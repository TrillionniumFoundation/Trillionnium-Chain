"""Source, ABI envelope and immutable original-declaration controls."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from hia.platform.oracle_observed_outcome_callable_v1 import static_build as native
from hia.platform.oracle_observed_outcome_consumer_v1 import publish


def clone(root):
    for name in native.ROSTER:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(native.ROOT / name, path)
        path.chmod(0o644)


class OracleObservedOutcomeCallableControls(unittest.TestCase):
    def test_complete_current_source_map_and_original_declarations(self):
        self.assertEqual(len(native.ROSTER), 20)
        self.assertEqual(tuple(native.source_map()), native.ROSTER)
        self.assertEqual(native.original_declarations(), native.ORIGINAL_DECLARATIONS)
        self.assertEqual(native.FUNCTIONS, (native.SYMBOL,))

    def test_altered_entry_is_refused_before_emission(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            clone(root)
            path = root / native.SOURCE
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                native.source_map(root)

    def test_original_typed_and_report_declarations_are_immutable(self):
        original = native.read(native.ROOT / native.ORIGINAL)
        changes = (
            (b"    let mut observation = OracleValidationObservation {",
             b"    let mut observation = OracleValidationObservation /* foreign */ {"),
            (b"#[derive(Debug, Error, Clone, PartialEq, Eq)]",
             b"#[derive(Debug, Error, Clone, PartialEq)]"),
            (b"pub stale_reject_total: u32", b"pub stale_reject_total: u64"),
            (b"fn canonical_source_cardinality(", b"fn foreign_source_cardinality("),
        )
        for old, new in changes:
            self.assertIn(old, original)
            with self.subTest(declaration=old), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path = root / native.ORIGINAL
                path.parent.mkdir(parents=True)
                path.write_bytes(original.replace(old, new, 1))
                with self.assertRaises(ValueError):
                    native.original_declarations(root)

    def test_component_entry_requires_the_exact_empty_include_list(self):
        for includes in ([native.SOURCE.removeprefix("hia/")], None, {}):
            with self.subTest(includes=includes), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                clone(root)
                path = root / "hia/components.json"
                value = json.loads(path.read_bytes())
                value["includes"][native.SOURCE.removeprefix("hia/")] = includes
                path.write_text(json.dumps(value) + "\n")
                with self.assertRaises(ValueError):
                    native.source_map(root)

    def test_archive_extent_index_and_member_geometry_are_exact(self):
        archive = bytes.fromhex(publish.read_file(publish.ROOT / publish.NATIVE / publish.HEX).decode())
        obj = native.archive_object(archive)
        self.assertEqual(publish.identity(obj), native.OBJECT_IDENTITY)
        changes = [archive + b"x", archive[:-1], b"x" + archive[1:]]
        index = bytearray(archive)
        index[8 + 60 + 7] ^= 1
        changes.append(bytes(index))
        for raw in changes:
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                native.archive_object(raw)

    def test_source_reader_refuses_symlinks_and_multiple_links(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source"
            source.write_bytes(b"actual source")
            alias = root / "symlink"
            alias.symlink_to(source)
            with self.assertRaises(ValueError):
                native.read(alias)
            hard = root / "hardlink"
            os.link(source, hard)
            with self.assertRaises(ValueError):
                native.read(source)
            with self.assertRaises(ValueError):
                native.read(hard)

    def test_complete_current_archive_object_and_native_code_are_bound(self):
        archive = bytes.fromhex(publish.read_file(publish.ROOT / publish.NATIVE / publish.HEX).decode())
        observed = publish.inspect_archive(archive)
        self.assertEqual(observed["archive"], publish.ARCHIVE)
        self.assertEqual(observed["object"], native.OBJECT_IDENTITY)
        self.assertEqual(observed["text"], native.CODE_IDENTITY)
        self.assertEqual(observed["undefined_imports"], [])
        self.assertEqual(observed["relocations"], 0)


if __name__ == "__main__":
    unittest.main()
