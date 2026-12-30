"""Finite publication controls; actual native execution is a separate suite."""
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.executor_profile_aarch64_v1 import build as native, publish


class ExecutorProfileAarch64PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observed = publish.verify_existing()
        cls.raw = {name: native.read_file(publish.ROOT / name)
                   for name in (*publish.source_names(), *publish.OUTPUTS)}

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-profile-publication-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name, raw in self.raw.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw); path.chmod(0o644)

    @contextmanager
    def changed(self, name, raw):
        path = self.root / name; before = path.read_bytes()
        try:
            path.write_bytes(raw)
            yield
        finally:
            path.write_bytes(before)

    def test_complete_current_publication_and_historical_owner(self):
        self.assertEqual(publish.verify_existing(self.root), self.observed)
        self.assertEqual(publish.historical_owner()["sha256"], publish.ORIGINAL_SHA256)
        self.assertEqual(self.observed["native"]["archive"], self.observed["native"]["archive"])
        self.assertEqual(self.observed["native"]["member"], "profile.o")
        self.assertEqual(self.observed["native"]["symbol"], native.SYMBOL)
        self.assertEqual(self.observed["native"]["undefined_imports"], ["abort","memset"])
        self.assertGreater(self.observed["native"]["relocations"], 0)

    def test_source_mutation_missing_and_noncanonical_mode(self):
        name = native.SOURCE; path = self.root / name
        with self.changed(name, self.raw[name] + b"\n"), self.assertRaises(ValueError):
            publish.verify_existing(self.root)
        path.unlink()
        with self.assertRaises(OSError):
            publish.verify_existing(self.root)
        path.write_bytes(self.raw[name]); path.chmod(0o600)
        with self.assertRaisesRegex(ValueError, "mode"):
            publish.verify_existing(self.root)

    def test_symlink_and_hardlink_source_refusals(self):
        name = native.PREFIX + "abi.h"; path = self.root / name
        path.unlink(); path.symlink_to(publish.ROOT / name)
        with self.assertRaisesRegex(ValueError, "linked"):
            publish.verify_existing(self.root)
        path.unlink(); path.write_bytes(self.raw[name])
        os.link(path, self.root / "second-name")
        with self.assertRaisesRegex(ValueError, "regular file"):
            publish.verify_existing(self.root)

    def test_literal_roster_omission_duplicate_and_publication_cycle(self):
        name = publish.LOADER; raw = self.raw[name]
        needle = ('    "' + native.PREFIX + 'abi.h",\n').encode()
        self.assertEqual(raw.count(needle), 1)
        for replacement in (b"", needle + needle,
                            needle + ('    "' + publish.OUTPUTS[0] + '",\n').encode()):
            with self.subTest(replacement=replacement), self.changed(name, raw.replace(needle, replacement)), self.assertRaises(ValueError):
                publish.verify_existing(self.root)

    def test_manifest_crlf_trailing_and_missing_source_refusals(self):
        name = publish.NATIVE + publish.MANIFEST; raw = self.raw[name]
        for changed in (raw.replace(b"\n", b"\r\n"), raw + b"\n", b"\n".join(raw.split(b"\n")[:-2]) + b"\n"):
            with self.subTest(raw=changed[:80]), self.changed(name, changed), self.assertRaises(ValueError):
                publish.verify_existing(self.root)

    def test_hex_uppercase_whitespace_odd_and_content_refusals(self):
        name = publish.NATIVE + publish.HEX; raw = self.raw[name]
        for changed in (raw.upper(), raw + b"\n", raw[:-1], b"00" + raw[2:]):
            with self.subTest(size=len(changed)), self.changed(name, changed), self.assertRaises(ValueError):
                publish.verify_existing(self.root)

    def test_self_consistent_archive_and_manifest_replacement_is_refused(self):
        hex_name, manifest_name = publish.NATIVE + publish.HEX, publish.NATIVE + publish.MANIFEST
        raw = bytearray(bytes.fromhex(self.raw[hex_name].decode())); raw[-1] ^= 1
        manifest = self.raw[manifest_name].replace(self.observed["native"]["archive"]["sha256"].encode(), native.identity(raw)["sha256"].encode(), 1)
        with self.changed(hex_name, raw.hex().encode()), self.changed(manifest_name, manifest), self.assertRaisesRegex(ValueError, "archive identity"):
            publish.verify_existing(self.root)

    def test_noncanonical_output_and_compiler_refuse_before_emission(self):
        with patch.object(native, "build", side_effect=AssertionError("producer must not execute")) as emit:
            with self.assertRaises(ValueError):
                publish.build(publish.ROOT / "unqualified-output")
            target = self.root / "existing"; target.mkdir()
            with self.assertRaises(ValueError):
                publish.build(target)
            linked = self.root / "alias"; linked.symlink_to(target, target_is_directory=True)
            with self.assertRaises(ValueError):
                publish.build(linked / "child")
            compiler = self.root / "bad-compiler"; compiler.write_bytes(b"not the sealed compiler")
            with self.assertRaisesRegex(ValueError, "compiler"):
                publish.build(self.root / "new-output", compiler)
            self.assertFalse((self.root / "new-output").exists())
            emit.assert_not_called()

    def test_final_verification_failure_rolls_back_both_products(self):
        baseline = publish.previous_files(self.root, publish.OUTPUTS)
        replacement = {name: b"replacement " + str(i).encode() for i, name in enumerate(publish.OUTPUTS)}
        def fail():
            raise ValueError("injected final verification failure")
        with self.assertRaisesRegex(ValueError, "final verification"):
            publish.install_files(self.root, replacement, baseline, fail)
        self.assertEqual({name: (self.root / name).read_bytes() for name in publish.OUTPUTS}, {name: row["raw"] for name, row in baseline.items()})
        self.assertEqual(publish.verify_existing(self.root), self.observed)

    def test_rollback_conflict_does_not_block_restoration_of_other_product(self):
        baseline = publish.previous_files(self.root, publish.OUTPUTS)
        replacement = {name: b"replacement " + str(i).encode() for i, name in enumerate(publish.OUTPUTS)}
        conflict = publish.OUTPUTS[-1]
        def fail():
            (self.root / conflict).write_bytes(b"concurrent owner bytes")
            raise ValueError("injected final conflict")
        with self.assertRaisesRegex(RuntimeError, "preserved conflicting paths"):
            publish.install_files(self.root, replacement, baseline, fail)
        self.assertEqual((self.root / conflict).read_bytes(), b"concurrent owner bytes")
        self.assertEqual((self.root / publish.OUTPUTS[0]).read_bytes(), baseline[publish.OUTPUTS[0]]["raw"])
        self.assertFalse(list((self.root / publish.NATIVE).glob(".profile-*")))

    def test_concurrent_baseline_change_refuses_before_writing(self):
        baseline = publish.previous_files(self.root, publish.OUTPUTS)
        first = publish.OUTPUTS[0]
        (self.root / first).write_bytes(b"concurrent owner bytes")
        with self.assertRaisesRegex(ValueError, "changed before install"):
            publish.install_files(self.root, {name: row["raw"] for name, row in baseline.items()}, baseline, lambda: None)
        self.assertEqual((self.root / first).read_bytes(), b"concurrent owner bytes")
        self.assertEqual((self.root / publish.OUTPUTS[1]).read_bytes(), baseline[publish.OUTPUTS[1]]["raw"])

    def test_output_mode_changes_are_rejected(self):
        for name in publish.OUTPUTS:
            with self.subTest(name=name):
                path = self.root / name
                path.chmod(0o600)
                with self.assertRaisesRegex(ValueError, "output modes"):
                    publish.verify_existing(self.root)
                path.chmod(0o644)

    def test_rollback_preserves_deleted_replaced_and_mode_changed_output(self):
        for action in ("delete", "replace", "mode"):
            with self.subTest(action=action):
                for name in publish.OUTPUTS:
                    path = self.root / name
                    if path.exists():
                        path.unlink()
                    path.write_bytes(self.raw[name]); path.chmod(0o644)
                baseline = publish.previous_files(self.root, publish.OUTPUTS)
                replacement = {name: b"replacement " + str(i).encode()
                               for i, name in enumerate(publish.OUTPUTS)}
                conflict = publish.OUTPUTS[-1]
                path = self.root / conflict
                def fail():
                    if action == "delete":
                        path.unlink()
                    elif action == "replace":
                        path.unlink(); path.write_bytes(replacement[conflict]); path.chmod(0o644)
                    else:
                        path.chmod(0o600)
                    raise ValueError("injected concurrent final change")
                with self.assertRaisesRegex(RuntimeError, "preserved conflicting paths"):
                    publish.install_files(self.root, replacement, baseline, fail)
                self.assertEqual((self.root / publish.OUTPUTS[0]).read_bytes(),
                                 baseline[publish.OUTPUTS[0]]["raw"])
                if action == "delete":
                    self.assertFalse(path.exists())
                else:
                    self.assertEqual(path.read_bytes(), replacement[conflict])
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600 if action == "mode" else 0o644)
                self.assertFalse(list((self.root / publish.NATIVE).glob(".profile-*")))

    def test_final_success_callback_cannot_hide_output_change(self):
        baseline = publish.previous_files(self.root, publish.OUTPUTS)
        replacement = {name: b"replacement " + str(i).encode()
                       for i, name in enumerate(publish.OUTPUTS)}
        conflict = publish.OUTPUTS[-1]
        def change():
            (self.root / conflict).write_bytes(b"concurrent success bytes")
        with self.assertRaisesRegex(RuntimeError, "preserved conflicting paths"):
            publish.install_files(self.root, replacement, baseline, change)
        self.assertEqual((self.root / conflict).read_bytes(), b"concurrent success bytes")
        self.assertEqual((self.root / publish.OUTPUTS[0]).read_bytes(),
                         baseline[publish.OUTPUTS[0]]["raw"])

    def test_absent_baseline_is_removed_after_verification_failure(self):
        for name in publish.OUTPUTS:
            (self.root / name).unlink()
        baseline = publish.previous_files(self.root, publish.OUTPUTS)
        replacement = {name: b"replacement " + str(i).encode()
                       for i, name in enumerate(publish.OUTPUTS)}
        def fail():
            raise ValueError("injected absent-baseline failure")
        with self.assertRaisesRegex(ValueError, "absent-baseline"):
            publish.install_files(self.root, replacement, baseline, fail)
        self.assertEqual(publish.previous_files(self.root, publish.OUTPUTS), baseline)

    def test_self_consistent_all_three_products_rejected_by_source_owned_pin(self):
        hex_name, manifest_name, binding_name = (publish.NATIVE + value for value in
            (publish.HEX, publish.MANIFEST, publish.BINDING))
        raw = bytearray(bytes.fromhex(self.raw[hex_name].decode())); raw[-1] ^= 1
        value = dict(self.observed["native"])
        value["archive"] = native.identity(raw)
        value["object"] = native.identity(native.archive_member(raw))
        manifest = self.raw[manifest_name]
        for field in ("archive", "object"):
            manifest = manifest.replace(self.observed["native"][field]["sha256"].encode(),
                                        value[field]["sha256"].encode(), 1)
        binding = publish.binding_bytes(value)
        with self.changed(hex_name, raw.hex().encode()), self.changed(manifest_name, manifest), self.changed(binding_name, binding), self.assertRaisesRegex(ValueError, "source-owned.*archive identity"):
            publish.verify_existing(self.root)


if __name__ == "__main__":
    unittest.main()
