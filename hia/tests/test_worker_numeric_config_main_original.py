"""Strict outer recovery and genuine ordinary numeric-caller controls."""
from hashlib import sha256
from pathlib import Path
import unittest

from hia.tests.worker_numeric_config_main_original import (
    CLOCK_MAIN_SHA256, PREFIX, SUFFIX, TEST_MODULE, recover_clock_worker_main,
)
from hia.tests.worker_numeric_config_original import (
    CALLER_TEST, FUNCTIONS, MAIN, caller_binding, caller_declaration, declarations,
)
from hia.tests.worker_retry_main_original import (
    ORIGINAL_SHA256, TRANSITION_PRIOR_MAIN_SHA256, recover_original_worker_main,
    recover_transition_worker_main,
)

ROOT = Path(__file__).resolve().parents[2]


class WorkerNumericConfigMainOriginal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = (ROOT / MAIN).read_bytes()
        cls.raw = recover_transition_worker_main(cls.current)
        cls.previous = recover_clock_worker_main(cls.raw)

    def test_current_transition_composes_with_the_exact_numeric_predecessor(self):
        self.assertNotEqual(self.current, self.raw)
        self.assertEqual(sha256(self.raw).hexdigest(), TRANSITION_PRIOR_MAIN_SHA256)
        self.assertEqual(recover_clock_worker_main(self.current), self.previous)
        self.assertEqual(recover_original_worker_main(self.current),
                         recover_original_worker_main(self.raw))

    def test_current_composition_refuses_every_retained_numeric_mutation(self):
        mutations = []
        for index, (before, after) in enumerate((
            (b"numeric_config::resolve_u64", b"numeric_config::resolve_u32"),
            (b'.expect("selected Worker numeric configuration contract failed")',
             b'.unwrap_or_else(|_| resolve_u64_original(cli, env_raw, default, min))'),
        )):
            mutations.append(("selected-dispatch-" + str(index),
                              self.current.replace(before, after, 1)))
        for width in (32, 64):
            before = ("parse_u%d_with_min(env_raw, default, min)" % width).encode()
            after = ("resolve_u%d(None, env_raw, default, min)" % width).encode()
            self.assertEqual(self.current.count(before), 1)
            mutations.append(("retained-resolver-" + str(width),
                              self.current.replace(before, after, 1)))
        start = self.current.index(PREFIX)
        end = self.current.index(SUFFIX) + len(SUFFIX)
        region = self.current[start:end]
        for index, (before, after) in enumerate((
            (b".unwrap_or(default)", b".unwrap_or(min)"),
            (b"cli.filter(|v| *v >= min)", b"cli.filter(|v| *v > min)"),
            (b"!ch.is_control()", b"ch.is_control()"),
        )):
            self.assertIn(before, region)
            mutations.append(("original-rule-" + str(index), self.current[:start]
                              + region.replace(before, after, 1) + self.current[end:]))
        for index, marker in enumerate((PREFIX, SUFFIX, TEST_MODULE)):
            self.assertEqual(self.current.count(marker), 1)
            mutations.extend((
                ("missing-boundary-" + str(index), self.current.replace(marker, b"", 1)),
                ("duplicate-boundary-" + str(index), self.current + marker),
            ))
        for index, (before, after) in enumerate((
            (b"boundary::clock::now_ms()", b"boundary::clock::other()"),
            (b"saturating_mul", b"wrapping_mul"),
            (b"truncate_for_error(&stderr, 512)", b"truncate_for_error(&stderr, 513)"),
        )):
            mutations.append(("prior-consumer-" + str(index),
                              self.current.replace(before, after, 1)))
        start = self.current.index(b"fn resolve_u64_original(")
        end = self.current.index(b"\n}", start) + 2
        mutations.append(("duplicate-retained-resolver",
                          self.current + b"\n" + self.current[start:end]))
        self.assertEqual(len(mutations), 17)
        self.assertEqual(len({sha256(raw).hexdigest() for _, raw in mutations}), 17)
        for label, changed in mutations:
            with self.subTest(mutation=label):
                self.assertNotEqual(changed, self.current)
                # This outer layer may refuse before the historical numeric
                # reader. The eight retained tests below still require every
                # original mutation's exact historical diagnostic on its own
                # strictly recovered predecessor source.
                with self.assertRaises(ValueError):
                    recover_clock_worker_main(changed)
                with self.assertRaises(ValueError):
                    recover_original_worker_main(changed)
        caller = (ROOT / CALLER_TEST).read_bytes()
        for before, after, message in (
            (b"resolve_u32_original(", b"resolve_u32(", "reaches a selected resolver"),
            (b"resolve_u64_original(", b"resolve_u64(", "reaches a selected resolver"),
            (b"DEFAULT_TX_ADAPTER_BACKOFF_MS", b"1", "original numeric policy caller differs"),
        ):
            with self.subTest(caller=before):
                changed = caller.replace(before, after, 1)
                self.assertNotEqual(changed, caller)
                with self.assertRaisesRegex(ValueError, message):
                    caller_declaration(changed, True)

    def test_exact_eighth_and_original_main_pins_are_preserved(self):
        self.assertEqual((len(self.previous), sha256(self.previous).hexdigest()),
                         (76366, CLOCK_MAIN_SHA256))
        self.assertEqual(recover_clock_worker_main(self.previous), self.previous)
        old = recover_original_worker_main(self.raw)
        self.assertEqual((len(old), sha256(old).hexdigest()), (70819, ORIGINAL_SHA256))
        self.assertEqual({name: sha256(value).hexdigest()
                          for name, value in declarations(self.raw).items()}, FUNCTIONS)

    def test_selected_dispatch_cannot_change_or_add_a_rust_fallback(self):
        for before, after in ((b"numeric_config::resolve_u64", b"numeric_config::resolve_u32"),
                              (b'.expect("selected Worker numeric configuration contract failed")',
                               b'.unwrap_or_else(|_| resolve_u64_original(cli, env_raw, default, min))')):
            changed = self.raw.replace(before, after, 1)
            self.assertNotEqual(changed, self.raw)
            with self.assertRaisesRegex(ValueError, "selection region differs"):
                recover_clock_worker_main(changed)

    def test_retained_resolvers_cannot_reach_selected_wrappers(self):
        for width in (32, 64):
            before = ("parse_u%d_with_min(env_raw, default, min)" % width).encode()
            after = ("resolve_u%d(None, env_raw, default, min)" % width).encode()
            self.assertEqual(self.raw.count(before), 1)
            with self.assertRaisesRegex(ValueError, "original numeric declaration differs"):
                recover_clock_worker_main(self.raw.replace(before, after, 1))

    def test_retained_normalization_and_default_rules_cannot_change(self):
        start = self.raw.index(PREFIX)
        end = self.raw.index(SUFFIX) + len(SUFFIX)
        region = self.raw[start:end]
        for before, after in ((b".unwrap_or(default)", b".unwrap_or(min)"),
                              (b"cli.filter(|v| *v >= min)", b"cli.filter(|v| *v > min)"),
                              (b"!ch.is_control()", b"ch.is_control()")):
            self.assertIn(before, region)
            changed = self.raw[:start] + region.replace(before, after, 1) + self.raw[end:]
            self.assertNotEqual(changed, self.raw)
            with self.assertRaisesRegex(ValueError, "original numeric declaration differs"):
                recover_clock_worker_main(changed)

    def test_selection_boundaries_and_module_are_not_optional(self):
        for marker in (PREFIX, SUFFIX, TEST_MODULE):
            self.assertEqual(self.raw.count(marker), 1)
            for changed in (self.raw.replace(marker, b"", 1), self.raw + marker):
                with self.assertRaises(ValueError):
                    recover_clock_worker_main(changed)

    def test_unrelated_prior_consumers_are_not_laundered(self):
        for before, after in ((b"boundary::clock::now_ms()", b"boundary::clock::other()"),
                              (b"saturating_mul", b"wrapping_mul"),
                              (b"truncate_for_error(&stderr, 512)", b"truncate_for_error(&stderr, 513)")):
            changed = self.raw.replace(before, after, 1)
            self.assertNotEqual(changed, self.raw)
            with self.assertRaisesRegex(ValueError, "complete prior Worker main differs"):
                recover_original_worker_main(changed)

    def test_actual_transaction_caller_copy_allows_only_explicit_renames(self):
        binding = caller_binding(ROOT)
        self.assertTrue(binding["only_explicit_identifier_renames"])
        raw = (ROOT / CALLER_TEST).read_bytes()
        for before, after in ((b"resolve_u32_original(", b"resolve_u32("),
                              (b"resolve_u64_original(", b"resolve_u64(")):
            with self.assertRaisesRegex(ValueError, "reaches a selected resolver"):
                caller_declaration(raw.replace(before, after, 1), True)
        with self.assertRaisesRegex(ValueError, "original numeric policy caller differs"):
            caller_declaration(raw.replace(b"DEFAULT_TX_ADAPTER_BACKOFF_MS", b"1", 1), True)

    def test_duplicate_retained_resolver_is_refused(self):
        marker = b"fn resolve_u64_original("
        start = self.raw.index(marker)
        end = self.raw.index(b"\n}", start) + 2
        with self.assertRaisesRegex(ValueError, "absent or duplicated"):
            recover_clock_worker_main(self.raw + b"\n" + self.raw[start:end])


if __name__ == "__main__":
    unittest.main()
