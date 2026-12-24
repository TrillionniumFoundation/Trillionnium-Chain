"""Exact whole-main controls, including refusal by the later diagnostic inverse.

The same eight source mutations remain required. A later whole-file inverse may
reject them before the retry-specific diagnostics, without changing any pin.
"""
from hashlib import sha256
from pathlib import Path
import os
import tempfile
import unittest

from hia.tests.worker_retry_main_original import (
    MAIN, ORIGINAL_SHA256, REGIONS, TEST_MODULE, recover_original_worker_main,
    read_original_main, recover_transition_worker_main, TRANSITION_PREFIX,
    TRANSITION_PRIOR_MAIN_SHA256, TRANSITION_REGION_SHA256, TRANSITION_GATES,
    recover_llm_transition_worker_main, LLM_TRANSITION_PRIOR_MAIN_BYTES,
    LLM_TRANSITION_PRIOR_MAIN_SHA256, LLM_TRANSITION_PREFIX, LLM_TRANSITION_CALL,
    LLM_TRANSITION_REGION_BYTES, LLM_TRANSITION_REGION_SHA256,
    LLM_TRANSITION_PREVIOUS_BYTES, LLM_TRANSITION_PREVIOUS_SHA256,
)

ROOT = Path(__file__).resolve().parents[2]


class WorkerRetryMainOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = (ROOT / MAIN).read_bytes()
        cls.active = recover_llm_transition_worker_main(cls.current)
        cls.original = recover_original_worker_main(cls.active)

    def test_llm_inverse_recovers_the_exact_complete_transaction_predecessor(self):
        self.assertNotEqual(self.current, self.active)
        self.assertEqual((len(self.active), sha256(self.active).hexdigest()),
                         (LLM_TRANSITION_PRIOR_MAIN_BYTES, LLM_TRANSITION_PRIOR_MAIN_SHA256))
        self.assertEqual(recover_llm_transition_worker_main(self.active), self.active)
        self.assertEqual(recover_llm_transition_worker_main(self.original), self.original)
        self.assertEqual(recover_original_worker_main(self.current), self.original)
        self.assertEqual(read_original_main(), self.original)
        for raw, length, digest in (
            (self.current, LLM_TRANSITION_REGION_BYTES, LLM_TRANSITION_REGION_SHA256),
            (self.active, LLM_TRANSITION_PREVIOUS_BYTES, LLM_TRANSITION_PREVIOUS_SHA256),
        ):
            start = raw.index(LLM_TRANSITION_PREFIX)
            end = raw.index(b"\n}", start) + 2
            self.assertEqual((end - start, sha256(raw[start:end]).hexdigest()), (length, digest))

    def test_complete_selected_llm_semantics_cannot_change(self):
        start = self.current.index(LLM_TRANSITION_PREFIX)
        end = self.current.index(b"\n}", start) + 2
        region = self.current[start:end]
        for before, after in (
            (LLM_TRANSITION_CALL, b"trnm_worker_task_state_boundary::adapter_retry::policy("),
            (b"for attempt in 0..=max_retries", b"for attempt in 0..max_retries"),
            (b"Ok(_) => LlmAttemptOutcome::Success", b"Ok(_) => LlmAttemptOutcome::RetriableError"),
            (b"error.kind == AdapterErrorKind::Retriable", b"error.kind != AdapterErrorKind::Retriable"),
            (b"Err(_) => LlmAttemptOutcome::NonRetriableError", b"Err(_) => LlmAttemptOutcome::RetriableError"),
            (b"match (transition.action, result)", b"match (LlmAction::Success, result)"),
            (b"(LlmAction::Success, Ok(resp))", b"(LlmAction::Continue, Ok(resp))"),
            (b"(LlmAction::Continue, Err(err))", b"(LlmAction::Exhausted, Err(err))"),
            (b"last_error = Some(err);", b"last_error = None;"),
            (b"transition.sleep_ms > 0", b"transition.sleep_ms >= 0"),
            (b"Duration::from_millis", b"Duration::from_secs"),
            (b"selected native Worker LLM transition refused its typed request", b"changed refusal"),
        ):
            with self.subTest(change=before):
                self.assertIn(before, region)
                changed = self.current[:start] + region.replace(before, after, 1) + self.current[end:]
                with self.assertRaisesRegex(ValueError, "Worker LLM transition selection region differs"):
                    recover_original_worker_main(changed)

    def test_llm_selected_boundary_cannot_be_missing_duplicated_or_escaped(self):
        changed_sources = (
            self.current + LLM_TRANSITION_PREFIX,
            self.current.replace(LLM_TRANSITION_PREFIX,
                                 LLM_TRANSITION_PREFIX.replace(b"worker_decisions_hia", b"test"), 1),
            self.active + LLM_TRANSITION_CALL,
            self.original + LLM_TRANSITION_CALL,
        )
        for changed in changed_sources:
            with self.subTest(length=len(changed)):
                with self.assertRaisesRegex(ValueError, "Worker LLM transition selection region differs"):
                    recover_original_worker_main(changed)

    def test_llm_inverse_preserves_retained_declarations_and_neighboring_main(self):
        for before, after in (
            (b"saturating_mul", b"wrapping_mul"),
            (b"let should_retry = err.kind == AdapterErrorKind::Retriable && attempt < max_retries;",
             b"let should_retry = err.kind == AdapterErrorKind::Retriable && attempt <= max_retries;"),
        ):
            self.assertIn(before, self.current)
            with self.assertRaisesRegex(ValueError, "Retained Worker retry declarations differ"):
                recover_original_worker_main(self.current.replace(before, after, 1))
        for changed in (self.current + b"\n",
                        self.current.replace(b"use ", b"// changed\nuse ", 1),
                        self.current.replace(TEST_MODULE, b"", 1),
                        self.current + TEST_MODULE):
            with self.assertRaisesRegex(ValueError, "Recovered complete prior Worker main differs: LLM transition"):
                recover_original_worker_main(changed)

    def test_current_llm_composition_refuses_all_retained_transaction_mutations(self):
        start = self.current.index(TRANSITION_PREFIX)
        end = self.current.index(b"\n}", start) + 2
        region = self.current[start:end]
        changed_sources = []
        for before, after in (
            (b"unwrap_or(1)", b"unwrap_or(0)"),
            (b"parse_tx_hash(&stderr)", b"parse_tx_hash(&stdout)"),
            (b"ReceiptSource::Current => tx_hash", b"ReceiptSource::Current => last_tx_hash"),
            (b"TransactionAction::Success =>", b"TransactionAction::Continue =>"),
            (b"transition.sleep_ms > 0", b"transition.sleep_ms >= 0"),
            (b".map_err(|_| anyhow!", b".map_err(|error| anyhow!"),
        ):
            self.assertEqual(region.count(before), 1)
            changed_sources.append(self.current[:start] + region.replace(before, after, 1)
                                   + self.current[end:])
        for _, selected in TRANSITION_GATES:
            self.assertEqual(self.current.count(selected), 1)
            changed_sources.append(self.current.replace(selected, b"// changed gate\n" + selected, 1))
        self.assertEqual(len(changed_sources), 11)
        for changed in changed_sources:
            with self.assertRaisesRegex(ValueError, "Recovered complete prior Worker main differs: LLM transition"):
                recover_original_worker_main(changed)

    def test_recovery_matches_the_unchanged_complete_historical_pin(self):
        self.assertEqual(sha256(self.original).hexdigest(), ORIGINAL_SHA256)
        self.assertEqual(len(self.original), 70819)
        self.assertNotIn(b"fn backoff_delay_ms_original(", self.original)
        self.assertNotIn(TEST_MODULE, self.original)

    def test_historical_main_is_returned_verbatim(self):
        self.assertEqual(recover_original_worker_main(self.original), self.original)

    def test_each_selected_region_is_exactly_bound(self):
        for name, (prefix, _, _) in REGIONS.items():
            with self.subTest(name=name):
                if name == "backoff_delay_ms":
                    prefix = b"#[cfg(test)]\nfn backoff_delay_ms("
                at = self.active.index(prefix) + len(prefix)
                altered = self.active[:at] + b"\t" + self.active[at:]
                with self.assertRaisesRegex(ValueError, "selection region differs|complete prior Worker main differs"):
                    recover_original_worker_main(altered)

    def test_transition_inverse_preserves_every_prior_complete_main_pin(self):
        previous = recover_transition_worker_main(self.active)
        self.assertEqual(sha256(previous).hexdigest(), TRANSITION_PRIOR_MAIN_SHA256)
        self.assertEqual(recover_transition_worker_main(previous), previous)
        self.assertEqual(recover_original_worker_main(previous), self.original)
        start = self.active.index(TRANSITION_PREFIX)
        end = self.active.index(b"\n}", start) + 2
        self.assertEqual(sha256(self.active[start:end]).hexdigest(), TRANSITION_REGION_SHA256)

    def test_complete_selected_transaction_semantics_cannot_change(self):
        start = self.active.index(TRANSITION_PREFIX)
        end = self.active.index(b"\n}", start) + 2
        region = self.active[start:end]
        for old, new in (
            (b"unwrap_or(1)", b"unwrap_or(0)"),
            (b"parse_tx_hash(&stderr)", b"parse_tx_hash(&stdout)"),
            (b"ReceiptSource::Current => tx_hash", b"ReceiptSource::Current => last_tx_hash"),
            (b"TransactionAction::Success =>", b"TransactionAction::Continue =>"),
            (b"transition.sleep_ms > 0", b"transition.sleep_ms >= 0"),
            (b".map_err(|_| anyhow!", b".map_err(|error| anyhow!"),
        ):
            with self.subTest(change=old):
                self.assertEqual(region.count(old), 1)
                changed = self.active[:start] + region.replace(old, new, 1) + self.active[end:]
                with self.assertRaisesRegex(ValueError, "selection region differs"):
                    recover_original_worker_main(changed)

    def test_transition_declaration_gates_and_neighboring_main_are_bound(self):
        for _, selected in TRANSITION_GATES:
            with self.subTest(gate=selected):
                self.assertEqual(self.active.count(selected), 1)
                changed = self.active.replace(selected, b"// changed gate\n" + selected, 1)
                with self.assertRaisesRegex(ValueError, "complete prior Worker main differs"):
                    recover_transition_worker_main(changed)
        with self.assertRaisesRegex(ValueError, "selection region differs"):
            recover_transition_worker_main(self.active + TRANSITION_PREFIX)

    def test_retained_original_cannot_reach_the_selected_wrapper(self):
        before = b"    backoff_delay_ms_original(base_ms, attempt)\n}"
        # The original exp helper contains this call; target its declaration
        # explicitly so the active default dispatch is not the mutation site.
        prefix = b"fn exp_backoff_delay_ms_original("
        start = self.active.index(prefix)
        end = self.active.index(b"\n}", start) + 2
        function = self.active[start:end]
        self.assertIn(before, function)
        altered = function.replace(before, b"    backoff_delay_ms(base_ms, attempt)\n}", 1)
        with self.assertRaisesRegex(ValueError, "Retained Worker retry declarations differ|complete prior Worker main differs"):
            recover_original_worker_main(self.active[:start] + altered + self.active[end:])

    def test_other_main_bytes_cannot_change(self):
        for altered in (self.active + b"\n", self.active.replace(b"use ", b"// changed\nuse ", 1)):
            with self.assertRaisesRegex(ValueError, "complete (?:original|prior) Worker main differs|selected import header differs"):
                recover_original_worker_main(altered)

    def test_missing_or_duplicate_new_test_module_is_refused(self):
        self.assertEqual(self.active.count(TEST_MODULE), 1)
        for altered in (self.active.replace(TEST_MODULE, b"", 1), self.active + TEST_MODULE):
            with self.assertRaisesRegex(ValueError, "test-module boundary differs|complete prior Worker main differs"):
                recover_original_worker_main(altered)

    def test_changed_original_arithmetic_is_refused(self):
        altered = self.active.replace(b"saturating_mul", b"wrapping_mul", 1)
        self.assertNotEqual(altered, self.active)
        with self.assertRaisesRegex(ValueError, "Retained Worker retry declarations differ|complete prior Worker main differs"):
            recover_original_worker_main(altered)

    def test_linked_original_inputs_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            regular = root / "main.rs"
            regular.write_bytes(self.active)
            self.assertEqual(read_original_main(regular), self.original)
            symbolic = root / "symbolic.rs"
            symbolic.symlink_to(regular)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                read_original_main(symbolic)
            hard = root / "hard.rs"
            os.link(regular, hard)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                read_original_main(hard)


if __name__ == "__main__":
    unittest.main()


def load_tests(loader, standard_tests, pattern):
    """Use the verified fourteenth parent for the exact 16 retained guards."""
    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite
    return verified_fourteenth_suite(loader, Path(__file__), kind="retry_main")
