"""Bind active nine and preserve all 46 earlier guards on explicit parents."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as reference
from hia.tests import worker_audit_verified_eighth_parent as history


class AuditProvenanceRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = (reference.ROOT / reference.AUDIT).read_bytes()
        cls.active_lib = (reference.ROOT / reference.JSONL_LIB).read_bytes()
        cls.boundary = (reference.ROOT / reference.PROVENANCE_BOUNDARY).read_bytes()
        cls.native = (reference.ROOT / reference.PROVENANCE_NATIVE).read_bytes()
        cls.parent = reference.recover_provenance_parent(cls.active)
        cls.parent_lib = reference.recover_provenance_lib_parent(cls.active_lib)
        cls.original = reference.recover_original_audit(cls.active)

    def install_current(self, root, *, audit=None, lib=None, boundary=None, native=None):
        files = {
            reference.AUDIT: self.active if audit is None else audit,
            reference.JSONL_LIB: self.active_lib if lib is None else lib,
            reference.PROVENANCE_BOUNDARY: self.boundary if boundary is None else boundary,
            reference.PROVENANCE_NATIVE: self.native if native is None else native,
        }
        for rel, raw in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)

    def mutate(self, bounds, before, after):
        start, end = bounds
        region = self.active[start:end]
        self.assertIn(before, region)
        changed = self.active[:start] + region.replace(before, after, 1) + self.active[end:]
        self.assertNotEqual(changed, self.active)
        return changed

    def assert_current_refuses(self, raw, diagnostic):
        with self.assertRaisesRegex(ValueError, diagnostic):
            reference.recover_provenance_parent(raw)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "audit.rs"
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, diagnostic):
                reference.read_original_audit(path)

    def test_active_ninth_and_every_inverse_layer_have_explicit_identities(self):
        binding = reference.original_audit_binding()
        self.assertEqual((len(self.active), sha256(self.active).hexdigest()),
                         (106753, reference.PROVENANCE_ACTIVE_SHA256))
        self.assertEqual((len(self.parent), sha256(self.parent).hexdigest()),
                         (92075, reference.PROVENANCE_PARENT_SHA256))
        self.assertEqual((len(self.parent_lib), sha256(self.parent_lib).hexdigest()),
                         (5231, reference.PROVENANCE_LIB_PARENT_SHA256))
        self.assertEqual((len(self.original), sha256(self.original).hexdigest()),
                         (21031, reference.ORIGINAL_SHA256))
        self.assertEqual(binding["active_file_bytes"], 106753)
        self.assertEqual(binding["active_file_sha256"], reference.PROVENANCE_ACTIVE_SHA256)
        for name in ("provenance_projection_applied", "jsonl_projection_applied",
                     "index_projection_applied"):
            self.assertIs(binding[name], True)
        self.assertEqual(binding["provenance_parent_file_bytes"], 92075)
        self.assertEqual(binding["provenance_lib_file_bytes"], 5287)
        self.assertEqual(binding["jsonl_lib_file_bytes"], 5231)
        self.assertEqual(binding["jsonl_selected_helper_source"], "verified_provenance_parent")
        self.assertEqual(binding["jsonl_selected_seam_source"], "verified_provenance_parent")
        self.assertEqual(binding["jsonl_selected_tests_source"], "verified_provenance_parent")
        seventh = reference.recover_jsonl_parent(self.parent)
        self.assertEqual((len(seventh), sha256(seventh).hexdigest()),
                         (71752, reference.INDEX_ACTIVE_SHA256))
        sixth = reference.recover_index_parent(seventh)
        self.assertEqual((len(sixth), sha256(sixth).hexdigest()),
                         (57890, reference.DISPLAY_ACTIVE_SHA256))
        self.assertEqual(reference.recover_original_audit(self.parent), self.original)
        self.assertEqual(reference.recover_original_audit(seventh), self.original)
        self.assertEqual(reference.recover_original_audit(sixth), self.original)
        self.assertEqual(reference.read_original_audit(), self.original)

    def test_historical_audit_and_lib_files_cannot_bind_as_current(self):
        seventh = reference.recover_jsonl_parent(self.parent)
        sixth = reference.recover_index_parent(seventh)
        older = (self.parent, seventh, sixth, reference.recover_display_parent(sixth),
                 reference.recover_selection_parent(sixth),
                 reference.recover_markdown_parent(sixth), self.original)
        for raw in older:
            with self.subTest(identity=sha256(raw).hexdigest()):
                self.assert_current_refuses(raw, "provenance")
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    self.install_current(root, audit=raw)
                    with self.assertRaisesRegex(ValueError, "provenance"):
                        reference.original_audit_binding(root)
        for raw in (self.parent_lib, self.active_lib + b"\n", self.active_lib[:-1],
                    self.active_lib.replace(reference.PROVENANCE_LIB_ADDITION, b"", 1),
                    self.active_lib.replace(reference.PROVENANCE_LIB_ADDITION,
                                            reference.PROVENANCE_LIB_ADDITION * 2, 1),
                    self.active_lib.replace(b"pub mod audit_provenance;",
                                            b"pub mod wrong_provenance;", 1)):
            with self.subTest(lib=sha256(raw).hexdigest()):
                with self.assertRaisesRegex(ValueError, "provenance lib"):
                    reference.recover_provenance_lib_parent(raw)
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    self.install_current(root, lib=raw)
                    with self.assertRaisesRegex(ValueError, "provenance lib"):
                        reference.original_audit_binding(root)

    def test_three_calls_gating_imports_and_fingerprint_reputation_order_are_exact(self):
        start, end = reference.provenance_selected_region(self.active)
        selected = self.active[start:end]
        self.assertEqual(selected.count(b"project_provenance("), 3)
        for forbidden in (b"normalized_", b".unwrap_or", b".trim(", b".filter(", b".sort("):
            self.assertNotIn(forbidden, selected)
        operations = (
            b"let schema_version = project(",
            b'let is_v2 = schema_version.as_deref() == Some("llm.v2");',
            b"let provider = project(", b"let model = project(", b"let adapter = project(",
            b"let agent_protocol = is_v2", b"ProvenanceField::AgentProtocol,",
            b"let compliance_profile = is_v2", b"ProvenanceField::ComplianceProfile,",
            b"let provenance_fingerprint = build_provenance_fingerprint(",
            b"AUDIT_REPUTATION_NATIVE_CALLS.with(",
            b"audit_reputation::project(rec.reputation_delta)",
            b"    EnterpriseAuditExportRecord {\n", b"provider_request_id: project_provenance(",
            b"ProvenanceField::ProviderRequestId,", b"rec.provider_request_id.as_deref(),",
        )
        offsets = [selected.index(part) for part in operations]
        self.assertEqual(offsets, sorted(offsets))
        self.assertEqual(selected.count(b".then(|| {"), 2)
        self.assertEqual(selected.count(b"        .flatten();"), 2)
        self.assertEqual(self.active.count(reference.PROVENANCE_SELECTED_IMPORTS), 1)
        imports = reference.PROVENANCE_SELECTED_IMPORTS
        cfg = imports.index(reference.CFG)
        for name in (b"normalized_agent_protocol", b"normalized_compliance_profile",
                     b"normalized_provider_request_id"):
            self.assertEqual(imports.count(name), 1)
            self.assertGreater(imports.index(name), cfg)
        retained = reference.converter_block(self.active, reference.RETAINED_DECLARATION)
        self.assertEqual(retained, reference.converter_block(self.parent, reference.RETAINED_DECLARATION))
        fingerprint = b"fn build_provenance_fingerprint("
        self.assertEqual(reference.converter_block(self.active, fingerprint),
                         reference.converter_block(self.parent, fingerprint))
        common_start = b"    let provenance_fingerprint = build_provenance_fingerprint("
        common_end = b"    EnterpriseAuditExportRecord {\n"
        original_selected = reference.PROVENANCE_ORIGINAL_SELECTED
        self.assertEqual(selected[selected.index(common_start):selected.index(common_end)],
                         original_selected[original_selected.index(common_start):
                                           original_selected.index(common_end)])
        self.assertEqual(reference.converter_block(self.active, reference.INDEX_HANDLER_START),
                         reference.converter_block(self.parent, reference.INDEX_HANDLER_START))
        self.assertIn(reference.JSONL_SELECTED_SEAM, self.active)
        self.assertEqual(self.active.count(reference.JSONL_SELECTED_SEAM), 1)

    def test_mapping_gates_import_cfg_and_native_call_mutations_refuse(self):
        selected = reference.provenance_selected_region(self.active)
        changes = (
            (b"project as project_provenance", b"project as fallback_provenance"),
            (b"ProvenanceField::ProviderRequestId,", b"ProvenanceField::AgentProtocol,"),
            (b"ProvenanceField::AgentProtocol,", b"ProvenanceField::ComplianceProfile,"),
            (b"ProvenanceField::ComplianceProfile,", b"ProvenanceField::ProviderRequestId,"),
            (b"rec.provider_request_id.as_deref()", b"Some(rec.request_id.as_str())"),
            (b"p.agent_protocol.as_deref()", b"p.compliance_profile.as_deref()"),
            (b"p.compliance_profile.as_deref()", b"p.agent_protocol.as_deref()"),
            (b'let is_v2 = schema_version.as_deref() == Some("llm.v2");',
             b"let is_v2 = true;"),
            (b"let agent_protocol = is_v2", b"let agent_protocol = true"),
            (b"let compliance_profile = is_v2", b"let compliance_profile = false"),
            (b"        .flatten();", b"        .flatten().or(Some(String::new()));"),
            (b'            .expect("selected native Worker audit protocol projection refused its typed request")',
             b"            .unwrap_or(None)"),
            (b"provider_request_id: project_provenance(", b"provider_request_id: fallback_project("),
            (b"    let provenance_fingerprint = build_provenance_fingerprint(",
             b"    let provenance_fingerprint = different_fingerprint_inputs("),
            (b"        agent_protocol.as_deref(),\n        compliance_profile.as_deref(),",
             b"        compliance_profile.as_deref(),\n        agent_protocol.as_deref(),"),
            (b"audit_reputation::project(rec.reputation_delta)", b"audit_reputation::project(None)"),
        )
        for before, after in changes:
            with self.subTest(change=before):
                self.assert_current_refuses(self.mutate(selected, before, after),
                                            "Selected audit provenance converter bytes differ")
        imports = reference.provenance_imports_region(self.active)
        for before, after in (
            (reference.CFG, b"#[cfg(worker_decisions_hia)]\n"),
            (b"normalized_agent_protocol", b"other_agent_protocol"),
            (b"normalized_compliance_profile", b"other_compliance_profile"),
            (b"normalized_provider_request_id", b"other_provider_request_id"),
        ):
            with self.subTest(import_change=before):
                self.assert_current_refuses(self.mutate(imports, before, after),
                                            "Selected audit provenance imports differ")
        marker = reference.PROVENANCE_SELECTED_CFG + reference.PROVENANCE_SELECTED_DECLARATION
        changed = self.active.replace(marker, marker.replace(b"worker_decisions_hia", b"test"), 1)
        self.assert_current_refuses(changed, "Selected audit provenance converter boundary differs")

    def test_retained_original_fingerprint_io_index_and_prior_tests_cannot_change(self):
        for before, after in (
            (b"let index = prepare_export_audit_index(&exports)?;",
             b"let index = prepare_export_audit_index(&[])?;"),
            (b"index.for_query()", b"&index.index"),
            (b"index.serialize_pretty()?", b"String::new()"),
            (b"let mut file = fs::File::create(&output_file)?;",
             b"let mut file = fs::File::open(&output_file)?;"),
            (b'file.write_all(b"\\n")?;', b'file.write_all(b"\\r\\n")?;'),
            (b"records.iter().zip(selection)", b"records.iter().rev().zip(selection)"),
            (b"fn build_provenance_fingerprint(", b"fn  build_provenance_fingerprint("),
            (b"for mask in 0u16..512", b"for mask in 0u16..2"),
            (b"for mask in 0u8..64", b"for mask in 0u8..2"),
        ):
            self.assertIn(before, self.parent)
            changed = self.active.replace(before, after, 1)
            with self.subTest(retained=before):
                self.assert_current_refuses(changed, "Retained eighth-selected audit parent changed")
        start = self.active.index(reference.RETAINED_DECLARATION)
        original = reference.converter_block(self.active, reference.RETAINED_DECLARATION)
        changed = self.mutate((start, start + len(original)),
                              b"status: rec.status.clone(),", b"status: rec.request_id.clone(),")
        self.assert_current_refuses(changed, "Retained eighth-selected audit parent changed")

    def test_missing_duplicate_reordered_regions_tests_and_extra_bytes_refuse(self):
        ins, ine = reference.provenance_imports_region(self.active)
        ss, se = reference.provenance_selected_region(self.active)
        ts, te = reference.provenance_tests_region(self.active)
        imports, selected, tests = self.active[ins:ine], self.active[ss:se], self.active[ts:te]
        candidates = (
            self.active[:ins] + self.active[ine:],
            self.active[:ins] + imports * 2 + self.active[ine:],
            self.active[:ss] + self.active[se:],
            self.active[:ss] + selected * 2 + self.active[se:],
            self.active[:ts], self.active + tests,
            self.active[:ss] + self.active[se:ts] + selected + tests,
            self.active.replace(reference.PROVENANCE_TESTS_START,
                                reference.PROVENANCE_TESTS_START.replace(b"all(test,", b"any(test,"), 1),
            self.active[:ts] + b"// unexpected provenance separator\n" + tests,
            self.active + b"\n", self.active[:-1], b"// unexpected prefix\n" + self.active,
        )
        for raw in candidates:
            with self.subTest(identity=sha256(raw).hexdigest()):
                self.assertNotEqual(raw, self.active)
                self.assert_current_refuses(raw, "audit")
        tests = self.active[ts:te]
        self.assertEqual(re.findall(rb"(?m)^    fn (selected_audit_provenance_[A-Za-z0-9_]+)\(", tests), [
            b"selected_audit_provenance_options_limits_aliases_and_v2_gating_match_original",
            b"selected_audit_provenance_unicode_controls_and_fillers_match_original",
            b"selected_audit_provenance_complete_raw_fields_over_seventeen_mib_match_original",
            b"selected_audit_provenance_real_export_preserves_full_rows_index_and_fingerprint_inputs",
        ])
        for before, after in (
            (b".chain(0..=31)", b".chain(0..=1)"),
            (b".chain(127..=159)", b".chain(127..=128)"),
            (b"(17 << 20)", b"(17 << 10)"),
            (b"assert_eq!(selected, original);", b"assert_eq!(selected, selected);"),
            (b"(0..129).map(record)", b"(0..2).map(record)"),
        ):
            self.assert_current_refuses(self.mutate((ts, te), before, after),
                                        "Selected audit provenance tests bytes differ")

    def test_current_extractors_refuse_changes_before_compiler_or_native_work(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        for module in (scope, cells, preselection):
            self.assertIs(module.read_original_audit, reference.read_original_audit)
        changed = self.mutate(reference.provenance_selected_region(self.active),
                              b"ProvenanceField::AgentProtocol,", b"ProvenanceField::ComplianceProfile,")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Selected audit provenance converter bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Selected audit provenance converter bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()
            binary = directory / "worker"
            binary.write_bytes(b"current provenance guard executable identity")
            build = {"repository_inputs": {}, "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule") as native:
                with self.assertRaisesRegex(ValueError, "Selected audit provenance converter bytes differ"):
                    preselection.observe_original(binary, build, directory)
                native.assert_not_called()
            audit.write_bytes(self.active)
            self.assertEqual(reference.read_original_audit(audit), self.original)
            alias = directory / "alias.rs"
            alias.symlink_to(audit)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                reference.read_original_audit(alias)
            hardlink = directory / "hard.rs"
            os.link(audit, hardlink)
            for path in (audit, hardlink):
                with self.assertRaisesRegex(ValueError, "missing or aliased"):
                    reference.read_original_audit(path)

    def test_native_boundary_kernel_and_declarations_are_bound_before_observation(self):
        self.assertEqual((len(self.boundary), sha256(self.boundary).hexdigest()),
                         (reference.PROVENANCE_BOUNDARY_BYTES, reference.PROVENANCE_BOUNDARY_SHA256))
        self.assertEqual((len(self.native), sha256(self.native).hexdigest()),
                         (reference.PROVENANCE_NATIVE_BYTES, reference.PROVENANCE_NATIVE_SHA256))
        self.assertIn(b"trnm_worker_audit_provenance_hia_v1", self.boundary)
        self.assertEqual(self.active_lib.count(reference.PROVENANCE_LIB_ADDITION), 1)
        for field, label, raw in (("boundary", "boundary", self.boundary),
                                  ("native", "native", self.native)):
            for changed in (raw + b"\n", raw[:-1]):
                with self.subTest(field=field, identity=sha256(changed).hexdigest()):
                    with tempfile.TemporaryDirectory() as temporary:
                        root = Path(temporary)
                        self.install_current(root, **{field: changed})
                        with self.assertRaisesRegex(ValueError, "provenance " + label + " source identity differs"):
                            reference.original_audit_binding(root)
        for rel, label in ((reference.JSONL_LIB, "lib"),
                           (reference.PROVENANCE_BOUNDARY, "boundary"),
                           (reference.PROVENANCE_NATIVE, "native")):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root)
                path = root / rel
                alias = path.with_name(path.name + ".alias")
                os.link(path, alias)
                with self.assertRaisesRegex(ValueError, "provenance " + label + " source is missing or aliased"):
                    reference.original_audit_binding(root)

    def test_verified_eighth_preserves_46_bodies_pins_and_all_nested_contexts_restore(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        captured = history.historical_sources()
        self.assertEqual((len(captured["capsule"]), sha256(captured["capsule"]).hexdigest()),
                         (34418, history.CAPSULE_SHA256))

        def assignments(raw):
            text = raw.decode()
            return {tuple(target.id for target in node.targets if isinstance(target, ast.Name)):
                    ast.get_source_segment(text, node)
                    for node in ast.parse(text).body if isinstance(node, ast.Assign)}

        current_assignments = assignments(Path(reference.__file__).read_bytes())
        parent_sources = (
            captured["worker_audit_sixth_parent_original.py"],
            captured["worker_audit_seventh_parent_original.py"],
            captured["capsule"],
        )
        self.assertEqual(len(assignments(parent_sources[0])), 69)
        self.assertEqual(len(assignments(parent_sources[1])), 94)
        for parent in parent_sources:
            for names, source in assignments(parent).items():
                self.assertEqual(current_assignments.get(names), source)
        for kind, (_, length, identity, count) in history.PARENT_TESTS.items():
            self.assertEqual((len(captured[kind]), sha256(captured[kind]).hexdigest()),
                             (length, identity))
            source = captured[kind].decode()
            methods = [node for node in ast.walk(ast.parse(source))
                       if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
            self.assertEqual(len(methods), count)
            active_hook, parent_hook = history.HOOKS[kind]
            self.assertEqual(captured[kind + "_live"].replace(active_hook, parent_hook, 1),
                             captured[kind])
        modules = (scope, cells, preselection)
        readers = [module.read_original_audit for module in modules]
        paths = (scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT)

        class InterruptedCase(unittest.TestCase):
            def run(self, result=None):
                raise RuntimeError("eighth outer suite exception restoration witness")

        rosters = {}
        for kind, count in (("original", 29), ("index", 9), ("jsonl", 8)):
            suite = history.verified_eighth_suite(unittest.TestLoader(), kind=kind)
            self.assertEqual(suite.countTestCases(), count)
            context = suite.qualification_context
            self.assertEqual(context["scope"], "verified_eighth_parent_only")
            self.assertEqual(context["guard_kind"], kind)
            self.assertEqual(context["current_active_file_bytes"], 106753)
            self.assertEqual(context["current_active_file_sha256"], reference.PROVENANCE_ACTIVE_SHA256)
            self.assertEqual(context["fixture_file_bytes"], 92075)
            self.assertEqual(context["fixture_file_sha256"], reference.JSONL_ACTIVE_SHA256)
            self.assertEqual(context["fixture_lib_bytes"], 5231)
            rosters[kind] = context["tests"]
            if kind in {"original", "index"}:
                seventh = context["inner_seventh_context"]
                self.assertEqual(seventh["scope"], "verified_seventh_parent_only")
                self.assertEqual(seventh["current_active_file_bytes"], 92075)
                self.assertEqual(seventh["fixture_file_bytes"], 71752)
                if kind == "original":
                    sixth = seventh["inner_sixth_context"]
                    self.assertEqual(sixth["scope"], "verified_sixth_parent_only")
                    self.assertEqual(sixth["current_active_file_bytes"], 71752)
                    self.assertEqual(sixth["fixture_file_bytes"], 57890)
            else:
                self.assertTrue(all(name.startswith(history.HISTORICAL_JSONL_MODULE_NAME + ".")
                                    for name in context["tests"]))
            suite._tests = [InterruptedCase()]
            with self.assertRaisesRegex(RuntimeError, "outer suite exception restoration witness"):
                suite.run(unittest.TestResult())
            self.assertIsNone(suite.temporary)
            self.assertIs(context["extractor_contexts_restored"], True)
            for module, original in zip(modules, readers):
                self.assertIs(module.read_original_audit, original)
                self.assertIs(module.read_original_audit, reference.read_original_audit)
            for actual, original in zip((scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT), paths):
                self.assertIs(actual, original)
        names = [name for roster in rosters.values() for name in roster]
        self.assertEqual(len(names), 46)
        self.assertEqual(len(set(names)), 46)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, audit=self.parent, lib=self.parent_lib)
            with patch.object(history.tempfile, "TemporaryDirectory") as constructor:
                for kind in history.PARENT_TESTS:
                    with self.assertRaisesRegex(ValueError, "provenance"):
                        history.verified_eighth_suite(unittest.TestLoader(), kind=kind, root=root)
                constructor.assert_not_called()
        self.assertIs(reference.original_audit_binding()["provenance_projection_applied"], True)




def load_tests(loader, standard_tests, pattern):
    """Run the exact 9 provenance guards through the verified thirteenth parent."""
    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite
    return verified_thirteenth_suite(loader, Path(__file__), kind="provenance")

if __name__ == "__main__":
    unittest.main()
