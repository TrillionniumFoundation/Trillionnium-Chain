"""Complete current Subreaper discovery, epoch, and collector controls."""
import ast
import hashlib
import inspect
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hia.platform.worker_subreaper_consumer_v1 import libc_profile
from hia.platform.worker_subreaper_current_v2 import source_contract as source
from hia.tests import worker_subreaper_consumer_current_scope_v2 as scope
from hia.tools import component_partition as partition
from hia.tools import qualify, qualify_components_ci as collector
from hia.tools import worker_subreaper_current_route_v2 as routing


def owned_suite():
    loader = unittest.TestLoader()
    modules = [prefix.rsplit(".", 2)[0] for prefix in (
        routing.HISTORICAL_PREFIX, routing.CURRENT_PREFIX,
        routing.INTEGRITY_PREFIX, routing.ROUTE_PREFIX)]
    return unittest.TestSuite(loader.loadTestsFromName(name) for name in modules)


def ids(suite):
    return [case.id() for case in partition.flatten(suite)]


def source_fixture(root):
    for name in (*sorted(source.CHANGED), source.CONTRACT):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((source.ROOT / name).read_bytes())
        target.chmod(0o644)


class CurrentSubreaperRouteTests(unittest.TestCase):
    def test_actual_current_roster_preserves_every_unrelated_case(self):
        unrelated = unittest.TestLoader().loadTestsFromName("hia.tests.test_worker_proc_identity")
        extra = ids(unrelated)
        self.assertTrue(extra)
        suite = unittest.TestSuite((unrelated, owned_suite()))
        before = ids(suite)
        self.assertEqual(set(before) & routing.EXPECTED, routing.EXPECTED)
        chosen = routing.route(suite, source.ROOT)
        self.assertEqual(ids(chosen), [name for name in before if name not in routing.HISTORICAL])
        self.assertEqual(ids(chosen)[:len(extra)], extra)
        self.assertEqual(chosen.countTestCases(), len(before) - 8)

    def test_current_successor_has_all_eight_original_controls(self):
        proof = scope.verify(source.ROOT)
        self.assertEqual(proof["status"], "PASS_COMPLETE_EIGHT_CONTROL_SUCCESSOR")
        original = (source.ROOT / scope.HISTORICAL).read_bytes()
        current = (source.ROOT / scope.CURRENT).read_bytes()
        self.assertEqual(current, scope.successor(original))
        self.assertEqual(proof["finite_edits"], 8)
        methods = []
        assertions = []
        for raw in (original, current):
            tree = ast.parse(raw)
            methods.append(sorted(node.name for node in ast.walk(tree)
                                  if isinstance(node, ast.FunctionDef)
                                  and node.name.startswith("test_")))
            assertions.append(sorted(node.attr for node in ast.walk(tree)
                                     if isinstance(node, ast.Attribute)
                                     and node.attr.startswith("assert")))
        self.assertEqual(methods[0], sorted(routing.CONSUMER_METHODS))
        self.assertEqual(methods[1], methods[0])
        self.assertEqual(assertions[0], assertions[1])
        self.assertNotIn(b"skipTest", current)
        self.assertNotIn(b"@unittest.skip", current)

    def test_current_successor_mutations_and_omissions_refuse(self):
        original = (source.ROOT / scope.HISTORICAL).read_bytes()
        current = scope.successor(original)
        with self.assertRaisesRegex(ValueError, "complete historical"):
            scope.successor(original + b"\n")
        mutations = (
            current + b"\n",
            current.replace(b'actual=libc_profile.current()', b'actual={}'),
            current.replace(b'with self.assertRaises(ValueError):', b'if False:', 1),
            current.replace(b'def test_current_libc_and_loader_physical_identity_required',
                            b'def omitted_current_libc_and_loader_physical_identity_required'),
            current.replace(b'actual=libc_profile.current()',
                            b'self.skipTest("environment")\n        actual=libc_profile.current()'),
        )
        with tempfile.TemporaryDirectory(prefix="subreaper-complete-successor-") as directory:
            root = Path(directory).resolve()
            for name, raw in ((scope.HISTORICAL, original), (scope.CURRENT, current)):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
                target.chmod(0o644)
            scope.verify(root)
            for changed in mutations:
                with self.subTest(sha256=hashlib.sha256(changed).hexdigest()):
                    self.assertNotEqual(changed, current)
                    (root / scope.CURRENT).write_bytes(changed)
                    with self.assertRaisesRegex(ValueError, "complete eight-control successor"):
                        scope.verify(root)

    def test_full_current_sources_select_without_libc_probe(self):
        with mock.patch.object(libc_profile, "current",
                               side_effect=AssertionError("routing must not select by host libc")):
            epoch, pins = routing.selector(source.ROOT)
            self.assertEqual(epoch, "current")
            self.assertEqual(set(pins), source.CHANGED)
            chosen = routing.route(owned_suite(), source.ROOT)
            self.assertEqual(set(ids(chosen)), routing.CURRENT | routing.INTEGRITY | routing.CONTROLS)

    def test_historical_selector_reconstructs_genuine_original_epoch(self):
        observed = {}
        for name, rule in source.historical.TRANSITION.items():
            prior, _, mode = source.committed_blob(source.ROOT, source.historical.BASE, name)
            self.assertEqual(mode, 0o644)
            self.assertEqual(hashlib.sha256(prior).hexdigest(), rule["prior_sha256"])
            current = prior
            for before, after in rule["patches"]:
                self.assertEqual(current.count(before.encode()), 1)
                current = current.replace(before.encode(), after.encode())
            observed[name] = hashlib.sha256(current).hexdigest()
        self.assertEqual(observed, routing.HISTORICAL_SOURCE)
        self.assertEqual(routing.classify(observed, routing.current_sources()), "historical")
        self.assertNotEqual(observed, routing.current_sources())

    def test_missing_duplicate_extra_and_masquerading_cases_refuse(self):
        original = list(partition.flatten(owned_suite()))
        for prefix in (routing.HISTORICAL_PREFIX, routing.CURRENT_PREFIX,
                       routing.INTEGRITY_PREFIX, routing.ROUTE_PREFIX):
            omitted = next(case for case in original if case.id().startswith(prefix))
            with self.subTest(prefix=prefix), self.assertRaisesRegex(ValueError, "complete historical/current"):
                routing.route(unittest.TestSuite(case for case in original if case is not omitted), source.ROOT)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            routing.route(unittest.TestSuite(original + [original[0]]), source.ROOT)
        extra = unittest.TestCase()
        extra.id = lambda: routing.CURRENT_PREFIX + "test_undeclared"
        with self.assertRaisesRegex(ValueError, "complete historical/current"):
            routing.route(unittest.TestSuite(original + [extra]), source.ROOT)
        fabricated = unittest.FunctionTestCase(lambda: None)
        fabricated.id = original[0].id
        with self.assertRaisesRegex(ValueError, "identity differs from actual"):
            routing.route(unittest.TestSuite([fabricated, *original[1:]]), source.ROOT)

    def test_unknown_mixed_and_incomplete_source_epochs_refuse(self):
        current = routing.current_sources()
        self.assertEqual(routing.classify(current, current), "current")
        different = [name for name in current if current[name] != routing.HISTORICAL_SOURCE[name]]
        self.assertGreaterEqual(len(different), 2)
        name = different[0]
        mutations = (
            {**current, name: "0" * 64},
            {**current, name: routing.HISTORICAL_SOURCE[name]},
            {key: value for key, value in current.items() if key != name},
            {**current, "undeclared.rs": "0" * 64},
            {**current, name: True},
            {**current, name: current[name].upper()},
        )
        for changed in mutations:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                routing.classify(changed, current)

    def test_linked_hardlinked_and_mode_changed_sources_refuse(self):
        name = sorted(source.CHANGED)[0]
        for kind in ("symlink", "hardlink", "parent-alias", "mode", "missing"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory(
                    prefix="subreaper-source-alias-") as directory:
                root = Path(directory).resolve()
                source_fixture(root)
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

    def test_guarded_suite_lifecycle_survives_routing(self):
        class Guarded(unittest.TestSuite):
            def run(self, result, debug=False):
                return super().run(result, debug)
        cases = list(partition.flatten(owned_suite()))
        guarded = Guarded(case for case in cases if case.id() in routing.CURRENT)
        suite = unittest.TestSuite([guarded, *(case for case in cases
                                             if case.id() not in routing.CURRENT)])
        chosen = routing.route(suite, source.ROOT)
        self.assertIn(guarded, list(chosen))
        self.assertEqual(ids(chosen)[:8], ids(guarded))
        mixed = Guarded(case for case in cases if case.id() in routing.CURRENT | routing.HISTORICAL)
        suite = unittest.TestSuite([mixed, *(case for case in cases
                                           if case.id() not in routing.CURRENT | routing.HISTORICAL)])
        with self.assertRaisesRegex(ValueError, "Cannot split"):
            routing.route(suite, source.ROOT)

    def test_current_cases_preserve_worker_partition_for_every_plan(self):
        original = min(routing.HISTORICAL)
        for plan in partition.PLANS:
            expected = partition.group_for(original, plan)
            for name in routing.EXPECTED:
                with self.subTest(plan=plan, identity=name):
                    self.assertEqual(partition.group_for(name, plan), expected)

    def test_collector_and_runner_use_same_current_pipeline(self):
        suite = owned_suite()
        selected = routing.route(owned_suite(), source.ROOT)
        with mock.patch.object(qualify, "route_current_suite", return_value=selected) as shared:
            self.assertEqual(collector.collect_identifiers(suite, source.ROOT), ids(selected))
            shared.assert_called_once_with(suite, source.ROOT)
        capsules = unittest.TestLoader().loadTestsFromName(
            "hia.tests.test_worker_audit_index_original")
        original_ids = ids(capsules)
        self.assertEqual(len(original_ids), 9)
        self.assertTrue(all(type(case).id is not unittest.TestCase.id
                            for case in partition.flatten(capsules)))
        self.assertEqual(collector.actual_identifiers(capsules), original_ids)
        self.assertIn("route_current_suite(suite, ROOT)", inspect.getsource(qualify.main))
        self.assertIn("discover_identifiers(ROOT)", inspect.getsource(collector.main))
        self.assertIn("qualify.route_current_suite(suite, root)",
                      inspect.getsource(collector.collect_identifiers))

    def test_collector_refuses_duplicate_or_fabricated_real_ids(self):
        cases = list(partition.flatten(owned_suite()))
        with self.assertRaisesRegex(ValueError, "denominator"):
            collector.actual_identifiers(unittest.TestSuite([cases[0], cases[0]]))
        fabricated = unittest.FunctionTestCase(lambda: None)
        fabricated.id = cases[0].id
        with self.assertRaisesRegex(ValueError, "actual TestCase"):
            collector.actual_identifiers(unittest.TestSuite([fabricated]))
        with mock.patch.object(qualify, "route_current_suite",
                               return_value=unittest.TestSuite([cases[0], cases[0]])):
            with self.assertRaisesRegex(ValueError, "denominator"):
                collector.collect_identifiers(owned_suite(), source.ROOT)

    def test_actual_full_discovery_matches_collector_denominator(self):
        loader = unittest.TestLoader()
        suite = loader.discover(str(source.ROOT / "hia/tests"), pattern="test_*.py",
                                top_level_dir=str(source.ROOT))
        chosen = qualify.route_current_suite(suite, source.ROOT)
        executed = collector.actual_identifiers(chosen)
        observed = collector.discover_identifiers(source.ROOT)
        self.assertEqual(observed, executed)
        self.assertEqual(chosen.countTestCases(), len(observed))
        self.assertTrue((routing.CURRENT | routing.INTEGRITY | routing.CONTROLS) <= set(observed))
        self.assertFalse(routing.HISTORICAL & set(observed))
        for plan in partition.PLANS:
            report = partition.descriptor(observed, "all", plan)
            self.assertEqual(report["discovered_tests"], sorted(executed))
            self.assertEqual(report["selected_tests"], sorted(executed))


if __name__ == "__main__":
    unittest.main()
