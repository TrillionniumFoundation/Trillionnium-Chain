"""Regression controls for original Cargo include_bytes dependencies.

These exercise source copying and refusal only. They do not qualify a native
runtime, grant authority or substitute for the complete original Rust tests.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import unittest

from hia.platform.transport_request.rust_oracle import (
    EMBEDDED_INVENTORY, copy_original_embedded_inputs, original_embedded_inputs,
)


def entry(label, target=None):
    target = label if target is None else target
    return ('(\n    "' + label + '",\n    include_bytes!(concat!(\n'
            '        env!("CARGO_MANIFEST_DIR"),\n'
            '        "/../../../' + target + '"\n    )),\n),\n').encode()


class OriginalEmbeddedSourcesTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-original-inputs-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "source"
        self.root.mkdir()
        self.index = self.root / EMBEDDED_INVENTORY
        self.index.parent.mkdir(parents=True)
        self.external = "hia/src/crypto/sha256_stream.hepta"
        self.put("trillionnium/Cargo.lock", b"original locked graph\n")
        self.put(self.external, b"original embedded source\n")
        self.index.write_bytes(entry("trillionnium/Cargo.lock") + entry(self.external))

    def put(self, name, raw):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return path

    def test_copied_external_bytes_join_the_same_source_manifest(self):
        isolated = Path(self.temporary.name) / "isolated"
        isolated.mkdir()
        sources = {"trillionnium/Cargo.lock": {"original": True}}
        copy_original_embedded_inputs(self.root, isolated, sources)
        raw = (self.root / self.external).read_bytes()
        self.assertEqual((isolated / self.external).read_bytes(), raw)
        self.assertEqual(sources[self.external], {
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        self.assertEqual(sources["trillionnium/Cargo.lock"], {"original": True})

    def test_historical_inventory_does_not_gain_current_hia_sources(self):
        self.index.write_bytes(entry("trillionnium/Cargo.lock"))
        self.assertEqual(original_embedded_inputs(self.root), {})
        self.index.unlink()
        self.assertEqual(original_embedded_inputs(self.root), {})

    def test_current_inventory_captures_all_four_compiler_inputs(self):
        repository = Path(__file__).resolve().parents[2]
        current = original_embedded_inputs(repository)
        self.assertEqual(set(current), {
            "hia/src/crypto/sha256_stream.hepta",
            "hia/src/worker_agent/execute_payload_digest.hepta",
            "hia/src/worker_agent/task_state_advance.hepta",
            "hia/toolchain.lock.json",
        })

    def test_label_cannot_disguise_a_different_compiled_path(self):
        self.index.write_bytes(entry(self.external, "trillionnium/Cargo.lock"))
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            original_embedded_inputs(self.root)

    def test_duplicate_and_unsupported_include_forms_refuse(self):
        for raw, message in (
            (entry(self.external) * 2, "Ambiguous"),
            (b'include_bytes!(concat!(env!("UNKNOWN"), "/file"))', "Unsupported"),
        ):
            with self.subTest(raw=raw):
                self.index.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, message):
                    original_embedded_inputs(self.root)

    def test_traversal_and_noncanonical_paths_refuse(self):
        for name in ("../outside", "hia/../outside", "/outside", "hia//file", "hia/./file"):
            with self.subTest(name=name):
                self.index.write_bytes(entry(name))
                with self.assertRaisesRegex(ValueError, "Noncanonical"):
                    original_embedded_inputs(self.root)

    def test_missing_external_input_refuses_before_copy(self):
        (self.root / self.external).unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            original_embedded_inputs(self.root)

    def test_symlinked_file_or_parent_refuses(self):
        source = self.root / self.external
        original = source.read_bytes()
        source.unlink()
        target = Path(self.temporary.name) / "external"
        target.write_bytes(original)
        source.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "Symlinked"):
            original_embedded_inputs(self.root)
        source.unlink()
        source.parent.rmdir()
        source.parent.symlink_to(target.parent, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlinked"):
            original_embedded_inputs(self.root)

    def test_symlinked_inventory_refuses(self):
        original = self.index.read_bytes()
        self.index.unlink()
        target = Path(self.temporary.name) / "inventory"
        target.write_bytes(original)
        self.index.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "Symlinked"):
            original_embedded_inputs(self.root)

    def test_existing_isolated_input_is_never_overwritten(self):
        isolated = Path(self.temporary.name) / "isolated"
        destination = isolated / self.external
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"existing independent contents")
        with self.assertRaises(FileExistsError):
            copy_original_embedded_inputs(self.root, isolated, {})
        self.assertEqual(destination.read_bytes(), b"existing independent contents")

    def test_isolated_directory_alias_cannot_redirect_the_copy(self):
        isolated = Path(self.temporary.name) / "isolated"
        isolated.mkdir()
        target = Path(self.temporary.name) / "outside"
        target.mkdir()
        (isolated / "hia").symlink_to(target, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlinked isolated"):
            copy_original_embedded_inputs(self.root, isolated, {})
        self.assertEqual(list(target.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
