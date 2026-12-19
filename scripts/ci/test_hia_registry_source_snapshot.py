#!/usr/bin/env python3
"""Data-only negative controls for original Cargo source admission."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("registry_source_reader", HERE / "hia_registry_source_snapshot.py")
reader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reader)


class OriginalRegistrySources(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-registry-source-control-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.label = "sample-1.2.3"
        self.archive = self.root / (self.label + ".crate")
        self.source = self.root / self.label
        self.files = {"Cargo.toml": b'[package]\nname="sample"\nversion="1.2.3"\n',
                      "src/lib.rs": b"pub fn original() -> u8 { 7 }\n",
                      ".cargo_vcs_info.json": b'{"git":{"sha1":"original"}}\n'}
        self.write_archive()
        self.source.mkdir()
        for name, raw in self.files.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        (self.source / ".cargo-ok").write_bytes(reader.CARGO_OK)
        self.checksum = hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def write_archive(self, extra=()):
        with tarfile.open(self.archive, "w:gz") as stream:
            for name, raw in self.files.items():
                row = tarfile.TarInfo(self.label + "/" + name)
                row.size = len(raw)
                row.mode = 0o644
                stream.addfile(row, io.BytesIO(raw))
            for row, raw in extra:
                stream.addfile(row, io.BytesIO(raw) if raw is not None else None)

    def audit(self, active=True, checksum=None):
        return reader.audit_package(self.archive, self.source, self.label,
                                    self.checksum if checksum is None else checksum, active=active)

    def refused(self, pattern=None):
        if pattern is None:
            with self.assertRaises(ValueError):
                self.audit()
        else:
            with self.assertRaisesRegex(ValueError, pattern):
                self.audit()

    def test_exact_original_payload_and_actual_cargo_marker_pass_without_writes(self):
        before = reader.source_tree(self.source)
        result = self.audit()
        self.assertEqual(result["archive_files"], 3)
        self.assertEqual(set(result["source_files"]), set(self.files) | {".cargo-ok"})
        self.assertFalse(result["cargo_checksum_manifest_trusted"])
        self.assertEqual(reader.source_tree(self.source), before)
        self.assertEqual(self.audit(), result)

    def test_modified_source_is_rejected_even_with_forged_cargo_checksum(self):
        changed = b"pub fn original() -> u8 { 8 }\n"
        (self.source / "src/lib.rs").write_bytes(changed)
        (self.source / ".cargo-checksum.json").write_text(json.dumps({
            "package": self.checksum, "files": {"src/lib.rs": hashlib.sha256(changed).hexdigest()}}))
        self.refused("actual source differs")

    def test_extra_compilation_file_is_rejected(self):
        (self.source / "build.rs").write_text("fn main() {}\n")
        self.refused("extra actual source file")

    def test_extra_checksum_manifest_is_not_an_admission_override(self):
        (self.source / ".cargo-checksum.json").write_text("{}")
        self.refused("extra actual source file")

    def test_extra_directory_is_rejected(self):
        (self.source / "unpacked-extra").mkdir()
        self.refused("extra actual source directory")

    def test_missing_published_file_is_rejected(self):
        (self.source / "Cargo.toml").unlink()
        self.refused("actual source differs")

    def test_vcs_info_is_an_original_payload_and_cannot_change(self):
        (self.source / ".cargo_vcs_info.json").write_text("{}")
        self.refused("actual source differs")

    def test_published_executable_bit_is_bound_without_requiring_writable_modes(self):
        file = self.source / "src/lib.rs"
        file.chmod(0o600)
        self.audit()
        file.chmod(0o700)
        self.refused("actual source differs")

    def test_generated_marker_requires_the_observed_cargo_195_bytes(self):
        for raw in (b"", b'{"v":2}', b'{"v":1}\n'):
            with self.subTest(raw=raw):
                (self.source / ".cargo-ok").write_bytes(raw)
                self.refused("completion marker differs")

    def test_symlinked_source_file_or_directory_is_rejected(self):
        file = self.source / "src/lib.rs"
        file.unlink()
        file.symlink_to(self.source / "Cargo.toml")
        self.refused("linked")
        file.unlink()
        file.parent.rmdir()
        file.parent.symlink_to(self.root, target_is_directory=True)
        self.refused("linked")

    def test_hardlinked_source_file_is_rejected(self):
        file = self.source / "src/lib.rs"
        file.unlink()
        os.link(self.source / "Cargo.toml", file)
        self.refused("linked")

    def test_original_archive_hash_is_not_replaced_by_source_metadata(self):
        self.archive.write_bytes(self.archive.read_bytes() + b"changed")
        self.refused("original archive digest differs")

    def test_active_absence_refuses_and_inactive_absence_is_explicit(self):
        for file in self.source.rglob("*"):
            if file.is_file():
                file.unlink()
        (self.source / "src").rmdir()
        self.source.rmdir()
        with self.assertRaisesRegex(ValueError, "active registry source is absent"):
            self.audit()
        result = self.audit(active=False)
        self.assertFalse(result["present"])
        self.assertFalse(result["active"])
        self.assertEqual(result["archive_files"], 3)
        self.assertEqual(result["source_files"], {})

    def test_archive_path_escape_duplicate_link_and_marker_shadow_are_rejected(self):
        for mode in ("escape", "duplicate", "symlink", "hardlink", "marker"):
            with self.subTest(mode=mode):
                name = {"escape": self.label + "/../elsewhere.rs",
                        "duplicate": self.label + "/src/lib.rs",
                        "marker": self.label + "/.cargo-ok"}.get(mode, self.label + "/linked.rs")
                row = tarfile.TarInfo(name)
                raw = b"x"
                row.size = len(raw)
                if mode in ("symlink", "hardlink"):
                    row.type = tarfile.SYMTYPE if mode == "symlink" else tarfile.LNKTYPE
                    row.linkname = "src/lib.rs"
                    row.size = 0
                    raw = None
                self.write_archive([(row, raw)])
                checksum = hashlib.sha256(self.archive.read_bytes()).hexdigest()
                with self.assertRaises(ValueError):
                    self.audit(checksum=checksum)

    def test_arbitrary_lock_cannot_redefine_the_original_registry(self):
        checkout = self.root / "checkout"
        (checkout / "trillionnium").mkdir(parents=True)
        (checkout / "trillionnium/Cargo.lock").write_text(
            'version=4\n[[package]]\nname="sample"\nversion="1.2.3"\n'
            'source="' + reader.REGISTRY + '"\nchecksum="' + self.checksum + '"\n')
        with self.assertRaisesRegex(ValueError, "original 162 registry identities/checksums changed"):
            reader.snapshot(checkout, self.root, {"packages": []})


if __name__ == "__main__":
    unittest.main()
