"""Source-domain and publication-invariance controls; no native execution claim."""
from __future__ import annotations
import ast
import copy
from pathlib import Path
import tempfile
import unittest
from hia.platform.worker_proc_children_merged_profile_source_v1 import source_history as h
from hia.platform.worker_proc_children_merged_profile_source_v1 import publish, arm, node

ROOT = Path(__file__).resolve().parents[2]


class MergedProfileSourceControls(unittest.TestCase):
    source_objects = ROOT

    def manifest(self):
        return h.validate_manifest((Path(h.__file__).parent / "source-transition.json").read_bytes())

    def test_complete_frozen_source_domains(self):
        value = self.manifest()
        self.assertEqual(len(value["current_callers"]), 26)
        self.assertEqual(len(value["source_parent_callers"]), 14)
        self.assertEqual(len(value["metadata_inputs"]), 7)
        self.assertEqual(len(value["preserved_source_readers"]), 18)
        self.assertEqual(len(value["changed_callers"]), 7)
        self.assertFalse(value["scope"]["whole_chain_native"])
        self.assertFalse(value["scope"]["native_execution_qualified"])

    def test_changed_incomplete_or_promoted_manifests_refused(self):
        original = self.manifest()
        for key in ("baseline", "source_parent", "incoming_parent", "metadata_relation",
                    "metadata_inputs", "current_callers", "preserved_source_readers"):
            value = copy.deepcopy(original)
            value[key] = {}
            with self.subTest(key=key), self.assertRaises(ValueError):
                h.validate_manifest(h.encoded(value))
        value = copy.deepcopy(original)
        value["scope"]["whole_chain_native"] = True
        with self.assertRaises(ValueError):
            h.validate_manifest(h.encoded(value))
        with self.assertRaises(ValueError):
            h.validate_manifest(h.encoded(original) + b" ")
        with self.assertRaises(ValueError):
            h.exact_json(b'{"same":1,"same":2}')

    def test_exact_bounded_identity_shapes(self):
        good = {"bytes": 1, "sha256": "a" * 64}
        h.pin_shape(good)
        for key, value in (("bytes", True), ("bytes", 0), ("bytes", -1),
                           ("bytes", (16 << 20) + 1), ("sha256", "A" * 64),
                           ("sha256", "a" * 63)):
            changed = {**good, key: value}
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                h.pin_shape(changed)

    def test_genuine_independent_directory_geometry(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            roots = tuple(base / str(index) for index in range(4))
            for path in roots:
                path.mkdir()
            self.assertEqual(h.independent_roots(*roots), roots)
            with self.assertRaises(ValueError):
                h.independent_roots(roots[0], roots[0], roots[2], roots[3])
            nested = roots[0] / "child"
            nested.mkdir()
            with self.assertRaises(ValueError):
                h.independent_roots(roots[0], nested, roots[2], roots[3])
            link = base / "alias"
            link.symlink_to(roots[1], target_is_directory=True)
            with self.assertRaises(ValueError):
                h.independent_roots(roots[0], link, roots[2], roots[3])

    def test_output_protection_before_directory_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            roots = tuple(base / str(index) for index in range(4))
            for path in roots:
                path.mkdir()
            for source in roots:
                target = source / "unexpected-output"
                with self.subTest(source=source), self.assertRaises(ValueError):
                    publish.fresh(target, *roots)
                self.assertFalse(target.exists())
            target = base / "safe-external-output"
            self.assertEqual(publish.fresh(target, *roots), target)
            self.assertTrue(target.is_dir())

    def test_source_parent_genuine_objects(self):
        value = self.manifest()
        for name, pin in value["source_parent_callers"].items():
            raw = h.blob(self.source_objects, h.SOURCE_PARENT, name)
            self.assertEqual(h.identity(raw), pin, name)
        for name, pin in value["preserved_source_readers"].items():
            raw = h.blob(self.source_objects, h.SOURCE_PARENT, name)
            self.assertEqual(h.identity(raw), pin, name)
        for name, pin in value["incoming_callers"].items():
            raw = h.registry.source_entry(self.source_objects, h.INCOMING_PARENT, name, pin)
            self.assertEqual(raw is None, pin is None, name)

    def test_metadata_and_current_caller_cross_binding(self):
        value = self.manifest()
        for name, row in h.registry.validate_manifest(
                (Path(h.registry.__file__).resolve().parents[2] / h.registry.SIDECAR).read_bytes()
        )["current_sources"].items():
            self.assertEqual(row, {**value["current_callers"][name], "mode": 0o644})
        self.assertEqual(value["metadata_relation"],
                         {"path": h.registry.SIDECAR, **h.registry.SIDECAR_IDENTITY})

    def test_original_native_commands_and_budgets_retained(self):
        def commands(tree):
            return [ast.dump(item, include_attributes=False)
                    for item in ast.walk(tree)
                    if isinstance(item, ast.Call)
                    and ((isinstance(item.func, ast.Name) and item.func.id == "command")
                         or (isinstance(item.func, ast.Attribute) and item.func.attr == "command"))]
        for module in (publish, arm, node):
            leaf = Path(module.__file__).name
            old = ast.parse(h.blob(self.source_objects, h.SOURCE_PARENT, h.retained.PREFIX + leaf))
            current = ast.parse(Path(module.__file__).read_bytes())
            self.assertTrue(commands(old), leaf)
            self.assertEqual(commands(current), commands(old), leaf)

    def test_complete_native_renderers_unchanged(self):
        for module, names in ((publish, ("render_files", "current_publication", "current_source_modes")),
                              (arm, ("render_files",)),
                              (node, ("rust_binding", "render_files", "same_sources"))):
            old = ast.parse(h.blob(self.source_objects, h.SOURCE_PARENT,
                                   h.retained.PREFIX + Path(module.__file__).name))
            current = ast.parse(Path(module.__file__).read_bytes())
            for name in names:
                before = next(item for item in old.body if isinstance(item, ast.FunctionDef)
                              and item.name == name)
                after = next(item for item in current.body if isinstance(item, ast.FunctionDef)
                             and item.name == name)
                self.assertEqual(ast.dump(before, include_attributes=False),
                                 ast.dump(after, include_attributes=False), name)

    def test_explicit_parent_roots_at_all_public_admission_boundaries(self):
        expected = ("root", "head", "baseline_root", "source_parent_root", "incoming_root")
        for module in (publish, arm, node):
            tree = ast.parse(Path(module.__file__).read_bytes())
            names = {"snapshot", "verify_existing", "build"}
            if module is publish:
                names.add("admission")
            if module is node:
                names.add("current_dependencies")
            for item in tree.body:
                if isinstance(item, ast.FunctionDef) and item.name in names:
                    self.assertEqual(tuple(arg.arg for arg in item.args.args[:5]),
                                     expected, module.__name__ + "." + item.name)
                    names.remove(item.name)
            self.assertFalse(names)
            main = next(item for item in tree.body if isinstance(item, ast.FunctionDef)
                        and item.name == "main")
            literals = {item.value for item in ast.walk(main)
                        if isinstance(item, ast.Constant) and type(item.value) is str}
            self.assertTrue({"source-parent-root", "incoming-root"} <= literals)

    def test_inherited_source_modes_are_not_normalized(self):
        baseline = {"old.py": {"bytes": 1, "sha256": "a" * 64, "mode": "0600"}}
        current = {**copy.deepcopy(baseline), "new.py": {"bytes": 1, "sha256": "b" * 64, "mode": "0644"}}
        value = {"baseline_sources": baseline, "current_sources": current,
                 "prior_profile_relation": {"baseline_sources": baseline}}
        self.assertEqual(h.verify_current_modes(value), {"old.py": "0600", "new.py": "0644"})
        for name, mode in (("old.py", "0644"), ("new.py", "0600"), ("new.py", 420)):
            changed = copy.deepcopy(value)
            changed["current_sources"][name]["mode"] = mode
            with self.subTest(name=name, mode=mode), self.assertRaises(ValueError):
                h.verify_current_modes(changed)

    def test_unrelated_source_location_refused_before_git_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            roots = tuple(Path(directory).resolve() / str(index) for index in range(4))
            for path in roots:
                path.mkdir()
            with self.assertRaisesRegex(ValueError, "actual declared source files"):
                h.relations(*roots)


if __name__ == "__main__":
    unittest.main()
