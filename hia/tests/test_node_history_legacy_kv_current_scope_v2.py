"""Current legacy KV source controls retain every original WAL scenario."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import tempfile
import unittest

from hia.tests import node_history_legacy_kv_current_scope_v2 as scope
from hia.tests import test_node_history_legacy_kv_delta_projection_current_v2 as current

ROOT = Path(__file__).resolve().parents[2]


def documents():
    return {name: (ROOT / name).read_bytes() for name in scope.SOURCES}


class NodeHistoryLegacyKvCurrentScopeV2(unittest.TestCase):
    def test_actual_current_extract_matches_original_complete_application(self):
        admitted = scope.admit(ROOT)
        self.assertEqual(admitted["status"], "SOURCE_ADMITTED")
        self.assertFalse(admitted["native_execution_performed"])
        raw = current.original_application()
        self.assertEqual(len(raw), 3737)
        self.assertEqual(sha256(raw).hexdigest(),
                         "de047fdc4f99d37f1028d1a1b131a5ffbb7ebe731293c5a12a4c891c741d63b9")
        self.assertEqual(raw.count(b"fn apply_delta_with_progress("), 1)
        self.assertEqual(raw.count(b"fn apply_candidate("), 1)
        self.assertEqual(raw.count(b"fn delta_rows_with_progress("), 1)

    def test_complete_original_methods_seed_and_controls_are_preserved(self):
        source = documents()
        self.assertEqual(scope.successor(source[scope.HISTORICAL]), source[scope.CURRENT])
        old, new = (ast.parse(source[name]) for name in (scope.HISTORICAL, scope.CURRENT))
        old_class = next(node for node in old.body if isinstance(node, ast.ClassDef))
        new_class = next(node for node in new.body if isinstance(node, ast.ClassDef))
        self.assertEqual(len(old_class.body), 3)
        self.assertEqual(len(new_class.body), 3)
        for before, after in zip(old_class.body, new_class.body, strict=True):
            self.assertEqual(ast.dump(ast.Module(body=before.body, type_ignores=[])),
                             ast.dump(ast.Module(body=after.body, type_ignores=[])))
        self.assertEqual([node.name for node in new_class.body],
                         ["test_current_attach_detach_commit_and_staged_refusal", "seed", "controls"])

    def test_changed_backends_deadlines_native_counts_and_assertions_refuse(self):
        original = documents()
        for before, after in ((b'("original", "direct", "selfhost")', b'("original", "direct")'),
                              (b"timeout=60", b"timeout=61"),
                              (b"[4, 4, 2, 2, 1, 1, 0, 1]", b"[4, 4]"),
                              (b"self.assertEqual(actual, original)", b"self.assertTrue(actual)"),
                              (b"admit_current(ROOT)", b"None")):
            with self.subTest(change=before.decode()):
                self.assertEqual(original[scope.CURRENT].count(before), 1)
                changed = {**original, scope.CURRENT: original[scope.CURRENT].replace(before, after, 1)}
                with self.assertRaisesRegex(ValueError, "reviewed relation"):
                    scope.validate_documents(changed)

    def test_historical_test_native_inputs_and_reference_relation_remain_exact(self):
        original = documents()
        for name in (scope.HISTORICAL, *scope.PINNED):
            with self.subTest(path=name), self.assertRaises(ValueError):
                scope.validate_documents({**original, name: original[name] + b"\n"})
        self.assertEqual(scope.ORIGINAL_WORKSPACE_TREE, "738781c06b435f19267409b39bbda6eefcc90ca3")
        self.assertEqual(current.retained.__name__, "hia.tests.test_node_history_native_delta_row_current_v3")

    def test_changed_original_read_or_apply_ranges_are_refused(self):
        store = (ROOT / scope.reference.reader.STORE).read_bytes()
        scope.validate_ranges(store)
        for first, _, _, _ in scope.UNCHANGED_SPANS:
            with self.subTest(first=first.decode()):
                index = store.index(first) + len(first)
                changed = store[:index] + b" " + store[index:]
                with self.assertRaisesRegex(ValueError, "read/apply range differs"):
                    scope.validate_ranges(changed)
        with self.assertRaisesRegex(ValueError, "complete original store bytes"):
            scope.validate_ranges(store.decode())

    def test_missing_extra_and_nonbyte_sources_refuse(self):
        original = documents()
        for name in scope.SOURCES:
            changed = dict(original)
            del changed[name]
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "source roster differs"):
                scope.validate_documents(changed)
        with self.assertRaisesRegex(ValueError, "source roster differs"):
            scope.validate_documents({**original, "unrelated": b""})
        with self.assertRaisesRegex(ValueError, "complete bytes"):
            scope.validate_documents({**original, scope.CURRENT: original[scope.CURRENT].decode()})

    def test_symlink_hardlink_and_parent_alias_refuse(self):
        raw = documents()[scope.CURRENT]
        with tempfile.TemporaryDirectory(prefix="trnm-kv-current-source-") as directory:
            root = Path(directory)
            path = root / scope.CURRENT
            path.parent.mkdir(parents=True)
            path.write_bytes(raw)
            self.assertEqual(scope.regular(root, scope.CURRENT), raw)
            saved = path.with_suffix(".saved")
            path.rename(saved)
            path.symlink_to(saved.name)
            with self.assertRaisesRegex(ValueError, "aliased fixture path"):
                scope.regular(root, scope.CURRENT)
            path.unlink()
            os.link(saved, path)
            with self.assertRaisesRegex(ValueError, "linked fixture"):
                scope.regular(root, scope.CURRENT)
            path.unlink()
            saved.rename(path)
            path.parent.rename(root / "tests-real")
            (root / "hia/tests").symlink_to(root / "tests-real", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "aliased fixture path"):
                scope.regular(root, scope.CURRENT)


if __name__ == "__main__":
    unittest.main()
