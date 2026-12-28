"""Use only the repository's synthetic, in-memory unit fixtures."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_pn5_paired as P
from pn5_design import R, inspect, main


class Design(unittest.TestCase):
    def setUp(self):
        with patch.object(P.F, "fixture", P.rotated):
            self.f = P.F.Synthetic()
        self.p = P.panel(self.f)

    def check(self):
        f = self.f
        # No terminal, pressure, monitor or event object is available here.
        excluded = {r["raw_receipt_sha256"] for r in f.rows.values()}
        excluded.update(r["raw_receipt_sha256"] for r in f.side["pressure_observations"])
        excluded.update(r["receipt_sha256"] for r in f.side["monitoring"])
        excluded.update(f.journal)

        def get(key):
            self.assertNotIn(key, excluded)
            return f.store.get(key)

        return inspect(f.m, f.side["profile"], f.reg, self.p, f.root, R.H(self.p), get)

    def test_original_design_and_postrun_denominators_are_separate(self):
        r = self.check()
        self.assertTrue(r["design_consistent"], r["blockers"])
        self.assertEqual((r["scheduled"], r["scheduled_timely_upper_bound"], r["observations_read"]),
                         (49, 48, 0))
        self.assertFalse(r["local_checks_met"])
        self.assertEqual(r["common_extra_exclusions"], [])
        for key, value in R.C.DISABLED.items():
            self.assertEqual(r[key], value)
        self.assertEqual(len(r["affected_groups"]), 1)
        g = r["affected_groups"][0]
        self.assertEqual((g["scheduled"], g["best_case_successes"], g["required_timely"]), (3, 2, 2))
        self.assertEqual(P.report(self.f, self.p)["base"]["receipt_present_totals"]["timely"], 48)

    def test_plan_ceiling_is_not_a_measured_deadline(self):
        self.p["pairs"][0]["ms"] = 500
        self.assertTrue(self.check()["design_consistent"])
        self.assertEqual(P.report(self.f, self.p)["satisfied"], 5)
        self.p["pairs"][0]["ms"] -= 1
        self.assertIn("PAIR_SCHEDULE_OUTSIDE_LIMIT", self.check()["blockers"])

    def test_interruption_does_not_count_as_a_successful_pair(self):
        self.p["pairs"][0]["repair"] = P.F.SRC
        self.assertIn("PAIR_REQUIRES_INTERRUPTED_REPAIR", self.check()["blockers"])

    def test_version_alignment(self):
        a, b = self.p["pairs"][:2]
        a["repair"], b["repair"] = b["repair"], a["repair"]
        self.assertIn("PAIR_VERSION_OR_LOSS_SLOT", self.check()["blockers"])

    def test_missing_pair_and_reused_ids(self):
        self.p["pairs"].pop()
        r = self.check()
        self.assertEqual(len(r["unassigned_pairs"]), 1)
        self.assertFalse(r["design_consistent"])
        self.p["pairs"].append(self.p["pairs"][0])
        with self.assertRaisesRegex(ValueError, "PLAN_PAIR"):
            self.check()

    def test_predeclared_interruption_caps_the_group(self):
        f = self.f
        cohort = next(c for c in f.m["cohorts"] if c["kind"] == "replica_repair")
        cohort.update(minimum_timely_ppm=666_667, minimum_tail_samples_per_operator_per_window=3)
        # Keep all frozen fields consistent inside the synthetic fixture.
        profile = f.side["profile"]
        profile["manifest_sha256"] = R.H(f.m)
        f.reg["body"]["profile_sha256"] = R.H(profile)
        for key, ref in list(f.reg["grants"].items()):
            grant = R.W.decode(f.store[ref])
            grant["body_sha256"] = R.H(f.reg["body"])
            f.reg["grants"][key] = f.put(grant)
        f.root = R.H(f.reg)
        self.p = P.panel(f)
        r = self.check()
        failed = next(x for x in r["affected_groups"] if x["planned_interruptions"])
        self.assertEqual((failed["best_case_successes"], failed["required_timely"]), (2, 3))
        self.assertEqual(failed["errors"], ["GROUP_TIMELY_CEILING", "GROUP_TAIL_CEILING"])

    def test_planning_documents_and_future_receipts_are_distinct(self):
        f = self.f
        del f.store[f.tasks[P.F.DST]["expected"]["target_receipt_sha256"]]
        self.assertTrue(self.check()["design_consistent"])
        self.assertFalse(P.report(f, self.p)["local_checks_met"])
        del f.store[f.reg["grants"]["o1"]]
        self.assertIn("OBJECT_MISSING_OR_DIGEST_MISMATCH", self.check()["blockers"])

    def test_original_unrotated_source_inventory(self):
        self.f = P.F.Synthetic()
        self.p = P.panel(self.f, late=True)
        self.assertIn("PAIR_OPERATOR_ASSIGNMENT", self.check()["blockers"])

    def test_cli_before_observations(self):
        f = self.f
        raw = dict(manifest=f.m, profile=f.side["profile"], registration=f.reg, pairs=self.p)
        argv = ["pn5_design.py", *raw, "--objects", "memory", "--registration-sha256",
                f.root, "--pairs-sha256", R.H(self.p)]

        def read(key):
            return f.store[key.name] if isinstance(key, Path) else json.dumps(raw[key]).encode()

        for code in (0, 2):
            out = io.StringIO()
            with patch.object(R.W, "bounded", read), patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
                self.assertEqual(main(), code)
            result = json.loads(out.getvalue())
            self.assertEqual(result["status"], "HOLD_NO_GO")
            self.assertFalse(result["local_checks_met"])
            argv[-1] = "0" * 64


if __name__ == "__main__":
    unittest.main()
