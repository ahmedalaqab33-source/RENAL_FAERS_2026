"""Reconcile independently recomputed outputs against frozen reference outputs.

STATUS: NEWLY DEVELOPED VALIDATION INFRASTRUCTURE (2026-12-07).

Tolerance policy (declared before any comparison; never relaxed to obtain PASS):
  * integer counts, labels and classifications: exact equality
  * floating-point statistics: PASS if |diff| <= ABS_TOL or |diff|/|expected| <= REL_TOL
    ABS_TOL = 1e-9, REL_TOL = 1e-9 (double precision; stored CSVs carry ~15 significant digits)
  * missing (NA) must match missing exactly
Frozen reference files are opened read-only and are never written.

A spec file (JSON) lists comparisons:
  [{"id": "...", "expected": path, "recomputed": path, "keys": [...],
    "columns": {"expected_col": "recomputed_col", ...}, "exact": [expected_col, ...],
    "key_map": {"expected_key": "recomputed_key"}, "value_map": {"col": {"old": "new"}}}]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

ABS_TOL = 1e-9
REL_TOL = 1e-9
NA = {"", "NA", "NaN", "nan", "None"}


def load(path: Path):
    text = Path(path).read_text(encoding="utf-8-sig")
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    return list(csv.DictReader(io.StringIO("\n".join(lines))))


def norm_bool(v):
    s = str(v).strip()
    return {"TRUE": "True", "True": "True", "FALSE": "False", "False": "False"}.get(s, s)


def compare_value(exp, rec, exact):
    if exp in NA or rec in NA:
        ok = (exp in NA) and (rec in NA)
        return ok, None, None
    if exact:
        e, r = norm_bool(exp), norm_bool(rec)
        try:
            ok = float(e) == float(r)
        except ValueError:
            ok = e == r
        return ok, None, None
    e, r = float(exp), float(rec)
    ad = abs(e - r)
    rd = ad / abs(e) if e != 0 else (0.0 if ad == 0 else math.inf)
    return (ad <= ABS_TOL or rd <= REL_TOL), ad, rd


def run(spec: list[dict]):
    detail, summary = [], []
    for c in spec:
        exp_rows, rec_rows = load(c["expected"]), load(c["recomputed"])
        key_map = c.get("key_map", {})
        vmap = c.get("value_map", {})

        def ekey(r):
            return tuple(vmap.get(k, {}).get(r[k], r[k]) for k in c["keys"])

        def rkey(r):
            return tuple(r[key_map.get(k, k)] for k in c["keys"])

        rec_idx = {}
        dup = 0
        for r in rec_rows:
            k = rkey(r)
            dup += k in rec_idx
            rec_idx[k] = r
        exp_keys = [ekey(r) for r in exp_rows]
        dup += len(exp_keys) - len(set(exp_keys))
        n_pass = n_fail = 0
        missing = 0
        if dup:  # duplicate keys make the comparison ambiguous: never let one row silently win
            n_fail += dup
            detail.append({"check": c["id"], "key": "<duplicates>", "column": "<row>", "expected": "unique keys",
                           "recomputed": f"{dup} duplicate key(s)", "abs_diff": "", "rel_diff": "",
                           "tolerance": "exact", "status": "FAIL"})
        for er in exp_rows:
            k = ekey(er)
            rr = rec_idx.get(k)
            if rr is None:
                missing += 1
                n_fail += 1
                detail.append({"check": c["id"], "key": "|".join(k), "column": "<row>", "expected": "present",
                               "recomputed": "absent", "abs_diff": "", "rel_diff": "", "tolerance": "exact", "status": "FAIL"})
                continue
            for ecol, rcol in c["columns"].items():
                exact = ecol in c.get("exact", [])
                ok, ad, rd = compare_value(er[ecol], rr[rcol], exact)
                n_pass += ok
                n_fail += not ok
                if not ok or c.get("record_all", False):
                    detail.append({"check": c["id"], "key": "|".join(k), "column": ecol, "expected": er[ecol],
                                   "recomputed": rr[rcol], "abs_diff": "" if ad is None else ad,
                                   "rel_diff": "" if rd is None else rd,
                                   "tolerance": "exact" if exact else f"abs<={ABS_TOL} or rel<={REL_TOL}",
                                   "status": "PASS" if ok else "FAIL"})
        extra = len(rec_rows) - (len(exp_rows) - missing)
        summary.append({"check": c["id"], "expected_file": str(c["expected"]), "expected_rows": len(exp_rows),
                        "recomputed_rows": len(rec_rows), "unmatched_expected_rows": missing,
                        "extra_recomputed_rows": extra, "values_compared": n_pass + n_fail,
                        "values_pass": n_pass, "values_fail": n_fail,
                        "status": "PASS" if n_fail == 0 and extra == 0 else "FAIL"})
    return summary, detail


def write(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as h:
        if not rows:
            h.write("status\nNO_DIFFERENCES\n")
            return
        w = csv.DictWriter(h, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    summary, detail = run(json.loads(a.spec.read_text(encoding="utf-8")))
    write(a.out / "RECONCILIATION_SUMMARY.csv", summary)
    write(a.out / "RECONCILIATION_DETAIL.csv", detail)
    bad = [s for s in summary if s["status"] != "PASS"]
    for s in summary:
        print(f'{s["status"]}  {s["check"]}  rows={s["expected_rows"]}  values={s["values_compared"]}  fail={s["values_fail"]}  extra={s["extra_recomputed_rows"]}')
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
