"""Narrow regressions for versioned Node test fixtures; no Node/native execution."""
from __future__ import annotations
import ast
import importlib
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from hia.tests import node_init_test_fixtures as fixtures

ROOT = Path(__file__).resolve().parents[2]


class NodeVersionedFixtureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="node-fixture-regression-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.current = fixtures.registration_fixture(ROOT, 14)[1]["current_version"]

    def test_all_capsules_keep_exact_original_rosters(self):
        expected = {"io-publication": 16, "io-qualification": 19,
                    "cleanup-publication": 12, "cleanup-qualification": 23}
        for key, row in fixtures.PINS["suites"].items():
            if row["version"] > self.current:
                self.assertFalse((ROOT / row["entry"]).exists())
                continue
            raw = (ROOT / row["capsule"]).read_bytes()
            self.assertEqual(fixtures.identity(raw), row["capsule_identity"])
            tree = ast.parse(raw.decode())
            found = {
                node.name: sorted(method.name for method in node.body
                                  if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"))
                for node in tree.body if isinstance(node, ast.ClassDef)
                and any(isinstance(method, ast.FunctionDef) and method.name.startswith("test_")
                        for method in node.body)}
            self.assertEqual(found, row["methods"])
            self.assertEqual(sum(map(len, found.values())), expected[key])
            entry = ast.parse((ROOT / row["entry"]).read_bytes())
            additions = {node.name: sorted(method.name for method in node.body
                                           if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"))
                         for node in entry.body if isinstance(node, ast.ClassDef)}
            self.assertEqual(additions, row.get("additional_methods", {}))

    def test_private_helpers_ignore_global_aliases_and_keep_versions_distinct(self):
        poison = {name: types.ModuleType("poison_" + name) for name in fixtures.LOCAL_MODULES}
        before_path = list(sys.path)
        loaded = {}
        with patch.dict(sys.modules, poison):
            for version in range(14, self.current + 1):
                loaded[version] = fixtures.private_modules(ROOT, version)
                for name, module in loaded[version].items():
                    self.assertTrue(module.__name__.startswith("_trnm_node_fixture_v" + str(version)))
                    self.assertIs(sys.modules[name], poison[name])
                    self.assertNotEqual(module.__name__, name)
            if self.current == 15:
                for name in set(loaded[14]) & set(loaded[15]):
                    self.assertIsNot(loaded[14][name], loaded[15][name])
        self.assertEqual(sys.path, before_path)

    def test_failed_private_import_restores_search_path_and_partial_modules(self):
        clone = self.base / "source"
        for row in fixtures.PINS["platforms"]["14"].values():
            path = clone / row["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / row["path"]).read_bytes())
        before_path = list(sys.path)
        before = set(sys.modules)
        original = fixtures._execute_source

        def fail_common(raw, path, namespace):
            if Path(path).name == "qualification_common.py":
                sys.path.insert(0, "must-be-restored")
                raise RuntimeError("private import restoration witness")
            return original(raw, path, namespace)

        with patch.object(fixtures, "_execute_source", side_effect=fail_common):
            with self.assertRaisesRegex(RuntimeError, "^private import restoration witness$"):
                fixtures.private_modules(clone, 14)
        self.assertEqual(sys.path, before_path)
        additions = set(sys.modules) - before
        self.assertFalse(any(name.startswith("_trnm_node_fixture_v") for name in additions))
        self.assertEqual(fixtures._GROUPS[(str(clone.resolve()), 14)].cache, {})

    def test_changed_capsule_is_refused_before_helpers_load(self):
        row = fixtures.PINS["suites"]["io-publication"]
        clone = self.base / "source"
        for name in (row["entry"], row["capsule"]):
            target = clone / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        (clone / row["capsule"]).write_bytes((clone / row["capsule"]).read_bytes() + b" ")
        namespace = {"__file__": str(clone / row["entry"]), "__name__": "fixture_active_probe"}
        with patch.object(fixtures, "_publisher", side_effect=AssertionError("must not load")) as load:
            with self.assertRaisesRegex(ValueError, "^Node fixture source identity differs: "):
                fixtures.install_test_module(namespace, "io-publication")
        load.assert_not_called()

    def test_registration_scope_is_exact_and_never_promotes_node14_to_node15(self):
        prior, scope = fixtures.registration_fixture(ROOT, 14)
        self.assertEqual({name: fixtures.identity(prior[name])
                          for name in fixtures.PINS["registration"]["14"]},
                         fixtures.PINS["registration"]["14"])
        self.assertEqual(scope["scope"], "current-node14" if self.current == 14
                         else "verified-node14-parent-from-node15")
        if self.current == 14:
            with self.assertRaisesRegex(ValueError, "^Node15 fixture requires an actual Node15 publication$"):
                fixtures.registration_fixture(ROOT, 15)
        else:
            active, current = fixtures.registration_fixture(ROOT, 15)
            self.assertEqual(current["scope"], "current-node15")
            for name in fixtures.PINS["registration"]["15"]:
                self.assertEqual(active[name], (ROOT / name).read_bytes())

    def test_changed_current_graph_is_not_accepted_as_a_historical_fixture(self):
        clone = self.base / "source"
        for name in ("hia/components.json", "config/hia-migration-additions-v2.json",
                     *fixtures.PINS["immutable"]):
            target = clone / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        target = clone / "hia/components.json"
        target.write_bytes(target.read_bytes() + b" ")
        with patch.object(fixtures.subprocess, "run", side_effect=AssertionError("no process")) as process:
            with self.assertRaisesRegex(ValueError, "^Node fixture current registration is not an admitted version$"):
                fixtures.registration_fixture(clone, 14)
        process.assert_not_called()

    def test_normal_unittest_cases_retain_ids_without_suite_wrappers(self):
        count, expected_count = 0, 0
        for key, row in fixtures.PINS["suites"].items():
            if row["version"] > self.current:
                continue
            module = importlib.import_module(row["entry"][:-3].replace("/", "."))
            suite = unittest.defaultTestLoader.loadTestsFromModule(module)
            cases = [case for child in suite for case in child]
            additions = row.get("additional_methods", {})
            self.assertFalse(set(row["methods"]) & set(additions))
            methods = {**row["methods"], **additions}
            expected = sorted(module.__name__ + "." + cls + "." + method
                              for cls, names in methods.items() for method in names)
            self.assertEqual(sorted(case.id() for case in cases), expected)
            for case in cases:
                self.assertIsInstance(case, unittest.TestCase)
                if type(case).__name__ in row["methods"]:
                    self.assertTrue(hasattr(type(case).setUpClass, "__wrapped__"))
                else:
                    self.assertIn(case._testMethodName, additions[type(case).__name__])
                    self.assertFalse(hasattr(type(case).setUpClass, "__wrapped__"))
            count += len(cases)
            expected_count += sum(map(len, methods.values()))
        self.assertEqual(count, expected_count)

    def test_explicit_bad_elf_never_falls_back_to_linking(self):
        malformed = self.base / "malformed.elf"
        malformed.write_bytes(b"not an ELF fixture")
        prefix = "TRNM_NODE_INIT_IO_TEST_" if self.current == 14 else "TRNM_NODE_INIT_CLEANUP_TEST_"
        with patch.dict(os.environ, {prefix + "ELF": str(malformed)}):
            with patch.object(fixtures, "_link", side_effect=AssertionError("fallback must not run")) as link:
                with self.assertRaises(ValueError) as observed:
                    fixtures.qualification_fixture(ROOT, self.current)
        self.assertIn("ELF", str(observed.exception))
        link.assert_not_called()

    def test_class_fixture_exception_restores_private_root_and_environment(self):
        row = fixtures.PINS["suites"]["io-publication"]
        namespace = {"__file__": str(ROOT / row["entry"]), "__name__": "fixture_exception_probe"}
        fixtures.install_test_module(namespace, "io-publication")
        module = namespace["__node_fixture_capsule__"]
        cls = namespace[next(iter(row["methods"]))]
        before_root, before_env, before_path = module.ROOT, dict(os.environ), list(sys.path)
        with patch.object(fixtures, "_invoke_setup",
                          side_effect=RuntimeError("class fixture restoration witness")):
            with self.assertRaisesRegex(RuntimeError, "^class fixture restoration witness$"):
                cls.setUpClass()
        self.assertEqual(module.ROOT, before_root)
        self.assertEqual(dict(os.environ), before_env)
        self.assertEqual(sys.path, before_path)
        qrow = fixtures.PINS["suites"]["io-qualification"]
        other = {"__file__": str(ROOT / qrow["entry"]), "__name__": "fixture_qualification_exception_probe"}
        fixtures.install_test_module(other, "io-qualification")
        qmodule = other["__node_fixture_capsule__"]
        qcls = other[next(iter(qrow["methods"]))]
        before_os = qmodule.os
        with patch.object(fixtures, "qualification_fixture",
                          return_value=({"FIXTURE_PRIVATE_ONLY": "x"}, {}, self.base)):
            with patch.object(fixtures, "_invoke_setup",
                              side_effect=RuntimeError("class fixture restoration witness")):
                with self.assertRaisesRegex(RuntimeError, "^class fixture restoration witness$"):
                    qcls.setUpClass()
        self.assertIs(qmodule.os, before_os)
        self.assertEqual(dict(os.environ), before_env)

    def test_unknown_version_and_duplicate_json_refuse_without_processes(self):
        with patch.object(fixtures.subprocess, "run", side_effect=AssertionError("no process")) as process:
            with self.assertRaisesRegex(ValueError, "^unsupported Node fixture version$"):
                fixtures.registration_fixture(ROOT, 99)
            with self.assertRaisesRegex(ValueError, "^duplicate Node fixture JSON key: schema$"):
                fixtures._json(b'{"schema":"a","schema":"b"}')

            checkout = self.base / "checkout"
            checkout.mkdir()
            outside = self.base / "outside"
            outside.mkdir()
            alias = self.base / "checkout-alias"
            alias.symlink_to(checkout, target_is_directory=True)
            for target in (outside / ".." / "checkout" / "evidence", alias / "evidence"):
                with self.subTest(evidence=str(target)):
                    with patch.dict(os.environ, {"TRNM_NODE_INIT_TEST_FIXTURE_OUTPUT": str(target)}):
                        with self.assertRaisesRegex(ValueError, "^Node fixture evidence must be outside the checkout$"):
                            fixtures._new_output(checkout.resolve(), 14)
                self.assertEqual(list(checkout.iterdir()), [])
            with patch.dict(os.environ, {"TRNM_NODE_INIT_TEST_FIXTURE_OUTPUT": "", "RUNNER_TEMP": str(alias)}):
                with self.assertRaisesRegex(ValueError, "^Node fixture evidence must be outside the checkout$"):
                    fixtures._new_output(checkout.resolve(), 14)
            self.assertEqual(list(checkout.iterdir()), [])
        process.assert_not_called()


if __name__ == "__main__":
    unittest.main()
