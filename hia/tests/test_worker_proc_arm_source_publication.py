"""Boundary controls for the current-source ARM publisher; no simulated native qualification."""
import copy
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest import mock

from hia.platform.worker_proc_arm_source_v1 import publish as p


class ArmCurrentPublication(unittest.TestCase):
    def test_canonical_source_names(self):
        self.assertEqual(p.name("hia/src/worker_agent/proc_identity.hepta"),
                         "hia/src/worker_agent/proc_identity.hepta")
        for value in ("", "/a", "./a", "a//b", "a/../b", "a\\\\b", "a\n", "a\0"):
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                p.name(value)

    def test_duplicate_json_keys_refuse_at_any_depth(self):
        self.assertEqual(p.decode(b'{"a":{"b":1}}'), {"a": {"b": 1}})
        for raw in (b'{"a":1,"a":2}', b'{"a":{"b":1,"b":2}}'):
            with self.assertRaises(ValueError):
                p.decode(raw)

    def test_fresh_external_output_and_lexical_parent_refusal(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(p.fresh(root / "new"), root / "new")
            with self.assertRaises(ValueError):
                p.fresh(root)
            (root / "inner").mkdir()
            with self.assertRaises(ValueError):
                p.fresh(root / "inner" / ".." / "new")

    def test_output_inside_source_and_symlink_parent_refuse(self):
        with self.assertRaises(ValueError):
            p.fresh(p.ROOT / "uncreated-arm-publication")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "real").mkdir()
            (root / "link").symlink_to(root / "real", target_is_directory=True)
            with self.assertRaises(ValueError):
                p.fresh(root / "link" / "new")

    def test_source_hardlinks_and_symlinks_refuse(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source"
            source.write_bytes(b"complete")
            self.assertEqual(p.read(source)[0], b"complete")
            os.link(source, root / "alias")
            with self.assertRaises(ValueError):
                p.read(source)
            (root / "alias").unlink()
            (root / "link").symlink_to(source)
            with self.assertRaises(ValueError):
                p.read(root / "link")

    def test_exact_original_archive_and_co_mutation_refusal(self):
        prefix, manifest_name, encoded_name, *_ = p.retained.PROFILES["process"]
        manifest = p.decode(p.read(p.ROOT / (prefix + manifest_name))[0])
        encoded = p.read(p.ROOT / (prefix + encoded_name))[0]
        original = p.validate_archive("process", manifest, encoded, encoded)
        changed = bytearray(original)
        changed[-1] ^= 1
        changed_encoded = changed.hex().encode()
        with self.assertRaisesRegex(ValueError, "qualified unchanged ARM archive identity"):
            p.validate_archive("process", manifest, changed_encoded, encoded)
        altered_manifest = copy.deepcopy(manifest)
        altered_manifest["archive"] = p.identity(changed)
        with self.assertRaisesRegex(ValueError, "qualified unchanged ARM archive identity"):
            p.validate_archive("process", altered_manifest, changed_encoded, encoded)

    def test_all_nine_fixed_archives_reject_co_mutated_baselines(self):
        for profile, (prefix, manifest_name, encoded_name, *unused) in p.PROFILES.items():
            with self.subTest(profile=profile):
                manifest = p.decode(p.read(p.ROOT / (prefix + manifest_name))[0])
                encoded = p.read(p.ROOT / (prefix + encoded_name))[0]
                original = p.validate_archive(profile, manifest, encoded, encoded)
                self.assertEqual(p.identity(original), p.ARCHIVES[profile])
                changed = bytearray(original); changed[-1] ^= 1
                altered = copy.deepcopy(manifest); altered["archive"] = p.identity(changed)
                modified = changed.hex().encode()
                with self.assertRaisesRegex(ValueError, "qualified unchanged ARM archive identity"):
                    p.validate_archive(profile, altered, modified, modified)

    def test_installation_failure_restores_complete_thirty_file_roster(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            baseline, files = {}, {}
            for index, path in enumerate(p.OUTPUTS):
                old = ("old-" + str(index)).encode()
                p.put(root / path, old, 0o644)
                baseline[path] = (old, 0o644)
                files[path] = ("new-" + str(index)).encode()
            captured = {path: p.pin(root / path) for path in p.OUTPUTS}
            original_replace = p.os.replace
            calls = 0
            def fail_third(source, destination):
                nonlocal calls
                calls += 1
                if calls == 3:
                    raise OSError("actual installation refusal")
                return original_replace(source, destination)
            with mock.patch.object(p.os, "replace", side_effect=fail_third):
                with self.assertRaisesRegex(OSError, "actual installation refusal"):
                    p.install_files(root, files, baseline, captured)
            self.assertGreater(calls, 3)
            self.assertEqual({path: p.read(root / path) for path in p.OUTPUTS}, baseline)
            self.assertFalse(list(root.rglob(".proc-arm-*")))

    def test_exact_hex_encoding_and_manifest_encoding_identity(self):
        for profile, (prefix, manifest_name, encoded_name, *unused) in p.PROFILES.items():
            manifest = p.decode(p.read(p.ROOT / (prefix + manifest_name))[0])
            original = p.read(p.ROOT / (prefix + encoded_name))[0]
            for changed in (original.upper(), b" " + original, original + b"\n"):
                with self.subTest(profile=profile, encoding=p.identity(changed)):
                    self.assertEqual(bytes.fromhex(changed.decode()), bytes.fromhex(original.decode()))
                    altered = copy.deepcopy(manifest)
                    if profile in p.HEX_METADATA_PROFILES:
                        altered["archive_hex"] = p.identity(changed)
                    with self.assertRaisesRegex(ValueError, "qualified unchanged ARM archive identity"):
                        p.validate_archive(profile, altered, changed, original)
            altered = copy.deepcopy(manifest)
            altered["archive_hex"] = {"bytes": 0, "sha256": "0" * 64}
            with self.assertRaisesRegex(ValueError, "qualified unchanged ARM archive identity"):
                p.validate_archive(profile, altered, original, original)

    def test_real_source_unions_reject_deleted_rows_and_regenerated_bindings(self):
        captured = p.materialized_sources(p.ROOT)
        extra = p.physical_inputs(p.ROOT, captured)
        original_files = {path: p.read(p.ROOT / path)[0] for path in p.OUTPUTS}
        for profile, (prefix, manifest_name, encoded_name, binding_name, *unused) in p.PROFILES.items():
            with self.subTest(profile=profile):
                manifest = p.decode(original_files[prefix + manifest_name])
                for path in sorted(extra - set(manifest["sources"])):
                    raw, mode = p.read(p.ROOT / path)
                    manifest["sources"][path] = p.source_row(profile, raw, mode)
                manifest["sources"] = dict(sorted(manifest["sources"].items()))
                p.check_source_roster(profile, manifest["sources"])
                target = next(path for path in manifest["sources"]
                              if path.endswith(".hepta") and path not in extra)
                del manifest["sources"][target]
                manifest[p.FIELD] = {"physical_current_source_map": p.identity(p.encoded(manifest["sources"]))}
                altered = p.encoded(manifest)
                binding = p.typed(profile, manifest, altered, original_files)
                self.assertNotEqual(binding, original_files[prefix + binding_name])
                with self.assertRaisesRegex(ValueError, "complete independent ARM source-name roster"):
                    p.check_source_roster(profile, manifest["sources"])
                manifest["sources"]["hia/undeclared-arm-input.hepta"] = p.source_row(profile, b"", 0o644)
                with self.assertRaisesRegex(ValueError, "complete independent ARM source-name roster"):
                    p.check_source_roster(profile, manifest["sources"])

    @staticmethod
    def installation_fixture(root):
        baseline, files = {}, {}
        for index, path in enumerate(p.OUTPUTS):
            old = ("old-" + str(index)).encode()
            p.put(root / path, old, 0o644)
            baseline[path] = (old, 0o644)
            files[path] = ("new-" + str(index)).encode()
        captured = {path: p.pin(root / path) for path in p.OUTPUTS}
        return baseline, files, captured

    def test_final_validation_failure_rolls_back_all_thirty_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            baseline, files, captured = self.installation_fixture(root)
            def refuse_final():
                self.assertEqual({path: p.read(root / path) for path in p.OUTPUTS},
                                 {path: (raw, 0o644) for path, raw in files.items()})
                raise ValueError("whole publication verification refused")
            with self.assertRaisesRegex(ValueError, "whole publication verification refused"):
                p.install_files(root, files, baseline, captured, validate=refuse_final)
            self.assertEqual({path: p.read(root / path) for path in p.OUTPUTS}, baseline)
            self.assertFalse(list(root.rglob(".proc-arm-*")))

    def test_rollback_restores_other_outputs_after_deleted_replaced_or_chmod_conflict(self):
        for operation in ("delete", "replace", "chmod"):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                baseline, files, captured = self.installation_fixture(root)
                conflict = p.OUTPUTS[1]
                original_replace = p.os.replace
                calls = 0
                def fail_after_conflict(source, destination):
                    nonlocal calls
                    calls += 1
                    if calls == 3:
                        if operation == "delete":
                            (root / conflict).unlink()
                        elif operation == "replace":
                            foreign = root / "foreign-output"
                            foreign.write_bytes(b"foreign retained output")
                            foreign.chmod(0o644)
                            original_replace(foreign, root / conflict)
                        else:
                            (root / conflict).chmod(0o600)
                        raise OSError("installation refused after concurrent conflict")
                    return original_replace(source, destination)
                with mock.patch.object(p.os, "replace", side_effect=fail_after_conflict):
                    with self.assertRaisesRegex(OSError, "installation refused after concurrent conflict") as failure:
                        p.install_files(root, files, baseline, captured)
                self.assertIn("ARM rollback conflicts preserved", "\n".join(failure.exception.__notes__))
                for path in p.OUTPUTS:
                    if path != conflict:
                        self.assertEqual(p.read(root / path), baseline[path])
                if operation == "delete":
                    self.assertFalse((root / conflict).exists())
                elif operation == "replace":
                    self.assertEqual(p.read(root / conflict), (b"foreign retained output", 0o644))
                else:
                    self.assertEqual(p.read(root / conflict), (files[conflict], 0o600))
                self.assertFalse(list(root.rglob(".proc-arm-*")))

    def test_timeout_reaps_descendant_that_ignores_sigterm(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            child_code = "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);print('ready',flush=True);time.sleep(30)"
            leader_code = (
                "import pathlib,subprocess,sys,time;"
                "child=subprocess.Popen([sys.executable,'-c'," + repr(child_code) + "],stdout=subprocess.PIPE,text=True);"
                "assert child.stdout.readline().strip()=='ready';"
                "pathlib.Path('child.pid').write_text(str(child.pid));time.sleep(30)")
            report = {"commands": []}
            runner = p.Commands(root, dict(os.environ), report)
            with self.assertRaisesRegex(ValueError, "actual ARM command failed"):
                runner("stubborn-descendant", [sys.executable, "-c", leader_code], cwd=root, timeout=1)
            child = int((root / "child.pid").read_text())
            row = report["commands"][0]
            self.assertTrue(row["timed_out"])
            self.assertTrue(row["group_cleanup_complete"])
            self.assertIsNone(row["cleanup_error"])
            self.assertIn(child, [value["pid"] for value in row["reaped_descendants"]])
            self.assertFalse(Path("/proc", str(child)).exists())
            self.assertEqual(p.decode(p.read(root / "commands/stubborn-descendant/command.json")[0]), row)

    def test_exact_nine_legacy_reports_and_nine_carriers_thirty_outputs(self):
        self.assertEqual(len(p.REPORTS), 9)
        self.assertEqual(len(p.OUTPUTS), 30)
        self.assertEqual(len(set(p.OUTPUTS)), 30)
        self.assertEqual(set(p.ORDER), set(p.PROFILES))
        self.assertEqual(len(p.PROFILES), 9)
        self.assertEqual(sum(path.endswith(".hex") for path in p.OUTPUTS), 9)
        self.assertLess(p.ORDER.index("shell_leaf"), p.ORDER.index("decisions"))
        self.assertLess(p.ORDER.index("ack"), p.ORDER.index("log"))

    @staticmethod
    def original_snapshot_member():
        prefix, unused_manifest, encoded_name, *unused = p.PROFILES["snapshot"]
        archive = bytes.fromhex(p.read(p.ROOT / (prefix + encoded_name))[0].decode())
        offset = 8
        while offset < len(archive):
            header = archive[offset:offset + 60]
            size = int(header[48:58])
            if header[:16].strip() == b"snapshot-v3.o/":
                return archive[offset + 60:offset + 60 + size]
            offset += 60 + size + size % 2
        raise AssertionError("fixed original Snapshot member missing")

    def test_fixed_snapshot_layout_roundtrip_and_all_payloads(self):
        packed = self.original_snapshot_member()
        self.assertEqual(p.identity(packed), p.snapshot.MEMBERS["snapshot-v3.o"])
        padded = p.snapshot_layout(packed, packed=False)
        self.assertEqual(p.identity(padded), p.SNAPSHOT_PADDED_OWNER)
        self.assertEqual(padded[3192:4096], b"\0" * 904)
        self.assertEqual(p.snapshot_layout(padded, packed=True), packed)
        unused_h0, before, symbols0, relocations0 = p.snapshot.native.elf(padded)
        unused_h1, after, symbols1, relocations1 = p.snapshot.native.elf(packed)
        self.assertEqual(symbols0, symbols1)
        self.assertEqual(relocations0, relocations1)
        for name, section in before.items():
            other = after[name]
            self.assertEqual(padded[section["offset"]:section["offset"] + section["size"]],
                             packed[other["offset"]:other["offset"] + other["size"]])

    def test_snapshot_layout_refuses_mutated_headers_padding_payload_and_extent(self):
        packed = self.original_snapshot_member()
        padded = p.snapshot_layout(packed, packed=False)
        for raw, target in ((packed, False), (padded, True)):
            offsets = (0, 40, 64, 3192, 4095, 4096, len(raw) - 1)
            for offset in offsets:
                changed = bytearray(raw); changed[offset] ^= 1
                with self.subTest(bytes=len(raw), offset=offset), self.assertRaisesRegex(
                        ValueError, "exact fixed Snapshot layout input"):
                    p.snapshot_layout(bytes(changed), packed=target)
            for changed in (raw[:-1], raw + b"\0"):
                with self.assertRaisesRegex(ValueError, "exact fixed Snapshot layout input"):
                    p.snapshot_layout(changed, packed=target)
        for raw, target in ((packed, True), (padded, False), (packed, 0), (padded, 1)):
            with self.assertRaisesRegex(ValueError, "exact fixed Snapshot layout input"):
                p.snapshot_layout(raw, packed=target)

    def test_real_command_retains_failure_streams(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            report = {"commands": []}
            runner = p.Commands(out, dict(os.environ), report)
            with self.assertRaisesRegex(ValueError, "actual ARM command failed"):
                runner("refusal", [sys.executable, "-c",
                                  "import sys;print('retained refusal');sys.exit(7)"], cwd=out)
            self.assertEqual(report["commands"][0]["returncode"], 7)
            self.assertFalse(report["commands"][0]["timed_out"])
            self.assertEqual(p.read(out / "commands/refusal/stdout.raw")[0], b"retained refusal\n")
            self.assertEqual(p.decode(p.read(out / "commands/refusal/command.json")[0]),
                             report["commands"][0])

    def test_real_owned_timeout_is_reaped_and_retained(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            report = {"commands": []}
            runner = p.Commands(out, dict(os.environ), report)
            with self.assertRaisesRegex(ValueError, "actual ARM command failed"):
                runner("timeout", [sys.executable, "-c", "import time;time.sleep(30)"],
                       cwd=out, timeout=0.1)
            row = report["commands"][0]
            self.assertTrue(row["timed_out"])
            self.assertIsInstance(row["returncode"], int)
            self.assertLess(row["returncode"], 0)
            self.assertEqual(p.decode(p.read(out / "commands/timeout/command.json")[0]), row)


if __name__ == "__main__":
    unittest.main()
