"""Independent re-implementation of the G2 P0-P5 identity-policy counting.

STATUS: NEWLY DEVELOPED VALIDATION INFRASTRUCTURE (2026-12-07). NOT the original
script. The original implementation is g2_03_sensitivity.R (RENAL-ROBUST final
acceptance audit, 2026-11-19). This module re-derives the policy units, renal units
and per-drug 2x2 cells from the ingested FAERS legacy tables (demo, drug, reac) with
independently written SQL, so that agreement is evidence, not tautology.

The source database is ATTACHed READ_ONLY and is never modified. Working tables live
in a separate scratch database. Requires locally held, non-public inputs:
  --source-db     legacy_audit.duckdb built by g2_01_build_legacy_db.R from FDA FAERS
                  legacy quarterly ASCII archives (2004Q1-2012Q3)
  --dictionary    renal dictionary CSV (columns pt_key, analysis_scope); the 85
                  'primary_core' terms define comparative Endpoint A
  --collisions-ref / --collisions-ext  private collision disposition registers
These inputs are confidential/licensed and are NOT distributed in the public repository.

Policy definitions (identical in meaning to the original):
  P0 every DEMO row in scope (period, ISR)
  P1 per ISR keep the row of the latest period                       (ISR replacement)
  P2 per CASE keep latest FDA_DT, then highest numeric ISR, then latest period
  P3 P1 then the P2 CASE rule                                         (reference)
  P4 P1 rows for non-collision ISRs and collision ISRs with disposition
     SUPPORTED_SAME_CASE; all P0 rows for other collision ISRs; then CASE rule
  P5 P1 rows excluding every collision ISR (ISR with >1 distinct CASE); then CASE rule
Drug exposure: Primary Suspect (ROLE_COD='PS'), non-empty DRUGNAME, exact label.
Renal unit: unit with >=1 reaction PT in the 85-term primary_core set (upper-cased).
Reported drug set per scope: top 25 drugs by P3 renal count (a) UNION drugs appearing
as PS on a collision ISR with a renal PT; restricted to drugs present under P3.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import duckdb

MISSING_REF = ("2006Q1", "2006Q2", "2006Q3", "2006Q4", "2012Q1")
POLICIES = {
    "P0": "P0_ROW_LEVEL_NAIVE",
    "P1": "P1_ISR_LATEST_VERSION",
    "P2": "P2_CASE_DEDUP_NO_ISR_REPLACEMENT",
    "P3": "P3_FDA_ISR_REPLACEMENT_THEN_CASE_DEDUP",
    "P4": "P4_REPLACE_ONLY_SUPPORTED_SAME_CASE",
    "P5": "P5_EXCLUDE_ALL_COLLISION_ISR",
}


def case_rule(src: str) -> str:
    return f"""SELECT period, ISR FROM {src}
               QUALIFY row_number() OVER (PARTITION BY cs ORDER BY FDA_DT DESC,
                       TRY_CAST(ISR AS BIGINT) DESC, period DESC) = 1"""


def run_scope(con, scope_name: str, periods: list[str], supported: set[str]):
    con.execute("CREATE OR REPLACE TEMP TABLE sp(period VARCHAR)")
    con.executemany("INSERT INTO sp VALUES (?)", [(p,) for p in periods])
    con.execute("CREATE OR REPLACE TEMP TABLE sup(ISR VARCHAR)")
    con.executemany("INSERT INTO sup VALUES (?)", [(i,) for i in sorted(supported)])
    con.execute("""CREATE OR REPLACE TEMP TABLE base AS
                   SELECT period, ISR, "CASE" AS cs, FDA_DT FROM src.demo WHERE period IN (SELECT period FROM sp)""")
    con.execute("CREATE OR REPLACE TEMP TABLE cisr AS SELECT ISR FROM base GROUP BY ISR HAVING count(DISTINCT cs) > 1")
    con.execute("""CREATE OR REPLACE TEMP TABLE p1src AS SELECT * FROM base
                   QUALIFY row_number() OVER (PARTITION BY ISR ORDER BY period DESC) = 1""")
    defs = {
        "P0": "SELECT period, ISR FROM base",
        "P1": "SELECT period, ISR FROM p1src",
        "P2": case_rule("base"),
        "P3": case_rule("p1src"),
        "P4": case_rule("""(SELECT * FROM p1src WHERE ISR NOT IN (SELECT ISR FROM cisr) OR ISR IN (SELECT ISR FROM sup)
                            UNION ALL
                            SELECT * FROM base WHERE ISR IN (SELECT ISR FROM cisr) AND ISR NOT IN (SELECT ISR FROM sup))"""),
        "P5": case_rule("(SELECT * FROM p1src WHERE ISR NOT IN (SELECT ISR FROM cisr))"),
    }
    counts, cells = [], {}
    for p, sql in defs.items():
        con.execute(f"CREATE OR REPLACE TEMP TABLE units AS {sql}")
        con.execute("""CREATE OR REPLACE TEMP TABLE renal_units AS
                       SELECT DISTINCT u.period, u.ISR FROM units u
                       JOIN reac1 r ON r.period = u.period AND r.ISR = u.ISR
                       JOIN rpt ON rpt.PT = r.PT""")
        con.execute("""CREATE OR REPLACE TEMP TABLE unit_drug AS
                       SELECT DISTINCT u.period, u.ISR, g.DRUGNAME FROM units u
                       JOIN ps g ON g.period = u.period AND g.ISR = u.ISR""")
        n, r = con.execute("SELECT (SELECT count(*) FROM units), (SELECT count(*) FROM renal_units)").fetchone()
        extra = con.execute("""SELECT
              (SELECT count(*) FROM units WHERE ISR IN (SELECT ISR FROM cisr)),
              (SELECT coalesce(sum(nd*np),0) FROM
                 (SELECT period, ISR, count(*) nd FROM unit_drug GROUP BY period, ISR) x
                 JOIN (SELECT r.period, r.ISR, count(DISTINCT r.PT) np FROM reac1 r
                       JOIN units u ON u.period=r.period AND u.ISR=r.ISR GROUP BY r.period, r.ISR) y
                 USING (period, ISR)),
              (SELECT count(*) FROM unit_drug x JOIN renal_units y USING (period, ISR))""").fetchone()
        counts.append({"scope": scope_name, "policy": POLICIES[p], "units": n, "renal_units": r,
                       "units_from_collision_isr": extra[0], "ps_drug_event_pairs": extra[1],
                       "ps_drug_renal_units": extra[2]})
        for dname, exp_n, a in con.execute("""SELECT x.DRUGNAME, count(*), count(y.ISR)
                                             FROM unit_drug x LEFT JOIN renal_units y USING (period, ISR)
                                             GROUP BY x.DRUGNAME""").fetchall():
            cells[(dname, p)] = (a, exp_n - a, r - a, n - exp_n - (r - a))
    p3 = sorted(((v[0], k[0]) for k, v in cells.items() if k[1] == "P3"), key=lambda t: -t[0])
    top = [d for _, d in p3[:25]]
    tie_at_25 = len(p3) > 25 and p3[24][0] == p3[25][0]
    hit = {row[0] for row in con.execute("""SELECT DISTINCT g.DRUGNAME FROM ps g
              JOIN cisr USING (ISR) JOIN reac1 r ON r.period=g.period AND r.ISR=g.ISR
              JOIN rpt ON rpt.PT=r.PT""").fetchall()}
    p3_drugs = {k[0] for k in cells if k[1] == "P3"}
    chosen = sorted((set(top) | hit) & p3_drugs)
    out = []
    for dname in chosen:
        for p in POLICIES:
            if (dname, p) in cells:
                a, b, c, d = cells[(dname, p)]
                out.append({"scope": scope_name, "DRUGNAME": dname, "policy": POLICIES[p], "policy_short": p,
                            "a": a, "b": b, "c": c, "d": d})
    return counts, out, {"scope": scope_name, "top25_tie_at_boundary": tie_at_25,
                         "collision_isr": con.execute("SELECT count(*) FROM cisr").fetchone()[0],
                         "reported_drugs": len(chosen)}


class InputError(SystemExit):
    """Raised for invalid or missing inputs; exits with code 2 and a readable message."""

    def __init__(self, msg):
        import sys
        print(f"INPUT_ERROR: {msg}", file=sys.stderr)  # SystemExit(int) would otherwise print nothing
        super().__init__(2)


def read_csv(path, required=()):
    p = Path(path)
    if not p.is_file():
        raise InputError(f"file not found: {p}")
    with open(p, newline="", encoding="utf-8-sig") as h:
        reader = csv.DictReader(h)
        missing = set(required) - set(reader.fieldnames or [])
        if missing:
            raise InputError(f"{p.name}: missing required columns {sorted(missing)}")
        return list(reader)


def check_source(con):
    need = {"demo": {"period", "ISR", "CASE", "FDA_DT"}, "drug": {"period", "ISR", "ROLE_COD", "DRUGNAME"},
            "reac": {"period", "ISR", "PT"}}
    for table, cols in need.items():
        got = {r[0] for r in con.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_catalog='src' AND table_name=?", [table]).fetchall()}
        if not got:
            raise InputError(f"source database has no table '{table}'")
        if cols - got:
            raise InputError(f"source table '{table}' missing columns {sorted(cols - got)}")


def write_csv(path: Path, rows):
    with path.open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-db", required=True)
    ap.add_argument("--dictionary", required=True)
    ap.add_argument("--collisions-ref", required=True)
    ap.add_argument("--collisions-ext", required=True)
    ap.add_argument("--scratch-db", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--memory-limit", default="3GB")
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args(argv)
    t0 = time.time()
    if not Path(a.source_db).is_file():
        raise InputError(f"source database not found: {a.source_db}")
    dictionary = read_csv(a.dictionary, ("pt_key", "analysis_scope"))
    ref = read_csv(a.collisions_ref, ("ISR", "technical_disposition"))
    ext = read_csv(a.collisions_ext, ("ISR", "technical_disposition"))
    if not any(r["analysis_scope"] == "primary_core" for r in dictionary):
        raise InputError("dictionary has no primary_core terms; the renal endpoint would be empty")
    a.out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(a.scratch_db)
    con.execute(f"SET memory_limit='{a.memory_limit}'")
    con.execute(f"SET threads={a.threads}")
    con.execute(f"SET temp_directory='{Path(a.scratch_db).parent.as_posix()}/spill'")
    con.execute(f"ATTACH '{Path(a.source_db).as_posix()}' AS src (READ_ONLY)")
    check_source(con)
    renal = sorted({r["pt_key"].upper() for r in dictionary if r["analysis_scope"] == "primary_core"})
    con.execute("CREATE OR REPLACE TEMP TABLE rpt(PT VARCHAR)")
    con.executemany("INSERT INTO rpt VALUES (?)", [(t,) for t in renal])
    con.execute("CREATE OR REPLACE TEMP TABLE ps AS SELECT DISTINCT period, ISR, DRUGNAME FROM src.drug WHERE ROLE_COD='PS' AND DRUGNAME <> ''")
    con.execute("CREATE OR REPLACE TEMP TABLE reac1 AS SELECT DISTINCT period, ISR, PT FROM src.reac")
    periods = [r[0] for r in con.execute("SELECT DISTINCT period FROM src.demo ORDER BY period").fetchall()]
    sup_ref = {r["ISR"] for r in ref if r["technical_disposition"] == "SUPPORTED_SAME_CASE"}
    sup_ext = sup_ref | {r["ISR"] for r in ext if r["technical_disposition"] == "SUPPORTED_SAME_CASE"}
    c30, r30, m30 = run_scope(con, "REFERENCE_30_PERIODS", [p for p in periods if p not in MISSING_REF], sup_ref)
    c35, r35, m35 = run_scope(con, "FULL_LEGACY_35_PERIODS", periods, sup_ext)
    write_csv(a.out / "INDEPENDENT_POLICY_COUNTS.csv", c30 + c35)
    write_csv(a.out / "INDEPENDENT_POLICY_CELLS.csv", sorted(r30 + r35, key=lambda r: (r["scope"], r["DRUGNAME"], r["policy"])))
    meta = {"renal_terms": len(renal), "periods": len(periods), "scopes": [m30, m35],
            "runtime_s": round(time.time() - t0, 1), "duckdb_version": duckdb.__version__}
    (a.out / "RUN_METADATA.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
