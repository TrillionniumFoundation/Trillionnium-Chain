"""Positive, refusal, disjointness and arithmetic controls for panel replay."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
from math import prod
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import replay_cell_panel as replay
import useful_learning_gate as gate


def panel(n=16):
    return {
        "schema": replay.SCHEMA,
        "models": {name: gate.digest(name) for name in replay.ROLES},
        "training": [gate.digest("train")],
        "calibration": [gate.digest("calibrate")],
        "groups": [
            dict(source=gate.digest([stratum, i]), stratum=stratum, target=[0, 15],
                 candidate=[0, 15], parent=[1, 2], reference=[1, 2])
            for stratum in ("gain", "retain") for i in range(n)
        ],
        "costs": {field: 3 for field in gate.COST_FIELDS},
    }


CAPS = {name: 3 for name in gate.COST_FIELDS}


class PanelTests(unittest.TestCase):
    def test_cli_keeps_panel_path_separate_from_all_four_external_pins(self):
        data = panel()
        pins = replay.replay(data)["roots"]
        with TemporaryDirectory() as directory:
            path = Path(directory) / "panel.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            caps = Path(directory) / "caps.json"
            caps.write_text(json.dumps(CAPS), encoding="utf-8")
            command = [sys.executable, replay.__file__, str(path)]
            no_pins = json.loads(subprocess.check_output(command, timeout=10))
            self.assertEqual(no_pins, replay.replay(data))
            for key, value in pins.items():
                command.extend(["--" + key + "-root", value])
            all_pins = json.loads(subprocess.check_output(command, timeout=10))
            self.assertEqual(all_pins, replay.replay(data, pins))
            command.extend(["--caps", str(caps)])
            with_caps = json.loads(subprocess.check_output(command, timeout=10))
            self.assertEqual(with_caps, replay.replay(data, pins, CAPS))
            data["groups"][0]["candidate"].reverse()
            path.write_text(json.dumps(data), encoding="utf-8")
            failure = subprocess.run(command, timeout=10, capture_output=True)
            self.assertEqual((failure.returncode, failure.stdout), (2, b""))
            self.assertIn(b"external pin mismatch: panel", failure.stderr)

    def test_strong_positive_replays_gate_without_grant(self):
        data = panel()
        pins = replay.replay(data)["roots"]
        result = replay.replay(data, pins, CAPS)
        self.assertEqual(result["gate_decision"], "EligibleForOwnerReview")
        self.assertEqual(result["blocked"], [])
        self.assertTrue(all(check["passes"] for check in result["checks"]))
        self.assertEqual({check["alpha"] for check in result["checks"]}, {"1/160"})
        for key, value in result.items():
            if key.endswith(("_authorized", "_authenticated", "_committed", "_admitted", "_activation")):
                self.assertIs(value, False)

    def test_any_missing_cost_aborts_even_with_all_pins(self):
        for name in gate.COST_FIELDS:
            data = panel()
            data["costs"][name] = None
            result = replay.replay(data, replay.replay(data)["roots"], CAPS)
            self.assertEqual(result["missing_costs"], [name])
            self.assertEqual(result["blocked"], ["incomplete_costs"])
            self.assertEqual(result["gate_decision"], "Aborted")
            self.assertIsNone(result["resource_failures"])

    def test_unbound_or_uncapped_report_never_finishes(self):
        data = panel()
        result = replay.replay(data)
        self.assertEqual(result["blocked"], ["no_external_caps", "incomplete_external_pins"])
        self.assertEqual(result["gate_decision"], "Aborted")
        for name in replay.PINS:
            subset = dict(result["roots"])
            del subset[name]
            self.assertEqual(replay.replay(data, subset, CAPS)["gate_decision"], "Aborted")

    def test_each_external_pin_refuses_drift(self):
        data = panel()
        pins = replay.replay(data)["roots"]
        for key in pins:
            with self.subTest(pin=key), self.assertRaisesRegex(ValueError, "pin mismatch"):
                replay.replay(data, {key: gate.digest("wrong")}, CAPS)
        for section, action in (
            ("models", lambda p: p["models"].update(reference=gate.digest("weaker"))),
            ("exposure", lambda p: p["training"].append(gate.digest("more"))),
            ("groups", lambda p: p["groups"].pop()),
            ("groups", lambda p: p["groups"][0]["target"].reverse()),
            ("panel", lambda p: p["groups"][0]["candidate"].reverse()),
            ("panel", lambda p: p["costs"].update(resident_bytes=0)),
        ):
            changed = deepcopy(data)
            action(changed)
            with self.subTest(section=section), self.assertRaisesRegex(ValueError, "pin mismatch"):
                replay.replay(changed, {section: pins[section]})

    def test_underpowered_gain_strong_control_and_retention_fail_separately(self):
        for n, cohort, role in [(2, "gain", None), (16, "gain", "reference"), (16, "retain", "parent")]:
            data = panel(n)
            if role:
                for row in data["groups"]:
                    if row["stratum"] == cohort:
                        row[role] = row["target"]
            result = replay.replay(data, replay.replay(data)["roots"], CAPS)
            self.assertEqual(result["gate_decision"], "NoUpdate")
            failures = [(r["stratum"], r["reference"]) for r in result["checks"] if not r["passes"]]
            if role:
                self.assertEqual(failures, [(cohort, role)])

    def test_excess_cost_keeps_parent_even_when_all_checks_pass(self):
        data = panel()
        data["costs"]["serving_p95_ns"] += 1
        result = replay.replay(data, replay.replay(data)["roots"], CAPS)
        self.assertEqual(result["resource_failures"], ["serving_p95_ns"])
        self.assertEqual(result["gate_decision"], "NoUpdate")

    def test_alias_reuse_and_overlap_refused(self):
        for source in ("training", "calibration"):
            data = panel()
            data["groups"][-1]["source"] = data[source][0]
            with self.assertRaisesRegex(ValueError, "nonfresh"):
                replay.replay(data)
        data = panel()
        data["groups"][-1]["source"] = data["groups"][0]["source"]
        with self.assertRaisesRegex(ValueError, "duplicate episode"):
            replay.replay(data)
        data = panel()
        data["calibration"] = data["training"]
        with self.assertRaisesRegex(ValueError, "overlap"):
            replay.replay(data)
        data = panel()
        data["training"] *= 2
        with self.assertRaisesRegex(ValueError, "duplicate source"):
            replay.replay(data)
        data = panel()
        data["models"]["candidate"] = data["models"]["reference"]
        with self.assertRaisesRegex(ValueError, "duplicate model"):
            replay.replay(data)

    def test_group_macro_average_never_counts_steps_as_users(self):
        data = panel(2)
        data["groups"][0] = dict(data["groups"][0], target=[0] * 4000, parent=[1] * 4000,
                                 candidate=[0] * 4000, reference=[1] * 4000)
        data["groups"][1] = dict(data["groups"][1], parent=[0, 15], candidate=[2, 2])
        result = replay.replay(data)
        self.assertEqual(result["checks"][0]["groups"], 2)
        self.assertEqual(result["checks"][0]["mean_gain_ppm"], "0")

    def test_outward_quantization_never_adds_advantage(self):
        for n in range(1, 13):
            for c, r in product(range(n + 1), repeat=2):
                row = dict(target=[0] * n, candidate=[1] * c + [0] * (n - c),
                           parent=[1] * r + [0] * (n - r), reference=[0] * n)
                obs = replay._observation(gate.Group("group", "source", "gain"), row)
                reported = obs.reference_losses_ppm[0] - obs.candidate_loss_ppm
                exact = Fraction((r - c) * gate.SCALE, n)
                self.assertLessEqual(reported, exact)
                self.assertLess(exact - reported, 2)

    def test_structural_refusals(self):
        for bad in (None, [], [0], [0, True], [0, 16], [0, -1], [0, 2.0], "01"):
            data = panel()
            data["groups"][0]["candidate"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                replay.replay(data)
        for change in (
            lambda d: d.update(prompt="forbidden field"),
            lambda d: d["groups"][0].update(user="forbidden field"),
            lambda d: d["costs"].pop("resident_bytes"),
            lambda d: d["costs"].update(evaluation_cpu_ns=True),
            lambda d: d.update(groups=d["groups"][:16]),
            lambda d: d["groups"][0].update(stratum="arbitrary"),
            lambda d: d["groups"][0].update(source="0" * 64),
        ):
            data = panel()
            change(data)
            with self.assertRaises(ValueError):
                replay.replay(data)

    def test_duplicate_keys_and_non_integer_json_refuse(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for raw in ('{"nested":{"a":1,"a":2}}', '2.0', 'NaN', 'Infinity', '2e1'):
                path.write_text(raw)
                with self.assertRaises(ValueError):
                    replay.load_json(path)

    def test_reordering_does_not_change_statistics_but_changes_panel_pin(self):
        data = panel()
        original = replay.replay(data)
        data["groups"].reverse()
        reordered = replay.replay(data)
        self.assertEqual(original["checks"], reordered["checks"])
        self.assertEqual(original["roots"]["groups"], reordered["roots"]["groups"])
        self.assertNotEqual(original["roots"]["panel"], reordered["roots"]["panel"])

    def test_exact_mixture_matches_independent_fraction_oracle(self):
        for floor in (-50_000, 0, 75_000):
            for sample in ([0] * 150, [-gate.SCALE] + [gate.SCALE] * 20,
                           [-777_777, 36_112, 420_000] * 5, [500_001] * 22, [-1] * 9):
                value = sum(prod(1 + Fraction(d - floor, b * (gate.SCALE + floor))
                                 for d in sample) for b in replay.BET_DENOMINATORS) / 8
                for alpha in (Fraction(1, 160), Fraction(1, 2)):
                    self.assertEqual(replay.mixture_at_floor(sample, floor, alpha), value * alpha > 1)
                if value > 1:
                    self.assertFalse(replay.mixture_at_floor(sample, floor, 1 / value))

    def test_supplementary_mixture_cannot_override_predeclared_gate(self):
        data = panel(512)
        for row in data["groups"]:
            if row["stratum"] == "retain":
                row["parent"] = row["reference"] = row["target"]
        result = replay.replay(data, replay.replay(data)["roots"], CAPS)
        self.assertTrue(all(r["diagnostic_mixture_only"] for r in result["checks"]))
        self.assertEqual([r["passes"] for r in result["checks"]], [True, True, False, False])
        self.assertEqual(result["gate_decision"], "NoUpdate")


if __name__ == "__main__":
    unittest.main()
