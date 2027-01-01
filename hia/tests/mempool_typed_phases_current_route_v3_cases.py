"""Physical finite epochs and exact shared typed M05 execution denominators."""
import ast
import inspect
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hia.tests import mempool_typed_phases_current_scope_v3 as scope
from hia.tests import mempool_typed_phases_current_scope_v3_cases as integrity
from hia.tests.native_support import NativeModule
from hia.tools import component_partition as partition
from hia.tools import mempool_typed_phases_current_route_v3 as routing
from hia.tools import qualify, qualify_components_ci as collector


def owned_suite():
    loader = unittest.TestLoader()
    modules = [prefix.rsplit(".", 2)[0] for prefix in (
        routing.HISTORICAL_PREFIX, routing.CURRENT_PREFIX, routing.MATRIX_PREFIX,
        routing.INTEGRITY_PREFIX, routing.ROUTE_PREFIX)]
    return unittest.TestSuite(loader.loadTestsFromName(name) for name in modules)


def ids(suite):
    return [case.id() for case in partition.flatten(suite)]


def selector_fixture(root):
    for name in scope.CHANGED:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(scope.read(scope.ROOT / name))
        target.chmod(0o644)


class CurrentTypedPhasesRouteTestsV3(unittest.TestCase):
    def test_actual_current_roster_preserves_every_unrelated_case(self):
        unrelated = unittest.TestLoader().loadTestsFromName("hia.tests.test_mempool_typed_metadata_v1")
        extra = ids(unrelated)
        self.assertTrue(extra)
        suite = unittest.TestSuite((unrelated, owned_suite()))
        before = ids(suite)
        self.assertEqual(set(before) & routing.EXPECTED, routing.EXPECTED)
        chosen = routing.route(suite, scope.ROOT)
        self.assertEqual(ids(chosen), [name for name in before if name not in routing.HISTORICAL])
        self.assertEqual(ids(chosen)[:len(extra)], extra)
        self.assertEqual(chosen.countTestCases(), len(before) - 3)

    def test_current_successor_preserves_all_original_methods_and_assertions(self):
        self.assertEqual(scope.verify()["status"], "PASS_COMPLETE_THREE_METHOD_SUCCESSOR_V3")
        methods, assertions = [], []
        for name in (scope.HISTORICAL, scope.CURRENT):
            tree = ast.parse(scope.read(scope.ROOT / name))
            methods.append(sorted(node.name for node in ast.walk(tree)
                                  if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")))
            assertions.append(sorted(node.attr for node in ast.walk(tree)
                                     if isinstance(node, ast.Attribute) and node.attr.startswith("assert")))
        self.assertEqual(methods[0], sorted(routing.CONSUMER_METHODS))
        self.assertEqual(methods[1], methods[0])
        self.assertEqual(assertions[1], assertions[0])

    def test_full_current_sources_select_without_native_or_cargo_probe(self):
        with mock.patch.object(NativeModule, "__init__", side_effect=AssertionError("No native probe")), \
                mock.patch("subprocess.run", side_effect=AssertionError("No Cargo or host probe")):
            epoch, pins = routing.selector()
            self.assertEqual(epoch, "current")
            self.assertEqual(set(pins), scope.CHANGED)
            chosen = routing.route(owned_suite(), scope.ROOT)
            self.assertEqual(set(ids(chosen)), routing.EXPECTED - routing.HISTORICAL)

    def test_historical_selector_and_publication_restore_genuine_epoch(self):
        with tempfile.TemporaryDirectory(prefix="m05-genuine-historical-") as temp:
            root = Path(temp).resolve()
            integrity.fixture(root, full=True)
            for name in scope.CHANGED:
                path = root / name
                path.write_bytes(scope.historical_source(name, scope.read(path)))
            registry = root / "hia/components.json"
            registry.write_bytes(scope.historical_registry(scope.read(registry), root))
            observed = {name: scope.pin(root / name)["sha256"] for name in scope.CHANGED}
            self.assertEqual(observed, scope.HISTORICAL_SOURCE)
            self.assertEqual(routing.classify(observed), "historical")
            self.assertEqual(routing.selector(root)[0], "historical")
            scope.historical_publication(root)
            chosen = routing.route(owned_suite(), root)
            self.assertEqual(set(ids(chosen)), routing.HISTORICAL)
            self.assertEqual(chosen.countTestCases(), 3)
            path = root / scope.HISTORICAL_MANIFEST
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "Retained historical"):
                routing.route(owned_suite(), root)

    def test_missing_duplicate_extra_and_masquerading_cases_refuse(self):
        original = list(partition.flatten(owned_suite()))
        for prefix in (routing.HISTORICAL_PREFIX, routing.CURRENT_PREFIX, routing.MATRIX_PREFIX,
                       routing.INTEGRITY_PREFIX, routing.ROUTE_PREFIX):
            omitted = next(case for case in original if case.id().startswith(prefix))
            with self.subTest(prefix=prefix), self.assertRaisesRegex(ValueError, "Complete historical/current"):
                routing.route(unittest.TestSuite(case for case in original if case is not omitted), scope.ROOT)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            routing.route(unittest.TestSuite(original + [original[0]]), scope.ROOT)
        extra = unittest.TestCase()
        extra.id = lambda: routing.CURRENT_PREFIX + "test_undeclared"
        with self.assertRaisesRegex(ValueError, "Complete historical/current"):
            routing.route(unittest.TestSuite(original + [extra]), scope.ROOT)
        fabricated = unittest.FunctionTestCase(lambda: None)
        fabricated.id = original[0].id
        with self.assertRaisesRegex(ValueError, "identity differs from actual"):
            routing.route(unittest.TestSuite([fabricated, *original[1:]]), scope.ROOT)

    def test_unknown_mixed_and_incomplete_source_epochs_refuse(self):
        current = dict(scope.CURRENT_SOURCE)
        self.assertEqual(routing.classify(current), "current")
        different = [name for name in current if current[name] != scope.HISTORICAL_SOURCE[name]]
        self.assertEqual(len(different), 3)
        name = different[0]
        changes = (
            {**current, name: "0" * 64},
            {**current, name: scope.HISTORICAL_SOURCE[name]},
            {key: value for key, value in current.items() if key != name},
            {**current, "undeclared.rs": "0" * 64},
            {**current, name: True},
            {**current, name: current[name].upper()},
        )
        for changed in changes:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                routing.classify(changed)

    def test_linked_hardlinked_and_mode_changed_sources_refuse(self):
        name = sorted(scope.CHANGED)[0]
        for kind in ("symlink", "hardlink", "parent-alias", "mode", "missing"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory(prefix="m05-selector-physical-") as temp:
                root = Path(temp).resolve()
                selector_fixture(root)
                routing.selector(root)
                target = root / name
                if kind == "symlink":
                    saved = target.with_name("saved-original")
                    target.rename(saved)
                    target.symlink_to(saved)
                elif kind == "hardlink":
                    os.link(target, target.with_name("duplicate-original"))
                elif kind == "parent-alias":
                    parent = target.parent
                    saved = parent.with_name("saved-parent")
                    parent.rename(saved)
                    parent.symlink_to(saved, target_is_directory=True)
                elif kind == "mode":
                    target.chmod(0o600)
                else:
                    target.unlink()
                with self.assertRaises((ValueError, FileNotFoundError)):
                    routing.selector(root)

    def test_source_interval_change_refuses(self):
        with tempfile.TemporaryDirectory(prefix="m05-route-interval-") as temp:
            root = Path(temp).resolve()
            selector_fixture(root)
            name = sorted(scope.CHANGED)[0]
            classify = routing.classify

            def mutate(observed):
                result = classify(observed)
                path = root / name
                path.write_bytes(path.read_bytes() + b"\n")
                return result

            with mock.patch.object(routing, "classify", side_effect=mutate):
                with self.assertRaisesRegex(ValueError, "physical interval changed"):
                    routing.selector(root)

    def test_guarded_suite_lifecycle_survives_routing(self):
        class Guarded(unittest.TestSuite):
            def run(self, result, debug=False):
                return super().run(result, debug)
        cases = list(partition.flatten(owned_suite()))
        guarded = Guarded(case for case in cases if case.id() in routing.CURRENT)
        suite = unittest.TestSuite([guarded, *(case for case in cases if case.id() not in routing.CURRENT)])
        chosen = routing.route(suite, scope.ROOT)
        self.assertIn(guarded, list(chosen))
        self.assertEqual(ids(chosen)[:3], ids(guarded))
        mixed = Guarded(case for case in cases if case.id() in routing.CURRENT | routing.HISTORICAL)
        suite = unittest.TestSuite([mixed, *(case for case in cases
                                           if case.id() not in routing.CURRENT | routing.HISTORICAL)])
        with self.assertRaisesRegex(ValueError, "Cannot split"):
            routing.route(suite, scope.ROOT)

    def test_current_cases_preserve_mempool_partition_for_every_plan(self):
        original = min(routing.HISTORICAL)
        for plan in partition.PLANS:
            expected = partition.group_for(original, plan)
            for name in routing.EXPECTED:
                with self.subTest(plan=plan, identity=name):
                    self.assertEqual(partition.group_for(name, plan), expected)

    def test_collector_and_runner_use_same_current_pipeline(self):
        suite = owned_suite()
        selected = routing.route(owned_suite(), scope.ROOT)
        with mock.patch.object(qualify, "route_current_suite", return_value=selected) as shared:
            self.assertEqual(collector.collect_identifiers(suite, scope.ROOT), ids(selected))
            shared.assert_called_once_with(suite, scope.ROOT)
        self.assertIn("route_current_suite(suite, ROOT)", inspect.getsource(qualify.main))
        self.assertIn("discover_identifiers(ROOT)", inspect.getsource(collector.main))
        self.assertIn("qualify.route_current_suite(suite, root)", inspect.getsource(collector.collect_identifiers))

    def test_collector_refuses_duplicate_or_fabricated_real_ids(self):
        cases = list(partition.flatten(owned_suite()))
        with self.assertRaisesRegex(ValueError, "denominator"):
            collector.actual_identifiers(unittest.TestSuite([cases[0], cases[0]]))
        fabricated = unittest.FunctionTestCase(lambda: None)
        fabricated.id = cases[0].id
        with self.assertRaisesRegex(ValueError, "actual TestCase"):
            collector.actual_identifiers(unittest.TestSuite([fabricated]))
        with mock.patch.object(qualify, "route_current_suite", return_value=unittest.TestSuite([cases[0], cases[0]])):
            with self.assertRaisesRegex(ValueError, "denominator"):
                collector.collect_identifiers(owned_suite(), scope.ROOT)

    def test_actual_full_discovery_matches_collector_denominator(self):
        suite = unittest.TestLoader().discover(str(scope.ROOT / "hia/tests"), pattern="test_*.py",
                                               top_level_dir=str(scope.ROOT))
        chosen = qualify.route_current_suite(suite, scope.ROOT)
        executed = collector.actual_identifiers(chosen)
        observed = collector.discover_identifiers(scope.ROOT)
        self.assertEqual(observed, executed)
        self.assertEqual(chosen.countTestCases(), len(observed))
        self.assertTrue((routing.EXPECTED - routing.HISTORICAL) <= set(observed))
        self.assertFalse(routing.HISTORICAL & set(observed))
        for plan in partition.PLANS:
            report = partition.descriptor(observed, "all", plan)
            self.assertEqual(report["discovered_tests"], sorted(executed))
            self.assertEqual(report["selected_tests"], sorted(executed))


if __name__ == "__main__":
    unittest.main()
