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
from decimal import Decimal, InvalidOperation
import json
import math
import sys
from pathlib import Path

ABS_TOL = 1e-9
REL_TOL = 1e-9
NA = {"", "NA", "NaN", "nan", "None"}


def load(path: Path):
    """Stream records, allowing provenance comments only before the header."""
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        header = next((line for line in stream if not line.startswith("#")), "")
        fields = next(csv.reader([header], strict=True))
        if not fields or any(not f.strip() for f in fields) or len(set(fields)) != len(fields):
            raise ValueError("empty or ambiguous CSV header")
        for row in csv.DictReader(stream, fieldnames=fields, strict=True):
            if None in row or None in row.values():
                raise ValueError("ragged CSV record")
            yield row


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
            x, y = Decimal(e), Decimal(r)
            ok = x.is_finite() and y.is_finite() and x == y
        except InvalidOperation:
            ok = e == r
        return ok, None, None
    e, r = float(exp), float(rec)
    if not math.isfinite(e) or not math.isfinite(r):
        return False, None, None
    ad = abs(e - r)
    rd = ad / abs(e) if e != 0 else (0.0 if ad == 0 else math.inf)
    return (ad <= ABS_TOL or rd <= REL_TOL), ad, rd


def run(spec: list[dict]):
    if not isinstance(spec, list) or not spec:
        raise ValueError("no comparisons specified")
    ids = set()
    detail, summary = [], []
    for c in spec:
        if not c["id"] or c["id"] in ids or not isinstance(c["keys"], list) or not c["keys"]:
            raise ValueError("invalid comparison identifier or keys")
        ids.add(c["id"])
        if not isinstance(c["columns"], dict) or not c["columns"] or set(c.get("exact", [])) - c["columns"].keys():
            raise ValueError("invalid comparison columns")
        if set(c.get("text", [])) - c["columns"].keys():
            raise ValueError("unknown text column")
        exp_rows, rec_rows = load(c["expected"]), load(c["recomputed"])
        key_map = c.get("key_map", {})
        vmap = c.get("value_map", {})

        def ekey(r):
            return tuple(vmap.get(k, {}).get(r[k], r[k]) for k in c["keys"])

        def rkey(r):
            return tuple(r[key_map.get(k, k)] for k in c["keys"])

        def checked(key):
            if any(not v.strip() or v.strip() in NA for v in key):
                raise ValueError("missing comparison key")
            return key

        rec_idx, seen = {}, set()
        dup = n_pass = n_fail = missing = n_rec = n_exp = compared = 0
        for r in rec_rows:
            n_rec += 1
            k = checked(rkey(r))
            dup += k in rec_idx
            rec_idx[k] = r
        for er in exp_rows:
            n_exp += 1
            k = checked(ekey(er))
            dup += k in seen
            seen.add(k)
            rr = rec_idx.get(k)
            if rr is None:
                missing += 1
                detail.append({"check": c["id"], "key": "|".join(k), "column": "<row>", "expected": "present",
                               "recomputed": "absent", "abs_diff": "", "rel_diff": "", "tolerance": "exact", "status": "FAIL"})
                continue
            for ecol, rcol in c["columns"].items():
                exact = ecol in c.get("exact", [])
                if ecol in c.get("text", []):
                    ok, ad, rd = er[ecol] == rr[rcol], None, None
                    exact = True
                else:
                    ok, ad, rd = compare_value(er[ecol], rr[rcol], exact)
                compared += 1
                n_pass += ok
                n_fail += not ok
                if not ok or c.get("record_all", False):
                    detail.append({"check": c["id"], "key": "|".join(k), "column": ecol, "expected": er[ecol],
                                   "recomputed": rr[rcol], "abs_diff": "" if ad is None else ad,
                                   "rel_diff": "" if rd is None else rd,
                                   "tolerance": "exact" if exact else f"abs<={ABS_TOL} or rel<={REL_TOL}",
                                   "status": "PASS" if ok else "FAIL"})
        if not n_exp:
            raise ValueError("empty reference table")
        def issue(key, expected, actual):
            detail.append({"check": c["id"], "key": key, "column": "<row>", "expected": expected,
                           "recomputed": actual, "abs_diff": "", "rel_diff": "",
                           "tolerance": "exact", "status": "FAIL"})

        if dup:
            issue("<duplicates>", "unique across each input", f"{dup} duplicate occurrence(s)")
        extra = 0
        for key in rec_idx:
            if key not in seen:
                extra += 1
                issue("|".join(key), "absent", "present")

        summary.append({"check": c["id"], "expected_file": str(c["expected"]), "expected_rows": n_exp,
                        "recomputed_rows": n_rec, "unmatched_expected_rows": missing,
                        "extra_recomputed_rows": extra, "duplicate_occurrences": dup, "values_compared": compared,
                        "values_pass": n_pass, "values_fail": n_fail,
                        "status": "PASS" if not (dup or missing or n_fail or extra) else "FAIL"})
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
