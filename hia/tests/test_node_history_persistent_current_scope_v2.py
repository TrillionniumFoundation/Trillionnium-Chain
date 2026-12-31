"""Current persistent WAL source admission and complete retained-test controls."""
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.tests import node_history_persistent_current_scope_v2 as scope
from hia.tests import test_node_history_persistent_state_merge_head_current_v2 as current

ROOT = Path(__file__).resolve().parents[2]


def documents():
    return {name: (ROOT / name).read_bytes() for name in scope.SOURCE_PATHS}


def reader_documents():
    return {name: (ROOT / name).read_bytes()
            for name in scope.READER_PATHS | {scope.AUTHORITY, scope.LOCK}}


class NodeHistoryPersistentCurrentScopeV2(unittest.TestCase):
    def test_actual_current_reader_and_unchanged_writer_inputs(self):
        result = scope.admit(ROOT)
        self.assertEqual(result["status"], "SOURCE_ADMITTED")
        self.assertFalse(result["native_execution_performed"])
        self.assertEqual(set(result["sources"]), scope.SOURCE_PATHS)
        self.assertEqual(len(result["current_reader_sources"]), 12)
        extracted = current.exact_writer_sources()
        self.assertEqual(extracted.count(b"fn write_original("), 1)
        self.assertEqual(extracted.count(b"fn write_candidate("), 1)
        self.assertEqual(extracted.count(b"fn visit_deltas_with_native_gate("), 1)
        self.assertIn(b"state_merge::entries_with_native_head(", extracted)
        self.assertIn(b"state_merge::entries(", extracted)

    def test_complete_original_test_body_and_deadlines_are_preserved(self):
        source = documents()
        self.assertEqual(scope.successor(source[scope.HISTORICAL]), source[scope.CURRENT])
        old_tree = ast.parse(source[scope.HISTORICAL])
        new_tree = ast.parse(source[scope.CURRENT])
        old_class = next(item for item in old_tree.body if isinstance(item, ast.ClassDef))
        new_class = next(item for item in new_tree.body if isinstance(item, ast.ClassDef))
        self.assertEqual(len(old_class.body), len(new_class.body))
        for old, new in zip(old_class.body, new_class.body, strict=True):
            self.assertEqual(ast.dump(ast.Module(body=old.body, type_ignores=[])),
                             ast.dump(ast.Module(body=new.body, type_ignores=[])))
        self.assertEqual(new_class.body[0].name,
                         "test_current_delta_writer_reader_commit_rollback_and_cold_reopen")
        self.assertEqual(new_class.body[1].name, "check_head_controls")

    def test_changed_historical_comparison_is_refused(self):
        for raw in (b"", documents()[scope.HISTORICAL] + b"\n",
                    documents()[scope.HISTORICAL].replace(b"timeout=45", b"timeout=46")):
            with self.assertRaisesRegex(ValueError, "historical comparison bytes changed"):
                scope.successor(raw)

    def test_changed_current_assertions_backends_and_deadlines_are_refused(self):
        original = documents()
        changes = (
            (b"timeout=45", b"timeout=46"),
            (b'for backend in ("direct", "selfhost"):', b'for backend in ("selfhost",):'),
            (b'self.assertEqual(observed, expected)', b'self.assertTrue(observed)'),
            (b'self.assertEqual(by_block[4]["count"], 0)', b'self.assertGreaterEqual(by_block[4]["count"], 0)'),
            (b"test_node_history_native_delta_row_current_v2", b"test_node_history_native_delta_row"),
        )
        for before, after in changes:
            with self.subTest(change=before.decode()):
                self.assertEqual(original[scope.CURRENT].count(before), 1)
                changed = {**original, scope.CURRENT: original[scope.CURRENT].replace(before, after, 1)}
                with self.assertRaisesRegex(ValueError, "reviewed source relation"):
                    scope.validate_documents(changed)

    def test_changed_native_driver_and_writer_bytes_are_refused(self):
        original = documents()
        for name in scope.PINNED:
            with self.subTest(path=name):
                changed = {**original, name: original[name] + b"\n"}
                with self.assertRaisesRegex(ValueError, "unchanged writer input differs"):
                    scope.validate_documents(changed)

    def test_current_reader_refuses_unreviewed_files_and_historical_lock(self):
        original = reader_documents()
        self.assertEqual(set(scope.validate_reader(original)), scope.READER_PATHS)
        for name in scope.READER_PATHS | {scope.AUTHORITY, scope.LOCK}:
            with self.subTest(path=name):
                changed = {**original, name: original[name] + b"\n"}
                with self.assertRaises(ValueError):
                    scope.validate_reader(changed)
        changed = {**original, scope.LOCK: original[scope.LOCK].replace(b"1.0.157", b"1.0.149")}
        with self.assertRaisesRegex(ValueError, "locked dependency graph differs"):
            scope.validate_reader(changed)

    def test_current_reader_preserves_all_three_historical_ranges(self):
        source = reader_documents()
        self.assertEqual(len(scope.UNCHANGED_SPANS), 3)
        for name, first, last, size, digest in scope.UNCHANGED_SPANS:
            with self.subTest(path=name, first=first):
                self.assertEqual(scope.identity(scope.span(source[name], first, last)),
                                 {"bytes": size, "sha256": digest})
        historical = json.loads(source[scope.AUTHORITY])["roles"]["history"]
        changed = {name for name, expected in historical.items()
                   if scope.identity(source[name]) != expected}
        self.assertEqual(changed, {scope.LIB, scope.STORE})
        self.assertEqual(scope.BASELINE_COMMIT, "fd0842de3cbf6b04e358a8203ba4d3976275126a")

    def test_missing_extra_and_nonbyte_documents_are_refused(self):
        original = documents()
        for name in scope.SOURCE_PATHS:
            changed = dict(original)
            del changed[name]
            with self.subTest(missing=name), self.assertRaisesRegex(ValueError, "source roster differs"):
                scope.validate_documents(changed)
        with self.assertRaisesRegex(ValueError, "source roster differs"):
            scope.validate_documents({**original, "unrelated": b""})
        with self.assertRaisesRegex(ValueError, "complete bytes"):
            scope.validate_documents({**original, scope.CURRENT: original[scope.CURRENT].decode()})

    def test_symlink_hardlink_and_parent_alias_are_refused(self):
        raw = documents()[scope.HISTORICAL]
        with tempfile.TemporaryDirectory(prefix="trnm-wal-source-controls-") as directory:
            root = Path(directory)
            target = root / scope.HISTORICAL
            target.parent.mkdir(parents=True)
            target.write_bytes(raw)
            self.assertEqual(scope.regular(root, scope.HISTORICAL), raw)
            original = target.with_suffix(".original")
            target.rename(original)
            target.symlink_to(original.name)
            with self.assertRaisesRegex(ValueError, "aliased source path"):
                scope.regular(root, scope.HISTORICAL)
            target.unlink()
            os.link(original, target)
            with self.assertRaisesRegex(ValueError, "linked source"):
                scope.regular(root, scope.HISTORICAL)
            target.unlink()
            original.rename(target)
            target.parent.rename(root / "tests-real")
            (root / "hia/tests").symlink_to(root / "tests-real", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "aliased source path"):
                scope.regular(root, scope.HISTORICAL)

    def test_historical_helper_and_original_lock_remain_distinct(self):
        from hia.tests import test_node_history_native_delta_row as historical
        from hia.tests.node_history_binding_current_scope_v2 import CURRENT_LOCK
        self.assertIsNot(current.retained, historical)
        self.assertEqual(current.retained.__name__,
                         "hia.tests.test_node_history_native_delta_row_current_v2")
        self.assertNotEqual(historical.PINS[historical.RUST_ROOT / "Cargo.lock"],
                            CURRENT_LOCK["sha256"])
        self.assertEqual(sha256((ROOT / scope.HISTORICAL).read_bytes()).hexdigest(),
                         scope.HISTORICAL_SHA256)


if __name__ == "__main__":
    unittest.main()
