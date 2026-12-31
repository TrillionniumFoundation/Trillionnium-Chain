"""Real guarded-suite lifecycle controls for the finite current route chain.

The named fixture cases below only exercise routing and suite execution. They do
not substitute for, or claim execution of, the native comparison methods.
"""
import unittest
from unittest.mock import patch

from hia.tools import node_history_binding_current_route_v2 as binding
from hia.tools import node_history_binding_current_route_v3 as reader
from hia.tools import node_history_legacy_kv_current_route_v2 as legacy
from hia.tools import node_history_persistent_current_route_v2 as writer
from hia.tools import oracle_current_scope_v2 as oracle
from hia.tools.component_partition import PLANS, flatten, group_for, replace_cases
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BEFORE = "hia.tests.test_unrelated_guarded_fixture.Probe.test_before"
AFTER = "hia.tests.test_unrelated_guarded_fixture.Probe.test_after"


def event_case(identifier, events):
    class RecordedCase(unittest.TestCase):
        def id(self):
            return identifier

        def runTest(self):
            events.append(("case", identifier))

    return RecordedCase()


def guarded(name, cases, events):
    class GuardedSuite(unittest.TestSuite):
        def run(self, result, debug=False):
            events.append(("before", name))
            try:
                return super().run(result, debug)
            finally:
                events.append(("after", name))

    return GuardedSuite(cases)


def routed(module, suite, historical):
    if not historical:
        return module.route(suite, ROOT)
    target = module if hasattr(module, "sha256") else module.hashlib
    with patch.object(target, "sha256") as digest:
        digest.return_value.hexdigest.return_value = binding.OLD_LOCK
        return module.route(suite, ROOT)


def oracle_identifiers():
    return [
        BEFORE,
        *(oracle.OLD + name for name in oracle.METHODS),
        *(oracle.CURRENT + name for name in oracle.METHODS),
        oracle.M05_OLD,
        *(oracle.SNAPSHOT_OLD + name for name in oracle.SNAPSHOT_METHODS),
        *(oracle.SNAPSHOT_ADMISSION + name for name in oracle.SNAPSHOT_ADMISSION_METHODS),
        *(oracle.WORKER_VALUE_OLD + name for name in oracle.WORKER_VALUE_METHODS),
        *(oracle.WORKER_VALUE_CURRENT + name for name in oracle.WORKER_VALUE_CURRENT_METHODS),
        *sorted(binding.OLD),
        *sorted(binding.CURRENT),
        AFTER,
    ]


def fixture_replacements(events):
    expected = [oracle.M05_CURRENT,
                *(oracle.SNAPSHOT_CURRENT + name for name in oracle.SNAPSHOT_METHODS)]

    def load(name):
        if name not in expected:
            raise AssertionError("Unreviewed replacement fixture: " + name)
        return unittest.TestSuite([event_case(name, events)])

    return patch.object(unittest.defaultTestLoader, "loadTestsFromName", side_effect=load)


def expected_oracle_ids(historical):
    replacements = {oracle.M05_OLD: oracle.M05_CURRENT,
                    **{oracle.SNAPSHOT_OLD + name: oracle.SNAPSHOT_CURRENT + name
                       for name in oracle.SNAPSHOT_METHODS}}
    omitted_prefixes = (oracle.CURRENT, oracle.WORKER_VALUE_CURRENT,
                        oracle.SNAPSHOT_ADMISSION) if historical else (
                            oracle.OLD, oracle.WORKER_VALUE_OLD)
    omitted = binding.CURRENT if historical else binding.OLD
    return [identifier if historical else replacements.get(identifier, identifier)
            for identifier in oracle_identifiers()
            if not identifier.startswith(omitted_prefixes) and identifier not in omitted]


class NodeHistoryCurrentRouteLifecycleV1(unittest.TestCase):
    def test_node_routes_preserve_before_case_after_and_refuse_split(self):
        controls = {case.id() for case in flatten(
            unittest.defaultTestLoader.loadTestsFromTestCase(type(self)))}
        self.assertEqual(controls, writer.SUITE_GUARD_CONTROLS)
        for identifier in controls:
            self.assertEqual(writer.historical_partition_identity(identifier), writer.HISTORICAL)
            for plan in PLANS:
                self.assertEqual(group_for(identifier, plan), group_for(writer.HISTORICAL, plan))

        for module in (writer, binding, reader, legacy):
            for historical in (False, True):
                with self.subTest(module=module.__name__, historical=historical):
                    events = []
                    if module is reader:
                        prior = [reader.HISTORICAL] if historical else sorted(reader.RETAINED)
                        current = sorted(reader.CURRENT)
                    elif module is binding:
                        prior, current = sorted(binding.OLD), sorted(binding.CURRENT)
                    else:
                        prior = [module.HISTORICAL]
                        current = [module.CURRENT, *sorted(module.SOURCE_CONTROLS)]
                    groups = (("before", [BEFORE]), ("prior", prior),
                              ("current", current), ("after", [AFTER]))
                    guards = [guarded(name, [event_case(identifier, events) for identifier in names], events)
                              for name, names in groups]
                    original = unittest.TestSuite([
                        unittest.TestSuite([guards[0], unittest.TestSuite(guards[1:3])]),
                        guards[3],
                    ])
                    selected = routed(module, original, historical)
                    chosen = ("before", "prior" if historical else "current", "after")
                    self.assertEqual(list(selected), [guard for (name, _), guard in zip(groups, guards)
                                                       if name in chosen])
                    expected = [identifier for name, names in groups if name in chosen for identifier in names]
                    self.assertEqual([case.id() for case in flatten(selected)], expected)
                    result = unittest.TestResult()
                    selected.run(result)
                    self.assertTrue(result.wasSuccessful(), (result.errors, result.failures))
                    self.assertEqual(result.testsRun, len(expected))
                    expected_events = []
                    for name, names in groups:
                        if name in chosen:
                            expected_events.extend([("before", name),
                                                    *(("case", identifier) for identifier in names),
                                                    ("after", name)])
                    self.assertEqual(events, expected_events)
                    events.clear()
                    mixed = guarded("mixed", [event_case(identifier, events)
                                               for _, names in groups for identifier in names], events)
                    with self.assertRaisesRegex(ValueError, "Cannot split or reorder a guarded"):
                        routed(module, mixed, historical)
                    self.assertEqual(events, [])

    def test_oracle_chain_preserves_guarded_events_and_exact_successor_ids(self):
        for historical in (False, True):
            with self.subTest(historical=historical):
                events = []
                identifiers = oracle_identifiers()
                before = guarded("before", [event_case(BEFORE, events)], events)
                after = guarded("after", [event_case(AFTER, events)], events)
                original = unittest.TestSuite([
                    before,
                    unittest.TestSuite(event_case(identifier, events) for identifier in identifiers[1:-1]),
                    after,
                ])
                with fixture_replacements(events) as loader:
                    selected = routed(oracle, original, historical)
                self.assertIs(list(selected)[0], before)
                self.assertIs(list(selected)[-1], after)
                expected = expected_oracle_ids(historical)
                self.assertEqual([case.id() for case in flatten(selected)], expected)
                calls = [] if historical else [
                    oracle.M05_CURRENT,
                    *(oracle.SNAPSHOT_CURRENT + name for name in oracle.SNAPSHOT_METHODS),
                ]
                self.assertEqual([call.args[0] for call in loader.call_args_list], calls)
                result = unittest.TestResult()
                selected.run(result)
                self.assertTrue(result.wasSuccessful(), (result.errors, result.failures))
                self.assertEqual(result.testsRun, len(expected))
                self.assertEqual(events, [
                    ("before", "before"), ("case", BEFORE), ("after", "before"),
                    *(("case", identifier) for identifier in expected[1:-1]),
                    ("before", "after"), ("case", AFTER), ("after", "after"),
                ])

    def test_oracle_chain_refuses_guarded_selection_or_replacement(self):
        identifiers = oracle_identifiers()
        probes = (
            ("oracle-selection", set(identifiers), "Cannot split or reorder a guarded"),
            ("m05-replacement", {oracle.M05_OLD}, "Cannot replace tests inside a guarded"),
            ("snapshot-replacement", {oracle.SNAPSHOT_OLD + name for name in oracle.SNAPSHOT_METHODS},
             "Cannot replace tests inside a guarded"),
            ("binding-selection", binding.OLD | binding.CURRENT, "Cannot split or reorder a guarded"),
        )
        for label, protected, message in probes:
            with self.subTest(label=label):
                events = []
                wrapper = guarded(label, [event_case(name, events)
                                          for name in identifiers if name in protected], events)
                items = []
                for name in identifiers:
                    if name in protected:
                        if wrapper not in items:
                            items.append(wrapper)
                    else:
                        items.append(event_case(name, events))
                with fixture_replacements(events), self.assertRaisesRegex(ValueError, message):
                    oracle.route(unittest.TestSuite(items), ROOT)
                self.assertEqual(events, [])

    def test_replacement_helper_refuses_unknown_repeated_or_failed_cases(self):
        def suite():
            return unittest.TestSuite(event_case(name, []) for name in (BEFORE, AFTER))

        with self.assertRaisesRegex(ValueError, "Replacement component roster differs"):
            replace_cases(suite(), {"hia.tests.test_unknown.Case.test_missing": event_case(BEFORE, [])})
        duplicate = "hia.tests.test_replacement_fixture.Case.test_same"
        with self.assertRaisesRegex(ValueError, "Duplicate replacement component test"):
            replace_cases(suite(), {BEFORE: event_case(duplicate, []), AFTER: event_case(duplicate, [])})
        with self.assertRaisesRegex(ValueError, "Replacement component roster differs"):
            replace_cases(suite(), {BEFORE: unittest.TestSuite([event_case(duplicate, [])])})
        previous_loader_errors = list(unittest.defaultTestLoader.errors)
        failed = list(unittest.TestLoader().loadTestsFromName(
            "hia.tests.missing_route_lifecycle_fixture"))
        self.assertEqual(len(failed), 1)
        with self.assertRaisesRegex(ValueError, "Failed test import"):
            replace_cases(suite(), {BEFORE: failed[0]})
        self.assertEqual(unittest.defaultTestLoader.errors, previous_loader_errors)


if __name__ == "__main__":
    unittest.main()
