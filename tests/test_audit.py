"""Independent arithmetic and adversarial reconciliation, synthetic inputs only."""
import itertools
import math
import tempfile
import unittest
from decimal import Decimal, localcontext
from pathlib import Path

from reproducibility.independent import paired_statistics as stats, reconcile
from tools.release_qc import metrics


class Arithmetic(unittest.TestCase):
    def test_positive_grid(self):
        with localcontext() as ctx:
            ctx.prec = 60
            for cells in itertools.product((1, 3, 97, 10**12), repeat=4):
                a, b, c, d = map(Decimal, cells)
                odds = ((a.ln() - b.ln()) - (c.ln() - d.ln())).exp()
                se = ((a+b)/(a*b) + (c+d)/(c*d)).sqrt()
                factor = (Decimal("1.96") * se).exp()
                ref = (odds, se, odds/factor, odds*factor, a*(c+d)/(c*(a+b)))
                x, y = stats.ror_row(*cells), metrics(*cells)
                actual = (x["ror"], x["se"], x["lcl95"], x["ucl95"], y["PRR"])
                for got, expected in zip(actual, ref, strict=True):
                    self.assertTrue(math.isclose(got, float(expected), rel_tol=5e-14),
                                    (cells, got, expected))

    def test_zero_positions(self):
        for cells in set(itertools.permutations((0, 1, 1, 1))):
            self.assertIsNone(stats.ror_row(*cells))
            self.assertEqual(metrics(*cells)["state"], "UNDEFINED")


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a, self.b = (Path(tmp.name)/name for name in ("a", "b"))
        self.spec = dict(id="audit", expected=self.a, recomputed=self.b,
                         keys=["k"], columns={"v": "v"}, exact=["v"])

    def compare(self, left, right):
        for p, data in ((self.a, left), (self.b, right)):
            p.write_bytes(("k,v\n"+data).encode())
        summary, detail = reconcile.run([self.spec])
        return summary[0], detail

    def test_integer_precision(self):
        self.assertEqual(self.compare("a,9007199254740992", "a,9007199254740993")[0]["status"], "FAIL")
        self.assertTrue(reconcile.compare_value("5", "5.0", True)[0])

    def test_literal_labels(self):
        self.spec["text"] = ["v"]
        self.assertEqual(self.compare("a,001", "a,1")[0]["status"], "FAIL")

    def test_nonfinite(self):
        for exact in (True, False):
            self.assertFalse(reconcile.compare_value("Infinity", "Infinity", exact)[0])

    def test_invalid_spec(self):
        for spec in ([], [dict(self.spec, columns={})], [dict(self.spec, keys=[])]):
            with self.assertRaises(ValueError):
                reconcile.run(spec)

    def test_bad_inputs(self):
        for data in ("", ",2", "a,1,2", "a", "NA,1"):
            with self.assertRaises(ValueError):
                self.compare(data, data)

    def test_duplicate_header(self):
        self.a.write_bytes(b"k,v,v\na,1,1")
        with self.assertRaises(ValueError):
            list(reconcile.load(self.a))

    def test_extra_and_missing(self):
        row, detail = self.compare("a,1\nb,2", "b,2\nc,3")
        self.assertEqual(row["status"], "FAIL")
        self.assertEqual(row["values_compared"], 1)
        self.assertEqual([d["key"] for d in detail], ["a", "c"])

    def test_duplicate_accounting(self):
        row, _ = self.compare("a,1\na,1", "a,1")
        self.assertEqual(row["extra_recomputed_rows"], 0)
        self.assertEqual(row["duplicate_occurrences"], 1)
        self.assertEqual(row["status"], "FAIL")

    def test_hash_and_multiline(self):
        self.assertEqual(self.compare('"a\n#b",1', '"a",1')[0]["status"], "FAIL")
        self.assertEqual(self.compare("#a,1", "#a,1")[0]["status"], "PASS")

    def test_tolerance(self):
        self.assertTrue(reconcile.compare_value("0", "1e-9", False)[0])
        self.assertFalse(reconcile.compare_value("0", "1.01e-9", False)[0])
