"""RENAL-FAERS scientific reproduction entry point.

  python reproduce.py preflight  [--config CONFIG.json]
  python reproduce.py synthetic                      # Tier 1, public, no private inputs
  python reproduce.py verify     --config CONFIG.json  # Tier 2: statistics from 2x2 cells vs frozen reference
  python reproduce.py upstream   --config CONFIG.json  # Tier 4 (partial): independent P0-P5 from legacy DB
  python reproduce.py end-to-end --config CONFIG.json  # Tier 4: raw FDA archives -> tables (checkpointed)

Private inputs (FAERS-derived databases, collision registers, renal dictionary, frozen
reference outputs) are NOT in this repository. Their locations are given in a local JSON
config (see environment/config.example.json). Every command exits non-zero with an
informative message when a required input, dependency or resource is missing.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IND = ROOT / "reproducibility" / "independent"


def fail(msg, code=2):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def load_config(path):
    if not path:
        fail("--config is required for this command (see environment/config.example.json)")
    p = Path(path)
    if not p.is_file():
        fail(f"config not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def preflight(cfg, need):
    report, ok = [], True
    report.append(("python", platform.python_version(), sys.version_info >= (3, 10)))
    dd = importlib.util.find_spec("duckdb") is not None
    if dd:
        import duckdb
        major = int(duckdb.__version__.split(".")[0])
        # The legacy audit database was written by DuckDB 2.0.0 (R); older readers cannot open it.
        report.append(("duckdb (python)", duckdb.__version__ + ("" if major >= 2 else " (>=2.0 required to read the legacy DB)"),
                       major >= 2 or "upstream" not in need))
    else:
        report.append(("duckdb (python)", "MISSING: pip install -r environment/requirements-reproducibility.txt", False))
    rs = (cfg or {}).get("rscript") or shutil.which("Rscript")
    rs_ok = bool(rs) and (Path(rs).is_file() or shutil.which(rs) is not None)
    report.append(("Rscript", rs if rs_ok else f"not found: {rs} (needed only for end-to-end)", rs_ok or "end-to-end" not in need))
    free = shutil.disk_usage(ROOT).free / 1e9
    report.append(("free disk GB (repo volume)", f"{free:.1f}", free > 2))
    for key, spec in (cfg or {}).get("inputs", {}).items():
        if spec.get("required_for") and not set(spec["required_for"]) & set(need):
            continue
        p = Path(spec["path"])
        exists = p.exists()
        good = exists
        detail = "present" if exists else "MISSING"
        if exists and spec.get("sha256") and p.is_file():
            if p.stat().st_size > 2e9:
                detail = "present (hash check skipped: >2 GB)"
            else:
                match = sha256(p) == spec["sha256"]
                good = match
                detail = "sha256 OK" if match else "SHA256 MISMATCH"
        report.append((f"input:{key}", detail, good))
    for name, val, good in report:
        ok &= bool(good)
        print(f"{'OK ' if good else 'BAD'}  {name}: {val}")
    return ok


def environment_report():
    """Provenance record a researcher can attach to a reproduction report (no paths, no personal data)."""
    rep = {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(),
           "TZ": os.environ.get("TZ"), "repository_commit": None, "duckdb_python": None, "Rscript": None,
           "renv_lock_packages": {}, "manifest_sha256": sha256(ROOT / "RELEASE_MANIFEST.csv")}
    try:
        rep["repository_commit"] = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                                                  text=True, timeout=30).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        pass
    if importlib.util.find_spec("duckdb"):
        import duckdb
        rep["duckdb_python"] = duckdb.__version__
    rs = shutil.which("Rscript")
    if rs:
        out = subprocess.run([rs, "--version"], capture_output=True, text=True, timeout=60)
        rep["Rscript"] = (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr) else "unknown"
    lock = ROOT / "environment" / "renv.lock.json"
    if lock.is_file():
        d = json.loads(lock.read_text(encoding="utf-8"))
        rep["renv_lock_R"] = d.get("R", {}).get("Version")
        rep["renv_lock_packages"] = {k: v.get("Version") for k, v in d.get("Packages", {}).items()}
    return rep


def run(cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd])
    if r.returncode:
        fail(f"step failed with exit code {r.returncode}", r.returncode)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["env", "preflight", "synthetic", "verify", "upstream", "end-to-end"])
    ap.add_argument("--config")
    ap.add_argument("--out", default=None, help="output directory (default: config 'output_dir')")
    a = ap.parse_args()
    py = sys.executable
    if a.command == "env":
        print(json.dumps(environment_report(), indent=1))
        return
    if a.command == "synthetic":
        if importlib.util.find_spec("duckdb") is None:
            fail("duckdb missing: pip install -r environment/requirements-reproducibility.txt")
        run([py, "-m", "unittest", "tests/test_scientific_reproducibility.py", "-v"])
        return
    cfg = load_config(a.config) if a.command != "preflight" or a.config else None
    if a.command == "preflight":
        sys.exit(0 if preflight(cfg, ["verify", "upstream", "end-to-end"]) else 1)
    if not preflight(cfg, [a.command]):
        fail("preflight failed; see lines marked BAD")
    out = Path(a.out or cfg["output_dir"]) / a.command.replace("-", "_")
    if out.exists() and any(out.iterdir()):
        fail(f"output directory not empty: {out} (outputs are never overwritten)")
    out.mkdir(parents=True, exist_ok=True)
    inp = {k: v["path"] for k, v in cfg["inputs"].items()}
    if a.command == "verify":
        run([py, "-I", IND / "paired_statistics.py", "--cells", inp["row_level_cells"], "--out", out / "recomputed"])
        spec = json.loads(Path(cfg["reference_spec"]).read_text(encoding="utf-8"))
        for c in spec:
            c["recomputed"] = str(out / "recomputed" / Path(c["recomputed"]).name)
        (out / "spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
        run([py, "-I", IND / "reconcile.py", "--spec", out / "spec.json", "--out", out / "reconciliation"])
    elif a.command == "upstream":
        run([py, "-I", IND / "g2_policy_counts.py", "--source-db", inp["legacy_db"], "--dictionary", inp["renal_dictionary"],
             "--collisions-ref", inp["collisions_ref"], "--collisions-ext", inp["collisions_ext"],
             "--scratch-db", out / "scratch.duckdb", "--out", out / "counts"])
        run([py, "-I", IND / "paired_statistics.py", "--cells", out / "counts" / "INDEPENDENT_POLICY_CELLS.csv", "--out", out / "recomputed"])
    elif a.command == "end-to-end":
        plan = cfg.get("end_to_end_plan")
        if not plan or not Path(plan).is_file():
            fail("end_to_end_plan (checkpoint plan JSON) missing from config")
        run([py, "-I", ROOT / "reproducibility" / "pipeline" / "checkpoint.py", "--plan", plan, "--state-dir", out / "checkpoints"])
    print(f"DONE: outputs in {out}")


if __name__ == "__main__":
    main()
