"""Control the explicit Node17/18 fixture successor without executing products."""
from __future__ import annotations
import ast
import builtins
import hashlib
import json
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from hia.tests import node_init_qualification_fixtures_v2 as fixtures

ROOT = Path(__file__).resolve().parents[2]
PARENT = "hia/tests/node_init_path_fixtures_original_v18.py"
FUNCTIONS = (
    "assert_artifact_role_environments", "_artifact_output_fixture",
    "assert_artifact_overwrite_isolation", "assert_artifact_role_escape",
)


def source_functions(source):
    tree = ast.parse(source)
    return {node.name: ast.get_source_segment(source, node)
            for node in tree.body if isinstance(node, ast.FunctionDef)}


class NodeFixtureSuccessorTests(unittest.TestCase):
    def copy_inputs(self, target):
        names = set(fixtures.RETAINED)
        for row in fixtures.VERSIONS.values():
            names.update(row["prefix"] + name + ".py" for name in row["order"])
        for name in names:
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, destination)
        return sorted(names)

    def test_exact_parent_fixture_bodies_and_retained_sources(self):
        parent = (ROOT / PARENT).read_text()
        current = Path(fixtures.__file__).read_text()
        old_defs, new_defs = source_functions(parent), source_functions(current)
        for name in FUNCTIONS:
            expected = old_defs[name].replace(
                "case.assertEqual(version, 18)", "case.assertIn(version, (17, 18))")
            self.assertEqual(new_defs[name], expected, name)
        for name, expected in fixtures.RETAINED.items():
            self.assertEqual(fixtures.identity((ROOT / name).read_bytes()), expected)
        self.assertEqual(set(fixtures.VERSIONS), {17, 18})

    def test_retained_old_loaders_still_expose_original_import_failures(self):
        for relative, version, message in (
            ("hia/tests/node_init_test_fixtures_original_v15.py", 17, "fixture version"),
            (PARENT, 18, "private pathname source identity differs"),
        ):
            spec = importlib.util.spec_from_file_location("_retained_fixture_failure", ROOT / relative)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            with self.assertRaisesRegex(ValueError, message):
                module.private_modules(ROOT, version)

    def test_both_real_groups_restore_existing_and_absent_module_aliases(self):
        for version in (17, 18):
            names = fixtures.VERSIONS[version]["order"]
            sentinel = types.ModuleType("_existing_private_fixture_sentinel")
            with patch.dict(sys.modules, {names[0]: sentinel}):
                before = {name: (name in sys.modules, sys.modules.get(name)) for name in names}
                with patch("subprocess.Popen", side_effect=AssertionError("pure fixture import launched a process")) as launch:
                    modules = fixtures.private_modules(ROOT, version)
                launch.assert_not_called()
                self.assertEqual(set(modules), set(names))
                self.assertEqual(modules["qualification_common"].PLATFORM,
                                 fixtures.VERSIONS[version]["prefix"].rstrip("/"))
                self.assertEqual(before, {name: (name in sys.modules, sys.modules.get(name)) for name in names})

    def test_exception_after_partial_import_restores_every_alias(self):
        for version in (17, 18):
            row = fixtures.VERSIONS[version]
            before = {name: (name in sys.modules, sys.modules.get(name)) for name in row["order"]}
            original = builtins.compile
            def fail_last(source, filename, *args, **kwargs):
                if filename == str(ROOT / row["prefix"] / "qualification_controller.py"):
                    raise RuntimeError("injected final private helper import failure")
                return original(source, filename, *args, **kwargs)
            with patch("builtins.compile", side_effect=fail_last):
                with self.assertRaisesRegex(RuntimeError, "^injected final private helper import failure$"):
                    fixtures.private_modules(ROOT, version)
            self.assertEqual(before, {name: (name in sys.modules, sys.modules.get(name)) for name in row["order"]})

    def test_every_fixed_input_mutation_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="node-fixture-fixed-inputs-") as temporary:
            root = Path(temporary).resolve()
            names = self.copy_inputs(root)
            for name in names:
                path = root / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                try:
                    versions = [version for version, row in fixtures.VERSIONS.items()
                                if name in fixtures.RETAINED or name.startswith(row["prefix"])]
                    self.assertTrue(versions)
                    for version in versions:
                        with self.subTest(path=name, version=version):
                            with self.assertRaisesRegex(ValueError, "^private initialization source identity differs: "):
                                fixtures.private_modules(root, version)
                finally:
                    path.write_bytes(original)

    def test_symlink_and_hard_link_inputs_are_refused(self):
        with tempfile.TemporaryDirectory(prefix="node-fixture-file-shapes-") as temporary:
            root = Path(temporary).resolve()
            self.copy_inputs(root)
            target = root / "hia/tests/node_init_test_fixtures_original_v15.py"
            original = target.read_bytes()
            retained = root / "retained.py"
            retained.write_bytes(original)
            target.unlink()
            target.symlink_to(retained)
            with self.assertRaisesRegex(ValueError, "^private initialization source is not canonical$"):
                fixtures.private_modules(root, 17)
            target.unlink()
            target.hardlink_to(retained)
            with self.assertRaisesRegex(ValueError, "^private initialization source is not one regular file$"):
                fixtures.private_modules(root, 18)

    def test_unsupported_and_boolean_versions_are_refused(self):
        for version in (None, True, False, 14, 15, 16, 19, 20, "17", 17.0):
            with self.subTest(version=version):
                with self.assertRaisesRegex(ValueError, "^private initialization fixture version differs$"):
                    fixtures.private_modules(ROOT, version)

    def test_input_change_during_module_execution_is_refused_and_aliases_restored(self):
        with tempfile.TemporaryDirectory(prefix="node-fixture-source-interval-") as temporary:
            root = Path(temporary).resolve()
            self.copy_inputs(root)
            row = fixtures.VERSIONS[18]
            target = root / row["prefix"] / "qualification_controller.py"
            before = {name: (name in sys.modules, sys.modules.get(name)) for name in row["order"]}
            original_compile = builtins.compile
            def change_after_capture(source, filename, *args, **kwargs):
                result = original_compile(source, filename, *args, **kwargs)
                if filename == str(target):
                    target.write_bytes(target.read_bytes() + b"\n")
                return result
            with patch("builtins.compile", side_effect=change_after_capture):
                with self.assertRaisesRegex(ValueError, "^private initialization source identity differs: "):
                    fixtures.private_modules(root, 18)
            self.assertEqual(before, {name: (name in sys.modules, sys.modules.get(name)) for name in row["order"]})


    def test_current_compatibility_preserves_original_prefix_and_launchers(self):
        transition = json.loads((ROOT / "hia/tests/node_init_fixture_transition_v2.json").read_bytes())
        original = (ROOT / "hia/tests/node_init_test_fixtures_original_v15.py").read_bytes()
        current = (ROOT / "hia/tests/node_init_test_fixtures.py").read_bytes()
        self.assertTrue(current.startswith(original))
        self.assertEqual(fixtures.identity(original), transition["retained_original_helper"])
        for name, expected in transition["unchanged_launchers"].items():
            self.assertEqual(fixtures.identity((ROOT / name).read_bytes()), expected)

    def test_provider_transition_changes_only_the_explicit_parent_pin(self):
        transition = json.loads((ROOT / "hia/tests/node_init_fixture_transition_v2.json").read_bytes())
        for row in transition["provider_transitions"]:
            source = (ROOT / row["path"]).read_text()
            tree = ast.parse(source)
            pins = [node for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "HISTORICAL_PIN"
                            for target in node.targets)]
            self.assertEqual(len(pins), 1)
            self.assertEqual(ast.literal_eval(pins[0].value), row["current_parent_identity"])
            self.assertNotEqual(row["previous_parent_identity"], row["current_parent_identity"])
            tree.body.remove(pins[0])
            normalized = ast.dump(tree, include_attributes=False).encode()
            self.assertEqual(hashlib.sha256(normalized).hexdigest(), row["unchanged_body_ast_sha256"])
            self.assertEqual(fixtures.identity((ROOT / row["parent"]).read_bytes()), row["current_parent_identity"])
            self.assertEqual(fixtures.identity(source.encode()), row["current_provider_identity"])

    def test_all_original_artifact_roles_through_their_explicit_versions(self):
        import hia.tests.node_init_test_fixtures as retained_current
        for version in (14, 15, 17, 18, 19, 20):
            with self.subTest(version=version):
                if version in (14, 15, 17):
                    provider = retained_current
                else:
                    directory = {18: "node_init_path_validation_v1",
                                 19: "node_init_guard_validation_v1",
                                 20: "node_init_schema_validation_v1"}[version]
                    path = ROOT / "hia/platform" / directory / "qualification_test_fixtures.py"
                    spec = importlib.util.spec_from_file_location("_current_fixture_provider_" + str(version), path)
                    provider = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(provider)
                provider.assert_artifact_role_environments(self, ROOT, version)
                provider.assert_artifact_overwrite_isolation(self, ROOT, version)
                provider.assert_artifact_role_escape(self, ROOT, version)


if __name__ == "__main__":
    unittest.main()
