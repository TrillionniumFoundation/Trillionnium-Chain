"""Source binding and negative controls for the retained active audit oracle."""
from hashlib import sha256
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as reference


class AuditOriginalRecovery(unittest.TestCase):
    def setUp(self):
        self.active = (reference.ROOT / reference.AUDIT).read_bytes()
        self.original = reference.read_original_audit()

    def assert_mutation_refuses(self, before, after):
        changed = self.active.replace(before, after, 1)
        self.assertNotEqual(changed, self.active)
        with self.assertRaises(ValueError):
            reference.recover_original_audit(changed)

    def test_exact_whole_file_and_original_converter_are_retained(self):
        self.assertEqual(len(self.original), 21031)
        self.assertEqual(sha256(self.original).hexdigest(), reference.ORIGINAL_SHA256)
        self.assertEqual(reference.recover_original_audit(self.original), self.original)
        self.assertEqual(reference.recover_original_audit(self.active), self.original)
        converter = reference.converter_block(self.original)
        self.assertEqual(len(converter), 2434)
        self.assertEqual(sha256(converter).hexdigest(), reference.CONVERTER_SHA256)
        self.assertEqual(converter.count(b"rec.status"), 1)
        self.assertIn(b"status: rec.status.clone(),", converter)
        self.assertNotIn(b"trnm_worker_task_state_boundary", converter)

    def test_current_cli_reaches_selected_native_conversion(self):
        directory = reference.ROOT / reference.AUDIT
        main = (directory.parent / "main.rs").read_bytes()
        dispatch = (directory.parent / "dispatch.rs").read_bytes()
        self.assertEqual(main.count(b"\nmod audit;\n"), 1)
        self.assertIn(b"use audit::{handle_export_audit, handle_query_audit};", main)
        self.assertIn(b"Command::ExportAudit {\n            ingress_file,\n"
                      b"            output_file,\n"
                      b"        } => handle_export_audit(ingress_file, output_file)?,", dispatch)
        self.assertIn(b"exports.push(to_enterprise_audit_export(rec));", self.active)
        dispatcher = reference.converter_block(self.active)
        self.assertIn(b"#[cfg(worker_decisions_hia)]\n    {\n"
                      b"        to_enterprise_audit_export_selected(rec)\n    }", dispatcher)
        selected = reference.converter_block(
            self.active, b"fn to_enterprise_audit_export_selected(")
        self.assertEqual(selected.count(
            b"trnm_worker_task_state_boundary::audit_reputation::project(rec.reputation_delta)"), 1)
        self.assertNotIn(b"reputation_signal_from_delta", selected)
        binding = reference.original_audit_binding()
        self.assertEqual(binding["active_file_sha256"], sha256(self.active).hexdigest())
        self.assertEqual(binding["selected_region_bytes"], reference.SELECTED_BYTES)

    def test_retained_original_and_status_dependency_mutations_refuse(self):
        for before, after in (
            (b"rec.reputation_delta.and_then(reputation_signal_from_delta)",
             b"None.and_then(reputation_signal_from_delta)"),
            (b"status: rec.status.clone(),", b"status: rec.request_id.clone(),"),
        ):
            with self.subTest(before=before):
                self.assert_mutation_refuses(before, after)

    def test_selected_dispatch_native_input_output_and_test_mutations_refuse(self):
        for before, after in (
            (b"        to_enterprise_audit_export_selected(rec)\n",
             b"        to_enterprise_audit_export_original(rec)\n"),
            (b"audit_reputation::project(rec.reputation_delta)",
             b"audit_reputation::project(None)"),
            (b"reputation_tier: reputation.map(|value| value.tier),",
             b"reputation_tier: reputation.map(|value| value.rank_ordinal),"),
            (b"let selected = to_enterprise_audit_export(rec);",
             b"let selected = to_enterprise_audit_export_original(rec);"),
        ):
            with self.subTest(before=before):
                self.assert_mutation_refuses(before, after)

    def test_actual_export_caller_and_unrelated_helpers_mutations_refuse(self):
        self.assert_mutation_refuses(
            b"exports.push(to_enterprise_audit_export(rec));",
            b"exports.push(to_enterprise_audit_export_original(rec));")
        self.assert_mutation_refuses(
            b"pub(crate) fn normalized_schema_version(",
            b"pub(crate) fn changed_schema_version(")

    def test_missing_duplicate_boundary_cfg_rename_and_tail_refuse(self):
        for changed in (
            self.active.replace(reference.REGION_END, b"", 1),
            reference.ORIGINAL_DECLARATION + self.active,
            self.active + reference.REGION_END,
            self.active.replace(reference.RETAINED_DECLARATION,
                                reference.CFG + b"fn changed_original(", 1),
            self.active.replace(reference.SELECTED_IMPORTS,
                                reference.ORIGINAL_IMPORTS, 1),
            self.active + b"\n// unreviewed suffix\n",
            self.original + b"\n",
        ):
            with self.subTest(identity=sha256(changed).hexdigest()), self.assertRaises(ValueError):
                reference.recover_original_audit(changed)

    def test_missing_symlink_and_hardlinked_sources_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            actual = Path(directory) / "audit.rs"
            with self.assertRaises(ValueError):
                reference.read_original_audit(actual)
            actual.write_bytes(self.active)
            self.assertEqual(reference.read_original_audit(actual), self.original)
            linked = Path(directory) / "symlink.rs"
            linked.symlink_to(actual)
            with self.assertRaises(ValueError):
                reference.read_original_audit(linked)
            hardlink = Path(directory) / "hardlink.rs"
            os.link(actual, hardlink)
            for path in (actual, hardlink):
                with self.assertRaises(ValueError):
                    reference.read_original_audit(path)

    def test_preselection_reads_verified_original_before_native_work(self):
        from hia.tests import test_worker_audit_export_preselection as preselection

        class ReachedNative(Exception):
            pass

        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            binary = directory / "worker"
            binary.write_bytes(b"source-guard-test executable identity")
            audit = directory / "audit.rs"
            build = {"repository_inputs": {},
                     "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule", side_effect=ReachedNative) as native:
                for raw in (self.original, self.active):
                    audit.write_bytes(raw)
                    with self.assertRaises(ReachedNative):
                        preselection.observe_original(binary, build, directory)
                self.assertEqual(native.call_count, 2)
                native.reset_mock()
                audit.write_bytes(self.active.replace(
                    b"audit_reputation::project(rec.reputation_delta)",
                    b"audit_reputation::project(None)", 1))
                with self.assertRaises(ValueError):
                    preselection.observe_original(binary, build, directory)
                native.assert_not_called()

    def test_preselection_keeps_independent_status_copy_guard(self):
        from hia.tests import test_worker_audit_export_preselection as preselection

        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            binary = directory / "worker"
            binary.write_bytes(b"source-guard-test executable identity")
            build = {"repository_inputs": {},
                     "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            for before, after in (
                (b"status: rec.status.clone(),", b"status: rec.request_id.clone(),"),
                (b"status: rec.status.clone(),", b"status: rec.status.clone() + &rec.status,"),
            ):
                changed = self.original.replace(before, after, 1)
                self.assertNotEqual(changed, self.original)
                with patch.object(preselection, "original_inputs", return_value={}), \
                        patch.object(preselection, "read_original_audit", return_value=changed), \
                        patch.object(preselection, "NativeModule") as native:
                    with self.assertRaisesRegex(AssertionError, "new dependency on status"):
                        preselection.observe_original(binary, build, directory)
                    native.assert_not_called()


if __name__ == "__main__":
    unittest.main()
