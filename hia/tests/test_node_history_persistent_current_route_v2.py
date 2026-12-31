"""Complete current/historical writer routing without relabeling observations."""
import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import test_node_history_persistent_current_scope_v2 as source
from hia.tests import test_node_history_persistent_state_merge_head as historical
from hia.tests import test_node_history_persistent_state_merge_head_current_v2 as current
from hia.tools import node_history_persistent_current_route_v2 as route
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
    return unittest.TestSuite([
        NamedCase("hia.tests.test_unrelated_before.Example.test_preserved"),
        loader.loadTestsFromTestCase(historical.NodeHistoryPersistentStateMergeHead),
        loader.loadTestsFromTestCase(current.NodeHistoryPersistentStateMergeHeadCurrentV2),
        loader.loadTestsFromTestCase(source.NodeHistoryPersistentCurrentScopeV2),
        NamedCase("hia.tests.test_unrelated_after.Example.test_preserved"),
    ])


class NodeHistoryPersistentCurrentRouteV2(unittest.TestCase):
    def test_actual_current_lock_preserves_unrelated_cases_and_real_ids(self):
        cases = list(flatten(both()))
        selected = list(flatten(route.route(unittest.TestSuite(cases), ROOT)))
        self.assertEqual(selected, [case for case in cases if case.id() != route.HISTORICAL])
        self.assertEqual(len(selected), 13)
        self.assertEqual({case.id() for case in selected[1:-1]},
                         {route.CURRENT} | route.SOURCE_CONTROLS)

    def test_historical_branch_keeps_only_the_original_writer(self):
        # A branch-only selector probe. Actual current bytes are checked by
        # the preceding test; this does not claim a historical native run.
        cases = list(flatten(both()))
        with patch.object(route, "sha256") as digest:
            digest.return_value.hexdigest.return_value = route.OLD_LOCK
            selected = list(flatten(route.route(unittest.TestSuite(cases), ROOT)))
        self.assertEqual([case.id() for case in selected],
                         [cases[0].id(), route.HISTORICAL, cases[-1].id()])
        self.assertEqual(selected, [case for case in cases
                                    if case.id() not in {route.CURRENT} | route.SOURCE_CONTROLS])

    def test_missing_duplicate_and_extra_method_rosters_refuse(self):
        cases = list(flatten(both()))
        for missing in {route.HISTORICAL, route.CURRENT} | route.SOURCE_CONTROLS:
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "roster differs"):
                route.route(unittest.TestSuite(case for case in cases if case.id() != missing), ROOT)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            route.route(unittest.TestSuite(cases + [cases[0]]), ROOT)
        extra = NamedCase(route.CURRENT.rsplit(".", 1)[0] + ".test_unreviewed_extra")
        with self.assertRaisesRegex(ValueError, "roster differs"):
            route.route(unittest.TestSuite(cases + [extra]), ROOT)

    def test_missing_linked_and_unknown_lock_refuse(self):
        with tempfile.TemporaryDirectory(prefix="trnm-wal-route-controls-") as directory:
            root = Path(directory)
            lock = root / "trillionnium/Cargo.lock"
            lock.parent.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing"):
                route.route(both(), root)
            lock.write_bytes(b"unreviewed lock\n")
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                route.route(both(), root)
            lock.unlink()
            lock.symlink_to(ROOT / "trillionnium/Cargo.lock")
            with self.assertRaisesRegex(ValueError, "Missing"):
                route.route(both(), root)

    def test_current_receipts_keep_the_original_shard_for_every_plan(self):
        loader = unittest.defaultTestLoader
        actual_controls = {case.id() for case in flatten(
            loader.loadTestsFromTestCase(NodeHistoryPersistentCurrentRouteV2))}
        self.assertEqual(actual_controls, route.ROUTE_CONTROLS)
        for plan in PLANS:
            for identifier in {route.CURRENT} | route.SOURCE_CONTROLS | route.ROUTE_CONTROLS:
                with self.subTest(plan=plan, identifier=identifier):
                    self.assertEqual(group_for(identifier, plan), group_for(route.HISTORICAL, plan))
        self.assertIsNone(route.historical_partition_identity(route.HISTORICAL))
        self.assertIsNone(route.historical_partition_identity("hia.tests.test_unrelated.Example.test_one"))

    def test_formal_runner_routes_after_the_original_complete_suite(self):
        tree = ast.parse((ROOT / "hia/tools/qualify.py").read_bytes())
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        old = [node for node in calls if isinstance(node.func, ast.Name) and node.func.id == "route_oracle"]
        new = [node for node in calls if isinstance(node.func, ast.Name) and node.func.id == "route_persistent_writer"]
        partition = [node for node in calls if isinstance(node.func, ast.Name) and node.func.id == "select_suite"]
        self.assertEqual((len(old), len(new), len(partition)), (1, 1, 1))
        self.assertLess(old[0].lineno, new[0].lineno)
        self.assertLess(new[0].lineno, partition[0].lineno)
        self.assertEqual([ast.unparse(arg) for arg in new[0].args], ["suite", "ROOT"])


if __name__ == "__main__":
    unittest.main()
