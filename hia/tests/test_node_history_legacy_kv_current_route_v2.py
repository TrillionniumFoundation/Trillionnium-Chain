"""Exact legacy KV current/historical routing without relabeling receipts."""
import ast
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import test_node_history_legacy_kv_current_scope_v2 as source
from hia.tests import test_node_history_legacy_kv_delta_projection as historical
from hia.tests import test_node_history_legacy_kv_delta_projection_current_v2 as current
from hia.tools import node_history_legacy_kv_current_route_v2 as route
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
        loader.loadTestsFromTestCase(historical.NodeHistoryLegacyKvDeltaProjection),
        loader.loadTestsFromTestCase(current.NodeHistoryLegacyKvDeltaProjectionCurrentV2),
        loader.loadTestsFromTestCase(source.NodeHistoryLegacyKvCurrentScopeV2),
        NamedCase("hia.tests.test_unrelated_after.Example.test_preserved"),
    ])


class NodeHistoryLegacyKvCurrentRouteV2(unittest.TestCase):
    def test_actual_current_lock_preserves_complete_current_and_unrelated_ids(self):
        cases = list(flatten(both()))
        selected = list(flatten(route.route(unittest.TestSuite(cases), ROOT)))
        self.assertEqual(selected, [case for case in cases if case.id() != route.HISTORICAL])
        self.assertEqual(len(selected), 10)
        self.assertEqual({case.id() for case in selected[1:-1]}, {route.CURRENT} | route.SOURCE_CONTROLS)

    def test_historical_lock_branch_preserves_complete_original(self):
        # Branch-only selector probe, with no historical native execution claim.
        cases = list(flatten(both()))
        with patch.object(route, "sha256") as digest:
            digest.return_value.hexdigest.return_value = route.OLD_LOCK
            selected = list(flatten(route.route(unittest.TestSuite(cases), ROOT)))
        self.assertEqual([case.id() for case in selected],
                         [cases[0].id(), route.HISTORICAL, cases[-1].id()])

    def test_missing_duplicate_and_extra_methods_refuse(self):
        cases = list(flatten(both()))
        for missing in {route.HISTORICAL, route.CURRENT} | route.SOURCE_CONTROLS:
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "roster differs"):
                route.route(unittest.TestSuite(case for case in cases if case.id() != missing), ROOT)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            route.route(unittest.TestSuite(cases + [cases[0]]), ROOT)
        extra = NamedCase(route.CURRENT.rsplit(".", 1)[0] + ".test_unreviewed_extra")
        with self.assertRaisesRegex(ValueError, "roster differs"):
            route.route(unittest.TestSuite(cases + [extra]), ROOT)

    def test_unknown_missing_and_linked_lock_refuse(self):
        with tempfile.TemporaryDirectory(prefix="trnm-kv-current-route-") as directory:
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

    def test_current_receipts_keep_original_partitions(self):
        actual = {case.id() for case in flatten(unittest.defaultTestLoader.loadTestsFromTestCase(
            NodeHistoryLegacyKvCurrentRouteV2))}
        self.assertEqual(actual, route.ROUTE_CONTROLS)
        for identifier in {route.CURRENT} | route.SOURCE_CONTROLS | route.ROUTE_CONTROLS:
            self.assertEqual(route.historical_partition_identity(identifier), route.HISTORICAL)
            for plan in PLANS:
                with self.subTest(identifier=identifier, plan=plan):
                    self.assertEqual(group_for(identifier, plan), group_for(route.HISTORICAL, plan))
        self.assertIsNone(route.historical_partition_identity(route.HISTORICAL))

    def test_formal_runner_routes_after_prior_current_reader(self):
        tree = ast.parse((ROOT / "hia/tools/qualify.py").read_bytes())
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        ordered = []
        for name in ("route_current_reader", "route_legacy_kv", "select_suite"):
            found = [node for node in calls if isinstance(node.func, ast.Name) and node.func.id == name]
            self.assertEqual(len(found), 1, name)
            ordered.append(found[0])
        self.assertEqual([node.lineno for node in ordered], sorted(node.lineno for node in ordered))
        self.assertEqual([ast.unparse(arg) for arg in ordered[1].args], ["suite", "ROOT"])


if __name__ == "__main__":
    unittest.main()
