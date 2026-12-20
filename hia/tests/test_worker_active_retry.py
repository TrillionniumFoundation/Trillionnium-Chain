"""Native retry policy consumed by the actual active Worker loops."""
from __future__ import annotations

import hashlib
import itertools
import os
from pathlib import Path
import random
import re
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.worker_active_retry_original import (
    FROZEN_FUNCTIONS, WORKER_MAIN, active_functions, paired_active_observations,
)

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/adapter_retry_policy.hepta"
FROZEN_KERNEL_SHA256 = "fde8f82aaec6f996b13b7107f9461e47263c40eef3698166bda3ea72d2136abd"
MAX64 = (1 << 64) - 1
MAX32 = (1 << 32) - 1


def corpus():
    backoff = set(itertools.product(
        (0, 1, 2, 3, 255, 1 << 31, (1 << 63) - 1, 1 << 63, MAX64 - 1, MAX64),
        (0, 1, 2, 31, 32, 62, 63, 64, 65, 80, MAX32 - 1, MAX32)))
    for attempt in range(64):
        threshold = MAX64 >> attempt
        for base in (max(0, threshold - 1), threshold, min(MAX64, threshold + 1)):
            backoff.add((base, attempt))
    rng = random.Random(0x574F524B45525259)
    for _ in range(512):
        backoff.add((rng.getrandbits(64), rng.choice((rng.randrange(82), rng.getrandbits(32)))))

    llm = []
    for limit, base, events in itertools.product(
            range(4), (0, 1, (1 << 63) + 1, MAX64), itertools.product(range(3), repeat=4)):
        llm.append({"label": "llm-" + str(len(llm)), "limit": limit,
                    "base": base, "events": [*events, 999]})
    for attempt, base, final in itertools.product(
            (31, 62, 63, 64, 65, 70), (0, 1, 3, MAX64), (0, 1, 2)):
        llm.append({"label": "llm-long-" + str(len(llm)), "limit": attempt,
                    "base": base, "events": [0] * attempt + [final, 999]})
    for base, events in itertools.product((0, 1, MAX64),
            ((0, 2), (0, 1), (1,), (2,))):
        llm.append({"label": "llm-full-limit-" + str(len(llm)), "limit": MAX32,
                    "base": base, "events": [*events, 999]})

    transaction = []
    for limit, base, events in itertools.product(
            range(3), (0, 1, MAX64), itertools.product((0, 1, 9, 10, 11, -1), repeat=3)):
        transaction.append({"label": "tx-" + str(len(transaction)), "limit": limit,
                            "base": base, "events": [*events, 999]})
    for attempt, base, final in itertools.product(
            (3, 31, 63, 64, 65), (0, 1, MAX64), (0, 1, 9, 10, 11, -1)):
        transaction.append({"label": "tx-long-" + str(len(transaction)), "limit": attempt,
                            "base": base, "events": [1] * attempt + [final, 999]})
    for base, events in itertools.product((0, 1, MAX64),
            ((1, 0), (1, 9), (1, -1), (-15, 10), (64, 11))):
        transaction.append({"label": "tx-full-limit-" + str(len(transaction)),
                            "limit": MAX32, "base": base, "events": [*events, 999]})
    return {"backoff": sorted(backoff), "llm": llm, "transaction": transaction}


def without_native_counter(row):
    return {key: value for key, value in row.items() if key != "native_calls"}


class WorkerActiveRetryOriginalIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        actual = (ROOT / WORKER_MAIN).read_bytes()
        functions = active_functions(actual)
        canonical = b"\n\n".join(functions.values())
        for name in FROZEN_FUNCTIONS:
            canonical = re.sub(rb"\b" + name.encode() + rb"_original\b",
                               name.encode(), canonical)
        cls.canonical = canonical
        cls.retained = canonical
        for name in FROZEN_FUNCTIONS:
            cls.retained = re.sub(rb"\b" + name.encode() + rb"\b",
                                  name.encode() + b"_original", cls.retained)

    def test_exact_original_and_retained_only_names_are_accepted(self):
        self.assertEqual(set(active_functions(self.canonical)), set(FROZEN_FUNCTIONS))
        self.assertEqual(set(active_functions(self.retained)), set(FROZEN_FUNCTIONS))

    def test_retained_originals_cannot_call_selected_wrapper_names(self):
        functions = active_functions(self.retained)
        for caller, callee in (("exp_backoff_delay_ms", "backoff_delay_ms"),
                ("run_adapter_with_retry_inner", "backoff_delay_ms"),
                ("run_llm_adapter_with_retry_inner", "exp_backoff_delay_ms")):
            with self.subTest(caller=caller, callee=callee):
                before = functions[caller]
                after = re.sub(rb"\b" + callee.encode() + rb"_original(?=\()",
                               callee.encode(), before, count=1)
                self.assertNotEqual(before, after)
                with self.assertRaisesRegex(AssertionError, "reaches a selected Worker name"):
                    active_functions(self.retained.replace(before, after, 1))

    def test_changed_original_arithmetic_is_rejected(self):
        changed = self.retained.replace(b"saturating_mul", b"wrapping_mul", 1)
        self.assertNotEqual(changed, self.retained)
        with self.assertRaisesRegex(AssertionError, "function bytes differ"):
            active_functions(changed)

    def test_duplicate_original_declaration_is_rejected(self):
        duplicate = active_functions(self.retained)["backoff_delay_ms"]
        with self.assertRaisesRegex(AssertionError, "function occurrence differs"):
            active_functions(self.retained + b"\n\n" + duplicate)


class WorkerActiveRetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != FROZEN_KERNEL_SHA256:
            raise AssertionError("The frozen historical policy kernel changed")
        cls.backend = os.environ.get("TRNM_HIA_RETRY_BACKEND", "selfhost")
        cls.native = NativeModule(SOURCE, byte_exports=("f0",), backend=cls.backend)
        cls.addClassCleanup(cls.native.close)
        if cls.native.exports != frozenset({"f0"}):
            raise AssertionError("Unexpected retry policy native export roster")
        cls.corpus = corpus()
        cls.pair = paired_active_observations(cls.corpus, cls.native)

    def test_complete_original_graph_and_source_identity(self):
        original = self.pair["original"]
        candidate = self.pair["candidate"]
        evidence = self.pair["evidence"]
        self.assertFalse(original["candidate"])
        self.assertTrue(candidate["candidate"])
        self.assertEqual(original["total_native_calls"], 0)
        self.assertGreater(candidate["total_native_calls"], 0)
        self.assertTrue(evidence["retained_root_unchanged"])
        self.assertEqual(evidence["native_artifact_sha256"], self.native.artifact_sha256)
        self.assertEqual(evidence["retained_tests_per_copy"], 16)
        self.assertEqual(candidate["total_native_calls"], sum(
            row["native_calls"] for section in ("backoff", "llm", "transaction")
            for row in candidate[section]))

    def test_full_width_backoff_against_both_actual_original_functions(self):
        original = self.pair["original"]["backoff"]
        candidate = self.pair["candidate"]["backoff"]
        self.assertEqual(len(original), len(self.corpus["backoff"]))
        self.assertEqual(len(candidate), len(original))
        for case, before, after in zip(self.corpus["backoff"], original, candidate):
            with self.subTest(case=case):
                self.assertEqual(without_native_counter(before), without_native_counter(after))
                self.assertEqual(before["transaction"], before["llm"])
                self.assertEqual(before["native_calls"], 0)
                self.assertEqual(after["native_calls"], 2)
                if case[0] == 0:
                    self.assertEqual(after["transaction"], 0)

    def test_active_llm_results_attempt_boundaries_and_exact_sleep_order(self):
        original = self.pair["original"]["llm"]
        candidate = self.pair["candidate"]["llm"]
        self.assertEqual(len(original), len(self.corpus["llm"]))
        self.assertEqual(len(candidate), len(original))
        for case, before, after in zip(self.corpus["llm"], original, candidate):
            with self.subTest(label=case["label"]):
                self.assertEqual(without_native_counter(before), without_native_counter(after))
                operations = [event for event in after["trace"] if event[0] == "operation"]
                self.assertEqual(after["native_calls"], sum(event[2] in (0, 1) for event in operations))
                self.assertEqual(before["native_calls"], 0)
                self.assertLessEqual(len(operations), case["limit"] + 1)
                self.assertNotIn(999, [event[2] for event in operations])
                if case["base"] == 0:
                    self.assertFalse(any(event[0] == "sleep" for event in after["trace"]))
                if not after["result"]["ok"]:
                    self.assertIn(":failure:" + str(len(operations) - 1) + ":",
                                  after["result"]["context"])

    def test_active_transaction_results_terminal_boundaries_and_exact_sleep_order(self):
        original = self.pair["original"]["transaction"]
        candidate = self.pair["candidate"]["transaction"]
        self.assertEqual(len(original), len(self.corpus["transaction"]))
        self.assertEqual(len(candidate), len(original))
        for case, before, after in zip(self.corpus["transaction"], original, candidate):
            with self.subTest(label=case["label"]):
                self.assertEqual(without_native_counter(before), without_native_counter(after))
                operations = [event for event in after["trace"] if event[0] == "operation"]
                self.assertEqual(after["native_calls"], len(operations) - 1)
                self.assertEqual(before["native_calls"], 0)
                self.assertLessEqual(len(operations), case["limit"] + 1)
                self.assertNotIn(999, [event[2] for event in operations])
                if case["base"] == 0:
                    self.assertFalse(any(event[0] == "sleep" for event in after["trace"]))
                if operations[-1][2] in (0, 9, 10, 11):
                    self.assertTrue(after["result"]["terminal"])
                if operations[-1][2] == -1:
                    self.assertFalse(after["result"]["returned"])


if __name__ == "__main__":
    unittest.main()
