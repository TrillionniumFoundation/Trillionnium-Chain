"""Bind active twelve; keep all 73 earlier guard bodies on verified parents."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as reference
from hia.tests import worker_audit_verified_eleventh_parent as history


class AuditLookupRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = (
            reference.AUDIT, reference.JSONL_LIB,
            reference.LOOKUP_BOUNDARY, reference.LOOKUP_NATIVE,
            reference.INDEX_VALIDATION_BOUNDARY, reference.INDEX_VALIDATION_NATIVE,
            reference.QUERY_BOUNDARY, reference.PROVENANCE_BOUNDARY,
            reference.PROVENANCE_NATIVE, *(row[0] for row in reference.QUERY_NATIVE_SOURCES),
        )
        cls.files = {rel: (reference.ROOT / rel).read_bytes() for rel in paths}
        cls.active = cls.files[reference.AUDIT]
        cls.active_lib = cls.files[reference.JSONL_LIB]
        cls.parent = reference.recover_lookup_parent(cls.active)
        cls.parent_lib = reference.recover_lookup_lib_parent(cls.active_lib)
        cls.original = reference.recover_original_audit(cls.active)

    def install_current(self, root, overrides=None):
        for rel, raw in {**self.files, **(overrides or {})}.items():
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
            reference.recover_lookup_parent(raw)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "audit.rs"
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, diagnostic):
                reference.read_original_audit(path)

    def test_active_twelfth_and_all_recovered_parents_have_explicit_identities(self):
        binding = reference.original_audit_binding()
        self.assertEqual((len(self.active), sha256(self.active).hexdigest()),
                         (reference.LOOKUP_ACTIVE_BYTES, reference.LOOKUP_ACTIVE_SHA256))
        self.assertEqual((len(self.parent), sha256(self.parent).hexdigest()),
                         (132606, reference.INDEX_VALIDATION_ACTIVE_SHA256))
        self.assertEqual((len(self.parent_lib), sha256(self.parent_lib).hexdigest()),
                         (5400, reference.INDEX_VALIDATION_LIB_ACTIVE_SHA256))
        self.assertEqual((len(self.original), sha256(self.original).hexdigest()),
                         (21031, reference.ORIGINAL_SHA256))
        self.assertEqual(binding["active_file_bytes"], reference.LOOKUP_ACTIVE_BYTES)
        self.assertEqual(binding["active_file_sha256"], reference.LOOKUP_ACTIVE_SHA256)
        for name in ("lookup_projection_applied", "index_validation_projection_applied",
                     "query_projection_applied", "provenance_projection_applied",
                     "jsonl_projection_applied", "index_projection_applied"):
            self.assertIs(binding[name], True)
        self.assertEqual(binding["lookup_parent_file_bytes"], 132606)
        self.assertEqual(binding["lookup_lib_file_bytes"], reference.LOOKUP_LIB_ACTIVE_BYTES)
        self.assertEqual(binding["lookup_parent_lib_bytes"], 5400)
        self.assertEqual(binding["lookup_original_function_bytes"], 1472)
        self.assertEqual(binding["lookup_selected_region_bytes"], reference.LOOKUP_REGION_BYTES)
        self.assertEqual(binding["lookup_selected_source"], "active_file")
        self.assertEqual(binding["index_validation_selected_source"], "verified_lookup_parent")
        self.assertEqual(binding["index_validation_lib_file_bytes"], 5400)
        self.assertEqual(binding["query_selected_source"], "verified_index_validation_parent")
        self.assertEqual(binding["query_lib_file_bytes"], 5338)
        self.assertEqual(binding["provenance_selected_source"], "verified_query_parent")
        self.assertEqual(binding["provenance_lib_file_bytes"], 5287)
        self.assertEqual(binding["jsonl_lib_file_bytes"], 5231)
        self.assertEqual(binding["lookup_native_sha256"], reference.LOOKUP_NATIVE_SHA256)
        tenth = reference.recover_index_validation_parent(self.parent)
        ninth = reference.recover_query_parent(tenth)
        eighth = reference.recover_provenance_parent(ninth)
        seventh = reference.recover_jsonl_parent(eighth)
        sixth = reference.recover_index_parent(seventh)
        for raw, count, digest in (
                (tenth, 120491, reference.QUERY_ACTIVE_SHA256),
                (ninth, 106753, reference.PROVENANCE_ACTIVE_SHA256),
                (eighth, 92075, reference.JSONL_ACTIVE_SHA256),
                (seventh, 71752, reference.INDEX_ACTIVE_SHA256),
                (sixth, 57890, reference.DISPLAY_ACTIVE_SHA256)):
            self.assertEqual((len(raw), sha256(raw).hexdigest()), (count, digest))
            self.assertEqual(reference.recover_original_audit(raw), self.original)
        self.assertEqual(reference.recover_original_audit(self.parent), self.original)
        self.assertEqual(reference.read_original_audit(), self.original)

    def test_historical_files_extra_bytes_and_old_lib_cannot_bind_as_current(self):
        tenth = reference.recover_index_validation_parent(self.parent)
        ninth = reference.recover_query_parent(tenth)
        eighth = reference.recover_provenance_parent(ninth)
        seventh = reference.recover_jsonl_parent(eighth)
        sixth = reference.recover_index_parent(seventh)
        fifth = reference.recover_display_parent(sixth)
        fourth = reference.recover_selection_parent(fifth)
        third = reference.recover_markdown_parent(fourth)
        for raw in (self.parent, tenth, ninth, eighth, seventh, sixth, fifth, fourth, third, self.original):
            self.assert_current_refuses(raw, "Selected audit lookup")
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root, {reference.AUDIT: raw})
                with self.assertRaisesRegex(ValueError, "Selected audit lookup"):
                    reference.original_audit_binding(root)
        for raw in (b"\n" + self.active, self.active + b"\n", self.active[:-1]):
            self.assert_current_refuses(raw, "audit")
        for lib in (self.parent_lib, self.active_lib + b"\n",
                    self.active_lib.replace(reference.LOOKUP_LIB_ADDITION, b"", 1)):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root, {reference.JSONL_LIB: lib})
                with self.assertRaisesRegex(ValueError, "Selected audit lookup lib identity differs"):
                    reference.original_audit_binding(root)

    def test_dispatch_original_scalar_body_and_retained_only_imports_are_exact(self):
        bounds = reference.lookup_selected_region(self.active)
        region = self.active[bounds[0]:bounds[1]]
        selected = reference.converter_block(region, reference.LOOKUP_SELECTED_DECLARATION)
        retained = reference.converter_block(region, reference.LOOKUP_RETAINED_DECLARATION)
        self.assertEqual((len(retained), sha256(retained).hexdigest()),
                         (1470, reference.LOOKUP_RETAINED_SHA256))
        original = retained.replace(reference.LOOKUP_RETAINED_DECLARATION,
                                    reference.LOOKUP_ORIGINAL_DECLARATION, 1)
        self.assertEqual((len(original), sha256(original).hexdigest()),
                         (1472, reference.LOOKUP_ORIGINAL_SHA256))
        self.assertIn(reference.CFG + reference.LOOKUP_RETAINED_DECLARATION, region)
        self.assertEqual(selected.count(
            b"trnm_worker_task_state_boundary::audit_lookup::normalize(value)"), 1)
        self.assertIn(b'.expect("native audit lookup projection must preserve its complete typed contract")',
                      selected)
        for forbidden in (b".trim(", b".to_ascii_lowercase(", b".unwrap_or",
                          b"normalize_provenance_fingerprint_lookup_original(",
                          b"if ", b"for ", b"normalized_provenance_label("):
            self.assertNotIn(forbidden, selected)
        for before, after in (
                (b"normalize_provenance_fingerprint_lookup_original(value)",
                 b"normalize_provenance_fingerprint_lookup(value)"),
                (b"audit_lookup::normalize(value)", b"audit_lookup::normalize(value.trim())"),
                (b"audit_lookup::normalize(value)", b"audit_lookup::normalize_changed(value)"),
                (b'.expect("native audit lookup projection must preserve its complete typed contract")',
                 b".unwrap_or(None)"),
                (b"for _ in 0..16", b"for _ in 0..15"),
                (b"normalized_provenance_label(Some(normalized.as_str()), 128)",
                 b"normalized_provenance_label(Some(normalized.as_str()), 127)"),
                (b"trim_boundary_audit_fillers(normalized.as_str())",
                 b"normalized.as_str().trim()"),
                (reference.CFG + reference.LOOKUP_RETAINED_DECLARATION,
                 reference.LOOKUP_RETAINED_DECLARATION)):
            with self.subTest(mutation=before):
                self.assert_current_refuses(self.mutate(bounds, before, after),
                                            "Selected audit lookup region bytes differ")
        for before, after in (
                (reference.LOOKUP_REGION_START, reference.LOOKUP_ORIGINAL_DECLARATION),
                (reference.LOOKUP_SELECTED_DECLARATION,
                 reference.LOOKUP_REGION_START)):
            self.assert_current_refuses(self.mutate(bounds, before, after),
                                        "Selected audit lookup region boundary differs")
        imports_start, imports_end = reference.lookup_imports_region(self.active)
        imports = self.active[imports_start:imports_end]
        self.assertEqual((len(imports), sha256(imports).hexdigest()),
                         (386, reference.LOOKUP_IMPORTS_SHA256))
        self.assertTrue(imports.startswith(b"use crate::{load_ingress_records, MessageIngressRecord};\n"))
        self.assertEqual(imports.count(reference.CFG), 1)
        before_cfg, after_cfg = imports.split(reference.CFG)
        for name in (b"normalized_optional_field", b"normalized_provenance_label",
                     b"trim_boundary_audit_fillers"):
            self.assertNotIn(name, before_cfg)
            self.assertIn(name, after_cfg)
        for before, after in (
                (reference.CFG, b""),
                (reference.CFG, b"#[cfg(worker_decisions_hia)]\n"),
                (b"load_ingress_records, MessageIngressRecord",
                 b"load_ingress_records, normalized_optional_field, MessageIngressRecord"),
                (b"reputation_surface, trim_boundary_audit_fillers",
                 b"reputation_surface")):
            self.assert_current_refuses(
                self.mutate((imports_start, imports_end), before, after),
                "Selected audit lookup imports differ")

    def test_actual_two_stage_calls_and_independent_hit_record_order_remain_original(self):
        start, end = reference.query_handler_region(self.active)
        handler = self.active[start:end]
        old_start, old_end = reference.query_handler_region(self.parent)
        self.assertEqual(handler, self.parent[old_start:old_end])
        self.assertEqual((len(handler), sha256(handler).hexdigest()),
                         (2539, reference.QUERY_HANDLER_SHA256))
        generic = reference.converter_block(self.active, reference.LOOKUP_REGION_END)
        self.assertEqual(generic,
                         reference.converter_block(self.parent, reference.LOOKUP_REGION_END))
        self.assertEqual((len(generic), sha256(generic).hexdigest()),
                         (539, reference.LOOKUP_GENERIC_QUERY_SHA256))
        sequence = (
            b"validate_audit_export_index(&index, exports.len())?",
            b"normalize_provenance_fingerprint_lookup(raw.as_str())",
            b".ok_or_else(|| anyhow!(\"invalid provenance fingerprint filter\"))?",
            b"let hits = index\n            .by_provenance_fingerprint",
            b"query_audit_export_by_provenance_fingerprint(&exports, &index, &normalized)",
            b"(hits, rows, Some(normalized))",
            b"records: records.into_iter().map(QueryAuditRecord::from).collect()",
            b'println!("{}", serialize_constructed_query_audit_output(&out)?)',
        )
        locations = [handler.index(part) for part in sequence]
        self.assertEqual(locations, sorted(locations))
        generic_sequence = (
            b"normalize_provenance_fingerprint_lookup(provenance_fingerprint)",
            b"return Vec::new();",
            b".get(&normalized)",
            b".flat_map(|rows| rows.iter().filter_map(|idx| exports.get(*idx)))",
            b".collect()",
        )
        locations = [generic.index(part) for part in generic_sequence]
        self.assertEqual(locations, sorted(locations))
        self.assertEqual(handler.count(b"normalize_provenance_fingerprint_lookup(raw.as_str())"), 1)
        self.assertEqual(generic.count(b"normalize_provenance_fingerprint_lookup(provenance_fingerprint)"), 1)
        for before, after in (
                (b"normalize_provenance_fingerprint_lookup(raw.as_str())",
                 b"normalize_provenance_fingerprint_lookup_original(raw.as_str())"),
                (b"normalize_provenance_fingerprint_lookup(raw.as_str())",
                 b"normalize_provenance_fingerprint_lookup(raw.trim())"),
                (b"query_audit_export_by_provenance_fingerprint(&exports, &index, &normalized)",
                 b"query_audit_export_by_provenance_fingerprint(&exports, &index, &raw)"),
                (b"(hits, rows, Some(normalized))", b"(hits, rows, None)"),
                (b".get(&normalized)", b".get(&raw)"),
                (b"serialize_constructed_query_audit_output(&out)?",
                 b"serde_json::to_string_pretty(&out)?")):
            self.assert_current_refuses(self.mutate((start, end), before, after),
                                        "Selected audit query handler bytes differ")
        helper_start = self.active.index(reference.LOOKUP_REGION_END)
        helper_bounds = (helper_start, helper_start + len(generic))
        for before, after in (
                (b"normalize_provenance_fingerprint_lookup(provenance_fingerprint)",
                 b"normalize_provenance_fingerprint_lookup_original(provenance_fingerprint)"),
                (b".get(&normalized)", b".get(provenance_fingerprint)"),
                (b"return Vec::new();", b"return exports.iter().collect();"),
                (b"rows.iter().filter_map", b"rows.iter().rev().filter_map")):
            self.assert_current_refuses(self.mutate(helper_bounds, before, after),
                                        "Original audit lookup generic query helper changed")

    def test_original_helpers_neighbors_and_new_test_tail_cannot_drift(self):
        worker = (reference.ROOT / reference.AUDIT).parent
        main = (worker / "main.rs").read_bytes()
        self.assertEqual((len(main), sha256(main).hexdigest()), history.SIBLINGS["main.rs"])
        for declaration, length, digest in (
                (b"pub(crate) fn normalized_optional_field(", 184,
                 "c59e5a45832adb590e0455eb5ad2e93fbfe32db927fa7fc7b2b2879033c11070"),
                (b"pub(crate) fn normalized_provenance_label(", 436,
                 "e7e038b694df17f7cb74d469549356d816e4fc4b6d790b2f7071a3d8afbc14be"),
                (b"pub(crate) fn trim_boundary_audit_fillers(", 163,
                 "9aee024c4e24f5f1df7fdb8b55e70aabb6b24fa4228f9e5af037e82e4cdda32c"),
                (b"fn is_invisible_filler(", 1205,
                 "1064a78befdcc1194eb7ee6bedb593f46329f120fee1b91e96e8c9d1a4bf799c")):
            raw = reference.converter_block(main, declaration)
            self.assertEqual((len(raw), sha256(raw).hexdigest()), (length, digest))
        for declaration in (
                b"pub(crate) fn build_provenance_fingerprint(",
                b"fn to_enterprise_audit_export_selected(",
                reference.CFG + reference.INDEX_BUILDER_DECLARATION,
                reference.CFG + reference.INDEX_PHASE_DECLARATION,
                b"pub(crate) fn validate_audit_export_index("):
            self.assertEqual(reference.converter_block(self.active, declaration),
                             reference.converter_block(self.parent, declaration))
        # The import-only ownership change does not rewrite a helper body,
        # either actual caller, fingerprint construction, or neighboring code.
        type_marker = b"pub(crate) struct AuditExportIndex {"
        start = self.active.index(type_marker)
        end = self.active.index(b"\n}\n", start) + 3
        changed = self.active[:start] + self.active[start:end].replace(
            b"pub(crate) total_records: usize,", b"pub(crate) total_records: u32,", 1) + self.active[end:]
        self.assert_current_refuses(changed, "Retained eleventh-selected audit parent changed")
        start, end = reference.lookup_tests_region(self.active)
        tail = self.active[start:end]
        self.assertEqual(end, len(self.active))
        self.assertEqual((len(tail), sha256(tail).hexdigest()),
                         (9287, reference.LOOKUP_TESTS_SHA256))
        names = re.findall(rb"(?m)^    fn (selected_audit_lookup_\w+)\(\)", tail)
        expected = (
            b"selected_audit_lookup_preserves_complete_original_scalar_domain",
            b"selected_audit_lookup_preserves_two_stage_generic_query_semantics",
            b"selected_audit_lookup_retains_wide_input_domain_and_final_admission",
            b"selected_audit_lookup_preserves_large_generic_duplicate_and_unordered_hits",
        )
        self.assertEqual(tuple(names), expected)
        for before, after in (
                (b"for depth in [17usize, 32, 33]", b"for depth in [17usize]"),
                (b"6 * 1024 * 1024", b"6 * 1024"),
                (b"vec![record(\"generic\", 0); 100_001]",
                 b"vec![record(\"generic\", 0); 100_000]"),
                (b"assert_eq!(paired(&normalized), None);",
                 b"let _ = paired(&normalized);"),
                (b"assert_eq!(out.hit_indexes, [2, 0]);", b"let _ = &out.hit_indexes;"),
                (b"Some(128)", b"Some(127)")):
            self.assert_current_refuses(self.mutate((start, end), before, after),
                                        "Selected audit lookup tests bytes differ")
        self.assert_current_refuses(self.active[:start],
                                    "Selected audit lookup tests boundary differs")

    def test_current_extractors_reject_changed_lookup_before_compiler_or_native_work(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        for module in (scope, cells, preselection):
            self.assertIs(module.read_original_audit, reference.read_original_audit)
        changed = self.mutate(reference.lookup_selected_region(self.active),
                              b"audit_lookup::normalize(value)",
                              b"audit_lookup::normalize(value.trim())")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Selected audit lookup region bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Selected audit lookup region bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()
            binary = directory / "worker"
            binary.write_bytes(b"current lookup guard executable identity")
            build = {"repository_inputs": {}, "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule") as native:
                with self.assertRaisesRegex(ValueError, "Selected audit lookup region bytes differ"):
                    preselection.observe_original(binary, build, directory)
                native.assert_not_called()
            audit.write_bytes(self.active)
            self.assertEqual(reference.read_original_audit(audit), self.original)

    def test_native_boundary_kernel_and_module_declaration_are_bound(self):
        boundary = self.files[reference.LOOKUP_BOUNDARY]
        native = self.files[reference.LOOKUP_NATIVE]
        self.assertEqual((len(boundary), sha256(boundary).hexdigest()),
                         (5688, reference.LOOKUP_BOUNDARY_SHA256))
        self.assertEqual((len(native), sha256(native).hexdigest()),
                         (7740, reference.LOOKUP_NATIVE_SHA256))
        self.assertIn(b"trnm_worker_audit_lookup_hia_v1", boundary)
        self.assertIn(b"trnm_worker_audit_lookup_v1", native)
        self.assertEqual(self.active_lib.count(reference.LOOKUP_LIB_ADDITION), 1)
        cases = ((reference.LOOKUP_BOUNDARY, "boundary", boundary),
                 (reference.LOOKUP_NATIVE, "native", native))
        for rel, label, raw in cases:
            for changed in (raw + b"\n", raw[:-1]):
                with self.subTest(path=rel, identity=sha256(changed).hexdigest()):
                    with tempfile.TemporaryDirectory() as temporary:
                        root = Path(temporary)
                        self.install_current(root, {rel: changed})
                        with self.assertRaisesRegex(ValueError,
                                "lookup " + label + " source identity differs"):
                            reference.original_audit_binding(root)
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root)
                (root / rel).unlink()
                with self.assertRaisesRegex(ValueError,
                        "lookup " + label + " source is missing or aliased"):
                    reference.original_audit_binding(root)
        declaration = reference.LOOKUP_LIB_ADDITION.replace(
            b"#[cfg(worker_decisions_hia)]", b"#[cfg(not(worker_decisions_hia))]")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, {reference.JSONL_LIB:
                self.active_lib.replace(reference.LOOKUP_LIB_ADDITION, declaration, 1)})
            with self.assertRaisesRegex(ValueError,
                    "Selected audit lookup lib identity differs"):
                reference.original_audit_binding(root)

    def test_aliased_active_sources_and_historical_capsule_are_rejected(self):
        for rel in self.files:
            for symbolic in (False, True):
                with self.subTest(path=rel, symbolic=symbolic):
                    with tempfile.TemporaryDirectory() as temporary:
                        root = Path(temporary)
                        self.install_current(root)
                        path = root / rel
                        alias = path.with_name(path.name + ".alias")
                        if symbolic:
                            path.rename(alias)
                            path.symlink_to(alias.name)
                        else:
                            os.link(path, alias)
                        with self.assertRaisesRegex(ValueError, "missing or aliased"):
                            reference.original_audit_binding(root)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            real = root / "real"
            self.install_current(real)
            linked = root / "linked"
            linked.symlink_to(real, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                reference.original_audit_binding(linked)
        original_capsule = history.CAPSULE.read_bytes()
        for symbolic in (False, True):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                path = root / "capsule.py"
                alias = root / "alias.py"
                path.write_bytes(original_capsule)
                if symbolic:
                    path.rename(alias)
                    path.symlink_to(alias.name)
                else:
                    os.link(path, alias)
                with patch.object(history, "CAPSULE", path):
                    with self.assertRaisesRegex(ValueError,
                            "Historical eleventh fixture source is missing or aliased"):
                        history.historical_sources()

    def test_verified_eleventh_preserves_73_bodies_pins_and_all_exception_contexts(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        captured = history.historical_sources()
        self.assertEqual((len(captured["capsule"]), sha256(captured["capsule"]).hexdigest()),
                         (63965, history.CAPSULE_SHA256))

        def assignments(raw):
            text = raw.decode()
            return {tuple(target.id for target in node.targets if isinstance(target, ast.Name)):
                    ast.get_source_segment(text, node)
                    for node in ast.parse(text).body if isinstance(node, ast.Assign)}

        def methods(raw):
            text = raw.decode()
            return {node.name: ast.get_source_segment(text, node)
                    for node in ast.walk(ast.parse(text))
                    if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}

        current = assignments(Path(reference.__file__).read_bytes())
        earlier = (
            captured["worker_audit_sixth_parent_original.py"],
            captured["worker_audit_seventh_parent_original.py"],
            captured["worker_audit_eighth_parent_original.py"],
            captured["worker_audit_ninth_parent_original.py"],
            captured["worker_audit_tenth_parent_original.py"],
            captured["capsule"],
        )
        self.assertEqual([len(assignments(raw)) for raw in earlier],
                         [69, 94, 116, 147, 175, 206])
        for raw in earlier:
            for names, source in assignments(raw).items():
                self.assertEqual(current.get(names), source)
        for kind, (_, length, digest, count) in history.PARENT_TESTS.items():
            self.assertEqual((len(captured[kind]), sha256(captured[kind]).hexdigest()),
                             (length, digest))
            self.assertEqual(len(methods(captured[kind])), count)
            self.assertEqual(methods(captured[kind]), methods(captured[kind + "_live"]))
            active_hook, parent_hook = history.HOOKS[kind]
            self.assertEqual(captured[kind + "_live"].replace(active_hook, parent_hook, 1),
                             captured[kind])
        modules = (scope, cells, preselection)
        readers = [module.read_original_audit for module in modules]
        paths = (scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT)
        rosters = {}
        for kind, count in (("original", 29), ("index", 9), ("jsonl", 8),
                            ("provenance", 9), ("query", 9), ("index_validation", 9)):
            suite = history.verified_eleventh_suite(unittest.TestLoader(), kind=kind)
            self.assertEqual(suite.countTestCases(), count)
            context = suite.qualification_context
            self.assertEqual(context["scope"], "verified_eleventh_parent_only")
            self.assertEqual(context["guard_kind"], kind)
            self.assertEqual(context["current_active_file_bytes"], reference.LOOKUP_ACTIVE_BYTES)
            self.assertEqual(context["current_active_file_sha256"],
                             reference.LOOKUP_ACTIVE_SHA256)
            self.assertEqual(context["fixture_file_bytes"], 132606)
            self.assertEqual(context["fixture_file_sha256"], reference.INDEX_VALIDATION_ACTIVE_SHA256)
            self.assertEqual(context["fixture_lib_bytes"], 5400)
            rosters[kind] = context["tests"]
            inner_contexts = []
            node = context
            prior = 132606
            for name, size, kinds in (
                    ("tenth", 120491, {"original", "index", "jsonl", "provenance", "query"}),
                    ("ninth", 106753, {"original", "index", "jsonl", "provenance"}),
                    ("eighth", 92075, {"original", "index", "jsonl"}),
                    ("seventh", 71752, {"original", "index"}),
                    ("sixth", 57890, {"original"})):
                if kind in kinds:
                    node = node["inner_" + name + "_context"]
                    inner_contexts.append(node)
                    self.assertEqual(node["scope"], "verified_" + name + "_parent_only")
                    self.assertEqual(node["current_active_file_bytes"], prior)
                    self.assertEqual(node["fixture_file_bytes"], size)
                    prior = size
            if kind == "index_validation":
                self.assertTrue(all(name.startswith(history.HISTORICAL_VALIDATION_MODULE_NAME + ".")
                                    for name in context["tests"]))
            with patch.object(unittest.TestCase, "run",
                              side_effect=RuntimeError("eleventh nested exception restoration witness")):
                with self.assertRaisesRegex(RuntimeError, "nested exception restoration witness"):
                    suite.run(unittest.TestResult())
            self.assertIsNone(suite.temporary)
            self.assertIs(context["extractor_contexts_restored"], True)
            for inner in inner_contexts:
                self.assertIs(inner["extractor_contexts_restored"], True)
            for module, reader in zip(modules, readers, strict=True):
                self.assertIs(module.read_original_audit, reader)
                self.assertIs(module.read_original_audit, reference.read_original_audit)
            for actual, before in zip((scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT),
                                      paths, strict=True):
                self.assertIs(actual, before)
        names = [name for roster in rosters.values() for name in roster]
        self.assertEqual(len(names), 73)
        self.assertEqual(len(set(names)), 73)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, {reference.AUDIT: self.parent, reference.JSONL_LIB: self.parent_lib})
            with patch.object(history.tempfile, "TemporaryDirectory") as constructor:
                for kind in history.PARENT_TESTS:
                    with self.assertRaisesRegex(ValueError, "Selected audit lookup"):
                        history.verified_eleventh_suite(unittest.TestLoader(), kind=kind, root=root)
                constructor.assert_not_called()
        self.assertIs(reference.original_audit_binding()["lookup_projection_applied"], True)


def load_tests(loader, standard_tests, pattern):
    """Run the exact 9 lookup guards through the verified thirteenth parent."""
    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite
    return verified_thirteenth_suite(loader, Path(__file__), kind="lookup")



if __name__ == "__main__":
    unittest.main()
