"""Finite source-relation controls; no compiler, Cargo, or native producer is invoked."""
from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from hia.tests import mempool_current_source_epoch_v3 as epoch


def publisher():
    path = epoch.ROOT / "trillionnium/crates/trnm-mempool/native/current_source_v3_publish.py"
    spec = importlib.util.spec_from_file_location("m05_v3_epoch_control_publisher", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_sources(root, names):
    for name in sorted(set(names)):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(epoch.read(epoch.ROOT / name))
        target.chmod(0o644)


def timed_calls(raw):
    return [ast.dump(node, include_attributes=False) for node in ast.walk(ast.parse(raw))
            if isinstance(node, ast.keyword) and node.arg == "timeout"]


def method_names(raw):
    return sorted(node.name for node in ast.walk(ast.parse(raw))
                  if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"))


class MempoolCurrentSourceEpochV3Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = epoch.relation()
        cls.registry = epoch.read(epoch.ROOT / epoch.REGISTRY)

    def test_actual_registry_has_only_the_declared_include(self):
        restored = epoch.restore_registry(self.registry)
        old, new = json.loads(restored), json.loads(self.registry)
        name = "platform/oracle_observed_outcome_callable_v1/entry.hepta"
        self.assertEqual(set(old), set(new))
        self.assertNotIn(name, old["includes"])
        self.assertEqual(new["includes"][name], [])
        self.assertEqual(len(old["includes"]), 772)
        self.assertEqual(len(new["includes"]), 773)
        del new["includes"][name]
        self.assertEqual(old, new)
        shared, _ = epoch.registry_document()
        self.assertEqual(epoch.identity(restored),
                         {key: shared["registry"]["before"][key] for key in ("bytes", "sha256")})
        self.assertEqual(epoch.git_blob(restored), shared["registry"]["before"]["git_blob"])

    def test_other_registry_mutations_are_rejected(self):
        restored = epoch.restore_registry(self.registry)
        changes = [
            restored,
            self.registry + b"\n",
            self.registry.replace(b"oracle_observed_outcome_callable_v1",
                                  b"oracle_observed_outcome_callable_v2"),
            self.registry.replace(b'"schema":', b'"another":', 1),
            self.registry[:-1],
        ]
        for raw in changes:
            with self.subTest(sha256=epoch.identity(raw)["sha256"]):
                self.assertNotEqual(raw, self.registry)
                with self.assertRaises(ValueError):
                    epoch.restore_registry(raw)

    def test_three_callers_restore_complete_originals_and_selected_guards(self):
        self.assertEqual(len(self.data["callers"]), 3)
        for name, spec in self.data["callers"].items():
            raw = epoch.read(epoch.ROOT / name)
            restored = epoch.restore_caller(name, raw)
            with self.subTest(path=name):
                self.assertEqual(epoch.identity(restored),
                                 {key: spec["before"][key] for key in ("bytes", "sha256")})
                self.assertEqual(epoch.patch(restored, spec["patches"]), raw)
                self.assertEqual(raw[raw.index(b"mod selected {"):],
                                 restored[restored.index(b"mod selected {"):])
                self.assertEqual(epoch.identity(raw[raw.index(b"mod selected {"):]),
                                 spec["retained_selected_suffix"])

    def test_extra_missing_and_guard_caller_changes_are_rejected(self):
        for name in self.data["callers"]:
            raw = epoch.read(epoch.ROOT / name)
            restored = epoch.restore_caller(name, raw)
            changes = (raw + b"\n", restored,
                       raw.replace(b"current_source_route_v3", b"current_source_route_v4", 1),
                       raw.replace(b"mod selected {", b"mod selected {\n", 1))
            for changed in changes:
                with self.subTest(path=name, sha256=epoch.identity(changed)["sha256"]):
                    self.assertNotEqual(changed, raw)
                    with self.assertRaises(ValueError):
                        epoch.restore_caller(name, changed)

    def test_exact_original_eleven_plus_two_pairs_and_complete_91_source_relation(self):
        result = epoch.verify()
        self.assertEqual(result["status"], "PASS_EXACT_CURRENT_M05_SOURCE_EPOCH")
        self.assertEqual(result["original_sources"], 91)
        self.assertFalse(result["native_qualified"])
        module = publisher()
        self.assertEqual(module.ALLOWED, sorted(module.ALLOWED))
        self.assertEqual(module.ALLOWED, self.data["allowed_pairs"])
        old = {tuple(row) for row in self.data["original_allowed_pairs"]}
        actual = {tuple(row) for row in module.ALLOWED}
        self.assertEqual(len(old), 11)
        self.assertEqual(actual - old, {("durable", epoch.REGISTRY), ("typed", epoch.REGISTRY)})
        self.assertFalse(old - actual)
        raw = module.delta_bytes()
        lines = raw.decode().splitlines()
        self.assertEqual(lines[0], "trnm-mempool-current-source-delta-v3")
        pairs = []
        for row in lines[1:]:
            tag, label, old_size, old_sha, new_size, new_sha, name = row.split(" ", 6)
            self.assertEqual(tag, "delta")
            self.assertEqual(old_size, str(int(old_size)))
            self.assertEqual(new_size, str(int(new_size)))
            self.assertEqual(len(old_sha), 64)
            self.assertEqual(len(new_sha), 64)
            pairs.append([label, name])
        self.assertEqual(pairs, module.ALLOWED)
        self.assertEqual(len(pairs), 13)

    def test_all_inherited_methods_and_timeout_literals_remain(self):
        observed_counts = []
        for name, spec in self.data["inherited_case_derivations"].items():
            original = epoch.read(epoch.ROOT / spec["origin"])
            actual = epoch.read(epoch.ROOT / name)
            with self.subTest(path=name):
                self.assertEqual(actual, epoch.derive_case(name))
                self.assertEqual(epoch.patch(actual, spec["patches"], reverse=True), original)
                self.assertEqual(method_names(actual), method_names(original))
                self.assertEqual(timed_calls(actual), timed_calls(original))
                observed_counts.append(len(method_names(actual)))
                for node in ast.walk(ast.parse(actual)):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                        self.assertNotEqual(node.func.attr, "skipTest")
                    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                        for decorator in node.decorator_list:
                            called = decorator.func if isinstance(decorator, ast.Call) else decorator
                            if isinstance(called, ast.Attribute):
                                self.assertFalse(called.attr.startswith("skip"))
        self.assertEqual(sorted(observed_counts), [2, 3, 6, 13])

    def test_complete_110_roster_keeps_every_original_source(self):
        module = publisher()
        original = self.data["original_source_roster"]
        added = self.data["supplemental_source_roster"]
        self.assertEqual(len(original), 91)
        self.assertEqual(len(added), 19)
        self.assertFalse(set(original).intersection(added))
        self.assertEqual(module.roster(), sorted(set(original) | set(added)))
        self.assertEqual(len(module.roster()), 110)
        self.assertEqual(module.roster(), epoch.source_names())
        for name in module.roster():
            self.assertEqual(epoch.pin(epoch.ROOT / name)["mode"], 0o644)

    def test_relation_and_shared_registry_document_mutations_are_rejected(self):
        shared = self.data["shared_registry_relation"]["path"]
        with tempfile.TemporaryDirectory(prefix="m05-v3-relation-controls-") as temporary:
            root = Path(temporary).resolve()
            copy_sources(root, [epoch.RELATION, shared])
            epoch.load_relation(root)
            epoch.registry_document(root)
            relation_path = root / epoch.RELATION
            original = relation_path.read_bytes()
            relation_path.write_bytes(original + b"\n")
            with self.assertRaises(ValueError):
                epoch.load_relation(root)
            relation_path.write_bytes(original)
            path = root / shared
            raw = path.read_bytes()
            for mutated in (raw + b"\n", raw.replace(b'"patches"', b'"discard"', 1)):
                path.write_bytes(mutated)
                with self.assertRaises(ValueError):
                    epoch.registry_document(root)
            path.write_bytes(raw)
            self.assertEqual(epoch.restore_registry(self.registry, root),
                             epoch.restore_registry(self.registry))

    def test_case_body_mutations_are_rejected_by_the_actual_reader(self):
        specs = self.data["inherited_case_derivations"]
        names = [epoch.RELATION, *specs, *(spec["origin"] for spec in specs.values())]
        with tempfile.TemporaryDirectory(prefix="m05-v3-case-controls-") as temporary:
            root = Path(temporary).resolve()
            copy_sources(root, names)
            epoch.verify_cases(root)
            for name in specs:
                path = root / name
                raw = path.read_bytes()
                try:
                    path.write_bytes(raw + b"\n")
                    with self.subTest(path=name), self.assertRaises(ValueError):
                        epoch.verify_cases(root)
                finally:
                    path.write_bytes(raw)
            epoch.verify_cases(root)

    def test_non_discovered_cases_have_exact_24_partition_aliases(self):
        from hia.tools import mempool_typed_phases_current_route_v3 as routing
        self.assertEqual(len(routing.OLD_TO_NEW), 24)
        self.assertEqual(len(routing.NEW_TO_OLD), 24)
        self.assertEqual(set(routing.NEW_TO_OLD),
                         routing.CURRENT | routing.MATRIX | routing.INTEGRITY | routing.CONTROLS)
        for old, new in routing.OLD_TO_NEW.items():
            self.assertEqual(routing.historical_partition_identity(new), old)
        for name in self.data["inherited_case_derivations"]:
            self.assertFalse(Path(name).name.startswith("test_"))
        self.assertIsNone(routing.historical_partition_identity("hia.tests.unrelated.Case.test_example"))
        with self.assertRaises(ValueError):
            routing.historical_partition_identity(routing.CURRENT_PREFIX + "test_undeclared")

    def test_original_guarded_replacement_refusal_remains(self):
        from hia.tools import component_partition as partition

        class Case(unittest.TestCase):
            def test_one(self):
                pass

            def test_two(self):
                pass

        class Guarded(unittest.TestSuite):
            def run(self, result, debug=False):
                return super().run(result, debug)

        first, second = Case("test_one"), Case("test_two")
        with self.assertRaisesRegex(ValueError, "Cannot replace tests inside a guarded"):
            partition.replace_cases(Guarded([first]), {first.id(): second})
        ordinary = partition.replace_cases(unittest.TestSuite([first]), {first.id(): second})
        self.assertEqual(list(partition.flatten(ordinary)), [second])

    def test_original_three_domains_and_four_machine_archives_stay_exact(self):
        module = publisher()
        self.assertEqual(len(module.LEGACY), 3)
        for label, name, digest in module.LEGACY:
            raw = epoch.read(epoch.ROOT / name)
            self.assertEqual(epoch.identity(raw)["sha256"], digest)
            declared = next(row for row in self.data["retained_manifests"] if row["label"] == label)
            self.assertEqual(sum(row.startswith("source ") for row in raw.decode().splitlines()),
                             declared["source_count"])
        self.assertEqual(len(module.PRODUCTS), 4)
        for label, name, library, length, digest, symbol, member in module.PRODUCTS:
            raw = bytes.fromhex(epoch.read(epoch.ROOT / name).decode())
            self.assertEqual(epoch.identity(raw), {"bytes": length, "sha256": digest}, label)


if __name__ == "__main__":
    unittest.main()
