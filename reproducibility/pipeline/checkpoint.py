"""Checkpointed stage runner for RENAL-FAERS reproduction workflows.

A stage resumes only when its input, output, code, command, stage/global configuration,
relevant environment, runner, and declared upstream-dependency fingerprints match a
valid completed checkpoint. Checkpoint state is atomically published. Invalid or
incompatible metadata is quarantined and the stage is rerun; a stage is never marked
complete unless every declared output exists and hashes successfully.
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

CHECKPOINT_SCHEMA = 2
STAGE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
FINGERPRINT_ENV_KEYS = (
    "PATH", "PYTHONPATH", "VIRTUAL_ENV", "TZ", "LANG", "LC_ALL",
    "R_HOME", "R_LIBS_USER", "R_PROFILE_USER", "R_ENVIRON_USER",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def hashes(paths):
    result = {}
    for item in paths:
        path = Path(item)
        result[str(item)] = sha256(path) if path.is_file() else None
    return result


def stage_working_directory(stage, repo: Path) -> Path:
    value = stage.get("cwd")
    if value is None:
        return repo.resolve()
    path = Path(value)
    return (path if path.is_absolute() else repo / path).resolve()


def resolve_stage_paths(paths, stage_cwd: Path) -> list[Path]:
    resolved = []
    for value in paths:
        path = Path(value)
        resolved.append((path if path.is_absolute() else stage_cwd / path).resolve())
    return resolved


def resolved_hashes(paths: list[Path]) -> dict[str, str | None]:
    return {str(path): sha256(path) if path.is_file() else None for path in paths}


def output_signature(path: Path):
    try:
        stat = path.stat()
    except OSError:
        return None
    if not path.is_file():
        return None
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)


def git_sha(repo: Path):
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            text=True, stderr=subprocess.DEVNULL, timeout=10
        ).strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def env_fingerprint(extra_tools, effective_env=None, stage_env=None, tool_results=None):
    effective_env = effective_env or os.environ
    relevant_env = {key: effective_env.get(key) for key in FINGERPRINT_ENV_KEYS}
    fingerprint = {
        "python": platform.python_version(),
        "os": platform.platform(),
        "machine": platform.machine(),
        "TZ": os.environ.get("TZ"),
        "tools": {},
        # Hash only: stage environment values may contain private tokens.
        "runtime_env_sha256": canonical_hash(relevant_env),
        "stage_env_sha256": canonical_hash(stage_env or {}),
    }
    if tool_results is not None:
        fingerprint["tools"] = tool_results
    else:
        for name, argv in extra_tools.items():
            try:
                result = subprocess.run(argv, capture_output=True, text=True, timeout=120)
                fingerprint["tools"][name] = {
                    "returncode": result.returncode,
                    "version": (result.stdout or result.stderr).strip()[-500:],
                }
            except Exception as exc:
                fingerprint["tools"][name] = {"unavailable": type(exc).__name__}
    fingerprint["sha256"] = canonical_hash(fingerprint)
    return fingerprint


def _peak_rss_windows(handle) -> int | None:
    class PMC(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
        ]
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(int(handle)), ctypes.byref(pmc), pmc.cb
    )
    return int(pmc.PeakWorkingSetSize) if ok else None


def run_command(argv, log_path: Path, env, cwd=None, timeout_s=None):
    started = time.monotonic()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(log_path, "w", encoding="utf-8", errors="replace") as log:
            process = subprocess.Popen(
                argv, stdout=log, stderr=subprocess.STDOUT, env=env, cwd=cwd
            )
            try:
                return_code = process.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                log.write("\nERROR: stage command timed out and was terminated.\n")
                return 124, round(time.monotonic() - started, 2), None
            except KeyboardInterrupt:
                process.kill()
                process.wait()
                log.write("\nERROR: stage runner was interrupted; child command was terminated.\n")
                raise
            peak = None
            if os.name == "nt":
                peak = _peak_rss_windows(process._handle)
            else:
                import resource
                peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024
    except OSError as exc:
        log_path.write_text(f"ERROR: could not start stage command: {exc}\n", encoding="utf-8")
        return 127, round(time.monotonic() - started, 2), None
    return return_code, round(time.monotonic() - started, 2), peak


def atomic_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, sort_keys=True) + "\n"
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=path.parent, prefix=path.name + ".", suffix=".tmp", delete=False
        ) as stream:
            temp_path = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def load_checkpoint(path: Path, state_dir: Path, sid: str):
    if not path.exists():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        valid = (
            isinstance(record, dict)
            and record.get("schema_version") == CHECKPOINT_SCHEMA
            and record.get("stage") == sid
            and record.get("status") == "COMPLETED"
            and isinstance(record.get("command"), list)
            and all(isinstance(arg, str) for arg in record["command"])
            and isinstance(record.get("input_sha256"), dict)
            and isinstance(record.get("code_sha256"), dict)
            and isinstance(record.get("output_sha256"), dict)
            and bool(record["output_sha256"])
            and all(isinstance(value, str) and SHA256.fullmatch(value)
                    for group in (record["input_sha256"], record["code_sha256"], record["output_sha256"])
                    for value in group.values())
            and isinstance(record.get("environment"), dict)
            and isinstance(record["environment"].get("sha256"), str)
            and SHA256.fullmatch(record["environment"]["sha256"])
            and isinstance(record.get("stage_fingerprint"), str)
            and SHA256.fullmatch(record["stage_fingerprint"])
            and isinstance(record.get("finished_utc"), str)
        )
        if valid:
            return record
    except (OSError, UnicodeError, json.JSONDecodeError):
        pass
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    quarantine = state_dir / f"{sid}.corrupt.{stamp}.json"
    os.replace(path, quarantine)
    print(f"INVALID_CHECKPOINT {sid}: quarantined as {quarantine.name}")
    return None


def load_attempt(path: Path, state_dir: Path, sid: str):
    if not path.exists():
        return None, False
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        valid = (
            isinstance(record, dict)
            and record.get("schema_version") == CHECKPOINT_SCHEMA
            and record.get("stage") == sid
            and isinstance(record.get("status"), str)
            and record.get("status") in {"RUNNING", "FAILED", "COMPLETED"}
            and isinstance(record.get("stage_fingerprint"), str)
            and SHA256.fullmatch(record["stage_fingerprint"])
        )
        if valid:
            return record, False
    except (OSError, UnicodeError, json.JSONDecodeError):
        pass
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    quarantine = state_dir / f"{sid}.attempt-corrupt.{stamp}.json"
    os.replace(path, quarantine)
    print(f"INVALID_ATTEMPT {sid}: quarantined as {quarantine.name}; prior checkpoint cannot resume")
    return None, True


def validate_plan(plan):
    if not isinstance(plan, dict) or not isinstance(plan.get("stages"), list) or not plan["stages"]:
        raise ValueError("plan must contain a non-empty stages list")
    if plan.get("execution_mode", "serial") != "serial":
        raise ValueError(f"unsupported execution_mode: {plan.get('execution_mode')!r}; only 'serial' is supported")
    seen = set()
    for stage in plan["stages"]:
        if not isinstance(stage, dict):
            raise ValueError("each stage must be an object")
        sid = stage.get("id")
        if not isinstance(sid, str) or not STAGE_ID.fullmatch(sid) or sid in seen:
            raise ValueError(f"invalid or duplicate stage id: {sid!r}")
        seen.add(sid)
        if not isinstance(stage.get("command"), list) or not stage["command"]:
            raise ValueError(f"stage {sid} command must be a non-empty argv list")
        if any(not isinstance(arg, str) for arg in stage["command"]):
            raise ValueError(f"stage {sid} command arguments must all be strings")
        if stage.get("execution_mode", "serial") != "serial":
            raise ValueError(f"stage {sid} has unsupported execution_mode: {stage.get('execution_mode')!r}")
        if not isinstance(stage.get("outputs"), list):
            raise ValueError(f"stage {sid} outputs must be a list")
        for key in ("inputs", "code", "outputs"):
            if key in stage and not isinstance(stage[key], list):
                raise ValueError(f"stage {sid} {key} must be a list")
        if "env" in stage and not isinstance(stage["env"], dict):
            raise ValueError(f"stage {sid} env must be an object")
        if stage.get("timeout_s") is not None and (
            not isinstance(stage["timeout_s"], (int, float)) or stage["timeout_s"] <= 0
        ):
            raise ValueError(f"stage {sid} timeout_s must be positive")
        if "depends_on" in stage and (
            not isinstance(stage["depends_on"], list)
            or any(not isinstance(dep, str) for dep in stage["depends_on"])
            or len(set(stage["depends_on"])) != len(stage["depends_on"])
        ):
            raise ValueError(f"stage {sid} depends_on must be a unique list of stage IDs")
    completed_ids = set()
    for stage in plan["stages"]:
        sid = stage["id"]
        dependencies = set(stage.get("depends_on", []))
        unknown = dependencies - seen
        if unknown:
            raise ValueError(f"stage {sid} has unknown dependencies: {sorted(unknown)}")
        if not dependencies <= completed_ids:
            raise ValueError(f"stage {sid} dependencies must appear earlier in the plan")
        completed_ids.add(sid)
    return seen


def stage_fingerprint(stage, plan_env, plan_configuration, code_hashes, tools_hash,
                      runner_hash, dependency_state):
    definition = {
        "stage": stage,
        "plan_env_sha256": canonical_hash(plan_env or {}),
        "plan_configuration_sha256": canonical_hash(plan_configuration),
        "code_sha256": code_hashes,
        "tools_sha256": tools_hash,
        "runner_sha256": runner_hash,
        "dependency_state": dependency_state,
    }
    return canonical_hash(definition)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--state-dir", required=True, type=Path)
    parser.add_argument("--force", nargs="*", default=[])
    parser.add_argument("--only", nargs="*", default=None)
    args = parser.parse_args(argv)

    try:
        plan_path = args.plan.resolve(strict=True)
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        stage_ids = validate_plan(plan)
        if not isinstance(plan.get("env", {}), dict):
            raise ValueError("plan env must be an object")
        if not isinstance(plan.get("tools", {}), dict):
            raise ValueError("plan tools must be an object")
        if not isinstance(plan.get("min_free_disk_gb", 5), (int, float)) or plan.get("min_free_disk_gb", 5) < 0:
            raise ValueError("min_free_disk_gb must be a non-negative number")
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"INVALID_PLAN: {exc}", file=sys.stderr)
        return 2

    unknown = (set(args.force) | set(args.only or [])) - stage_ids
    if unknown:
        print(f"INVALID_PLAN: unknown stage id(s): {sorted(unknown)}", file=sys.stderr)
        return 2
    if args.only:
        selected = set(args.only)
        omitted_dependencies = {
            dep for stage in plan["stages"] if stage["id"] in selected
            for dep in stage.get("depends_on", []) if dep not in selected
        }
        if omitted_dependencies:
            print(f"INVALID_PLAN: --only must include dependencies: {sorted(omitted_dependencies)}",
                  file=sys.stderr)
            return 2

    state_dir = args.state_dir.resolve()
    state_dir.mkdir(parents=True, exist_ok=True)
    repo = Path(plan.get("repo", ".")).resolve()
    base_env = dict(os.environ)
    base_env.update({str(k): str(v) for k, v in plan.get("env", {}).items()})
    tools = plan.get("tools", {})
    if not isinstance(tools, dict):
        print("INVALID_PLAN: tools must be an object", file=sys.stderr)
        return 2
    base_environment = env_fingerprint(tools, base_env)
    tool_fp = base_environment["sha256"]
    runner_hash = sha256(Path(__file__).resolve())
    plan_configuration = {
        key: value for key, value in plan.items()
        if key not in {"stages", "repo", "min_free_disk_gb", "tools", "env"}
    }
    min_free_gb = float(plan.get("min_free_disk_gb", 5))
    overall = 0
    completed_state = {}

    for stage in plan["stages"]:
        sid = stage["id"]
        if args.only and sid not in args.only:
            continue

        checkpoint_path = state_dir / f"{sid}.checkpoint.json"
        stage_cwd = stage_working_directory(stage, repo)
        input_paths = resolve_stage_paths(stage.get("inputs", []), stage_cwd)
        output_paths = resolve_stage_paths(stage["outputs"], stage_cwd)
        code_paths = list(stage.get("code", []))
        runner_path = str(Path(__file__).resolve())
        code_paths = resolve_stage_paths(code_paths, stage_cwd)
        input_hashes = resolved_hashes(input_paths)
        code_hashes = resolved_hashes(code_paths + [Path(runner_path)])
        missing = [path for path, digest in {**input_hashes, **code_hashes}.items() if digest is None]
        if missing:
            record = {
                "schema_version": CHECKPOINT_SCHEMA, "stage": sid,
                "status": "BLOCKED_MISSING_INPUT", "missing": missing,
                "time": dt.datetime.now(dt.timezone.utc).isoformat(),
            }
            atomic_json(state_dir / f"{sid}.blocked.json", record)
            print(f"BLOCKED {sid}: missing declared input/code {missing}")
            return 2

        stage_env = {str(k): str(v) for k, v in stage.get("env", {}).items()}
        effective_env = dict(base_env)
        effective_env.update(stage_env)
        environment = env_fingerprint(
            {}, effective_env, stage_env, tool_results=base_environment["tools"]
        )
        dependency_state = {}
        for dependency in stage.get("depends_on", []):
            state = completed_state.get(dependency)
            if state is None:
                print(f"BLOCKED {sid}: dependency {dependency} has no verified completion state")
                return 2
            dependency_state[dependency] = state
        fingerprint = stage_fingerprint(
            stage, plan.get("env", {}), plan_configuration, code_hashes,
            tool_fp, runner_hash, dependency_state
        )
        previous = load_checkpoint(checkpoint_path, state_dir, sid)
        attempt_path = state_dir / f"{sid}.attempt.json"
        attempt, invalid_attempt = load_attempt(attempt_path, state_dir, sid)
        prior_attempt_incomplete = invalid_attempt or bool(
            attempt and attempt.get("status") in {"RUNNING", "FAILED"}
        )
        expected_output_keys = {str(path) for path in output_paths}
        outputs_match = bool(previous) and all(
            Path(path).is_file() and sha256(Path(path)) == digest
            for path, digest in previous["output_sha256"].items()
        ) and set(previous["output_sha256"]) == expected_output_keys

        if (
            previous and sid not in args.force
            and previous.get("stage_fingerprint") == fingerprint
            and previous.get("input_sha256") == input_hashes
            and previous.get("code_sha256") == code_hashes
            and previous.get("environment", {}).get("sha256") == environment["sha256"]
            and outputs_match
            and not prior_attempt_incomplete
        ):
            print(f"RESUMED {sid}: verified checkpoint {previous['finished_utc']}")
            completed_state[sid] = {
                "stage_fingerprint": previous["stage_fingerprint"],
                "output_sha256": previous["output_sha256"],
            }
            continue

        free_gb = shutil.disk_usage(state_dir).free / 1e9
        if free_gb < min_free_gb:
            print(f"BLOCKED {sid}: free disk {free_gb:.1f} GB < {min_free_gb} GB")
            return 2

        started = dt.datetime.now(dt.timezone.utc).isoformat()
        attempt_record = {
            "schema_version": CHECKPOINT_SCHEMA, "stage": sid, "status": "RUNNING",
            "stage_fingerprint": fingerprint, "started_utc": started,
        }
        # This marker makes any previous completion ineligible if the process is
        # interrupted or the rerun fails. The previous checkpoint remains intact.
        atomic_json(attempt_path, attempt_record)
        before_outputs = {str(path): output_signature(path) for path in output_paths}
        log_path = state_dir / f"{sid}.log"
        rc, seconds, peak = run_command(
            stage["command"], log_path, effective_env,
            cwd=stage_cwd, timeout_s=stage.get("timeout_s")
        )
        output_hashes = resolved_hashes(output_paths)
        not_generated = [
            path for path in output_paths
            if output_hashes[str(path)] is None
            or (before_outputs[str(path)] is not None
                and output_signature(path) == before_outputs[str(path)])
        ]
        if rc == 0 and not_generated:
            print(f"OUTPUT_NOT_GENERATED {sid}: {not_generated}")
        complete = rc == 0 and bool(output_hashes) and all(
            digest is not None for digest in output_hashes.values()
        ) and not not_generated
        record = {
            "schema_version": CHECKPOINT_SCHEMA,
            "stage": sid,
            "status": "COMPLETED" if complete else "FAILED",
            "command": stage["command"],
            "git_commit": git_sha(repo),
            "stage_fingerprint": fingerprint,
            "environment": environment,
            "input_sha256": input_hashes,
            "code_sha256": code_hashes,
            "output_sha256": output_hashes,
            "started_utc": started,
            "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "runtime_s": seconds,
            "peak_working_set_bytes": peak,
            "exit_code": rc,
            "validation_error": "OUTPUT_NOT_GENERATED" if not_generated else None,
            "log": str(log_path),
        }
        if complete:
            atomic_json(checkpoint_path, record)
            attempt_record.update({
                "status": "COMPLETED", "finished_utc": record["finished_utc"],
                "output_sha256": output_hashes, "exit_code": rc,
            })
            atomic_json(attempt_path, attempt_record)
        else:
            atomic_json(state_dir / f"{sid}.failed.json", record)
            attempt_record.update({
                "status": "FAILED", "finished_utc": record["finished_utc"],
                "output_sha256": output_hashes, "exit_code": rc,
                "validation_error": record["validation_error"],
            })
            atomic_json(attempt_path, attempt_record)
        print(f"{record['status']} {sid}: rc={rc} runtime={seconds}s peak={peak}")
        if not complete:
            return 1
        completed_state[sid] = {
            "stage_fingerprint": fingerprint,
            "output_sha256": output_hashes,
        }
    return overall


if __name__ == "__main__":
    raise SystemExit(main())
