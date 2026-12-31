"""Current reader routing preserves the complete binding role and old suite."""
import ast
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import test_node_history_binding_current_scope_v2 as old_admission
from hia.tests import test_node_history_binding_current_scope_v3 as admission
from hia.tests import test_node_history_delta_row_current_scope_v3 as source
from hia.tests import test_node_history_native_delta_row as historical
from hia.tests import test_node_history_native_delta_row_current_v2 as retained
from hia.tests import test_node_history_native_delta_row_current_v3 as current
from hia.tools import node_history_binding_current_route_v3 as route
from hia.tools.component_partition import PLANS, flatten, group_for

ROOT = Path(__file__).resolve().parents[2]
UNRELATED = ("hia.tests.test_unrelated_before.Example.test_preserved",
             "hia.tests.test_unrelated_after.Example.test_preserved")


class NamedCase(unittest.TestCase):
    def __init__(self, identifier):
        super().__init__()
        self.identifier = identifier

    def id(self):
        return self.identifier


def both():
    loader = unittest.defaultTestLoader
    return unittest.TestSuite([
        NamedCase(UNRELATED[0]),
        loader.loadTestsFromTestCase(historical.NodeHistoryNativeDeltaRow),
        loader.loadTestsFromTestCase(retained.NodeHistoryNativeDeltaRowCurrentV2),
        loader.loadTestsFromTestCase(current.NodeHistoryNativeDeltaRowCurrentV3),
        loader.loadTestsFromTestCase(old_admission.CurrentOrdinaryReferenceScopeTests),
        loader.loadTestsFromTestCase(admission.CurrentOrdinaryReferenceScopeTestsV3),
        loader.loadTestsFromTestCase(source.NodeHistoryDeltaRowCurrentScopeV3),
        NamedCase(route.previous.BINDING_OLD), NamedCase(route.previous.BINDING_CURRENT),
        NamedCase(UNRELATED[1]),
    ])


class NodeHistoryBindingCurrentRouteV3(unittest.TestCase):
    def test_actual_current_route_preserves_binding_and_unrelated_methods(self):
        cases = list(flatten(route.previous.route(both(), ROOT)))
        selected = list(flatten(route.route(unittest.TestSuite(cases), ROOT)))
        self.assertEqual(selected, [case for case in cases if case.id() not in route.RETAINED])
        self.assertEqual({case.id() for case in selected},
                         route.CURRENT | {route.previous.BINDING_CURRENT, *UNRELATED})
        self.assertEqual(len(selected), 13)

    def test_original_lock_branch_keeps_both_original_roles(self):
        # Selector-only probe; no historical native observation is claimed.
        with patch.object(route.previous.hashlib, "sha256") as old_digest, \
                patch.object(route, "sha256") as new_digest:
            old_digest.return_value.hexdigest.return_value = route.previous.OLD_LOCK
            new_digest.return_value.hexdigest.return_value = route.previous.OLD_LOCK
            cases = list(flatten(route.previous.route(both(), ROOT)))
            selected = list(flatten(route.route(unittest.TestSuite(cases), ROOT)))
        self.assertEqual(selected, [case for case in cases if case.id() not in route.CURRENT])
        self.assertEqual({case.id() for case in selected},
                         {route.HISTORICAL, route.previous.BINDING_OLD, *UNRELATED})

    def test_missing_duplicate_extra_and_out_of_order_rosters_refuse(self):
        cases = list(flatten(route.previous.route(both(), ROOT)))
        for missing in route.RETAINED | route.CURRENT:
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "roster differs"):
                route.route(unittest.TestSuite(case for case in cases if case.id() != missing), ROOT)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            route.route(unittest.TestSuite(cases + [cases[0]]), ROOT)
        extra = NamedCase(route.CURRENT_ROW.rsplit(".", 1)[0] + ".test_unreviewed_extra")
        with self.assertRaisesRegex(ValueError, "roster differs"):
            route.route(unittest.TestSuite(cases + [extra]), ROOT)
        with self.assertRaisesRegex(ValueError, "roster differs"):
            route.route(both(), ROOT)

    def test_missing_linked_and_unknown_lock_refuse(self):
        cases = list(flatten(route.previous.route(both(), ROOT)))
        with tempfile.TemporaryDirectory(prefix="trnm-row-current-route-") as directory:
            root = Path(directory)
            lock = root / "trillionnium/Cargo.lock"
            lock.parent.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing"):
                route.route(unittest.TestSuite(cases), root)
            lock.write_bytes(b"unreviewed lock\n")
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                route.route(unittest.TestSuite(cases), root)
            lock.unlink()
            lock.symlink_to(ROOT / "trillionnium/Cargo.lock")
            with self.assertRaisesRegex(ValueError, "linked"):
                route.route(unittest.TestSuite(cases), root)
            lock.unlink()
            saved = root / "exact-lock"
            saved.write_bytes((ROOT / "trillionnium/Cargo.lock").read_bytes())
            os.link(saved, lock)
            with self.assertRaisesRegex(ValueError, "linked"):
                route.route(unittest.TestSuite(cases), root)

    def test_all_current_receipts_keep_the_original_reader_partition(self):
        actual = {case.id() for case in flatten(unittest.defaultTestLoader.loadTestsFromTestCase(
            NodeHistoryBindingCurrentRouteV3))}
        self.assertEqual(actual, route.ROUTE_CONTROLS)
        for identifier in route.CURRENT | route.ROUTE_CONTROLS:
            self.assertEqual(route.historical_partition_identity(identifier), route.HISTORICAL)
            for plan in PLANS:
                with self.subTest(plan=plan, identifier=identifier):
                    self.assertEqual(group_for(identifier, plan), group_for(route.HISTORICAL, plan))
        self.assertIsNone(route.historical_partition_identity(route.HISTORICAL))
        self.assertIsNone(route.historical_partition_identity(route.previous.BINDING_CURRENT))

    def test_formal_runner_orders_both_finite_successors_after_original_route(self):
        tree = ast.parse((ROOT / "hia/tools/qualify.py").read_bytes())
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        names = ("route_oracle", "route_persistent_writer", "route_current_reader", "select_suite")
        ordered = []
        for name in names:
            found = [node for node in calls if isinstance(node.func, ast.Name) and node.func.id == name]
            self.assertEqual(len(found), 1, name)
            ordered.append(found[0])
        self.assertEqual([node.lineno for node in ordered], sorted(node.lineno for node in ordered))
        self.assertEqual([ast.unparse(arg) for arg in ordered[2].args], ["suite", "ROOT"])


if __name__ == "__main__":
    unittest.main()
