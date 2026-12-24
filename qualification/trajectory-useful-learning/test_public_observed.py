"""Offline arithmetic checks and explicit cross-repository file verification."""
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import public_observed as observed
import useful_learning_gate as gate


SAVED = Path(__file__).with_name("public_observed_results.json")


def reported(values):
    # The upstream format carries the nearest 0.001 ppm, even for negative means.
    rounded = round(F(sum(values), len(values))*1000)
    return dict(positive=sum(x > 0 for x in values), zero=values.count(0),
                negative=sum(x < 0 for x in values), mean_ppm=Decimal(rounded)/1000)


def synthetic(deltas, baseline):
    # A toy panel with 17 equal ten-action gain tasks. The untouched
    # retention side stays strictly above every post-removal gain margin.
    hits = [v*F(170,2530) for v in deltas]
    return dict(tasks=len(deltas), joint_margin=reported(deltas), domain_margin=reported(deltas),
                task_accuracy=reported([v*F(17,55) for v in deltas]),
                minimum_arm_change=reported([min(x, 0) for x in deltas]), step_accuracy=reported(hits),
                bottleneck_changed=0, masked=0, pass_lost=sum(baseline > 0 >= baseline-v for v in deltas),
                pass_gained=sum(baseline <= 0 < baseline-v for v in deltas),
                different_accuracy_signs=0, opposite_accuracy_signs=0, abstentions=0,
                changed_actions=sum(abs(x)*170 for x in deltas)/gate.SCALE)


def bound(block, baseline):
    return observed._bound(block, local=block["domain_margin"], baseline=baseline,
                           untouched=F(550000), variable=baseline, threshold=F(500000),
                           eval_tasks=17, affected_airline=True)


class ObservedTests(unittest.TestCase):
    def test_complete_small_grid_of_signed_outcomes(self):
        # 3 tasks, all 5^3 cases per baseline. Include a strict zero transition.
        for baseline in (0, 100000):
            for deltas in product((-200000, -100000, 0, 100000, 200000), repeat=3):
                summary = synthetic(deltas, F(baseline))
                result = bound(summary, F(baseline))
                lo, hi = map(F, result["anonymous_outer_ppm"])
                self.assertLessEqual(lo, min(deltas))
                self.assertGreaterEqual(hi, max(deltas))
                self.assertEqual(observed._hits(summary["step_accuracy"],3),
                                 F(sum(deltas)*170, gate.SCALE))

    def test_same_summary_different_extrema(self):
        # In each task the full model has nine hits out of ten. Removing one
        # source changes hits by (1,3,-1) or (2,2,-1) on every gain task.
        a = (100000,300000,-100000)
        b = (200000,200000,-100000)
        first, second = [synthetic(values, F(400000)) for values in (a,b)]
        self.assertEqual(first,second)
        self.assertEqual(bound(first,F(400000)),bound(second,F(400000)))
        self.assertNotEqual(max(a),max(b))
        self.assertEqual(first,synthetic(a[::-1],F(400000)))
        self.assertNotEqual(a[0],a[-1])

    def test_units_rounding_and_lattice(self):
        for invalid in (True, False, 1.0, 0, "0.001", Decimal("0.0001"), Decimal("1e+9")):
            with self.assertRaises(ValueError):
                observed._reported(invalid)
        for n in (33,76,109):
            for hits in (-987, -1, 0, 1, 272):
                mean = reported([F(hits*gate.SCALE, n*2530)])
                self.assertEqual(observed._hits(mean, n),hits)
        with self.assertRaisesRegex(ValueError, "integer hit count"):
            observed._hits(dict(mean_ppm=Decimal("0.1")),109)

    def test_impossible_counter_summaries(self):
        block = synthetic((100000,100000,-100000),F(100000))
        for wrong in (dict(bottleneck_changed=1), dict(pass_lost=3),
                      dict(pass_gained=1), dict(masked=1), dict(pass_lost=True),
                      dict(minimum_arm_change=block["joint_margin"]),
                      dict(task_accuracy=block["domain_margin"])):
            with self.assertRaises(ValueError):
                bound(dict(block,**wrong), F(100000))

    def test_no_new_budget_or_exposure_reset(self):
        profile = observed.Scope()
        upstream = observed._history(profile)
        self.assertEqual(upstream["new_groups_observed"],0)
        self.assertEqual(upstream["observed_removal_models"],0)
        for invalid in (dict(panel="0"*64), dict(revision="1"*40), dict(prior_identities=219),
                        dict(inventory_root="2"*64), dict(unit="percent"), dict(unit="fraction"),
                        dict(additional_alpha_ppm=1), dict(additional_alpha_ppm=False),
                        dict(new_independent_groups=55), dict(new_trial_attempts=109)):
            with self.assertRaises(ValueError):
                observed._history(replace(profile, **invalid))

    def test_missing_and_changed_inputs(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            (root / "attribution").mkdir()
            for relative in observed.FILES:
                with self.assertRaises(FileNotFoundError):
                    observed._read(root,relative)
                for raw in (b"", b"{}", b"x"*65537):
                    (root / relative).write_bytes(raw)
                    with self.assertRaisesRegex(ValueError, "upstream bytes"):
                        observed._read(root,relative)

    def test_bound_nesting_and_old_negative_preserved(self):
        record = json.loads(SAVED.read_bytes())
        self.assertEqual(record["files"], observed.FILES)
        self.assertEqual(record["upstream"], observed.HEPTA)
        historical = observed._history(observed.Scope())
        self.assertEqual(record["models"]["candidate"]["arbitrary_removal_ppm"],
                         historical["conditional_removal_ppm"])
        self.assertEqual(record["historical_decision"], "Aborted")
        for role, model in record["models"].items():
            self.assertEqual(model["legacy_candidate_baseline_applicable"], role == "candidate")
            prior = list(map(F, model["arbitrary_removal_ppm"]))
            by_domain = model["by_training_domain"]
            self.assertEqual(sum(b["total_hit_difference"] for b in by_domain.values()),
                             model["total_hit_difference"])
            for name, group in by_domain.items():
                local = list(map(F,group["single_domain_prior_ppm"]))
                anonymous = list(map(F,group["anonymous_outer_ppm"]))
                self.assertEqual(sorted((prior[0],local[0],*anonymous,local[1],prior[1])),
                                 [prior[0],local[0],*anonymous,local[1],prior[1]])
                if name == "retail":
                    self.assertEqual(anonymous, [0,0])
            self.assertEqual(sum(model["joint_positive_zero_negative"]),109)
        for key in ("individual_values","verified_users","net_value","shapley"):
            self.assertIsNone(record[key])
        for key in ("per_task_verified","adoption_authorized","credit_authorized",
                    "reward_authorized","production_activation","consensus_work_admitted"):
            self.assertIs(record[key],False)


def cross_check(source):
    """Require the exact three upstream files, including a real subprocess CLI check."""
    probe = [sys.executable, "-B", observed.__file__, source, "--revision", observed.HEPTA]
    replay = subprocess.run(probe, capture_output=True, timeout=30)
    gate.require(replay.returncode == 0 and replay.stdout == SAVED.read_bytes(), "cross-repo mismatch")
    for args in (probe+["--unit","percent"], [*probe[:-1], "0"*40]):
        bad = subprocess.run(args, capture_output=True, timeout=30)
        gate.require(bad.returncode == 2 and bad.stdout == b"", "CLI accepted wrong context")
    with TemporaryDirectory() as name:
        work = Path(name)
        (work / "attribution").mkdir()
        for relative in observed.FILES:
            (work / relative).write_bytes((source / relative).read_bytes())
        for path in observed.FILES:
            item = work / path
            original = item.read_bytes()
            for replacement in (None, original+b" "):
                if replacement is None:
                    item.unlink()
                else:
                    item.write_bytes(replacement)
                try:
                    observed.review(work,observed.Scope())
                except (ValueError, FileNotFoundError):
                    pass
                else:
                    raise AssertionError("missing or altered file accepted")
                item.write_bytes(original)
        gate.require(observed.review(work,observed.Scope()) == json.loads(SAVED.read_bytes()),
                     "restored aggregate mismatch")
    print("Cross-repository replay and refusal controls passed")


if __name__ == "__main__":
    cross_check(Path(sys.argv[1]))
