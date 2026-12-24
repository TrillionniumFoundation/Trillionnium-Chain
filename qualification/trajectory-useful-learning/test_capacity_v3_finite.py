"""Finite-population arithmetic and independent-prefix refusal tests."""
from dataclasses import replace
from fractions import Fraction
from itertools import product
import json
import unittest

import capacity_v3 as history
import capacity_v3_finite as finite
from capacity_v3_finite_math import FIXED, RANDOM, Finite, PairedPrefix
from capacity_v3_math import BETS
from test_capacity_v3 import ALPHA, OWNER, challenge, reserve, root, study
import useful_learning_gate as gate


M = gate.SCALE


def pin(events):
    current = finite.genesis(OWNER)
    for event in events:
        current = finite.extend(current, event)
    return current


def opened(mode=FIXED, ordinal=1, allocation=50_000):
    old = study(ordinal, allocation)
    tagged = finite.task(old.task_root, mode)
    return finite.Open(replace(old.plan, semantics_root=history.semantics(tagged)),
                       old.task_root, mode)


def fixture(mode=FIXED):
    groups = challenge(16).groups
    roots, batch = [], []
    draws = []
    for i, group in enumerate(groups):
        # Shared gain ±1, positives first. Retention +1 throughout.
        good = i % 2 or i < 16
        row = gate.Observation(group.group_root, 0 if good else M,
                               (M, M) if good else (0, 0))
        nonce = root(["nonce", i])
        roots.append(finite.commitment(row, nonce))
        batch.append(finite.Reveal(row, nonce))
    base = (opened(mode), reserve(), finite.Manifest(groups, tuple(roots)))
    if mode == FIXED:
        return base, tuple(batch), None
    # Biased audit fixture. The external slot record matches, but the ordering
    # is deliberately chosen using labels and is invalid for random inference.
    slots = [list(range(i, len(groups), 2)) for i in range(2)]
    manifest_pin = pin(base)
    head = finite.draw_genesis(OWNER)
    for i, group in enumerate(groups):
        available = slots[i % 2]
        chosen = available.index(i)
        batch[i] = replace(batch[i], slot=chosen)
        available[chosen] = available[-1]
        available.pop()
        head = finite.draw_extend(head, manifest_pin, group.stratum, chosen)
        draws.append(head)
    return base, tuple(batch), draws


def read(base, extension, draws=None):
    return finite.review(OWNER, base + extension, previous=pin(base),
                         expected=pin(base + extension), draws=draws)


class FiniteArithmetic(unittest.TestCase):
    def test_every_completion_of_short_ternary_prefixes(self):
        for floor in (0, -50_000):
            for t in range(6):
                for prefix in product((-M, 0, M), repeat=t):
                    process = Finite(5, floor, ALPHA)
                    for x in prefix:
                        process.observe(x)
                    totals = [sum(prefix + tail) for tail in product((-M, 0, M), repeat=5-t)]
                    self.assertEqual(process.snapshot()["final_sum_bounds_ppm"],
                                     [min(totals), max(totals)])
                    self.assertEqual(bool(process.certified), min(totals) > 5 * floor)
                    self.assertEqual(bool(process.impossible), max(totals) <= 5 * floor)
                    self.assertIsNone(process.evidence)

    def test_floor_equal_is_failure_and_no_zero_denominator(self):
        for mode in (FIXED, RANDOM):
            for path in [(M, -M), (-M, M), (0, 0)]:
                process = Finite(2, 0, ALPHA, mode)
                for x in path:
                    process.observe(x)
                self.assertIsNotNone(process.impossible)
                self.assertIsNone(process.certified)
                with self.assertRaises(ValueError):
                    process.observe(0)
            process = Finite(2, 0, ALPHA, mode)
            process.observe(M)
            self.assertFalse(process.supported)
            process.observe(-M + 1)
            self.assertEqual(process.certified, 2)

    def test_dynamic_exact_threshold_fallback(self):
        # A nonzero initial sum moves the remaining conditional null upper bound.
        first, second = 123_457, 23_459
        m = Fraction(-first, 2)
        total = sum((1 + Fraction(first, b * M)) * (1 + (second - m) / (b * (M + m)))
                    for b in BETS)
        for direction in (-1, 0, 1):
            alpha = 8 / total + Fraction(direction, 10**60)
            stream = Finite(3, 0, alpha, RANDOM)
            stream.observe(first)
            self.assertIsNone(stream.evidence)
            stream.observe(second)
            self.assertLessEqual(sum(stream.lower) * alpha.numerator, stream.threshold)
            self.assertGreater(sum(stream.upper) * alpha.numerator, stream.threshold)
            self.assertEqual(stream.evidence, 2 if direction > 0 else None)

    def test_shared_candidate_constraint(self):
        stream = PairedPrefix(2, ALPHA, RANDOM)
        for invalid in [(M, -M), (-M, 1), (True, 0)]:
            with self.assertRaises(ValueError):
                stream.observe(*invalid)
        self.assertEqual(stream.seen_groups, 0)
        stream.observe(M // 2, -M // 2)
        self.assertEqual(stream.seen_groups, 1)

    def test_saved_experiment_keeps_early_and_final_results_separate(self):
        data = json.loads((history.HERE / "capacity_v3_finite_results.json").read_text())
        self.assertEqual(data["protocol"], finite.protocol())
        records = data["fixed"]
        self.assertEqual(records["drift"]["at_16356"], records["positive"]["at_16356"])
        self.assertEqual(records["drift"]["at_16356"], records["severe_negative"]["at_16356"])
        self.assertEqual([records[k]["first_decisive_round"] for k in
                          ("drift", "severe_negative", "positive", "failed_retention")],
                         [32_713, 24_862, 31_078, 32_405])
        exact = data["exhaustive"]
        self.assertEqual(exact["orders"], 12_870)
        self.assertEqual(exact["orders"], sum(exact["first_crossing_counts"]) + exact["never"])
        self.assertLessEqual(Fraction(exact["probability"]), ALPHA)
        self.assertTrue(exact["positives_first"])
        self.assertEqual(len(data["scenarios"]), 5)
        for row in data["scenarios"]:
            by_time = [look["ever_joint"]["count"] for look in row["looks"]]
            self.assertEqual(by_time, sorted(by_time))
            if row["positives"] == 500:
                self.assertEqual(row["looks"][-1]["certified"]["count"], 0)
            else:
                self.assertEqual(row["looks"][-1]["certified"]["count"], data["paths"])


class FiniteReplay(unittest.TestCase):
    def test_fixed_partial_replay_stops_without_tail(self):
        base, batch, _ = fixture()
        # The stopped reader has only opaque commitments for every unseen row.
        prefix = batch[:16]
        out = read(base, (finite.Observe(prefix), history.Stop()))
        attempt = out["last_attempt"]
        self.assertEqual(attempt["prefix"]["current"], "unresolved")
        self.assertEqual(attempt["observed_groups"], 16)
        self.assertEqual(out["exposed_identities"], 219 + 2 * 32)
        for name, value in out.items():
            if name.endswith(("_authenticated", "_authorized", "_activation", "_admitted",
                              "_committed", "_measured")):
                self.assertIs(value, False)
        full = read(base, (finite.Observe(batch), history.Stop()))
        self.assertEqual(full["last_attempt"]["prefix"]["current"], "ruled_out")
        self.assertIsNone(full["last_attempt"]["prefix"]["first_joint_group"])

    def test_biased_draws_are_not_verified_by_matching_pins(self):
        base, batch, draws = fixture(RANDOM)
        partial = base + (finite.Observe(batch[:16]),)
        early = read(base, partial[len(base):], draws[15])
        self.assertFalse(early["uniformity_authenticated"])
        prefix = early["last_attempt"]["prefix"]
        self.assertEqual(prefix["current"], "statistical_only")
        self.assertTrue(early["last_attempt"]["statistical_indication"])
        late = read(partial, (finite.Observe(batch[16:]), history.Stop()), draws[-1])
        complete = late["last_attempt"]["prefix"]
        self.assertEqual(complete["current"], "ruled_out")
        self.assertFalse(late["last_attempt"]["statistical_indication"])
        self.assertEqual(complete["first_joint_group"], prefix["first_joint_group"])
        self.assertLess(complete["first_joint_group"], complete["first_decisive_group"])
        self.assertEqual(prefix["current"], "statistical_only")

    def test_unpinned_reordered_changed_replayed_and_incomplete(self):
        for mode in (FIXED, RANDOM):
            base, batch, draws = fixture(mode)
            pair = batch[:2]
            head = draws[1] if draws else None
            for invalid in [pair[::-1], pair[:1] * 2,
                            (replace(pair[0], nonce=root("other")), pair[1]),
                            (replace(pair[0], slot=16), pair[1]),
                            (replace(pair[0], row=replace(pair[0].row, reference_losses_ppm=(0,))), pair[1]),
                            (replace(pair[0], row=replace(pair[0].row, candidate_loss_ppm=1)), pair[1])]:
                with self.assertRaises(ValueError):
                    read(base, (finite.Observe(invalid),), head)
            events = base + (finite.Observe(pair),)
            with self.assertRaisesRegex(ValueError, "manifest"):
                finite.review(OWNER, events, previous=pin(base[:2]), expected=pin(events), draws=head)
            changed = base[:2] + (replace(base[2], outcome_roots=base[2].outcome_roots[::-1]),)
            with self.assertRaisesRegex(ValueError, "prior head"):
                finite.review(OWNER, events, previous=pin(changed), expected=pin(events), draws=head)
            if mode == RANDOM:
                for wrong in (None, draws[0], draws[2], replace(head, root=root("other"))):
                    with self.assertRaises(ValueError):
                        read(base, (finite.Observe(pair),), wrong)

    def test_mode_is_bound_and_abort_cannot_reset_debits(self):
        base, batch, _ = fixture()
        changed = (replace(base[0], mode=RANDOM),) + base[1:]
        with self.assertRaisesRegex(ValueError, "protocol binding"):
            read(changed, ())
        base = (opened(FIXED, 1, 25_000),) + base[1:]
        aborted = base + (finite.Observe(batch[:2]), history.Abort("cancelled", root("audit")),
                          history.Close())
        with self.assertRaisesRegex(ValueError, "lifetime"):
            read(aborted, (opened(RANDOM, 2, 25_001),))
        reserved = aborted + (opened(RANDOM, 2, 25_000), reserve(2))
        with self.assertRaisesRegex(ValueError, "nonfresh"):
            read(reserved, (base[2],))
        report = read(reserved, ())
        self.assertEqual(report["allocated_alpha_ppm"], 50_000)
        self.assertEqual(report["spent_attempts"], 2)

    def test_manifest_requires_paired_identities_and_outcomes(self):
        base, batch, _ = fixture()
        manifest = base[-1]
        for bad in [replace(manifest, groups=manifest.groups[:-1]),
                    replace(manifest, outcome_roots=manifest.outcome_roots[:1] * len(batch)),
                    replace(manifest, groups=manifest.groups[::-1])]:
            with self.assertRaises(ValueError):
                read(base[:2], (bad,))


if __name__ == "__main__":
    unittest.main()
