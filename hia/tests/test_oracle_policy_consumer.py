"""Source, archive and transaction controls for ordinary Oracle policy selection."""
from __future__ import annotations

import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hia.platform.oracle_policy_consumer_v1 import publish as p


class OraclePolicyConsumerPublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = p.capture(p.ROOT, p.SOURCES)
        cls.caller = p.read_file(p.ROOT / p.CALLER)
        cls.loader = p.read_file(p.ROOT / p.LOADER)
        cls.archive = bytes.fromhex(p.read_file(p.ROOT / p.NATIVE / p.HEX).decode("ascii"))

    def test_complete_callable_sources_and_exact_loader_roster_are_bound(self):
        self.assertEqual(len(p.SOURCES), 23)
        self.assertEqual(p.source_names(), p.SOURCES)
        self.assertLessEqual(set(p.native.source_map()), set(p.SOURCES))
        self.assertFalse(set(p.SOURCES) & {p.NATIVE + n for n in p.OUTPUTS})

    def test_selected_wiring_restores_the_complete_original_oracle_crate(self):
        result = p.caller_contract(self.caller)
        self.assertEqual(result["restored_original_crate"], p.ORIGINAL_CRATE)
        self.assertEqual(result["original_declarations_sha256"], p.retained_id.native.ORIGINAL_DECLARATIONS)

    def test_modified_original_caller_or_missing_selection_is_refused(self):
        values = (
            self.caller.replace(b"policy_hia::validate(self)", b"Ok(())", 1),
            self.caller.replace(b"mod policy_hia;", b"mod foreign_policy;", 1),
            self.caller + b"\n",
            self.caller.replace(b"mod id_hia;", b"mod foreign;", 1),
            self.caller.replace(b"#[cfg(not(oracle_id_hia))]\n", b"", 1),
            self.caller.replace(b"const MAX_DEVIATION_BPS_CAP: u32 = 10_000;",
                                b"const MAX_DEVIATION_BPS_CAP: u32 = 10_001;", 1),
        )
        for raw in values:
            with self.subTest(identity=p.identity(raw)), self.assertRaises(ValueError):
                p.caller_contract(raw)

    def test_missing_duplicate_reordered_or_foreign_loader_source_is_refused(self):
        first, second = (n.encode() for n in p.SOURCES[:2])
        for raw in (
            self.loader.replace(b'"' + first + b'",', b"", 1),
            self.loader.replace(b'"' + first + b'",', b'"' + first + b'", "' + first + b'",', 1),
            self.loader.replace(first, b"temporary_first").replace(second, first).replace(b"temporary_first", second),
            self.loader.replace(first, b"foreign/input.rs", 1),
        ):
            with self.subTest(identity=p.identity(raw)), self.assertRaises(ValueError):
                p.loader_sources(raw)

    def test_adapter_body_is_not_replaceable_by_another_rust_parser(self):
        original = p.read_file
        def changed(path, *args, **kwargs):
            raw = original(path, *args, **kwargs)
            return raw + b"\n" if Path(path) == p.ROOT / p.ADAPTER else raw
        with mock.patch.object(p, "read_file", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "reviewed ordinary Oracle adapter changed"):
                p.source_names()

    def test_exact_native_archive_has_one_real_hia_export_and_no_imports(self):
        observed = p.inspect_archive(self.archive)
        self.assertEqual(observed["archive"], p.ARCHIVE)
        self.assertEqual(observed["symbol"], "trnm_oracle_policy_validate_v1")
        self.assertEqual(observed["member"], "oracle_policy.o")
        self.assertEqual(observed["undefined_imports"], [])
        self.assertEqual(observed["relocations"], 0)
        self.assertEqual(observed["text"]["sha256"],
                         "48923df4ce031d452d06fde18e3803e93397ac565b9b4b6130062b398dbfaac6")

    def test_changed_truncated_extended_or_relabelled_archive_is_refused(self):
        changed = bytearray(self.archive); changed[-1] ^= 1
        for raw in (bytes(changed), self.archive[:-1], self.archive + b"\n", b"!<arch>\n"):
            with self.subTest(identity=p.identity(raw)), self.assertRaises(ValueError):
                p.inspect_archive(raw)
            with self.subTest(manifest_identity=p.identity(raw)), self.assertRaises(ValueError):
                p.manifest_bytes(self.sources, raw)

    def test_manifest_has_exact_canonical_source_rows_and_fixed_compiler(self):
        actual = p.manifest_bytes(self.sources, self.archive)
        rows = actual.decode().splitlines()
        self.assertEqual(rows[:3], [
            "trnm-oracle-policy-selfhost-v1",
            "compiler " + p.COMPILER["sha256"],
            f"archive {p.ARCHIVE['bytes']} {p.ARCHIVE['sha256']}",
        ])
        self.assertEqual(len(rows), 26)
        self.assertTrue(actual.endswith(b"\n"))
        self.assertNotIn(b"\r", actual)
        for name, row in zip(p.SOURCES, rows[3:]):
            value = self.sources[name]
            self.assertEqual(row, f"source {value['bytes']} {value['sha256']} {name}")

    def test_malformed_source_identity_or_roster_is_refused(self):
        first = p.SOURCES[0]
        changed = copy.deepcopy(self.sources); changed.pop(first)
        with self.assertRaises(ValueError):
            p.manifest_bytes(changed, self.archive)
        for wrong in ({"bytes": True, "sha256": "0" * 64},
                      {"bytes": -1, "sha256": "0" * 64},
                      {"bytes": 1, "sha256": "A" * 64},
                      {"bytes": 1, "sha256": "0" * 64, "extra": 1}):
            changed = copy.deepcopy(self.sources); changed[first] = wrong
            with self.subTest(value=wrong), self.assertRaises(ValueError):
                p.manifest_bytes(changed, self.archive)

    def test_ordinary_reads_refuse_symlink_hardlink_and_oversized_inputs(self):
        with tempfile.TemporaryDirectory(prefix="oracle-policy-read-") as folder:
            root = Path(folder).resolve()
            source = root / "source"; source.write_bytes(b"original"); source.chmod(0o644)
            self.assertEqual(p.read_file(source), b"original")
            with self.assertRaises(ValueError):
                p.read_file(source, limit=7)
            linked = root / "linked"; linked.symlink_to(source)
            with self.assertRaises(ValueError):
                p.read_file(linked)
            peer = root / "peer"; os.link(source, peer)
            with self.assertRaises(ValueError):
                p.read_file(source)
            with self.assertRaises(ValueError):
                p.read_file(peer)

    def test_publication_installation_checks_exact_baseline_and_readback(self):
        with tempfile.TemporaryDirectory(prefix="oracle-policy-install-") as folder:
            root = Path(folder).resolve()
            (root / p.CRATE).mkdir(parents=True)
            self.assertFalse((root / p.NATIVE).exists())
            files = {p.NATIVE + p.MANIFEST: b"manifest\n", p.NATIVE + p.HEX: b"00"}
            absent = {name: None for name in files}
            validations = []
            def validated():
                observed = p.previous_files(root, files)
                validations.append(observed)
                return observed == files
            p.install_files(root, files, absent, validated)
            self.assertEqual(validations, [files])
            self.assertEqual(p.previous_files(root, files), files)
            for name in files:
                self.assertEqual((root / name).stat().st_mode & 0o777, 0o644)
            with self.assertRaisesRegex(ValueError, "publication changed before installation"):
                p.install_files(root, files, absent, validated)
            self.assertEqual(validations, [files])
            self.assertEqual(p.previous_files(root, files), files)
            changed = root / p.NATIVE / p.MANIFEST
            changed.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "publication output mode must be 0644"):
                p.install_files(root, files, files, validated)
            self.assertEqual(changed.stat().st_mode & 0o777, 0o600)
            self.assertEqual({name: (root / name).read_bytes() for name in files}, files)
            self.assertEqual(validations, [files])

    def test_partial_installation_restores_previous_outputs_without_temp_leaks(self):
        with tempfile.TemporaryDirectory(prefix="oracle-policy-rollback-") as folder:
            root = Path(folder).resolve()
            (root / p.NATIVE).mkdir(parents=True)
            before = {p.NATIVE + p.MANIFEST: b"old manifest\n", p.NATIVE + p.HEX: b"00"}
            after = {p.NATIVE + p.MANIFEST: b"new manifest\n", p.NATIVE + p.HEX: b"ff"}
            for name, raw in before.items():
                (root / name).write_bytes(raw); (root / name).chmod(0o644)
            original = os.replace
            calls = 0
            def fail_second(source, destination):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("injected second replacement failure")
                return original(source, destination)
            with mock.patch.object(p.os, "replace", side_effect=fail_second):
                with self.assertRaisesRegex(OSError, "second replacement"):
                    p.install_files(root, after, before, lambda: True)
            self.assertEqual(p.previous_files(root, before), before)
            self.assertEqual(sorted(path.name for path in (root / p.NATIVE).iterdir()),
                             sorted(p.OUTPUTS))
            def refuse_complete_readback():
                raise ValueError("injected final source readback refusal")
            with self.assertRaisesRegex(ValueError, "final source readback refusal"):
                p.install_files(root, after, before, refuse_complete_readback)
            self.assertEqual(p.previous_files(root, before), before)
            self.assertEqual(sorted(path.name for path in (root / p.NATIVE).iterdir()),
                             sorted(p.OUTPUTS))
            for name in before:
                self.assertEqual((root / name).stat().st_mode & 0o777, 0o644)
        with tempfile.TemporaryDirectory(prefix="oracle-policy-new-directory-rollback-") as folder:
            root = Path(folder).resolve()
            (root / p.CRATE).mkdir(parents=True)
            self.assertFalse((root / p.NATIVE).exists())
            absent = {name: None for name in after}
            with self.assertRaisesRegex(ValueError, "final source readback refusal"):
                p.install_files(root, after, absent, refuse_complete_readback)
            self.assertFalse((root / p.NATIVE).exists())


if __name__ == "__main__":
    unittest.main()
