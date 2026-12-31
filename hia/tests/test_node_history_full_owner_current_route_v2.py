"""Complete-method routing and unchanged shard identities for current Node owners."""
import ast
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import test_node_history_full_owner_current_scope_v2 as source
from hia.tests import test_node_history_persistent_full_owner as historical_owner
from hia.tests import test_node_history_persistent_full_owner_current_v2 as current_owner
from hia.tests import test_node_history_reorg_lifecycle_selection as historical_selection
from hia.tests import test_node_history_reorg_lifecycle_selection_current_v2 as current_selection
from hia.tests import test_node_history_reorg_lifecycle_live as historical_live
from hia.tests import test_node_history_reorg_lifecycle_live_current_v2 as current_live
from hia.tools import node_history_full_owner_current_route_v2 as route
from hia.tools.component_partition import PLANS, flatten, group_for

ROOT = Path(__file__).resolve().parents[2]


class NamedCase(unittest.TestCase):
    def __init__(self, identifier):
        super().__init__()
        self.identifier = identifier

    def id(self):
        return self.identifier


def both():
    loader = unittest.defaultTestLoader
    classes = (
        historical_owner.NodeHistoryPersistentFullOwner,
        current_owner.NodeHistoryPersistentFullOwnerCurrentV2,
        historical_selection.NodeHistoryReorgLifecycleSelection,
        current_selection.NodeHistoryReorgLifecycleSelectionCurrentV2,
        historical_live.NodeHistoryReorgLifecycleLive,
        current_live.NodeHistoryReorgLifecycleLiveCurrentV2,
        source.NodeHistoryFullOwnerCurrentScopeV2,
    )
    return unittest.TestSuite([
        NamedCase("hia.tests.test_unrelated_before.Example.test_preserved"),
        *(loader.loadTestsFromTestCase(case) for case in classes),
        NamedCase("hia.tests.test_unrelated_after.Example.test_preserved"),
    ])


class NodeHistoryFullOwnerCurrentRouteV2(unittest.TestCase):
    def test_actual_current_lock_preserves_all_complete_current_methods_and_unrelated_ids(self):
        cases = list(flatten(both()))
        selected = list(flatten(route.route(unittest.TestSuite(cases), ROOT)))
        self.assertEqual(selected, [case for case in cases if case.id() not in route.HISTORICAL])
        self.assertEqual(len(route.HISTORICAL), 3)
        self.assertEqual(len(route.CURRENT), 3)
        self.assertEqual(len(selected), 16)
        self.assertEqual({case.id() for case in selected[1:-1]}, route.CURRENT | route.SOURCE_CONTROLS)

    def test_guarded_discovery_preserves_real_before_and_after_events(self):
        # These inert cases exercise real suite run/cleanup boundaries only;
        # their official identifiers do not claim native owner execution.
        events = []

        class RecordedCase(NamedCase):
            def runTest(self):
                events.append(("test", self.id()))

        class GuardedSuite(unittest.TestSuite):
            def __init__(self, name, identifiers):
                super().__init__(RecordedCase(identifier) for identifier in identifiers)
                self.name = name

            def run(self, result, debug=False):
                events.append(("before", self.name))
                try:
                    return super().run(result, debug)
                finally:
                    events.append(("after", self.name))

        identifiers = [case.id() for case in flatten(both())]
        groups = (
            ("before", [identifiers[0]]),
            ("historical", [name for name in identifiers if name in route.HISTORICAL]),
            ("current", [name for name in identifiers if name in route.CURRENT]),
            ("source", [name for name in identifiers if name in route.SOURCE_CONTROLS]),
            ("after", [identifiers[-1]]),
        )
        for historical in (False, True):
            with self.subTest(historical=historical):
                events.clear()
                guards = [GuardedSuite(name, names) for name, names in groups]
                original = unittest.TestSuite(guards)
                if historical:
                    with patch.object(route, "sha256") as digest:
                        digest.return_value.hexdigest.return_value = route.OLD_LOCK
                        selected = route.route(original, ROOT)
                    chosen = ("before", "historical", "after")
                else:
                    selected = route.route(original, ROOT)
                    chosen = ("before", "current", "source", "after")
                self.assertEqual(list(selected), [guard for guard in guards if guard.name in chosen])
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
                                                *(("test", identifier) for identifier in names),
                                                ("after", name)])
                self.assertEqual(events, expected_events)
        # An indivisible wrapper spanning both branches must fail before any
        # event executes, rather than silently detach or partially run a guard.
        events.clear()
        with self.assertRaisesRegex(ValueError, "Cannot split or reorder a guarded"):
            route.route(GuardedSuite("mixed", identifiers), ROOT)
        self.assertEqual(events, [])

    def test_historical_lock_branch_preserves_all_complete_original_methods(self):
        # Branch-only selector probe; no historical native execution is claimed.
        cases = list(flatten(both()))
        with patch.object(route, "sha256") as digest:
            digest.return_value.hexdigest.return_value = route.OLD_LOCK
            selected = list(flatten(route.route(unittest.TestSuite(cases), ROOT)))
        self.assertEqual(selected, [case for case in cases
                                    if case.id() not in route.CURRENT | route.SOURCE_CONTROLS])
        self.assertEqual(len(selected), 5)
        self.assertEqual({case.id() for case in selected[1:-1]}, route.HISTORICAL)

    def test_missing_duplicate_and_extra_methods_refuse(self):
        cases = list(flatten(both()))
        for missing in route.HISTORICAL | route.CURRENT | route.SOURCE_CONTROLS:
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "roster differs"):
                route.route(unittest.TestSuite(case for case in cases if case.id() != missing), ROOT)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            route.route(unittest.TestSuite(cases + [cases[0]]), ROOT)
        for current in route.CURRENT:
            extra = NamedCase(current.rsplit(".", 1)[0] + ".test_unreviewed_extra")
            with self.subTest(extra=extra.id()), self.assertRaisesRegex(ValueError, "roster differs"):
                route.route(unittest.TestSuite(cases + [extra]), ROOT)

    def test_unknown_missing_and_linked_lock_refuse(self):
        with tempfile.TemporaryDirectory(prefix="trnm-full-owner-current-route-") as directory:
            root = Path(directory)
            lock = root / "trillionnium/Cargo.lock"
            lock.parent.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing"):
                route.route(both(), root)
            lock.write_bytes(b"unknown lock\n")
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                route.route(both(), root)
            lock.unlink()
            lock.symlink_to(ROOT / "trillionnium/Cargo.lock")
            with self.assertRaisesRegex(ValueError, "linked"):
                route.route(both(), root)
            lock.unlink()
            saved = root / "original-lock"
            saved.write_bytes((ROOT / "trillionnium/Cargo.lock").read_bytes())
            os.link(saved, lock)
            with self.assertRaisesRegex(ValueError, "linked"):
                route.route(both(), root)

    def test_current_receipts_keep_each_original_partition(self):
        actual = {case.id() for case in flatten(unittest.defaultTestLoader.loadTestsFromTestCase(
            NodeHistoryFullOwnerCurrentRouteV2))}
        self.assertEqual(actual, route.ROUTE_CONTROLS)
        for old, current in route.PAIRS.items():
            self.assertEqual(route.historical_partition_identity(current), old)
            self.assertIsNone(route.historical_partition_identity(old))
        for identifier in route.CURRENT | route.SOURCE_CONTROLS | route.ROUTE_CONTROLS:
            original = route.historical_partition_identity(identifier)
            self.assertIn(original, route.HISTORICAL)
            for plan in PLANS:
                with self.subTest(identifier=identifier, plan=plan):
                    self.assertEqual(group_for(identifier, plan), group_for(original, plan))

    def test_formal_runner_routes_after_current_legacy_kv(self):
        tree = ast.parse((ROOT / "hia/tools/qualify.py").read_bytes())
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        ordered = []
        for name in ("route_legacy_kv", "route_full_owner", "select_suite"):
            found = [node for node in calls if isinstance(node.func, ast.Name) and node.func.id == name]
            self.assertEqual(len(found), 1, name)
            ordered.append(found[0])
        self.assertEqual([node.lineno for node in ordered], sorted(node.lineno for node in ordered))
        self.assertEqual([ast.unparse(arg) for arg in ordered[1].args], ["suite", "ROOT"])


if __name__ == "__main__":
    unittest.main()
