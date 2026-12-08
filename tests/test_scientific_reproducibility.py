"""Tier 1 synthetic validation of the RENAL-FAERS scientific reproduction tooling.

Runs without any proprietary or confidential resource. Expected values are hand-derived
(see synthetic_data/g2_legacy/README.md) or are textbook values that R reproduces
(quantile type 7, Spearman with average ranks, Kendall tau-b).
Run:  python -m unittest tests/test_scientific_reproducibility.py -v
DuckDB-dependent tests are reported as errors, not skipped, when duckdb is missing.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "synthetic_data" / "g2_legacy"
IND = ROOT / "reproducibility" / "independent"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ps = load("paired_statistics", IND / "paired_statistics.py")
rc = load("reconcile", IND / "reconcile.py")


def rows(path):
    with open(path, newline="", encoding="utf-8-sig") as h:
        return list(csv.DictReader(h))


def build_fixture_db(target: Path):
    import duckdb
    con = duckdb.connect(str(target))
    for t in ("demo", "drug", "reac"):
        con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv('{(FIX / (t + '.csv')).as_posix()}', all_varchar=true, header=true)")
    con.execute("UPDATE drug SET DRUGNAME = coalesce(DRUGNAME, '')")
    con.close()


class FormulaTests(unittest.TestCase):
    def test_ror_and_wald_interval(self):
        r = ps.ror_row(10, 20, 30, 40)
        self.assertAlmostEqual(r["ror"], 400 / 600, places=15)
        se = math.sqrt(1 / 10 + 1 / 20 + 1 / 30 + 1 / 40)
        self.assertAlmostEqual(r["se"], se, places=15)
        self.assertAlmostEqual(r["lcl95"], math.exp(math.log(400 / 600) - 1.96 * se), places=15)

    def test_zero_cell_is_nonestimable_without_correction(self):
        for cells in [(0, 1, 1, 1), (1, 0, 1, 1), (1, 1, 0, 1), (1, 1, 1, 0)]:
            self.assertIsNone(ps.ror_row(*cells))

    def test_missing_cells_are_nonestimable(self):
        self.assertIsNone(ps.ror_row(None, 1, 1, 1))

    def test_quantile_type7_matches_r(self):
        # R: quantile(c(1,2,3,4), c(.25,.5,.975)) -> 1.75 2.5 3.925
        self.assertAlmostEqual(ps.quantile7([4, 1, 3, 2], 0.25), 1.75)
        self.assertAlmostEqual(ps.quantile7([4, 1, 3, 2], 0.5), 2.5)
        self.assertAlmostEqual(ps.quantile7([4, 1, 3, 2], 0.975), 3.925)

    def test_spearman_and_kendall_with_ties_match_r(self):
        x, y = [1, 2, 2, 3], [1, 3, 2, 4]
        # R: cor(x,y,method="spearman") = 0.9486833 ; method="kendall" = 0.9128709
        self.assertAlmostEqual(ps.pearson(ps.avg_ranks(x), ps.avg_ranks(y)), 0.9486832980505138, places=12)
        self.assertAlmostEqual(ps.kendall_tau_b(x, y), 0.9128709291752769, places=12)

    def test_signal_rule_is_strict_lower_limit_above_one(self):
        rows_in = [{"scope": "S", "DRUGNAME": "X", "policy_short": p, "a": 50, "b": 50, "c": 50, "d": 50} for p in ps.POLICIES]
        out, tables = ps.compute(rows_in)
        self.assertTrue(all(r["signal"] is False for r in out))  # ROR = 1 exactly: not a signal
        self.assertTrue(all(r["transition"] == "STABLE_NON_SIGNAL" for r in out))


class SyntheticPolicyTests(unittest.TestCase):
    """Hand-derived P0-P5 expectations on the synthetic legacy fixture."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="renal_t1_"))
        build_fixture_db(cls.tmp / "fixture.duckdb")
        cls.out = cls.tmp / "out"
        cmd = [sys.executable, "-I", str(IND / "g2_policy_counts.py"),
               "--source-db", str(cls.tmp / "fixture.duckdb"),
               "--dictionary", str(FIX / "dictionary.csv"),
               "--collisions-ref", str(FIX / "collisions_ref.csv"),
               "--collisions-ext", str(FIX / "collisions_ext.csv"),
               "--scratch-db", str(cls.tmp / "scratch.duckdb"), "--out", str(cls.out),
               "--memory-limit", "256MB", "--threads", "1"]
        cls.proc = subprocess.run(cmd, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_runs(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)

    def test_policy_denominators_exact(self):
        exp = {(r["scope"], r["policy"]): r for r in rows(FIX / "EXPECTED_POLICY_COUNTS.csv")}
        got = {(r["scope"], r["policy"]): r for r in rows(self.out / "INDEPENDENT_POLICY_COUNTS.csv")}
        self.assertEqual(set(exp), set(got))
        for k, e in exp.items():
            for col in ("units", "renal_units", "units_from_collision_isr", "ps_drug_event_pairs", "ps_drug_renal_units"):
                self.assertEqual(int(got[k][col]), int(e[col]), f"{k} {col}")

    def test_contingency_cells_exact(self):
        exp = {(r["scope"], r["DRUGNAME"], r["policy_short"]): r for r in rows(FIX / "EXPECTED_POLICY_CELLS.csv")}
        got = {(r["scope"], r["DRUGNAME"], r["policy_short"]): r for r in rows(self.out / "INDEPENDENT_POLICY_CELLS.csv")}
        self.assertEqual(set(exp), set(got))
        for k, e in exp.items():
            self.assertEqual(tuple(int(got[k][c]) for c in "abcd"), tuple(int(e[c]) for c in "abcd"), str(k))

    def test_cell_identities(self):
        n = {(r["scope"], r["policy"]): r for r in rows(self.out / "INDEPENDENT_POLICY_COUNTS.csv")}
        for r in rows(self.out / "INDEPENDENT_POLICY_CELLS.csv"):
            tot = sum(int(r[c]) for c in "abcd")
            self.assertEqual(tot, int(n[(r["scope"], r["policy"])]["units"]))
            self.assertEqual(int(r["a"]) + int(r["c"]), int(n[(r["scope"], r["policy"])]["renal_units"]))

    def test_metadata(self):
        meta = json.loads((self.out / "RUN_METADATA.json").read_text())
        self.assertEqual(meta["renal_terms"], 1)
        self.assertEqual([s["collision_isr"] for s in meta["scopes"]], [2, 2])


class RegressionContractTests(unittest.TestCase):
    def _spec(self, tmp, expected_rows, recomputed_rows):
        e, r = tmp / "e.csv", tmp / "r.csv"
        for path, data in ((e, expected_rows), (r, recomputed_rows)):
            with path.open("w", newline="") as h:
                w = csv.DictWriter(h, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)
        return [{"id": "X", "expected": str(e), "recomputed": str(r), "keys": ["k"],
                 "columns": {"n": "n", "v": "v"}, "exact": ["n"]}]

    def test_detects_count_change_and_numeric_drift(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            base = [{"k": "1", "n": "5", "v": "0.5"}]
            self.assertEqual(rc.run(self._spec(tmp, base, base))[0][0]["status"], "PASS")
            self.assertEqual(rc.run(self._spec(tmp, base, [{"k": "1", "n": "6", "v": "0.5"}]))[0][0]["status"], "FAIL")
            self.assertEqual(rc.run(self._spec(tmp, base, [{"k": "1", "n": "5", "v": "0.5000001"}]))[0][0]["status"], "FAIL")
            self.assertEqual(rc.run(self._spec(tmp, base, [{"k": "1", "n": "5", "v": ""}]))[0][0]["status"], "FAIL")
            self.assertEqual(rc.run(self._spec(tmp, base, [{"k": "2", "n": "5", "v": "0.5"}]))[0][0]["status"], "FAIL")

    def test_tolerance_is_declared_not_relaxed(self):
        self.assertEqual((rc.ABS_TOL, rc.REL_TOL), (1e-9, 1e-9))


class CheckpointTests(unittest.TestCase):
    def test_resume_skips_only_verified_stage(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            src, out = tmp / "in.txt", tmp / "out.txt"
            src.write_text("synthetic")
            code = "import shutil,sys;shutil.copy(sys.argv[1],sys.argv[2])"
            plan = {"repo": str(ROOT), "min_free_disk_gb": 0, "stages": [
                {"id": "copy", "command": [sys.executable, "-c", code, str(src), str(out)],
                 "inputs": [str(src)], "code": [], "outputs": [str(out)]}]}
            (tmp / "plan.json").write_text(json.dumps(plan))
            run = lambda: subprocess.run([sys.executable, "-I", str(ROOT / "reproducibility/pipeline/checkpoint.py"),
                                          "--plan", str(tmp / "plan.json"), "--state-dir", str(tmp / "state")],
                                         capture_output=True, text=True)
            first = run()
            self.assertIn("COMPLETED copy", first.stdout)
            self.assertIn("RESUMED copy", run().stdout)
            src.write_text("changed input")
            self.assertIn("COMPLETED copy", run().stdout)
            out.write_text("tampered output")
            self.assertIn("COMPLETED copy", run().stdout)

    def test_missing_input_blocks(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            plan = {"min_free_disk_gb": 0, "stages": [{"id": "s", "command": [sys.executable, "-c", "pass"],
                                                       "inputs": [str(tmp / "absent.csv")], "outputs": []}]}
            (tmp / "plan.json").write_text(json.dumps(plan))
            r = subprocess.run([sys.executable, "-I", str(ROOT / "reproducibility/pipeline/checkpoint.py"),
                                "--plan", str(tmp / "plan.json"), "--state-dir", str(tmp / "state")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("BLOCKED", r.stdout)

    def test_failed_stage_keeps_previous_completed_checkpoint(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            src, out = tmp / "in.txt", tmp / "out.txt"
            src.write_text("v1")
            ok = "import shutil,sys;shutil.copy(sys.argv[1],sys.argv[2])"
            plan = {"min_free_disk_gb": 0, "stages": [{"id": "s", "command": [sys.executable, "-c", ok, str(src), str(out)],
                                                       "inputs": [str(src)], "outputs": [str(out)]}]}
            (tmp / "plan.json").write_text(json.dumps(plan))
            run = lambda: subprocess.run([sys.executable, "-I", str(ROOT / "reproducibility/pipeline/checkpoint.py"),
                                          "--plan", str(tmp / "plan.json"), "--state-dir", str(tmp / "state")], capture_output=True, text=True)
            self.assertEqual(run().returncode, 0)
            good = (tmp / "state" / "s.checkpoint.json").read_text()
            plan["stages"][0]["command"] = [sys.executable, "-c", "raise SystemExit(3)"]
            (tmp / "plan.json").write_text(json.dumps(plan))
            src.write_text("v2")  # force re-execution
            r = run()
            self.assertEqual(r.returncode, 1)
            self.assertEqual((tmp / "state" / "s.checkpoint.json").read_text(), good)
            self.assertTrue((tmp / "state" / "s.failed.json").exists())


class InputValidationTests(unittest.TestCase):
    """Invalid inputs must fail loudly, never be coerced."""

    HEAD = "scope,DRUGNAME,policy_short,a,b,c,d\n"

    def _cells(self, body):
        d = Path(tempfile.mkdtemp(prefix="renal_cells_"))
        p = d / "cells.csv"
        p.write_text(self.HEAD + body)
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return p

    def test_rejects_non_integer_negative_and_text_counts(self):
        for bad in ("S,X,P0,1.5,1,1,1\n", "S,X,P0,-1,1,1,1\n", "S,X,P0,x,1,1,1\n", "S,X,P0,inf,1,1,1\n"):
            with self.assertRaises(ValueError, msg=bad):
                ps.read_cells(self._cells(bad))

    def test_rejects_duplicates_partial_cells_unknown_policy(self):
        for bad in ("S,X,P0,1,1,1,1\nS,X,P0,1,1,1,1\n", "S,X,P0,1,,1,1\n", "S,X,P9,1,1,1,1\n"):
            with self.assertRaises(ValueError, msg=bad):
                ps.read_cells(self._cells(bad))

    def test_rejects_missing_columns_and_empty_input(self):
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        (d / "m.csv").write_text("scope,DRUGNAME,a,b,c,d\nS,X,1,1,1,1\n")
        with self.assertRaises(ValueError):
            ps.read_cells(d / "m.csv")
        with self.assertRaises(ValueError):
            ps.read_cells(self._cells(""))

    def test_accepts_integer_valued_floats_and_absent_rows(self):
        rows = ps.read_cells(self._cells("S,X,P0,6.0,104.0,1,2\nS,X,P5,,,,\n"))
        self.assertEqual((rows[0]["a"], rows[0]["b"]), (6, 104))
        self.assertIsNone(rows[1]["a"])

    def test_reconcile_flags_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            spec = RegressionContractTests._spec(None, tmp, [{"k": "1", "n": "5", "v": "0.5"}],
                                                 [{"k": "1", "n": "5", "v": "0.5"}, {"k": "1", "n": "5", "v": "0.5"}])
            self.assertEqual(rc.run(spec)[0][0]["status"], "FAIL")

    def test_statistics_output_is_byte_deterministic(self):
        cells = self._cells("".join(f"S,D{i},{p},{3 + i},{20 + i},{30 + i},{400 + i}\n" for i in range(6) for p in ps.POLICIES))
        outs = []
        for _ in range(2):
            d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d, ignore_errors=True)
            subprocess.run([sys.executable, "-I", str(IND / "paired_statistics.py"), "--cells", str(cells), "--out", str(d)],
                           check=True, capture_output=True)
            outs.append({p.name: p.read_bytes() for p in sorted(d.iterdir())})
        self.assertEqual(outs[0], outs[1])


class PolicyInputValidationTests(unittest.TestCase):
    def _run(self, **override):
        tmp = Path(tempfile.mkdtemp(prefix="renal_val_")); self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        db = tmp / "fixture.duckdb"
        build_fixture_db(db)
        args = {"--source-db": str(db), "--dictionary": str(FIX / "dictionary.csv"), "--collisions-ref": str(FIX / "collisions_ref.csv"),
                "--collisions-ext": str(FIX / "collisions_ext.csv"), "--scratch-db": str(tmp / "s.duckdb"), "--out": str(tmp / "out")}
        for k, v in override.items():
            args[k] = v(tmp) if callable(v) else v
        cmd = [sys.executable, "-I", str(IND / "g2_policy_counts.py")] + [x for kv in args.items() for x in kv] + ["--threads", "1"]
        return subprocess.run(cmd, capture_output=True, text=True)

    def test_missing_dictionary_column(self):
        def bad(tmp):
            p = tmp / "dict.csv"; p.write_text("term,scope\nx,primary_core\n"); return str(p)
        r = self._run(**{"--dictionary": bad})
        self.assertEqual(r.returncode, 2); self.assertIn("missing required columns", r.stderr)

    def test_empty_endpoint_rejected(self):
        def bad(tmp):
            p = tmp / "dict.csv"; p.write_text("pt_key,analysis_scope\nx,secondary\n"); return str(p)
        r = self._run(**{"--dictionary": bad})
        self.assertEqual(r.returncode, 2); self.assertIn("no primary_core", r.stderr)

    def test_missing_source_file_and_table(self):
        r = self._run(**{"--source-db": lambda tmp: str(tmp / "absent.duckdb")})
        self.assertEqual(r.returncode, 2); self.assertIn("not found", r.stderr)

        def no_reac(tmp):
            import duckdb
            p = tmp / "noreac.duckdb"; con = duckdb.connect(str(p))
            con.execute(f"CREATE TABLE demo AS SELECT * FROM read_csv('{(FIX / 'demo.csv').as_posix()}', all_varchar=true)")
            con.execute(f"CREATE TABLE drug AS SELECT * FROM read_csv('{(FIX / 'drug.csv').as_posix()}', all_varchar=true)")
            con.close(); return str(p)
        r = self._run(**{"--source-db": no_reac})
        self.assertEqual(r.returncode, 2); self.assertIn("no table 'reac'", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
