"""Unit tests use artificial counts. Run reconcile.py for the remote report."""
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from reconcile import ARMS, cost, paired, read, summarize


def sample():
    g = [[i, 3] for i in range(40)]
    return {"groups": g, "dialogs": 40, "correct": {a: [1]*40 for a in ARMS},
            "diagnostics": {a: dict(first=45, timeouts=0, complete=0,
                                    decisions=0 if a == "nearest" else 240) for a in ARMS}}


class Cases(unittest.TestCase):
    def test_same_statistics(self):
        b = sample()
        self.assertEqual(summarize(b, b["groups"])[0]["graph"], Fraction(1, 3))

    def test_group_repetition(self):
        b = sample()
        b["groups"][1][0] = 0
        with self.assertRaises(ValueError):
            summarize(b, sample()["groups"])

    def test_missing_control(self):
        b = sample()
        del b["correct"]["adam"]
        with self.assertRaises(ValueError):
            summarize(b, b["groups"])

    def test_control_substitution(self):
        b = sample()
        b["correct"]["fresh"] = b["correct"].pop("local")
        with self.assertRaises(ValueError):
            summarize(b, b["groups"])

    def test_impossible_counts(self):
        for value in (-1, 4, True, 1.0):
            b = sample()
            b["correct"]["graph"][3] = value
            with self.assertRaises(ValueError):
                summarize(b, b["groups"])

    def test_underreported_timeouts(self):
        b = sample()
        b["diagnostics"]["bp"]["timeouts"] = 19
        with self.assertRaises(ValueError):
            summarize(b, b["groups"])

    def test_missing_clock(self):
        with self.assertRaises(ValueError):
            cost({"total": {"wall_ns": 1, "cpu_ns": 1}})

    def test_wrong_observation_bytes(self):
        with tempfile.TemporaryDirectory() as work:
            (Path(work)/"freeze.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "observation identity"):
                list(read(work))

    def test_ties(self):
        self.assertEqual(paired([0]*40)["upper_sign"], "1")

    def test_sign_is_not_mean(self):
        pair = paired([Fraction(1, 50)]*30+[-1])
        self.assertLess(Fraction(pair["upper_sign"]), Fraction(1, 60))
        self.assertFalse(pair["signal"])

    def test_six_decisive(self):
        self.assertTrue(paired([1]*6+[0]*34)["signal"])
        self.assertFalse(paired([1]*5+[0]*35)["signal"])


if __name__ == "__main__":
    unittest.main()
