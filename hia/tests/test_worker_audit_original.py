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

    def markdown_mutation(self, before, after):
        start, end = reference.markdown_selected_region(self.active)
        region = self.active[start:end]
        self.assertIn(before, region)
        changed = region.replace(before, after, 1)
        self.assertNotEqual(changed, region)
        return self.active[:start] + changed + self.active[end:]

    def test_markdown_outer_inverse_restores_exact_parent_before_original(self):
        parent = reference.recover_markdown_parent(self.active)
        self.assertEqual(len(parent), 26941)
        self.assertEqual(sha256(parent).hexdigest(),
                         "cf060e64a060c087d9822bba5e9ac58e265e07477bdef3bfc33a990a8a059429")
        self.assertEqual(reference.recover_markdown_parent(parent), parent)
        self.assertEqual(reference.recover_original_audit(parent), self.original)
        escape = reference.converter_block(parent, reference.MARKDOWN_ESCAPE_DECLARATION)
        renderer = reference.converter_block(parent, reference.MARKDOWN_DECLARATION)
        self.assertEqual(len(escape), 164)
        self.assertEqual(sha256(escape).hexdigest(),
                         "f23d3682848c8275885ac57732529d958a1a8b4af0f590ac5f672e4cc3b964e7")
        self.assertEqual(len(renderer), 2186)
        self.assertEqual(sha256(renderer).hexdigest(),
                         "e6ec7ecd2aab6ffd26473be291c3cb37cb646da2047456be796293783ec4b33a")
        self.assertEqual(escape, reference.converter_block(
            self.original, reference.MARKDOWN_ESCAPE_DECLARATION))
        self.assertEqual(renderer, reference.converter_block(
            self.original, reference.MARKDOWN_DECLARATION))
        self.assertNotIn(b"native::", renderer)

    def test_current_cli_materializes_selected_native_markdown_before_single_write(self):
        selected = reference.converter_block(self.active, reference.MARKDOWN_SELECTED_DECLARATION)
        for required in (
            b"use trnm_worker_task_state_boundary::audit_markdown::{",
            b"native::table_token(TableToken::Header)",
            b"native::table_token(TableToken::TaskId(rec.task_id))",
            b"native::append_cell(&mut output, Some(rec.request_id.as_str()))",
            b"native::append_cell(&mut output, text)",
            b"native::reputation_tail(ReputationFields {",
            b"rank_ordinal: rec.reputation_rank_ordinal,",
            b"gap_bps_from_best: rec.reputation_gap_bps_from_best,",
            b"String::from_utf8(output)",
        ):
            self.assertEqual(selected.count(required), 1)
        for forbidden in (b"render_enterprise_audit_markdown_original(", b"markdown_escape(",
                          b"format!(", b"write_all(", b"fs::"):
            self.assertNotIn(forbidden, selected)
        default = reference.converter_block(
            self.active, b"#[cfg(not(worker_decisions_hia))]\n" + reference.MARKDOWN_DECLARATION)
        self.assertIn(b"render_enterprise_audit_markdown_original(exports)", default)
        handler = reference.converter_block(self.active, reference.MARKDOWN_REGION_END)
        create = b"let mut file = fs::File::create(&output_file)?;"
        write = b"file.write_all(render_enterprise_audit_markdown(&exports).as_bytes())?;"
        index = b"let index = build_audit_export_index(&exports);"
        self.assertEqual(handler.count(write), 1)
        self.assertLess(handler.index(create), handler.index(write))
        self.assertLess(handler.index(write), handler.index(index))
        binding = reference.original_audit_binding()
        self.assertEqual(binding["markdown_parent_file_sha256"], reference.MARKDOWN_PARENT_SHA256)
        self.assertEqual(binding["markdown_selected_region_bytes"], 11343)
        self.assertEqual(binding["markdown_selected_region_sha256"],
                         reference.MARKDOWN_SELECTED_SHA256)

    def test_markdown_selected_tokens_cells_numbers_and_tests_mutations_refuse(self):
        for before, after in (
            (b"native::table_token(TableToken::Header)",
             b"native::table_token(TableToken::RowEnd)"),
            (b"native::table_token(TableToken::TaskId(rec.task_id))",
             b"native::table_token(TableToken::TaskId(0))"),
            (b"native::append_cell(&mut output, text)",
             b"native::append_cell(&mut output, None)"),
            (b"rank_ordinal: rec.reputation_rank_ordinal,",
             b"rank_ordinal: rec.reputation_tier,"),
            (b"gap_bps_from_best: rec.reputation_gap_bps_from_best,",
             b"gap_bps_from_best: rec.reputation_delta,"),
            (b"output.extend_from_slice(&row_end);", b"output.clear();"),
            (b"assert_eq!(selected, render_enterprise_audit_markdown_original(records));",
             b"assert_eq!(selected, selected);"),
        ):
            with self.subTest(before=before), self.assertRaises(ValueError):
                reference.recover_original_audit(self.markdown_mutation(before, after))

    def test_markdown_retained_renderer_escape_and_cfg_mutations_refuse(self):
        for before, after in (
            (b'.unwrap_or("-")', b'.unwrap_or("?")'),
            (b"        out.push_str(&row);", b'        out.push_str("");'),
            (reference.MARKDOWN_RETAINED_SIGNATURE,
             reference.MARKDOWN_RETAINED_SIGNATURE.replace(b"exports:", b"changed:")),
            (reference.MARKDOWN_REGION_START, reference.MARKDOWN_ESCAPE_DECLARATION),
            (reference.MARKDOWN_SELECTED_DECLARATION,
             b"#[cfg(not(worker_decisions_hia))]\n" + reference.MARKDOWN_DECLARATION),
        ):
            with self.subTest(before=before), self.assertRaises(ValueError):
                reference.recover_original_audit(self.markdown_mutation(before, after))

    def test_markdown_selected_region_missing_duplicate_and_suffix_refuse(self):
        start, end = reference.markdown_selected_region(self.active)
        region = self.active[start:end]
        for replacement in (b"", region + region, region + b"// unreviewed Markdown bytes\n",
                            region[:-1]):
            changed = self.active[:start] + replacement + self.active[end:]
            self.assertNotEqual(changed, self.active)
            with self.subTest(identity=sha256(changed).hexdigest()), self.assertRaises(ValueError):
                reference.recover_original_audit(changed)

    def test_markdown_binding_refuses_parent_rollback(self):
        parent = reference.recover_markdown_parent(self.active)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit = root / reference.AUDIT
            audit.parent.mkdir(parents=True)
            audit.write_bytes(self.active)
            self.assertEqual(reference.original_audit_binding(root)["active_file_sha256"],
                             sha256(self.active).hexdigest())
            # The parent remains a valid old oracle, but cannot certify this
            # batch's actual selected Markdown consumer as present.
            audit.write_bytes(parent)
            self.assertEqual(reference.read_original_audit(audit), self.original)
            with self.assertRaisesRegex(ValueError, "Markdown region boundary differs"):
                reference.original_audit_binding(root)

    def test_markdown_extractors_recover_original_before_selected_mutation_or_tools(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells

        fixture = scope.active_fixture()
        for declaration in (reference.MARKDOWN_ESCAPE_DECLARATION, reference.MARKDOWN_DECLARATION):
            self.assertEqual(reference.converter_block(fixture, declaration),
                             reference.converter_block(self.original, declaration))
        self.assertNotIn(b"trnm_worker_task_state_boundary", fixture)
        changed = self.markdown_mutation(b"native::append_cell(&mut output, text)",
                                        b"native::append_cell(&mut output, None)")
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Markdown region bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), \
                    patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Markdown region bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()


class AuditSelectionRecovery(unittest.TestCase):
    def setUp(self):
        self.active = (reference.ROOT / reference.AUDIT).read_bytes()

    def test_selection_outer_inverse_restores_exact_markdown_parent_and_original_chain(self):
        parent = reference.recover_selection_parent(self.active)
        self.assertEqual(len(parent), 35932)
        self.assertEqual(sha256(parent).hexdigest(),
                         "1959962b00a68ad12ff5e40c022c6cfb8e9cc2bda8278cc11b0b29cc759b79ec")
        self.assertEqual(reference.recover_selection_parent(parent), parent)
        self.assertEqual(reference.recover_markdown_parent(self.active),
                         reference.recover_markdown_parent(parent))
        self.assertEqual(reference.recover_original_audit(self.active),
                         reference.recover_original_audit(parent))
        start, end = reference.selection_selected_region(self.active)
        self.assertEqual(end - start, 12482)
        self.assertEqual(sha256(self.active[start:end]).hexdigest(),
                         reference.SELECTION_SELECTED_SHA256)
        handler = reference.converter_block(parent, reference.SELECTION_REGION_START) + b"\n"
        self.assertEqual(len(handler), 1584)
        self.assertEqual(sha256(handler).hexdigest(), reference.SELECTION_ORIGINAL_SHA256)

    def test_selection_caller_finishes_full_load_and_collection_before_output_side_effects(self):
        handler = reference.converter_block(self.active, reference.SELECTION_REGION_START)
        operations = (b"let records = load_ingress_records(&ingress_file)?;",
                      b"let exports = collect_audit_exports(records)?;",
                      b"fs::create_dir_all(parent)?;",
                      b"let mut file = fs::File::create(&output_file)?;",
                      b"file.write_all(render_enterprise_audit_markdown(&exports).as_bytes())?;",
                      b"let index = build_audit_export_index(&exports);",
                      b"fs::write(&index_file, serde_json::to_string_pretty(&index)?)?;")
        self.assertEqual([handler.count(operation) for operation in operations], [1] * len(operations))
        positions = [handler.index(operation) for operation in operations]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn(b"matches!", handler)
        self.assertNotIn(b"RequestStatus", handler)

    def test_selection_dispatch_sends_every_raw_status_before_conversion(self):
        dispatch = reference.converter_block(self.active, b"fn collect_audit_exports(")
        self.assertIn(b"#[cfg(worker_decisions_hia)]\n    {\n"
                      b"        collect_audit_exports_selected(records)\n    }", dispatch)
        self.assertIn(b"#[cfg(not(worker_decisions_hia))]\n    {\n"
                      b"        Ok(collect_audit_exports_original(records))\n    }", dispatch)
        selected = reference.converter_block(self.active, b"fn collect_audit_exports_selected(")
        inputs = b"records.iter().map(|rec| rec.status.as_str()).collect()"
        native = b"trnm_worker_task_state_boundary::audit_selection::select_statuses(&statuses)"
        output = b"for (rec, selected) in records.iter().zip(selection)"
        conversion = b"exports.push(to_enterprise_audit_export(rec));"
        self.assertEqual([selected.count(value) for value in (inputs, native, output, conversion)],
                         [1, 1, 1, 1])
        self.assertLess(selected.index(inputs), selected.index(native))
        self.assertLess(selected.index(native), selected.index(output))
        self.assertLess(selected.index(output), selected.index(conversion))
        for forbidden in (b"matches!", b"RequestStatus", b".filter(", b".trim(",
                          b"collect_audit_exports_original(", b".len() >", b"fs::"):
            self.assertNotIn(forbidden, selected)

    def test_selection_selected_caller_mask_retained_loop_and_test_mutations_refuse(self):
        start, end = reference.selection_selected_region(self.active)
        region = self.active[start:end]
        mutations = (
            (reference.SELECTION_CALL, b"    let exports = collect_audit_exports(Vec::new())?;\n\n"),
            (b"collect_audit_exports_selected(records)", b"collect_audit_exports_selected(Vec::new())"),
            (b"rec.status.as_str()).collect()", b"rec.request_id.as_str()).collect()"),
            (b"select_statuses(&statuses)", b"select_statuses(&[])"),
            (b"records.iter().zip(selection)", b"records.iter().rev().zip(selection)"),
            (b"        if selected {", b"        if !selected {"),
            (b'"reveal_submitted" | "rejected" | "failed_submission" | "failed_adapter"',
             b'"reveal_submitted" | "Rejected" | "failed_submission" | "failed_adapter"'),
            (b"assert_eq!(selected, original);", b"assert_eq!(selected, selected);"),
            (b"native_calls + 1", b"native_calls + 0"),
            (b"for bytes in [(1 << 20) + 1, (17 << 20) + 1]",
             b"for bytes in [(1 << 10) + 1, (17 << 10) + 1]"),
        )
        for before, after in mutations:
            self.assertIn(before, region)
            changed = self.active[:start] + region.replace(before, after, 1) + self.active[end:]
            with self.subTest(before=before), self.assertRaisesRegex(
                    ValueError, "Selected audit selection region bytes differ"):
                reference.recover_original_audit(changed)

    def test_selection_missing_duplicate_cfg_signature_boundary_and_suffix_refuse(self):
        start, end = reference.selection_selected_region(self.active)
        region = self.active[start:end]
        candidates = (
            self.active[:start] + self.active[end:],
            self.active[:start] + region + region + self.active[end:],
            self.active.replace(reference.SELECTION_RETAINED_DECLARATION,
                                b"fn collect_audit_exports_original(", 1),
            self.active.replace(reference.SELECTION_RETAINED_SIGNATURE,
                                reference.SELECTION_RETAINED_SIGNATURE.replace(b"records:", b"other:"), 1),
            self.active + reference.SELECTION_REGION_END,
            self.active[:end] + b"// unreviewed selector bytes\n" + self.active[end:],
            self.active + b"\n// unreviewed suffix\n",
        )
        for changed in candidates:
            self.assertNotEqual(changed, self.active)
            with self.subTest(identity=sha256(changed).hexdigest()), self.assertRaises(ValueError):
                reference.recover_original_audit(changed)

    def test_selection_binding_rejects_markdown_parent_rollback(self):
        parent = reference.recover_selection_parent(self.active)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit = root / reference.AUDIT
            audit.parent.mkdir(parents=True)
            audit.write_bytes(self.active)
            binding = reference.original_audit_binding(root)
            self.assertEqual(binding["selection_parent_file_bytes"], 35932)
            self.assertEqual(binding["selection_parent_file_sha256"], reference.SELECTION_PARENT_SHA256)
            self.assertEqual(binding["original_selection_filter_bytes"], 288)
            self.assertEqual(binding["selection_selected_region_bytes"], 12482)
            audit.write_bytes(parent)
            self.assertEqual(reference.read_original_audit(audit), reference.recover_original_audit(parent))
            with self.assertRaisesRegex(ValueError, "Selected audit selection region bytes differ"):
                reference.original_audit_binding(root)



class AuditDisplayRecovery(unittest.TestCase):
    def setUp(self):
        self.active = (reference.ROOT / reference.AUDIT).read_bytes()
        self.parent = reference.recover_display_parent(self.active)
        self.original = reference.recover_original_audit(self.active)

    def display_mutation(self, before, after):
        start, end = reference.display_selected_region(self.active)
        region = self.active[start:end]
        self.assertIn(before, region)
        changed = region.replace(before, after, 1)
        self.assertNotEqual(changed, region)
        return self.active[:start] + changed + self.active[end:]

    def test_display_inverse_restores_exact_selection_parent_and_every_original_layer(self):
        self.assertEqual(len(self.active), 57890)
        self.assertEqual(sha256(self.active).hexdigest(), reference.DISPLAY_ACTIVE_SHA256)
        self.assertEqual(len(self.parent), 46830)
        self.assertEqual(sha256(self.parent).hexdigest(),
                         "d2c368c98b4d7ce4bf942bc1ab13272d6a86d4bbf7536e789f16140bf47c6c15")
        self.assertEqual(reference.recover_display_parent(self.parent), self.parent)
        self.assertEqual(reference.recover_selection_parent(self.active),
                         reference.recover_selection_parent(self.parent))
        self.assertEqual(reference.recover_markdown_parent(self.active),
                         reference.recover_markdown_parent(self.parent))
        self.assertEqual(reference.recover_original_audit(self.parent), self.original)
        self.assertEqual(len(self.original), 21031)
        self.assertEqual(sha256(self.original).hexdigest(), reference.ORIGINAL_SHA256)
        for locate in (reference.markdown_selected_region, reference.selection_selected_region):
            start, end = locate(self.active)
            old_start, old_end = locate(self.parent)
            self.assertEqual(self.active[start:end], self.parent[old_start:old_end])
        self.assertEqual(reference.converter_block(self.active, reference.RETAINED_DECLARATION),
                         reference.converter_block(self.parent, reference.RETAINED_DECLARATION))
        start, end = reference.display_schema_region(self.active)
        schema = self.active[start + len(reference.CFG):end]
        self.assertEqual(len(schema), 452)
        self.assertEqual(schema, reference.converter_block(
            self.parent, reference.DISPLAY_SCHEMA_DECLARATION) + b"\n")
        start, end = reference.display_selected_region(self.active)
        self.assertEqual(end - start, 3007)
        start, end = reference.display_tests_region(self.active)
        self.assertEqual(end - start, 10481)
        self.assertEqual(end, len(self.active))
        reference.selected_region(self.parent)

    def test_current_display_projects_all_original_fields_before_derived_provenance(self):
        start, end = reference.display_selected_region(self.active)
        selected = self.active[start:end]
        self.assertEqual(selected.count(
            b"use trnm_worker_task_state_boundary::audit_display::{project, DisplayField};"), 1)
        for kind, source in (
            (b"SchemaVersion", b"rec.provenance_schema_version.as_deref()"),
            (b"Provider", b"provenance.and_then(|p| p.provider.as_deref())"),
            (b"Model", b"provenance.and_then(|p| p.model.as_deref())"),
            (b"Adapter", b"provenance.and_then(|p| p.adapter.as_deref())"),
        ):
            field = b"DisplayField::" + kind + b",\n        " + source + b",\n"
            self.assertEqual(selected.count(field), 1)
        self.assertEqual(selected.count(b" = project(\n"), 4)
        self.assertLess(selected.index(b"DisplayField::SchemaVersion"),
                        selected.index(b'let is_v2 = schema_version.as_deref() == Some("llm.v2");'))
        self.assertLess(selected.index(b"DisplayField::Adapter"),
                        selected.index(b"let provenance_fingerprint = build_provenance_fingerprint("))
        self.assertIn(b"schema_version.as_deref(),\n        provider.as_deref(),\n"
                      b"        model.as_deref(),\n        adapter.as_deref(),", selected)
        self.assertIn(b"provenance_schema_version: schema_version,", selected)
        self.assertIn(b"provenance_fingerprint,\n        provider,\n        model,\n        adapter,",
                      selected)
        self.assertEqual(selected.count(
            b"trnm_worker_task_state_boundary::audit_reputation::project(rec.reputation_delta)"), 1)
        for forbidden in (b"normalized_schema_version(", b"normalized_provenance_label(",
                          b".trim(", b".filter(", b".len() >", b".unwrap_or(",
                          b"to_enterprise_audit_export_original("):
            self.assertNotIn(forbidden, selected)
        dispatcher = reference.converter_block(self.active)
        self.assertIn(b"to_enterprise_audit_export_selected(rec)", dispatcher)
        self.assertIn(b"to_enterprise_audit_export_original(rec)", dispatcher)

    def test_display_native_kinds_inputs_outputs_and_derived_branch_mutations_refuse(self):
        for before, after in (
            (b"audit_display::{project, DisplayField}", b"audit_other::{project, DisplayField}"),
            (b"DisplayField::SchemaVersion,", b"DisplayField::Provider,"),
            (b"DisplayField::Provider,", b"DisplayField::Adapter,"),
            (b"DisplayField::Model,", b"DisplayField::Provider,"),
            (b"DisplayField::Adapter,", b"DisplayField::Model,"),
            (b"rec.provenance_schema_version.as_deref(),", b"None,"),
            (b"provenance.and_then(|p| p.provider.as_deref()),", b"None,"),
            (b"provenance.and_then(|p| p.model.as_deref()),",
             b"provenance.and_then(|p| p.adapter.as_deref()),"),
            (b"provenance.and_then(|p| p.adapter.as_deref()),", b"None,"),
            (b'.expect("selected native Worker audit schema projection refused its typed request")',
             b".unwrap_or_default()"),
            (b'let is_v2 = schema_version.as_deref() == Some("llm.v2");',
             b"let is_v2 = schema_version.is_some();"),
            (b"        schema_version.as_deref(),", b"        None,"),
            (b"provenance_schema_version: schema_version,", b"provenance_schema_version: None,"),
            (b"        provenance_fingerprint,", b"        provenance_fingerprint: None,"),
        ):
            with self.subTest(before=before), self.assertRaisesRegex(
                    ValueError, "Selected audit display region bytes differ"):
                reference.recover_original_audit(self.display_mutation(before, after))

    def test_display_schema_cfg_retained_converter_and_new_test_mutations_refuse(self):
        for before, after in (
            (reference.DISPLAY_SCHEMA_REGION_START, reference.DISPLAY_SCHEMA_DECLARATION),
            (reference.DISPLAY_SCHEMA_REGION_START,
             b"#[cfg(worker_decisions_hia)]\n" + reference.DISPLAY_SCHEMA_DECLARATION),
            (b'"llmv2" | "llm2" => Some("llm.v2".to_string()),',
             b'"llmv2" | "llm2" => Some("llm.v1".to_string()),'),
            (b"    let schema_version = normalized_schema_version(rec.provenance_schema_version.as_deref());",
             b"    let schema_version = normalized_schema_version(None);"),
        ):
            changed = self.active.replace(before, after, 1)
            self.assertNotEqual(changed, self.active)
            with self.subTest(before=before), self.assertRaises(ValueError):
                reference.recover_original_audit(changed)
        start, end = reference.display_tests_region(self.active)
        region = self.active[start:end]
        for before, after in (
            (b"assert_eq!(selected, original);", b"assert_eq!(selected, selected);"),
            (b"calls + 1,", b"calls + 0,"),
            (b"(17usize << 20) + 1", b"(17usize << 10) + 1"),
            (b"for code in whitespace {", b"for code in [] {"),
            (b"Some(label_value.as_str())", b"None"),
            (b"assert!(output.provenance_fingerprint.is_some());",
             b"assert!(output.provenance_fingerprint.is_none());"),
        ):
            self.assertIn(before, region)
            changed = self.active[:start] + region.replace(before, after, 1) + self.active[end:]
            with self.subTest(before=before), self.assertRaisesRegex(
                    ValueError, "Selected audit display tests bytes differ"):
                reference.recover_original_audit(changed)

    def test_display_missing_duplicate_partial_boundary_and_extra_bytes_refuse(self):
        start, end = reference.display_selected_region(self.active)
        region = self.active[start:end]
        tests_start, tests_end = reference.display_tests_region(self.active)
        tests = self.active[tests_start:tests_end]
        old_start = self.parent.index(reference.DISPLAY_SELECTED_DECLARATION)
        old_end = self.parent.index(reference.DISPLAY_REGION_END)
        old_selected = self.parent[old_start:old_end]
        candidates = (
            self.active[:start] + self.active[end:],
            self.active[:start] + region + region + self.active[end:],
            self.active.replace(reference.DISPLAY_SELECTED_DECLARATION,
                                b"fn to_enterprise_audit_export_selected(", 1),
            self.active.replace(reference.DISPLAY_SELECTED_DECLARATION,
                                reference.DISPLAY_SELECTED_DECLARATION.replace(
                                    b"export_selected(", b"export_changed("), 1),
            self.active + reference.DISPLAY_REGION_END,
            self.active[:tests_start],
            self.active + tests,
            self.active.replace(reference.DISPLAY_TESTS_START,
                                reference.DISPLAY_TESTS_START.replace(b"all(test,", b"any(test,"), 1),
            self.active.replace(reference.DISPLAY_SCHEMA_REGION_START,
                                reference.CFG + reference.DISPLAY_SCHEMA_REGION_START, 1),
            self.active + b"\n",
            self.active[:-1],
            b"// unreviewed prefix\n" + self.active,
            self.active[:start] + old_selected + self.active[end:],
            self.parent + tests,
        )
        for changed in candidates:
            self.assertNotEqual(changed, self.active)
            with self.subTest(identity=sha256(changed).hexdigest()), self.assertRaises(ValueError):
                reference.recover_original_audit(changed)

    def test_display_binding_reports_current_parent_and_refuses_older_rollbacks(self):
        binding = reference.original_audit_binding()
        self.assertEqual(binding["active_file_bytes"], 57890)
        self.assertEqual(binding["active_file_sha256"], reference.DISPLAY_ACTIVE_SHA256)
        self.assertEqual(binding["display_parent_file_bytes"], 46830)
        self.assertEqual(binding["display_parent_file_sha256"], reference.DISPLAY_PARENT_SHA256)
        self.assertEqual(binding["display_original_selected_region_bytes"], 2473)
        self.assertEqual(binding["display_selected_region_bytes"], 3007)
        self.assertEqual(binding["display_original_schema_bytes"], 452)
        self.assertEqual(binding["display_schema_cfg_bytes"], 45)
        self.assertEqual(binding["display_selected_tests_bytes"], 10481)
        self.assertEqual(binding["selected_region_source"], "verified_display_parent")
        self.assertEqual(binding["selected_region_bytes"], reference.SELECTED_BYTES)
        self.assertEqual(binding["selection_parent_file_bytes"], 35932)
        self.assertEqual(binding["markdown_parent_file_bytes"], 26941)
        self.assertEqual(binding["retained_file_bytes"], 21031)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit = root / reference.AUDIT
            audit.parent.mkdir(parents=True)
            for raw, diagnostic in (
                (self.parent, "Selected audit display region bytes differ"),
                (reference.recover_selection_parent(self.active),
                 "Selected audit selection region bytes differ"),
                (reference.recover_markdown_parent(self.active),
                 "Markdown region boundary differs"),
                (self.original, "Markdown region boundary differs"),
            ):
                audit.write_bytes(raw)
                self.assertEqual(reference.read_original_audit(audit), self.original)
                with self.subTest(identity=sha256(raw).hexdigest()), self.assertRaisesRegex(
                        ValueError, diagnostic):
                    reference.original_audit_binding(root)

    def test_display_extractors_refuse_changed_consumer_before_native_or_rust_tools(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection

        changed = self.display_mutation(b"DisplayField::Model,", b"DisplayField::Provider,")
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Selected audit display region bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), \
                    patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Selected audit display region bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()
            binary = directory / "worker"
            binary.write_bytes(b"display source guard executable identity")
            build = {"repository_inputs": {},
                     "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule") as native:
                with self.assertRaisesRegex(ValueError, "Selected audit display region bytes differ"):
                    preselection.observe_original(binary, build, directory)
                native.assert_not_called()





def load_tests(loader, standard_tests, pattern):
    """Run the exact 29 original guards through the verified thirteenth parent."""
    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite
    return verified_thirteenth_suite(loader, Path(__file__), kind="original")

if __name__ == "__main__":
    unittest.main()
