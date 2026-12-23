"""Bind active eight and keep the complete 38 earlier guards explicitly historical."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as reference
from hia.tests import worker_audit_verified_seventh_parent as history


class AuditJsonlRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = (reference.ROOT / reference.AUDIT).read_bytes()
        cls.active_lib = (reference.ROOT / reference.JSONL_LIB).read_bytes()
        cls.parent = reference.recover_jsonl_parent(cls.active)
        cls.parent_lib = reference.recover_jsonl_lib_parent(cls.active_lib)
        cls.original = reference.recover_original_audit(cls.active)

    def mutate(self, bounds, before, after):
        start, end = bounds
        region = self.active[start:end]
        self.assertIn(before, region)
        changed = self.active[:start] + region.replace(before, after, 1) + self.active[end:]
        self.assertNotEqual(changed, self.active)
        return changed

    def assert_current_refuses(self, raw, diagnostic="audit"):
        with self.assertRaisesRegex(ValueError, diagnostic):
            reference.recover_jsonl_parent(raw)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            audit = root / reference.AUDIT
            audit.parent.mkdir(parents=True)
            audit.write_bytes(raw)
            lib = root / reference.JSONL_LIB
            lib.parent.mkdir(parents=True)
            lib.write_bytes(self.active_lib)
            with self.assertRaises(ValueError):
                reference.read_original_audit(audit)
            with self.assertRaises(ValueError):
                reference.original_audit_binding(root)

    def test_jsonl_inverse_restores_final_seventh_and_all_original_layers(self):
        self.assertEqual((len(self.active), sha256(self.active).hexdigest()),
                         (92075, reference.JSONL_ACTIVE_SHA256))
        self.assertEqual((len(self.parent), sha256(self.parent).hexdigest()),
                         (71752, reference.INDEX_ACTIVE_SHA256))
        self.assertEqual(reference.JSONL_PARENT_SHA256, reference.INDEX_ACTIVE_SHA256)
        sixth = reference.recover_index_parent(self.parent)
        fifth = reference.recover_display_parent(sixth)
        fourth = reference.recover_selection_parent(sixth)
        third = reference.recover_markdown_parent(sixth)
        expected = (
            (sixth, 57890, reference.DISPLAY_ACTIVE_SHA256),
            (fifth, 46830, reference.DISPLAY_PARENT_SHA256),
            (fourth, 35932, reference.SELECTION_PARENT_SHA256),
            (third, 26941, reference.MARKDOWN_PARENT_SHA256),
            (self.original, 21031, reference.ORIGINAL_SHA256),
        )
        for raw, size, digest in expected:
            self.assertEqual((len(raw), sha256(raw).hexdigest()), (size, digest))
            self.assertEqual(reference.recover_original_audit(raw), self.original)
        self.assertEqual(reference.recover_original_audit(self.parent), self.original)
        self.assertEqual((len(self.active_lib), sha256(self.active_lib).hexdigest()),
                         (5231, reference.JSONL_LIB_ACTIVE_SHA256))
        self.assertEqual((len(self.parent_lib), sha256(self.parent_lib).hexdigest()),
                         (5180, reference.JSONL_LIB_PARENT_SHA256))
        self.assertEqual(len(reference.JSONL_LIB_ADDITION), 51)
        self.assertEqual(self.active_lib.replace(reference.JSONL_LIB_ADDITION, b"", 1),
                         self.parent_lib)

    def test_binding_reports_actual_eight_and_rejects_every_historical_active_file(self):
        binding = reference.original_audit_binding()
        self.assertIs(binding["jsonl_projection_applied"], True)
        self.assertIs(binding["index_projection_applied"], True)
        self.assertEqual(binding["active_file_bytes"], 92075)
        self.assertEqual(binding["active_file_sha256"], reference.JSONL_ACTIVE_SHA256)
        self.assertEqual(binding["jsonl_parent_file_bytes"], 71752)
        self.assertEqual(binding["jsonl_parent_file_sha256"], reference.INDEX_ACTIVE_SHA256)
        self.assertEqual(binding["jsonl_selected_helper_bytes"], 1640)
        self.assertEqual(binding["jsonl_selected_seam_bytes"], 323)
        self.assertEqual(binding["jsonl_selected_tests_bytes"], 18509)
        self.assertEqual(binding["jsonl_lib_file_bytes"], 5231)
        self.assertEqual(binding["jsonl_parent_lib_bytes"], 5180)
        for name in ("helper", "seam", "tests"):
            self.assertEqual(binding["jsonl_selected_" + name + "_source"], "active_file")
        for name in ("handler", "helper", "tests"):
            self.assertEqual(binding["index_selected_" + name + "_source"], "verified_jsonl_parent")
        self.assertEqual(binding["selection_selected_region_source"], "verified_index_parent")
        self.assertEqual(binding["display_selected_tests_source"], "verified_index_parent")
        self.assertEqual(binding["index_parent_file_bytes"], 57890)
        sixth = reference.recover_index_parent(self.parent)
        for raw in (self.parent, sixth, reference.recover_display_parent(sixth),
                    reference.recover_selection_parent(sixth),
                    reference.recover_markdown_parent(sixth), self.original):
            with self.subTest(identity=sha256(raw).hexdigest()):
                self.assert_current_refuses(raw, "JSONL")
        for changed in (self.parent_lib, self.active_lib + b"\n", self.active_lib[:-1],
                        self.active_lib.replace(reference.JSONL_LIB_ADDITION, b"", 1),
                        self.active_lib.replace(reference.JSONL_LIB_ADDITION,
                                                reference.JSONL_LIB_ADDITION * 2, 1),
                        self.active_lib.replace(b"pub mod audit_jsonl;", b"pub mod wrong_jsonl;", 1)):
            with self.subTest(lib=sha256(changed).hexdigest()):
                with self.assertRaisesRegex(ValueError, "JSONL lib"):
                    reference.recover_jsonl_lib_parent(changed)
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    audit = root / reference.AUDIT
                    audit.parent.mkdir(parents=True)
                    audit.write_bytes(self.active)
                    lib = root / reference.JSONL_LIB
                    lib.parent.mkdir(parents=True)
                    lib.write_bytes(changed)
                    with self.assertRaisesRegex(ValueError, "JSONL lib"):
                        reference.original_audit_binding(root)

    def test_per_row_materialization_and_both_original_write_calls_keep_their_order(self):
        handler = reference.converter_block(self.active, reference.JSONL_HELPER_END)
        operations = (
            b"let records = load_ingress_records(&ingress_file)?;",
            b"let exports = collect_audit_exports(records)?;",
            b"fs::create_dir_all(parent)?;",
            b"let mut file = fs::File::create(&output_file)?;",
            b"for export in &exports {",
            b"let line = serialize_enterprise_audit_jsonl_selected(export)?;",
            b"let line = serde_json::to_string(export)?;",
            b"file.write_all(line.as_bytes())?;",
            b'file.write_all(b"\\n")?;',
            b"let index = prepare_export_audit_index(&exports)?;",
            b"query_audit_export_by_task_id(&exports, index.for_query(), first.task_id)",
            b"fs::write(&index_file, index.serialize_pretty()?)?;",
        )
        self.assertEqual([handler.count(part) for part in operations], [1] * len(operations))
        self.assertEqual([handler.index(part) for part in operations],
                         sorted(handler.index(part) for part in operations))
        self.assertEqual(self.active.count(reference.JSONL_ORIGINAL_SEAM), 1)
        self.assertIn(reference.JSONL_SELECTED_SEAM, handler)
        self.assertEqual(handler.count(b"file.write_all("), 3)  # JSON, LF, unchanged Markdown.
        self.assertNotIn(b"build_audit_export_index(", handler)
        self.assertNotIn(b"serde_json::to_string_pretty(", handler)
        hs, he = reference.jsonl_helper_region(self.active)
        helper = self.active[hs:he]
        self.assertEqual(helper.count(b"let line = encode_line(&AuditJsonlRow {"), 1)
        fields = (
            ("request_id", "export.request_id.as_str()"), ("task_id", "export.task_id"),
            ("status", "export.status.as_str()"),
            *((name, "export." + name + ".as_deref()") for name in (
                "provider_request_id", "provenance_schema_version", "provenance_fingerprint",
                "provider", "model", "adapter", "agent_protocol", "compliance_profile", "reputation_label")),
            *((name, "export." + name) for name in (
                "reputation_delta", "reputation_tier", "reputation_weight_bps",
                "reputation_score_bps", "reputation_rank_ordinal", "reputation_gap_bps_from_best")),
        )
        for name, expression in fields:
            self.assertEqual(helper.count((name + ": " + expression + ",").encode()), 1)
        self.assertEqual(len(fields), 18)
        for forbidden in (b"serde_json", b".sort", b".chunks", b".filter(", b".trim(",
                          b"normalized_", b".unwrap_or", b"write_all", b"File::"):
            self.assertNotIn(forbidden, helper)
        self.assertIn(b"Ok(line)", helper)
        self.assertIn(b'#[cfg(test)]\n    AUDIT_JSONL_SELECTED_ROWS', helper)
        ts, te = reference.jsonl_tests_region(self.active)
        tests = self.active[ts:te]
        self.assertEqual(re.findall(rb"(?m)^    fn (selected_audit_jsonl_[A-Za-z0-9_]+)\(", tests), [
            b"selected_audit_jsonl_matches_all_fields_options_and_integer_domains",
            b"selected_audit_jsonl_preserves_utf8_escaping_and_large_typed_fields",
            b"selected_audit_jsonl_handler_preserves_order_duplicates_formats_and_index",
            b"selected_audit_jsonl_handler_retains_input_and_write_failure_order",
        ])

    def test_selected_field_transfers_native_call_and_per_row_seam_mutations_refuse(self):
        helper = reference.jsonl_helper_region(self.active)
        for field, before, after in (
            ("request_id", b"export.request_id.as_str()", b"export.status.as_str()"),
            ("task_id", b"export.task_id", b"0"),
            ("status", b"export.status.as_str()", b"export.request_id.as_str()"),
            *((name, ("export." + name + ".as_deref()").encode(), b"None") for name in (
                "provider_request_id", "provenance_schema_version", "provenance_fingerprint",
                "provider", "model", "adapter", "agent_protocol", "compliance_profile", "reputation_label")),
            *((name, ("export." + name).encode(), b"None") for name in (
                "reputation_delta", "reputation_tier", "reputation_weight_bps",
                "reputation_score_bps", "reputation_rank_ordinal", "reputation_gap_bps_from_best")),
        ):
            key = (field + ": ").encode()
            changed = self.mutate(helper, key + before + b",", key + after + b",")
            with self.subTest(field=field):
                self.assert_current_refuses(changed, "Selected audit JSONL helper bytes differ")
        for before, after in (
            (b"let line = encode_line(&AuditJsonlRow {", b"let line = fallback_line(&AuditJsonlRow {"),
            (b"-> Result<String>", b"-> Result<Vec<u8>>"),
            (b"native audit JSONL serialization failed:", b"native audit JSONL serialization ignored:"),
            (b"rows.set(rows.get() + 1)", b"rows.set(0)"),
        ):
            self.assert_current_refuses(self.mutate(helper, before, after),
                                        "Selected audit JSONL helper bytes differ")
        seam = reference.jsonl_seam_region(self.active)
        for before, after in (
            (b"serialize_enterprise_audit_jsonl_selected(export)?",
             b"serialize_enterprise_audit_jsonl_selected(&exports[0])?"),
            (b"#[cfg(worker_decisions_hia)]", b"#[cfg(not(worker_decisions_hia))]"),
            (b"#[cfg(not(worker_decisions_hia))]", b"#[cfg(worker_decisions_hia)]"),
            (b"serde_json::to_string(export)?", b"serde_json::to_string(&exports)?"),
            (b"file.write_all(line.as_bytes())?;", b'file.write_all(b"")?;'),
            (b'file.write_all(b"\\n")?;', b'file.write_all(b"\\r\\n")?;'),
            (b'                file.write_all(b"\\n")?;\n', b""),
            (b'                file.write_all(line.as_bytes())?;\n'
             b'                file.write_all(b"\\n")?;\n',
             b'                file.write_all(b"\\n")?;\n'
             b'                file.write_all(line.as_bytes())?;\n'),
        ):
            with self.subTest(seam=before):
                self.assert_current_refuses(self.mutate(seam, before, after),
                                            "Selected audit JSONL per-row seam")

    def test_missing_duplicate_reordered_tests_and_extra_current_bytes_refuse(self):
        hs, he = reference.jsonl_helper_region(self.active)
        ss, se = reference.jsonl_seam_region(self.active)
        ts, te = reference.jsonl_tests_region(self.active)
        helper, tests = self.active[hs:he], self.active[ts:te]
        candidates = (
            self.active[:hs] + self.active[he:],
            self.active[:hs] + helper + helper + self.active[he:],
            self.active[:ss] + self.active[se:],
            self.active[:ss] + self.active[ss:se] * 2 + self.active[se:],
            self.active[:ts],
            self.active + tests,
            self.active[:hs] + self.active[he:ts] + helper + self.active[ts:],
            self.active.replace(reference.JSONL_HELPER_START,
                                reference.JSONL_HELPER_START.replace(b"worker_decisions_hia",
                                                                    b"test"), 1),
            self.active.replace(reference.JSONL_TESTS_START,
                                reference.JSONL_TESTS_START.replace(b"all(test,", b"any(test,"), 1),
            self.active[:ts] + b"// unexpected JSONL separator\n" + self.active[ts:],
            self.active + b"\n", self.active[:-1], b"// unexpected prefix\n" + self.active,
        )
        for changed in candidates:
            with self.subTest(identity=sha256(changed).hexdigest()):
                self.assertNotEqual(changed, self.active)
                self.assert_current_refuses(changed, "audit")
        for before, after in (
            (b"for mask in 0u16..512", b"for mask in 0u16..2"),
            (b"for mask in 0u8..64", b"for mask in 0u8..2"),
            (b"u8::MIN..=u8::MAX", b"0u8..=1"),
            (b"assert_eq!(selected, original);", b"assert_eq!(selected, selected);"),
        ):
            self.assert_current_refuses(self.mutate((ts, te), before, after),
                                        "Selected audit JSONL tests bytes differ")

    def test_retained_index_display_selection_original_and_prior_tests_cannot_change(self):
        for before, after in (
            (b"let index = prepare_export_audit_index(&exports)?;",
             b"let index = prepare_export_audit_index(&[])?;"),
            (b"index.for_query()", b"&index.index"),
            (b"index.serialize_pretty()?", b"String::new()"),
            (b"let native = group(&rows)", b"let native = group(&[])"),
            (b"let mut file = fs::File::create(&output_file)?;",
             b"let mut file = fs::File::open(&output_file)?;"),
            (b"status: rec.status.clone(),", b"status: rec.request_id.clone(),"),
            (b"audit_reputation::project(rec.reputation_delta)", b"audit_reputation::project(None)"),
            (b"select_statuses(&statuses)", b"select_statuses(&[])"),
            (b"records.iter().zip(selection)", b"records.iter().rev().zip(selection)"),
            (b"DisplayField::Model,", b"DisplayField::Provider,"),
            (b"for code in whitespace {", b"for code in [] {"),
            (b"(17usize << 20) + 1", b"(17usize << 10) + 1"),
        ):
            self.assertIn(before, self.parent)
            changed = self.active.replace(before, after, 1)
            with self.subTest(before=before):
                self.assert_current_refuses(changed, "Retained seventh-selected audit parent changed")
                with self.assertRaisesRegex(ValueError, "Retained seventh-selected audit parent changed"):
                    reference.recover_original_audit(changed)

    def test_current_extractors_reject_changed_source_before_compiler_or_native_work(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        for module in (scope, cells, preselection):
            self.assertIs(module.read_original_audit, reference.read_original_audit)
        changed = self.mutate(reference.jsonl_helper_region(self.active),
                              b"task_id: export.task_id,", b"task_id: 0,")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Selected audit JSONL helper bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Selected audit JSONL helper bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()
            binary = directory / "worker"
            binary.write_bytes(b"current JSONL guard executable identity")
            build = {"repository_inputs": {}, "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule") as native:
                with self.assertRaisesRegex(ValueError, "Selected audit JSONL helper bytes differ"):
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
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            audit = root / reference.AUDIT
            audit.parent.mkdir(parents=True)
            audit.write_bytes(self.active)
            lib = root / reference.JSONL_LIB
            lib.parent.mkdir(parents=True)
            lib.write_bytes(self.active_lib)
            alias = lib.with_name("other-lib.rs")
            os.link(lib, alias)
            with self.assertRaisesRegex(ValueError, "JSONL lib source is missing or aliased"):
                reference.original_audit_binding(root)

    def test_verified_seventh_preserves_all_38_guards_and_nested_contexts_restore(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        captured = history.historical_sources()
        self.assertEqual((len(captured["capsule"]), sha256(captured["capsule"]).hexdigest()),
                         (27571, history.CAPSULE_SHA256))
        self.assertEqual((len(captured["original"]), sha256(captured["original"]).hexdigest()),
                         (40697, history.ORIGINAL_TEST_SHA256))
        self.assertEqual((len(captured["index"]), sha256(captured["index"]).hexdigest()),
                         (21960, history.INDEX_TEST_SHA256))
        self.assertEqual((len(captured["sixth_runner"]), sha256(captured["sixth_runner"]).hexdigest()),
                         (8972, history.SIXTH_RUNNER_SHA256))
        def assignments(raw):
            text = raw.decode()
            return {tuple(target.id for target in node.targets if isinstance(target, ast.Name)):
                    ast.get_source_segment(text, node)
                    for node in ast.parse(text).body if isinstance(node, ast.Assign)}
        sixth_assignments = assignments(captured["sixth_capsule"])
        seventh_assignments = assignments(captured["capsule"])
        current_assignments = assignments(Path(reference.__file__).read_bytes())
        self.assertEqual(len(sixth_assignments), 69)
        for earlier in (sixth_assignments, seventh_assignments):
            for names, source in earlier.items():
                self.assertEqual(current_assignments.get(names), source)
        modules = (scope, cells, preselection)
        original_readers = [module.read_original_audit for module in modules]
        original_paths = (scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT)

        class InterruptedCase(unittest.TestCase):
            def run(self, result=None):
                raise RuntimeError("seventh outer suite exception restoration witness")

        rosters = {}
        for kind, count in (("original", 29), ("index", 9)):
            suite = history.verified_seventh_suite(unittest.TestLoader(), kind=kind)
            self.assertEqual(suite.countTestCases(), count)
            context = suite.qualification_context
            self.assertEqual(context["scope"], "verified_seventh_parent_only")
            self.assertEqual(context["guard_kind"], kind)
            self.assertEqual(context["current_active_file_bytes"], 92075)
            self.assertEqual(context["current_active_file_sha256"], reference.JSONL_ACTIVE_SHA256)
            self.assertEqual(context["fixture_file_bytes"], 71752)
            self.assertEqual(context["fixture_file_sha256"], reference.INDEX_ACTIVE_SHA256)
            self.assertEqual(context["fixture_lib_bytes"], 5180)
            rosters[kind] = context["tests"]
            if kind == "original":
                self.assertEqual(context["inner_sixth_context"]["scope"], "verified_sixth_parent_only")
                self.assertEqual(context["inner_sixth_context"]["fixture_file_bytes"], 57890)
                self.assertEqual(context["inner_sixth_context"]["current_active_file_bytes"], 71752)
            else:
                self.assertTrue(all(name.startswith(history.HISTORICAL_INDEX_MODULE_NAME + ".")
                                    for name in context["tests"]))
            suite._tests = [InterruptedCase()]
            with self.assertRaisesRegex(RuntimeError, "outer suite exception restoration witness"):
                suite.run(unittest.TestResult())
            self.assertIsNone(suite.temporary)
            self.assertIs(context["extractor_contexts_restored"], True)
            for module, original in zip(modules, original_readers):
                self.assertIs(module.read_original_audit, original)
                self.assertIs(module.read_original_audit, reference.read_original_audit)
            for actual, original in zip((scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT),
                                        original_paths):
                self.assertIs(actual, original)
        self.assertEqual(sum(len(roster) for roster in rosters.values()), 38)
        self.assertEqual(len(set(rosters["original"] + rosters["index"])), 38)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            audit = root / reference.AUDIT
            audit.parent.mkdir(parents=True)
            audit.write_bytes(self.parent)
            with patch.object(history.tempfile, "TemporaryDirectory") as constructor:
                for kind in ("original", "index"):
                    with self.assertRaisesRegex(ValueError, "JSONL"):
                        history.verified_seventh_suite(unittest.TestLoader(), kind=kind, root=root)
                constructor.assert_not_called()
        self.assertIs(reference.original_audit_binding()["jsonl_projection_applied"], True)



def load_tests(loader, standard_tests, pattern):
    """Run the exact 8 jsonl guards through the verified thirteenth parent."""
    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite
    return verified_thirteenth_suite(loader, Path(__file__), kind="jsonl")

if __name__ == "__main__":
    unittest.main()
