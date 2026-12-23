"""Strict current-seventh audit index binding and independent mutation guards.

The preserved 29 earlier guards execute in their separately named
verified-sixth-parent suite. Every test here reads and binds active seven.
"""
from hashlib import sha256
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as reference
from hia.tests import worker_audit_verified_sixth_parent as history


class AuditIndexRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = (reference.ROOT / reference.AUDIT).read_bytes()
        cls.parent = reference.recover_index_parent(cls.active)
        cls.original = reference.recover_original_audit(cls.active)

    def mutate(self, bounds, before, after):
        start, end = bounds
        region = self.active[start:end]
        self.assertIn(before, region)
        changed = self.active[:start] + region.replace(before, after, 1) + self.active[end:]
        self.assertNotEqual(changed, self.active)
        return changed

    def assert_current_refuses(self, raw, diagnostic="audit index"):
        with self.assertRaisesRegex(ValueError, diagnostic):
            reference.recover_index_parent(raw)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit = root / reference.AUDIT
            audit.parent.mkdir(parents=True)
            audit.write_bytes(raw)
            with self.assertRaises(ValueError):
                reference.original_audit_binding(root)

    def test_index_inverse_restores_every_complete_historical_layer(self):
        self.assertEqual((len(self.active), sha256(self.active).hexdigest()),
                         (71752, reference.INDEX_ACTIVE_SHA256))
        self.assertEqual((len(self.parent), sha256(self.parent).hexdigest()),
                         (57890, reference.DISPLAY_ACTIVE_SHA256))
        display_parent = reference.recover_display_parent(self.parent)
        selection_parent = reference.recover_selection_parent(self.parent)
        markdown_parent = reference.recover_markdown_parent(self.parent)
        self.assertEqual((len(display_parent), sha256(display_parent).hexdigest()),
                         (46830, reference.DISPLAY_PARENT_SHA256))
        self.assertEqual((len(selection_parent), sha256(selection_parent).hexdigest()),
                         (35932, reference.SELECTION_PARENT_SHA256))
        self.assertEqual((len(markdown_parent), sha256(markdown_parent).hexdigest()),
                         (26941, reference.MARKDOWN_PARENT_SHA256))
        self.assertEqual((len(self.original), sha256(self.original).hexdigest()),
                         (21031, reference.ORIGINAL_SHA256))
        for raw in (self.parent, display_parent, selection_parent, markdown_parent, self.original):
            self.assertEqual(reference.recover_original_audit(raw), self.original)
            with self.assertRaises(ValueError):
                reference.recover_index_parent(raw)
        hstart, hend = reference.index_handler_region(self.active)
        original_handler = self.active[hstart:hend]
        for selected, original in reference.INDEX_HANDLER_REPLACEMENTS:
            original_handler = original_handler.replace(selected, original, 1)
        self.assertEqual((len(original_handler), sha256(original_handler).hexdigest()),
                         (1348, reference.INDEX_ORIGINAL_HANDLER_SHA256))
        self.assertEqual(original_handler, reference.converter_block(
            self.parent, reference.INDEX_HANDLER_START) + b"\n")

    def test_index_binding_identifies_actual_seven_and_every_verified_parent_scope(self):
        binding = reference.original_audit_binding()
        self.assertIs(binding["index_projection_applied"], True)
        self.assertEqual(binding["active_file_bytes"], 71752)
        self.assertEqual(binding["active_file_sha256"], reference.INDEX_ACTIVE_SHA256)
        self.assertEqual(binding["index_parent_file_bytes"], 57890)
        self.assertEqual(binding["index_parent_file_sha256"], reference.DISPLAY_ACTIVE_SHA256)
        self.assertEqual(binding["index_selected_handler_bytes"], 1350)
        self.assertEqual(binding["index_original_handler_bytes"], 1348)
        self.assertEqual(binding["index_selected_helper_bytes"], 3384)
        self.assertEqual(binding["index_original_phase_bytes"], 190)
        self.assertEqual(binding["index_original_builder_bytes"], 2714)
        self.assertEqual(binding["index_retained_cfg_bytes_each"], 45)
        self.assertEqual(binding["index_selected_tests_bytes"], 10386)
        self.assertEqual(binding["selection_selected_region_source"], "verified_index_parent")
        self.assertEqual(binding["display_selected_tests_source"], "verified_index_parent")
        self.assertEqual(binding["display_parent_source"], "verified_index_parent")
        self.assertEqual(binding["selected_region_source"], "verified_display_parent")
        self.assertEqual(binding["display_parent_file_bytes"], 46830)
        self.assertEqual(binding["selection_parent_file_bytes"], 35932)
        self.assertEqual(binding["markdown_parent_file_bytes"], 26941)
        self.assertEqual(binding["retained_file_bytes"], 21031)
        for raw in (self.parent, reference.recover_display_parent(self.parent),
                    reference.recover_selection_parent(self.parent),
                    reference.recover_markdown_parent(self.parent), self.original):
            with self.subTest(identity=sha256(raw).hexdigest()):
                self.assert_current_refuses(raw)

    def test_handler_retains_primary_write_group_query_serialization_and_index_write_order(self):
        start, end = reference.index_handler_region(self.active)
        handler = self.active[start:end]
        operations = (
            b"let records = load_ingress_records(&ingress_file)?;",
            b"let exports = collect_audit_exports(records)?;",
            b"fs::create_dir_all(parent)?;",
            b"let mut file = fs::File::create(&output_file)?;",
            b"file.write_all(render_enterprise_audit_markdown(&exports).as_bytes())?;",
            b"let index = prepare_export_audit_index(&exports)?;",
            b"query_audit_export_by_task_id(&exports, index.for_query(), first.task_id)",
            b"let index_file = audit_export_index_path(&output_file);",
            b"fs::write(&index_file, index.serialize_pretty()?)?;",
        )
        self.assertEqual([handler.count(value) for value in operations], [1] * len(operations))
        self.assertEqual([handler.index(value) for value in operations],
                         sorted(handler.index(value) for value in operations))
        self.assertIn(b"for export in &exports {", handler)
        self.assertIn(b"let line = serde_json::to_string(export)?;", handler)
        self.assertIn(b'file.write_all(b"\\n")?;', handler)
        self.assertNotIn(b"build_audit_export_index(", handler)
        self.assertNotIn(b"serde_json::to_string_pretty(", handler)
        hs, he = reference.index_helper_region(self.active)
        helper = self.active[hs:he]
        prepare = helper[helper.index(b"fn prepare_export_audit_index("):]
        selected = prepare[prepare.index(b"    #[cfg(worker_decisions_hia)]\n"):]
        self.assertIn(b"let rows: Vec<_> = exports\n            .iter()\n", selected)
        for field, value in (
            ("task_id", "record.task_id"), ("status", "record.status.as_str()"),
            ("provider", "record.provider.as_deref()"), ("model", "record.model.as_deref()"),
            ("agent_protocol", "record.agent_protocol.as_deref()"),
            ("compliance_profile", "record.compliance_profile.as_deref()"),
            ("provenance_fingerprint", "record.provenance_fingerprint.as_deref()"),
        ):
            self.assertIn((field + ": " + value + ",").encode(), selected)
        self.assertEqual(selected.count(b"let native = group(&rows)"), 1)
        for name in ("total_records", "by_task_id", "by_status", "by_status_phase", "by_provider",
                     "by_model", "by_agent_protocol", "by_compliance_profile", "by_provenance_fingerprint"):
            self.assertIn((name + ": maps." + name + ",").encode(), selected)
        self.assertIn(b"wire: native.wire,", selected)
        for value in (b".sort", b".chunks", b".merge", b".filter(", b".trim(",
                      b"normalized_", b"BTreeMap", b"build_audit_export_index(",
                      b"serde_json", b".unwrap_or"):
            self.assertNotIn(value, selected)
        self.assertIn(b"index: build_audit_export_index(exports),", prepare)
        self.assertIn(b"Ok(serde_json::to_string_pretty(&self.index)?)", helper)
        serial = helper[helper.index(b"        #[cfg(worker_decisions_hia)]\n"):
                        helper.index(b"\nfn prepare_export_audit_index(")]
        self.assertIn(b"let json = self\n                .wire\n                .serialize_pretty()", serial)
        self.assertNotIn(b"serde_json", serial)
        self.assertIn(b'push("query")', helper)
        self.assertIn(b"&self.index", helper)

    def test_current_handler_and_native_helper_mutations_refuse(self):
        handler = reference.index_handler_region(self.active)
        for before, after in (
            (b"prepare_export_audit_index(&exports)?", b"prepare_export_audit_index(&[])?"),
            (b"index.for_query()", b"&index.index"),
            (b"index.serialize_pretty()?", b"serde_json::to_string_pretty(&index.index)?"),
            (b"let exports = collect_audit_exports(records)?;", b"let exports = collect_audit_exports(Vec::new())?;"),
            (b"fs::File::create(&output_file)?", b"fs::File::open(&output_file)?"),
            (b"file.write_all(line.as_bytes())?;", b"file.write_all(b\"\")?;"),
        ):
            with self.subTest(before=before):
                self.assert_current_refuses(self.mutate(handler, before, after),
                                            "Selected audit index handler bytes differ")
        helper = reference.index_helper_region(self.active)
        for before, after in (
            (b".iter()\n", b".iter().rev()\n"),
            (b"task_id: record.task_id,", b"task_id: 0,"),
            (b"status: record.status.as_str(),", b"status: \"rejected\","),
            (b"provider: record.provider.as_deref(),", b"provider: None,"),
            (b"model: record.model.as_deref(),", b"model: record.provider.as_deref(),"),
            (b"agent_protocol: record.agent_protocol.as_deref(),", b"agent_protocol: None,"),
            (b"compliance_profile: record.compliance_profile.as_deref(),", b"compliance_profile: None,"),
            (b"provenance_fingerprint: record.provenance_fingerprint.as_deref(),", b"provenance_fingerprint: None,"),
            (b"let native = group(&rows)", b"let native = group(&[])"),
            (b"by_status: maps.by_status,", b"by_status: maps.by_status_phase,"),
            (b"wire: native.wire,", b"wire: build_other_wire(),"),
            (b".serialize_pretty()", b".serialize_changed()"),
            (b'push("query")', b'push("serialize")'),
        ):
            with self.subTest(before=before):
                self.assert_current_refuses(self.mutate(helper, before, after),
                                            "Selected audit index helper bytes differ")

    def test_retained_generic_helpers_cfg_and_new_native_test_mutations_refuse(self):
        for declaration in (reference.INDEX_PHASE_DECLARATION, reference.INDEX_BUILDER_DECLARATION):
            marker = reference.CFG + declaration
            for replacement in (declaration, b"#[cfg(worker_decisions_hia)]\n" + declaration,
                                reference.CFG + marker):
                with self.subTest(declaration=declaration, replacement=replacement):
                    self.assert_current_refuses(self.active.replace(marker, replacement, 1))
        for declaration, size, digest, before, after in (
            (reference.INDEX_PHASE_DECLARATION, reference.INDEX_PHASE_BYTES,
             reference.INDEX_PHASE_SHA256, b'"cancelled" => "terminal"', b'"cancelled" => "active"'),
            (reference.INDEX_BUILDER_DECLARATION, reference.INDEX_BUILDER_BYTES,
             reference.INDEX_BUILDER_SHA256, b"rec.task_id.to_string()", b"idx.to_string()"),
        ):
            bounds = reference.index_retained_region(self.active, declaration, size, digest)
            self.assert_current_refuses(self.mutate(bounds, before, after),
                                        "Retained original audit index helper changed")
        tests = reference.index_tests_region(self.active)
        for before, after in (
            (b"0..100_000", b"0..100"),
            (b"63, 64, 65, 127, 128, 129", b"63, 64"),
            (b"prepared.index == original", b"prepared.index == prepared.index"),
            (b'["group", "query", "serialize"]', b'["group", "serialize"]'),
            (b"serde_json::to_string_pretty(&original).unwrap()", b"json.clone()"),
            (b"assert_eq!(exports.len(), 100_000);", b"assert!(!exports.is_empty());"),
            (b"assert!(index_path.is_dir());", b"assert!(!index_path.is_dir());"),
        ):
            with self.subTest(before=before):
                self.assert_current_refuses(self.mutate(tests, before, after),
                                            "Selected audit index tests bytes differ")

    def test_missing_duplicate_partial_reordered_and_extra_current_regions_refuse(self):
        hs, he = reference.index_handler_region(self.active)
        ps, pe = reference.index_helper_region(self.active)
        ts, te = reference.index_tests_region(self.active)
        helper = self.active[ps:pe]
        tests = self.active[ts:te]
        candidates = (
            self.active[:ps] + self.active[pe:],
            self.active[:ps] + helper + helper + self.active[pe:],
            self.active[:ts],
            self.active + tests,
            self.active[:hs] + helper + self.active[hs:ps] + self.active[pe:],
            self.active.replace(reference.INDEX_HELPER_START, b"struct OtherAuditIndex {\n", 1),
            self.active.replace(reference.INDEX_HELPER_END, b"fn collect_changed_exports(", 1),
            self.active.replace(reference.INDEX_TESTS_START,
                                reference.INDEX_TESTS_START.replace(b"all(test,", b"any(test,"), 1),
            self.active[:ts] + b"// unexpected index separator\n" + self.active[ts:],
            self.active.replace(*reference.INDEX_HANDLER_REPLACEMENTS[0], 1),
            self.active + b"\n",
            self.active[:-1],
            b"// unexpected prefix\n" + self.active,
        )
        for changed in candidates:
            self.assertNotEqual(changed, self.active)
            with self.subTest(identity=sha256(changed).hexdigest()):
                self.assert_current_refuses(changed, "audit")

    def test_all_lower_layers_remain_exact_inside_current_projection(self):
        for before, after in (
            (b"status: rec.status.clone(),", b"status: rec.request_id.clone(),"),
            (b"audit_reputation::project(rec.reputation_delta)", b"audit_reputation::project(None)"),
            (b"to_enterprise_audit_export_selected(rec)", b"to_enterprise_audit_export_original(rec)"),
            (b"select_statuses(&statuses)", b"select_statuses(&[])"),
            (b"records.iter().zip(selection)", b"records.iter().rev().zip(selection)"),
            (b"DisplayField::Model,", b"DisplayField::Provider,"),
            (b'normalized_schema_version(rec.provenance_schema_version.as_deref())',
             b"normalized_schema_version(None)"),
            (b"for code in whitespace {", b"for code in [] {"),
            (b"(17usize << 20) + 1", b"(17usize << 10) + 1"),
        ):
            self.assertIn(before, self.active)
            changed = self.active.replace(before, after, 1)
            with self.subTest(before=before):
                self.assert_current_refuses(changed, "Retained display-selected audit parent changed")
                with self.assertRaisesRegex(ValueError, "Retained display-selected audit parent changed"):
                    reference.recover_original_audit(changed)

    def test_current_extractors_reject_changed_source_before_compiler_or_native_work(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        for module in (scope, cells, preselection):
            self.assertIs(module.read_original_audit, reference.read_original_audit)
        changed = self.mutate(reference.index_helper_region(self.active),
                              b"let native = group(&rows)", b"let native = group(&[])")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Selected audit index helper bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Selected audit index helper bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()
            binary = directory / "worker"
            binary.write_bytes(b"current index guard executable identity")
            build = {"repository_inputs": {}, "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule") as native:
                with self.assertRaisesRegex(ValueError, "Selected audit index helper bytes differ"):
                    preselection.observe_original(binary, build, directory)
                native.assert_not_called()
            audit.write_bytes(self.active)
            self.assertEqual(reference.read_original_audit(audit), self.original)
            symlink = directory / "alias.rs"
            symlink.symlink_to(audit)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                reference.read_original_audit(symlink)
            hardlink = directory / "hard.rs"
            os.link(audit, hardlink)
            for path in (audit, hardlink):
                with self.assertRaisesRegex(ValueError, "missing or aliased"):
                    reference.read_original_audit(path)

    def test_historical_capsule_is_exact_and_exception_cannot_leak_reader_context(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        capsule, tests, _ = history.historical_sources()
        self.assertEqual((len(capsule), sha256(capsule).hexdigest()),
                         (19822, history.CAPSULE_SHA256))
        self.assertEqual((len(tests), sha256(tests).hexdigest()),
                         (40432, history.HISTORICAL_TEST_SHA256))
        suite = history.verified_sixth_suite(unittest.TestLoader())
        self.assertEqual(suite.countTestCases(), 29)
        self.assertEqual(suite.qualification_context["scope"], "verified_sixth_parent_only")
        self.assertEqual(suite.qualification_context["fixture_file_bytes"], 57890)
        self.assertEqual(suite.qualification_context["current_active_file_bytes"], 71752)
        self.assertTrue(all(name.startswith(history.HISTORICAL_MODULE_NAME + ".")
                            for name in suite.qualification_context["tests"]))

        class InterruptedCase(unittest.TestCase):
            def run(self, result=None):
                raise RuntimeError("historical suite exception restoration witness")

        modules = (scope, cells, preselection)
        original_readers = [module.read_original_audit for module in modules]
        original_paths = (scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT)
        suite._tests = [InterruptedCase()]
        with self.assertRaisesRegex(RuntimeError, "exception restoration witness"):
            suite.run(unittest.TestResult())
        self.assertIsNone(suite.temporary)
        self.assertIs(suite.qualification_context["extractor_contexts_restored"], True)
        for module, original in zip(modules, original_readers):
            self.assertIs(module.read_original_audit, original)
            self.assertIs(module.read_original_audit, reference.read_original_audit)
        for actual, original in zip((scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT),
                                    original_paths):
            self.assertIs(actual, original)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            audit = root / reference.AUDIT
            audit.parent.mkdir(parents=True)
            audit.write_bytes(self.parent)
            with patch.object(history.tempfile, "TemporaryDirectory") as constructor:
                with self.assertRaises(ValueError):
                    history.verified_sixth_suite(unittest.TestLoader(), root=root)
                constructor.assert_not_called()
        self.assertIs(reference.original_audit_binding()["index_projection_applied"], True)




def load_tests(loader, standard_tests, pattern):
    """Run the exact 9 index guards through the verified thirteenth parent."""
    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite
    return verified_thirteenth_suite(loader, Path(__file__), kind="index")

if __name__ == "__main__":
    unittest.main()
