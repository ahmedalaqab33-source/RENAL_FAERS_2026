"""Checkpointed stage runner for RENAL-FAERS reproduction workflows.

STATUS: NEWLY DEVELOPED INFRASTRUCTURE (2026-12-07).

Each stage is defined by: id, command (argv list), declared input files, declared code
files and expected output files. A checkpoint JSON records input/code/output SHA-256,
git commit, environment fingerprint, command, timestamps, runtime, peak memory, exit
code and validation status. A stage is skipped ("RESUMED") only when a prior checkpoint
has status COMPLETED, all input and code hashes are unchanged, the environment
fingerprint is unchanged, and all recorded outputs still exist with identical hashes.
Otherwise it is re-executed. Failed stages never overwrite a previous COMPLETED
checkpoint; the failure is written alongside it.

Usage:
  python checkpoint.py --plan plan.json --state-dir DIR [--force STAGE_ID ...] [--only STAGE_ID ...]
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def hashes(paths):
    out = {}
    for p in paths:
        pp = Path(p)
        out[str(p)] = sha256(pp) if pp.is_file() else None
    return out


def git_sha(repo: Path):
    try:
        return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return None


def env_fingerprint(extra_tools):
    fp = {"python": platform.python_version(), "os": platform.platform(), "machine": platform.machine(),
          "TZ": os.environ.get("TZ"), "tools": {}}
    for name, argv in extra_tools.items():
        try:
            fp["tools"][name] = subprocess.run(argv, capture_output=True, text=True, timeout=120).stdout.strip()[-200:]
        except Exception as exc:  # recorded, not hidden
            fp["tools"][name] = f"UNAVAILABLE: {exc}"
    fp["sha256"] = hashlib.sha256(json.dumps(fp, sort_keys=True).encode()).hexdigest()
    return fp


def _peak_rss_windows(handle) -> int | None:
    class PMC(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(handle)), ctypes.byref(pmc), pmc.cb)
    return int(pmc.PeakWorkingSetSize) if ok else None


def run_command(argv, log_path: Path, env):
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8", errors="replace") as log:
        p = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT, env=env)
        rc = p.wait()
        peak = None
        if os.name == "nt":
            peak = _peak_rss_windows(p._handle)  # handle remains valid until Popen is collected
        else:
            import resource
            peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024  # max over children
    return rc, round(time.time() - t0, 2), peak


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--state-dir", required=True, type=Path)
    ap.add_argument("--force", nargs="*", default=[])
    ap.add_argument("--only", nargs="*", default=None)
    a = ap.parse_args(argv)
    plan = json.loads(a.plan.read_text(encoding="utf-8"))
    a.state_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, **plan.get("env", {}))
    fp = env_fingerprint(plan.get("tools", {}))
    repo_sha = git_sha(Path(plan.get("repo", ".")))
    min_free_gb = plan.get("min_free_disk_gb", 5)
    overall = 0
    for st in plan["stages"]:
        sid = st["id"]
        if a.only and sid not in a.only:
            continue
        ck_path = a.state_dir / f"{sid}.checkpoint.json"
        ins, code = hashes(st.get("inputs", [])), hashes(st.get("code", []))
        missing = [k for k, v in {**ins, **code}.items() if v is None]
        if missing:
            rec = {"stage": sid, "status": "BLOCKED_MISSING_INPUT", "missing": missing,
                   "time": dt.datetime.now(dt.timezone.utc).isoformat()}
            (a.state_dir / f"{sid}.blocked.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
            print(f"BLOCKED {sid}: missing {missing}")
            overall = 2
            break
        prev = json.loads(ck_path.read_text(encoding="utf-8")) if ck_path.exists() else None
        if prev and sid not in a.force and prev.get("status") == "COMPLETED" \
                and prev["input_sha256"] == ins and prev["code_sha256"] == code \
                and prev["environment"]["sha256"] == fp["sha256"] \
                and all(Path(k).is_file() and sha256(Path(k)) == v for k, v in prev["output_sha256"].items()):
            print(f"RESUMED {sid}: verified checkpoint {prev['finished_utc']}")
            continue
        free_gb = shutil.disk_usage(a.state_dir).free / 1e9
        if free_gb < min_free_gb:
            print(f"BLOCKED {sid}: free disk {free_gb:.1f} GB < {min_free_gb} GB")
            overall = 2
            break
        started = dt.datetime.now(dt.timezone.utc).isoformat()
        rc, secs, peak = run_command(st["command"], a.state_dir / f"{sid}.log", env)
        outs = hashes(st.get("outputs", []))
        status = "COMPLETED" if rc == 0 and all(v is not None for v in outs.values()) else "FAILED"
        rec = {"stage": sid, "status": status, "command": st["command"], "git_commit": repo_sha,
               "environment": fp, "input_sha256": ins, "code_sha256": code, "output_sha256": outs,
               "started_utc": started, "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
               "runtime_s": secs, "peak_working_set_bytes": peak, "exit_code": rc,
               "log": str(a.state_dir / f"{sid}.log")}
        target = ck_path if status == "COMPLETED" else a.state_dir / f"{sid}.failed.json"
        target.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        print(f"{status} {sid}: rc={rc} runtime={secs}s peak={peak}")
        if status != "COMPLETED":
            overall = 1
            break
    sys.exit(overall)


if __name__ == "__main__":
    main()
