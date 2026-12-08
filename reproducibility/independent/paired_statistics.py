"""Independent re-implementation of the RENAL-FAERS paired ROR statistics.

STATUS: NEWLY DEVELOPED VALIDATION INFRASTRUCTURE (2026-12-07). This is NOT a
recovered historical script. It re-derives every downstream statistic from the
2x2 cell counts (a, b, c, d) only, using the Python standard library, so that it
shares no code with the original R implementation (g2_03_sensitivity.R and the
V1.2 scientific-analysis pipeline).

Definitions reproduced (from the original g2_03_sensitivity.R and V1.2 outputs):
  ROR   = (a*d)/(b*c); SE = sqrt(1/a+1/b+1/c+1/d); 95% CI = exp(log ROR +/- 1.96 SE)
  ROR is non-estimable when any cell is zero (no continuity correction).
  signal          = lower 95% limit > 1
  reference       = P3 (FDA ISR replacement then CASE de-duplication)
  ratio_vs_P3     = ROR_policy / ROR_P3   (paired only when both are estimable)
  Bland-Altman    = log(ROR_policy) - log(ROR_P3); LoA = mean +/- 1.96 * SD (n-1)
  quantiles       = Hyndman-Fan type 7 (R default)

Input CSV columns: scope, DRUGNAME, policy_short, a, b, c, d  (cells may be blank
when the drug label is absent under that policy). Lines starting with '#' ignored.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
from collections import defaultdict
from pathlib import Path

POLICIES = ["P0", "P1", "P2", "P3", "P4", "P5"]
REFERENCE = "P3"
Z = 1.96


def read_cells(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    required = {"scope", "DRUGNAME", "policy_short", "a", "b", "c", "d"}
    missing = required - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"{path}: missing required columns {sorted(missing)}")
    rows, seen = [], set()
    for line_no, r in enumerate(reader, start=2):
        key = (r["scope"], r["DRUGNAME"], r["policy_short"])
        if key in seen:
            raise ValueError(f"{path}: duplicate row for {key} (data line {line_no})")
        seen.add(key)
        if r["policy_short"] not in POLICIES:
            raise ValueError(f"{path}: unknown policy {r['policy_short']!r} (data line {line_no})")
        cells = {}
        for k in "abcd":
            v = (r.get(k) or "").strip()
            if v in ("", "NA"):
                cells[k] = None
                continue
            try:
                x = float(v)
            except ValueError:
                raise ValueError(f"{path}: cell {k}={v!r} is not numeric (data line {line_no})") from None
            # Counts must be exact non-negative integers; never round silently.
            if not math.isfinite(x) or x < 0 or x != int(x):
                raise ValueError(f"{path}: cell {k}={v!r} is not a non-negative integer count (data line {line_no})")
            cells[k] = int(x)
        if (None in cells.values()) and any(v is not None for v in cells.values()):
            raise ValueError(f"{path}: partially missing 2x2 cells for {key} (data line {line_no})")
        rows.append({"scope": r["scope"], "DRUGNAME": r["DRUGNAME"],
                     "policy_short": r["policy_short"], **cells})
    if not rows:
        raise ValueError(f"{path}: no data rows")
    return rows


def ror_row(a, b, c, d):
    if None in (a, b, c, d):
        return None
    if min(a, b, c, d) == 0:
        return None
    ror = (a * d) / (b * c)
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    lr = math.log(ror)
    return {"ror": ror, "se": se, "lcl95": math.exp(lr - Z * se), "ucl95": math.exp(lr + Z * se)}


def quantile7(xs, p):
    s = sorted(xs)
    n = len(s)
    h = (n - 1) * p
    lo = math.floor(h)
    hi = min(lo + 1, n - 1)
    return s[lo] + (h - lo) * (s[hi] - s[lo])


def avg_ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        r = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = r
        i = j + 1
    return ranks


def pearson(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy)


def kendall_tau_b(x, y):
    n = len(x)
    conc = disc = tx = ty = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx = (x[i] > x[j]) - (x[i] < x[j])
            dy = (y[i] > y[j]) - (y[i] < y[j])
            if dx == 0 and dy == 0:
                continue
            if dx == 0:
                tx += 1
            elif dy == 0:
                ty += 1
            elif dx == dy:
                conc += 1
            else:
                disc += 1
    return (conc - disc) / math.sqrt((conc + disc + tx) * (conc + disc + ty))


def sd(xs):
    m = sum(xs) / len(xs)
    return math.sqrt(sum((v - m) ** 2 for v in xs) / (len(xs) - 1))


def compute(rows: list[dict]):
    by = {(r["scope"], r["DRUGNAME"], r["policy_short"]): r for r in rows}
    scopes = sorted({r["scope"] for r in rows})
    row_out, tables = [], {"T02": [], "T03": [], "T04": [], "T05": [], "T07": []}
    for scope in scopes:
        drugs = sorted({r["DRUGNAME"] for r in rows if r["scope"] == scope})
        est = {}
        for dname in drugs:
            for p in POLICIES:
                r = by.get((scope, dname, p))
                est[(dname, p)] = ror_row(r["a"], r["b"], r["c"], r["d"]) if r else None
        for p in POLICIES:
            ratios, alt_l, ref_l = [], [], []
            trans = defaultdict(int)
            status_counts = defaultdict(int)
            for dname in drugs:
                r = by.get((scope, dname, p))
                e, ref = est[(dname, p)], est[(dname, REFERENCE)]
                present = r is not None and r["a"] is not None
                if e and ref:
                    status = "ESTIMABLE_PAIR"
                elif not present:
                    status = "ALTERNATIVE_ROW_ABSENT"
                elif e is None and ref is None:
                    status = "BOTH_ROR_NONESTIMABLE"
                elif e is None:
                    status = "ALTERNATIVE_ROR_NONESTIMABLE"
                else:
                    status = "REFERENCE_ROR_NONESTIMABLE"
                status_counts[status] += 1
                if e and ref:
                    s_alt, s_ref = e["lcl95"] > 1, ref["lcl95"] > 1
                    t = ("STABLE_SIGNAL" if s_alt and s_ref else "STABLE_NON_SIGNAL" if not s_alt and not s_ref
                         else "GAINED_SIGNAL" if s_alt else "LOST_SIGNAL")
                    ratio = e["ror"] / ref["ror"]
                    ratios.append(ratio)
                    alt_l.append(math.log(e["ror"]))
                    ref_l.append(math.log(ref["ror"]))
                else:
                    t = "ALTERNATIVE_ROW_ABSENT" if not present else "UNCLASSIFIABLE"
                    ratio = None
                trans[t] += 1
                row_out.append({"scope": scope, "DRUGNAME": dname, "policy_short": p,
                                "a": r["a"] if r else None, "b": r["b"] if r else None,
                                "c": r["c"] if r else None, "d": r["d"] if r else None,
                                "ror": e["ror"] if e else None, "se": e["se"] if e else None,
                                "lcl95": e["lcl95"] if e else None, "ucl95": e["ucl95"] if e else None,
                                "signal": (e["lcl95"] > 1) if e else None,
                                "P3_ror": ref["ror"] if ref else None,
                                "ratio_vs_P3": ratio, "transition": t, "estimability_status": status})
            n = len(ratios)
            logs = [math.log(v) for v in ratios]
            union = len(drugs)
            tables["T07"] += [{"scope": scope, "policy_short": p, "estimability_status": k, "rows": v}
                              for k, v in sorted(status_counts.items())]
            gained, lost = trans["GAINED_SIGNAL"], trans["LOST_SIGNAL"]
            classifiable = trans["STABLE_SIGNAL"] + trans["STABLE_NON_SIGNAL"] + gained + lost
            tables["T03"].append({"scope": scope, "policy_short": p, "union_rows": union,
                                  "classifiable_pairs": classifiable, "stable_signal": trans["STABLE_SIGNAL"],
                                  "stable_non_signal": trans["STABLE_NON_SIGNAL"], "gained_signals": gained,
                                  "lost_signals": lost, "total_changed": gained + lost,
                                  "unclassifiable_rows": union - classifiable,
                                  "pct_changed_classifiable": 100 * (gained + lost) / classifiable if classifiable else None})
            if n == 0:
                continue
            mean_l = sum(logs) / n
            sd_l = sd(logs) if n > 1 else 0.0
            tables["T02"].append({"scope": scope, "policy_short": p, "union_drug_rows": union,
                                  "estimable_pairs": n, "nonestimable_or_unmatched": union - n,
                                  # Recovered definition (reconciliation 2026-12-07): the frozen V1.2
                                  # median/Q1/Q3 are exp(type-7 quantile of log ratios), not type-7
                                  # quantiles of the raw ratios (first-pass rel. diff up to 1.2e-6).
                                  "median_ROR_ratio": math.exp(quantile7(logs, 0.5)),
                                  "geometric_mean_ROR_ratio": math.exp(mean_l),
                                  "Q1_ratio": math.exp(quantile7(logs, 0.25)), "Q3_ratio": math.exp(quantile7(logs, 0.75)),
                                  "minimum_ratio": min(ratios), "maximum_ratio": max(ratios),
                                  "maximum_absolute_log_shift": max(abs(v) for v in logs),
                                  "pct_ratio_outside_0_8_to_1_25": 100 * sum(1 for v in ratios if v < 0.8 or v > 1.25) / n})
            tables["T05"].append({"scope": scope, "policy_short": p, "n_pairs": n,
                                  "mean_log_difference": mean_l, "sd_log_difference": sd_l,
                                  "lower_descriptive_LOA": mean_l - Z * sd_l, "upper_descriptive_LOA": mean_l + Z * sd_l,
                                  "geometric_mean_ratio": math.exp(mean_l),
                                  "empirical_Q025": quantile7(logs, 0.025), "empirical_Q975": quantile7(logs, 0.975)})
            if n > 2:
                tables["T04"].append({"scope": scope, "policy_short": p, "n_pairs": n,
                                      "spearman_rho": pearson(avg_ranks(alt_l), avg_ranks(ref_l)),
                                      "kendall_tau": kendall_tau_b(alt_l, ref_l),
                                      "pearson_log_ror": pearson(alt_l, ref_l)})
    return row_out, tables


def write_csv(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else repr(v) if isinstance(v, float) else v) for k, v in r.items()})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cells", required=True, type=Path, help="CSV with scope, DRUGNAME, policy_short, a, b, c, d")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    rows = read_cells(a.cells)
    row_out, tables = compute(rows)
    write_csv(a.out / "ROW_LEVEL_RECOMPUTED.csv", row_out)
    for k, v in tables.items():
        write_csv(a.out / f"{k}_RECOMPUTED.csv", v)
    summary = {"rows": len(row_out),
               "individually_estimable_rows": sum(1 for r in row_out if r["ror"] is not None),
               "paired_estimable_rows": sum(1 for r in row_out if r["ratio_vs_P3"] is not None),
               "alternative_policy_paired_comparisons": sum(1 for r in row_out if r["ratio_vs_P3"] is not None and r["policy_short"] != REFERENCE)}
    (a.out / "SUMMARY.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
