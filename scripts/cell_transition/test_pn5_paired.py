"""Synthetic records in memory only. No hosts, grants or campaign evidence."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_check_pn5_receipts as F
from pn5_paired import paired, R, main


build = F.fixture


def rotated(n):
    m, rows, side = build(n)
    for t, r in zip(m["schedule"], rows):
        if t["cohort"] not in ("cell_retrieval", "replica_repair"):
            continue
        i = int(t["operator"][1:])
        delay = 5000 + 4000*i + 1200*int(t["id"][-1])
        if t["cohort"] == "cell_retrieval":
            t["expected"]["forbidden_source_operators"] = [f"o{(i+2)%3}"]
            r["result"]["source_operators"] = [f"o{i}", f"o{(i+1)%3}"]
        else:
            delay += 500
        t["scheduled_unix_ms"] += delay
        for k in ("started_unix_ms", "terminal_unix_ms", "recorded_unix_ms"):
            r[k] += delay
    return m, rows, side


def panel(f, late=False):
    target = "late" if late else "early"
    return dict(schema="local-pn5-pairs-v1", registration_sha256=f.root, pairs=[
        dict(lost=f"o{(i+2)%3}", read=f"cell_retrieval-o{i}-early-{j}",
             repair=f"replica_repair-o{i}-{target}-{j}", funding=0, io=440,
             ms=R.W.V2_DURATION_MS + 500 if late else 1000)
        for i in range(3) for j in range(2)])


def report(f, plan, pin=None):
    return paired(f.m, list(f.rows.values()), f.side, f.reg, f.journal, f.root,
                  f.store.get, plan, pin or R.H(plan))


class SyntheticPairing(unittest.TestCase):
    def setUp(self):
        with patch.object(F, "fixture", rotated):
            self.f = F.Synthetic()
        self.p = panel(self.f)

    def test_original_only_one_loss(self):
        f = F.Synthetic()
        r = report(f, panel(f, late=True))
        self.assertTrue(r["base"]["local_checks_met"])
        self.assertEqual(r["satisfied"], 2)
        self.assertFalse(r["local_checks_met"])

    def test_rotation_and_denominator(self):
        r = report(self.f, self.p)
        self.assertTrue(r["local_checks_met"], r["base"]["failure_codes"])
        self.assertEqual(r["satisfied"], 6)
        self.assertEqual(r["base"]["receipt_present_totals"], dict(
            scheduled=49, terminal=49, missing=0, timely=48, terminal_not_timely=1, failed_or_missing=1))
        self.assertEqual(r["base"]["repair"]["reconciled"], [F.SRC])
        for k, v in R.C.DISABLED.items():
            self.assertEqual(r[k], v)
        for event in r["measured"]:
            self.assertEqual((event["ms"], event["io"], event["funding"]), (1000, 440, 0))

    def test_each_pair_has_its_own_budget(self):
        for k, limit in (("ms", 999), ("io", 439)):
            p = panel(self.f)
            p["pairs"][0][k] = limit
            r = report(self.f, p)
            self.assertEqual(r["satisfied"], 5)
            self.assertFalse(r["local_checks_met"])

    def test_interrupted_not_replaced_by_reconciliation(self):
        self.p["pairs"][0]["repair"] = F.SRC
        r = report(self.f, self.p)
        self.assertEqual(r["measured"][0]["not_timely"], [F.SRC])
        self.assertEqual(r["satisfied"], 5)

    def test_versions_and_order(self):
        a, b = self.p["pairs"][:2]
        a["repair"], b["repair"] = b["repair"], a["repair"]
        a["ms"] = 5000
        self.assertEqual(report(self.f, self.p)["satisfied"], 4)
        f = F.Synthetic()
        self.assertEqual(report(f, panel(f))["satisfied"], 0)

    def test_independent_pin_and_unique_pair(self):
        pin = R.H(self.p)
        self.p["pairs"][1]["repair"] = self.p["pairs"][0]["repair"]
        with self.assertRaisesRegex(ValueError, "PLAN_BINDING"):
            report(self.f, self.p, pin)
        with self.assertRaisesRegex(ValueError, "PLAN_PAIR"):
            report(self.f, self.p)

    def test_still_six_required(self):
        self.p["pairs"].pop()
        r = report(self.f, self.p)
        self.assertEqual((r["satisfied"], r["required"], len(r["unassigned"])), (5, 6, 1))
        self.assertFalse(r["local_checks_met"])

    def test_original_grants_still_required(self):
        f = F.Synthetic(custody=True)
        r = report(f, panel(f))
        self.assertFalse(r["base"]["local_checks_met"])
        self.assertFalse(r["local_checks_met"])

    def test_cli_in_memory_only(self):
        f = self.f
        inputs = dict(manifest=f.m, observations=None, sidecar=f.side,
                      registration=f.reg, journal=f.journal, pairs=self.p)
        argv = ["pn5_paired.py", *inputs, "--objects", "mem", "--registration-sha256",
                f.root, "--pairs-sha256", R.H(self.p)]
        raw = {k: json.dumps(v).encode() for k, v in inputs.items()}
        raw["observations"] = b"\n".join(json.dumps(v).encode() for v in f.rows.values())
        def read(key):
            return f.store[key.name] if isinstance(key, Path) else raw[key]
        for code in (0, 2):
            stdout = io.StringIO()
            with patch.object(R.W, "bounded", read), patch.object(sys, "argv", argv), contextlib.redirect_stdout(stdout):
                self.assertEqual(main(), code)
            result = json.loads(stdout.getvalue())
            self.assertEqual(result["status"], "HOLD_NO_GO")
            self.assertEqual(result["local_checks_met"], code == 0)
            if not code:
                self.assertEqual(set(result["raw_input_sha256"]), set(inputs))
            argv[-1] = "0"*64
