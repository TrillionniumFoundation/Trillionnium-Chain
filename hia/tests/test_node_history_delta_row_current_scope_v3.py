"""Refuse any V3 reader successor beyond the complete retained comparison."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import tempfile
import unittest

from hia.tests import node_history_binding_current_scope_v3 as scope
from hia.tests import test_node_history_native_delta_row_current_v3 as current

ROOT = Path(__file__).resolve().parents[2]


def documents():
    return {name: (ROOT / name).read_bytes() for name in scope.SOURCES}


class NodeHistoryDeltaRowCurrentScopeV3(unittest.TestCase):
    def test_actual_current_reader_preserves_exact_historical_extract(self):
        self.assertEqual(set(scope.validate_documents(documents())), scope.SOURCES)
        self.assertEqual(len(scope.admit(ROOT, "history")), 12)
        raw = current.exact_sources()
        self.assertEqual(len(raw), 4155)
        self.assertEqual(sha256(raw).hexdigest(),
                         "3a543ccccb37b4e049c77e534498d514840e7c45340cebdd0d1d6ea86f9ec5fb")
        self.assertEqual(raw.count(b"fn visit_deltas("), 1)
        self.assertEqual(raw.count(b"fn visit_deltas_with_native_gate("), 1)

    def test_complete_retained_method_and_compiler_helpers_are_preserved(self):
        source = documents()
        for old_path, current_path in ((scope.OLD_ROW, scope.CURRENT_ROW),
                                       (scope.OLD_CONTROLS, scope.CURRENT_CONTROLS)):
            old_tree, new_tree = (ast.parse(source[name]) for name in (old_path, current_path))
            old_functions = [node for node in old_tree.body if isinstance(node, ast.FunctionDef)]
            new_functions = [node for node in new_tree.body if isinstance(node, ast.FunctionDef)]
            self.assertEqual([ast.dump(node) for node in old_functions],
                             [ast.dump(node) for node in new_functions])
            old_class = next(node for node in old_tree.body if isinstance(node, ast.ClassDef))
            new_class = next(node for node in new_tree.body if isinstance(node, ast.ClassDef))
            self.assertEqual(len(old_class.body), len(new_class.body))
            for old, new in zip(old_class.body, new_class.body, strict=True):
                self.assertEqual(ast.dump(ast.Module(body=old.body, type_ignores=[])),
                                 ast.dump(ast.Module(body=new.body, type_ignores=[])))

    def test_changed_backends_bounds_deadlines_and_assertions_are_refused(self):
        original = documents()
        changes = (
            (b'for backend in ("direct", "selfhost"):', b'for backend in ("direct",):'),
            (b"timeout=360", b"timeout=361"),
            (b"(14, 131_073)", b"(14, 300)"),
            (b"self.assertEqual(got, visited, (name, expected))", b"self.assertTrue(got)"),
            (b"--offline", b"--future-offline"),
        )
        for before, after in changes:
            with self.subTest(change=before.decode()):
                self.assertEqual(original[scope.CURRENT_ROW].count(before), 1)
                changed = {**original, scope.CURRENT_ROW: original[scope.CURRENT_ROW].replace(before, after, 1)}
                with self.assertRaisesRegex(ValueError, "reviewed relation"):
                    scope.validate_documents(changed)

    def test_prior_authorities_and_shared_reader_relation_remain_exact(self):
        original = documents()
        for name in (scope.OLD_ROW, scope.OLD_CONTROLS, scope.READER_RELATION):
            with self.subTest(path=name), self.assertRaises(ValueError):
                scope.validate_documents({**original, name: original[name] + b"\n"})
        current_controls = original[scope.CURRENT_CONTROLS]
        changed = current_controls.replace(b'len(admit(ROOT, "history")), 12',
                                           b'len(admit(ROOT, "history")), 0', 1)
        self.assertNotEqual(current_controls, changed)
        with self.assertRaisesRegex(ValueError, "reviewed relation"):
            scope.validate_documents({**original, scope.CURRENT_CONTROLS: changed})

    def test_unchanged_binding_role_keeps_its_original_authority(self):
        self.assertEqual(scope.admit(ROOT, "binding"), scope.previous.admit(ROOT, "binding"))
        self.assertIs(current.serde_artifact, scope.previous.serde_artifact)
        self.assertIs(current.admit, scope.admit)
        for role in ("unknown", "", None, "history-extra"):
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "unreviewed source role"):
                scope.admit(ROOT, role)

    def test_missing_extra_and_nonbyte_sources_are_refused(self):
        original = documents()
        for name in scope.SOURCES:
            changed = dict(original)
            del changed[name]
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "source roster differs"):
                scope.validate_documents(changed)
        with self.assertRaisesRegex(ValueError, "source roster differs"):
            scope.validate_documents({**original, "extra": b""})
        with self.assertRaisesRegex(ValueError, "complete bytes"):
            scope.validate_documents({**original, scope.CURRENT_ROW: original[scope.CURRENT_ROW].decode()})

    def test_symlink_hardlink_and_parent_alias_are_refused(self):
        raw = documents()[scope.CURRENT_ROW]
        with tempfile.TemporaryDirectory(prefix="trnm-row-current-source-") as directory:
            root = Path(directory)
            path = root / scope.CURRENT_ROW
            path.parent.mkdir(parents=True)
            path.write_bytes(raw)
            self.assertEqual(scope.regular(root, scope.CURRENT_ROW), raw)
            saved = path.with_suffix(".saved")
            path.rename(saved)
            path.symlink_to(saved.name)
            with self.assertRaisesRegex(ValueError, "aliased comparison path"):
                scope.regular(root, scope.CURRENT_ROW)
            path.unlink()
            os.link(saved, path)
            with self.assertRaisesRegex(ValueError, "linked comparison"):
                scope.regular(root, scope.CURRENT_ROW)
            path.unlink()
            saved.rename(path)
            path.parent.rename(root / "tests-real")
            (root / "hia/tests").symlink_to(root / "tests-real", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "aliased comparison path"):
                scope.regular(root, scope.CURRENT_ROW)


if __name__ == "__main__":
    unittest.main()
