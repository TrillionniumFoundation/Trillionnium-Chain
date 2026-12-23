"""Bind active thirteen; keep all 82 earlier guard bodies on verified parents."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as reference
from hia.tests import worker_audit_verified_twelfth_parent as history


class AuditQueryOffsetsRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = (
            reference.AUDIT, reference.JSONL_LIB,
            reference.QUERY_OFFSETS_BOUNDARY, reference.QUERY_OFFSETS_NATIVE,
            reference.LOOKUP_BOUNDARY, reference.LOOKUP_NATIVE,
            reference.INDEX_VALIDATION_BOUNDARY, reference.INDEX_VALIDATION_NATIVE,
            reference.QUERY_BOUNDARY, reference.PROVENANCE_BOUNDARY,
            reference.PROVENANCE_NATIVE, *(row[0] for row in reference.QUERY_NATIVE_SOURCES),
        )
        cls.files = {rel: (reference.ROOT / rel).read_bytes() for rel in paths}
        cls.active = cls.files[reference.AUDIT]
        cls.active_lib = cls.files[reference.JSONL_LIB]
        cls.parent = reference.recover_query_offsets_parent(cls.active)
        cls.parent_lib = reference.recover_query_offsets_lib_parent(cls.active_lib)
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
            reference.recover_query_offsets_parent(raw)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "audit.rs"
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, diagnostic):
                reference.read_original_audit(path)

    def test_active_thirteenth_and_all_recovered_parents_have_explicit_identities(self):
        binding = reference.original_audit_binding()
        self.assertEqual((len(self.active), sha256(self.active).hexdigest()),
                         (154511, reference.QUERY_OFFSETS_ACTIVE_SHA256))
        self.assertEqual((len(self.parent), sha256(self.parent).hexdigest()),
                         (142392, reference.LOOKUP_ACTIVE_SHA256))
        self.assertEqual((len(self.parent_lib), sha256(self.parent_lib).hexdigest()),
                         (5452, reference.LOOKUP_LIB_ACTIVE_SHA256))
        self.assertEqual((len(self.original), sha256(self.original).hexdigest()),
                         (21031, reference.ORIGINAL_SHA256))
        self.assertEqual(binding["active_file_bytes"], reference.QUERY_OFFSETS_ACTIVE_BYTES)
        self.assertEqual(binding["active_file_sha256"], reference.QUERY_OFFSETS_ACTIVE_SHA256)
        for name in ("query_offsets_projection_applied", "lookup_projection_applied",
                     "index_validation_projection_applied", "query_projection_applied",
                     "provenance_projection_applied", "jsonl_projection_applied",
                     "index_projection_applied"):
            self.assertIs(binding[name], True)
        self.assertEqual(binding["query_offsets_parent_file_bytes"], 142392)
        self.assertEqual(binding["query_offsets_lib_file_bytes"], 5511)
        self.assertEqual(binding["query_offsets_parent_lib_bytes"], 5452)
        self.assertEqual(binding["query_offsets_original_task_bytes"], 370)
        self.assertEqual(binding["query_offsets_original_fingerprint_bytes"], 539)
        self.assertEqual(binding["query_offsets_selected_source"], "active_file")
        self.assertEqual(binding["lookup_selected_source"], "verified_query_offsets_parent")
        self.assertEqual(binding["lookup_lib_file_bytes"], 5452)
        self.assertEqual(binding["index_validation_selected_source"], "verified_lookup_parent")
        self.assertEqual(binding["index_validation_lib_file_bytes"], 5400)
        self.assertEqual(binding["query_selected_source"], "verified_index_validation_parent")
        self.assertEqual(binding["query_lib_file_bytes"], 5338)
        self.assertEqual(binding["provenance_lib_file_bytes"], 5287)
        self.assertEqual(binding["jsonl_lib_file_bytes"], 5231)
        self.assertEqual(binding["query_offsets_native_sha256"], reference.QUERY_OFFSETS_NATIVE_SHA256)
        eleventh = reference.recover_lookup_parent(self.parent)
        tenth = reference.recover_index_validation_parent(eleventh)
        ninth = reference.recover_query_parent(tenth)
        eighth = reference.recover_provenance_parent(ninth)
        seventh = reference.recover_jsonl_parent(eighth)
        sixth = reference.recover_index_parent(seventh)
        for raw, count, digest in (
                (eleventh, 132606, reference.INDEX_VALIDATION_ACTIVE_SHA256),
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
        eleventh = reference.recover_lookup_parent(self.parent)
        tenth = reference.recover_index_validation_parent(eleventh)
        ninth = reference.recover_query_parent(tenth)
        eighth = reference.recover_provenance_parent(ninth)
        seventh = reference.recover_jsonl_parent(eighth)
        sixth = reference.recover_index_parent(seventh)
        fifth = reference.recover_display_parent(sixth)
        fourth = reference.recover_selection_parent(fifth)
        third = reference.recover_markdown_parent(fourth)
        for raw in (self.parent, eleventh, tenth, ninth, eighth, seventh, sixth,
                    fifth, fourth, third, self.original):
            self.assert_current_refuses(raw, "Selected audit query offsets")
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root, {reference.AUDIT: raw})
                with self.assertRaisesRegex(ValueError, "Selected audit query offsets"):
                    reference.original_audit_binding(root)
        for raw in (b"\n" + self.active, self.active + b"\n", self.active[:-1]):
            self.assert_current_refuses(raw, "audit")
        for lib in (self.parent_lib, self.active_lib + b"\n",
                    self.active_lib.replace(reference.QUERY_OFFSETS_LIB_ADDITION, b"", 1)):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root, {reference.JSONL_LIB: lib})
                with self.assertRaisesRegex(ValueError, "Selected audit query offsets lib identity differs"):
                    reference.original_audit_binding(root)

    def test_task_dispatch_lookup_default_cfg_and_retained_original_are_exact(self):
        bounds = reference.query_offsets_task_region(self.active)
        region = self.active[bounds[0]:bounds[1]]
        dispatcher = reference.converter_block(region, reference.QUERY_OFFSETS_TASK_DECLARATION)
        retained = reference.converter_block(region, reference.QUERY_OFFSETS_TASK_RETAINED)
        original = retained.replace(reference.QUERY_OFFSETS_TASK_RETAINED,
                                    reference.QUERY_OFFSETS_TASK_DECLARATION, 1)
        self.assertEqual((len(retained), sha256(retained).hexdigest()),
                         (368, reference.QUERY_OFFSETS_TASK_RETAINED_SHA256))
        self.assertEqual((len(original), sha256(original).hexdigest()),
                         (370, reference.QUERY_OFFSETS_TASK_ORIGINAL_SHA256))
        self.assertEqual(original, reference.converter_block(
            self.parent, reference.QUERY_OFFSETS_TASK_DECLARATION))
        self.assertIn(b"#[cfg(not(worker_decisions_hia))]\n", dispatcher)
        self.assertIn(b"query_audit_export_by_task_id_original(exports, index, task_id)", dispatcher)
        marker = b"    #[cfg(worker_decisions_hia)]\n"
        self.assertEqual(dispatcher.count(marker), 1)
        selected = dispatcher[dispatcher.index(marker):]
        sequence = (b"index.by_task_id.get(&task_id.to_string())",
                    b"return Vec::new();",
                    b"selected_audit_query_offset_rows(exports, offsets)")
        positions = [selected.index(part) for part in sequence]
        self.assertEqual(positions, sorted(positions))
        for forbidden in (b".filter", b".sort", b".dedup", b"total_records",
                          b".version", b".clone", b"exports.get(", b"usize::MAX",
                          b"query_audit_export_by_task_id_original"):
            self.assertNotIn(forbidden, selected)
        for before, after in (
                (b".get(&task_id.to_string())", b".get(&task_id.to_string().trim())"),
                (b"selected_audit_query_offset_rows(exports, offsets)",
                 b"query_audit_export_by_task_id_original(exports, index, task_id)"),
                (b"return Vec::new();", b"return exports.iter().collect();"),
                (b"#[cfg(not(worker_decisions_hia))]", b"#[cfg(worker_decisions_hia)]"),
                (b"query_audit_export_by_task_id_original(exports, index, task_id)",
                 b"query_audit_export_by_task_id(exports, index, task_id)"),
                (b"rows.iter().filter_map", b"rows.iter().rev().filter_map"),
                (b"exports.get(*idx)", b"exports.get(0)")):
            self.assert_current_refuses(self.mutate(bounds, before, after),
                                        "Selected audit query offsets task bytes differ")
        self.assert_current_refuses(self.mutate(
            bounds, reference.CFG + reference.QUERY_OFFSETS_TASK_RETAINED,
            reference.QUERY_OFFSETS_TASK_RETAINED),
            "Selected audit query offsets task boundary differs")

    def test_fingerprint_normalization_and_shared_native_filter_have_no_rust_fallback(self):
        bounds = reference.query_offsets_fingerprint_region(self.active)
        region = self.active[bounds[0]:bounds[1]]
        dispatcher = reference.converter_block(region, reference.QUERY_OFFSETS_FINGERPRINT_DECLARATION)
        retained = reference.converter_block(region, reference.QUERY_OFFSETS_FINGERPRINT_RETAINED)
        original = retained.replace(reference.QUERY_OFFSETS_FINGERPRINT_RETAINED,
                                    reference.QUERY_OFFSETS_FINGERPRINT_DECLARATION, 1)
        self.assertEqual((len(retained), sha256(retained).hexdigest()),
                         (537, reference.QUERY_OFFSETS_FINGERPRINT_RETAINED_SHA256))
        self.assertEqual((len(original), sha256(original).hexdigest()),
                         (539, reference.QUERY_OFFSETS_FINGERPRINT_ORIGINAL_SHA256))
        self.assertEqual(original, reference.converter_block(
            self.parent, reference.QUERY_OFFSETS_FINGERPRINT_DECLARATION))
        marker = b"    #[cfg(worker_decisions_hia)]\n"
        self.assertEqual(dispatcher.count(marker), 1)
        selected = dispatcher[dispatcher.index(marker):]
        sequence = (
            b"normalize_provenance_fingerprint_lookup(provenance_fingerprint)",
            b"return Vec::new();",
            b"index.by_provenance_fingerprint.get(&normalized)",
            b"selected_audit_query_offset_rows(exports, offsets)",
        )
        positions = [selected.index(part) for part in sequence]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(selected.count(b"normalize_provenance_fingerprint_lookup("), 1)
        self.assertEqual(selected.count(b"return Vec::new();"), 2)
        helper = reference.converter_block(region, reference.QUERY_OFFSETS_HELPER_DECLARATION)
        self.assertEqual(helper.count(
            b"audit_query_offsets::select(exports.len(), offsets)"), 1)
        self.assertIn(b'.expect("native audit query offset selection must preserve its complete typed contract")',
                      helper)
        self.assertIn(b".map(|offset| &exports[offset])", helper)
        for text in (selected, helper):
            for forbidden in (b".filter", b".sort", b".dedup", b"total_records",
                              b".version", b".trim(", b".clone", b"exports.get(",
                              b".unwrap_or", b"normalize_provenance_fingerprint_lookup_original"):
                self.assertNotIn(forbidden, text)
        for before, after in (
                (b"normalize_provenance_fingerprint_lookup(provenance_fingerprint)",
                 b"normalize_provenance_fingerprint_lookup_original(provenance_fingerprint)"),
                (b".get(&normalized)", b".get(provenance_fingerprint)"),
                (b"return Vec::new();", b"return exports.iter().collect();"),
                (b"selected_audit_query_offset_rows(exports, offsets)",
                 b"query_audit_export_by_provenance_fingerprint_original(exports, index, provenance_fingerprint)"),
                (b"select(exports.len(), offsets)", b"select(0, offsets)"),
                (b"select(exports.len(), offsets)", b"select(exports.len(), &[])"),
                (b".map(|offset| &exports[offset])", b".filter_map(|offset| exports.get(offset))"),
                (b'.expect("native audit query offset selection must preserve its complete typed contract")',
                 b".unwrap_or_default()"),
                (b"rows.iter().filter_map", b"rows.iter().rev().filter_map")):
            self.assert_current_refuses(self.mutate(bounds, before, after),
                                        "Selected audit query offsets fingerprint bytes differ")
        for before, after in (
                (reference.CFG + reference.QUERY_OFFSETS_FINGERPRINT_RETAINED,
                 reference.QUERY_OFFSETS_FINGERPRINT_RETAINED),
                (b"#[cfg(worker_decisions_hia)]\n" + reference.QUERY_OFFSETS_HELPER_DECLARATION,
                 reference.QUERY_OFFSETS_HELPER_DECLARATION)):
            self.assert_current_refuses(self.mutate(bounds, before, after),
                                        "Selected audit query offsets fingerprint boundary differs")

    def test_handler_two_stage_order_neighbors_and_new_test_tail_are_unchanged(self):
        start, end = reference.query_handler_region(self.active)
        handler = self.active[start:end]
        old_start, old_end = reference.query_handler_region(self.parent)
        self.assertEqual(handler, self.parent[old_start:old_end])
        self.assertEqual((len(handler), sha256(handler).hexdigest()),
                         (2539, reference.QUERY_HANDLER_SHA256))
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
        self.assertEqual(handler.count(b"normalize_provenance_fingerprint_lookup(raw.as_str())"), 1)
        for before, after in (
                (b"normalize_provenance_fingerprint_lookup(raw.as_str())",
                 b"normalize_provenance_fingerprint_lookup_original(raw.as_str())"),
                (b"query_audit_export_by_provenance_fingerprint(&exports, &index, &normalized)",
                 b"query_audit_export_by_provenance_fingerprint(&exports, &index, &raw)"),
                (b"(hits, rows, Some(normalized))", b"(hits, rows, None)"),
                (b".get(&normalized)", b".get(&raw)"),
                (b"serialize_constructed_query_audit_output(&out)?",
                 b"serde_json::to_string_pretty(&out)?")):
            self.assert_current_refuses(self.mutate((start, end), before, after),
                                        "Selected audit query handler bytes differ")
        lookup_start, lookup_end = reference.lookup_selected_region(self.active)
        old_lookup_start, old_lookup_end = reference.lookup_selected_region(self.parent)
        self.assertEqual(self.active[lookup_start:lookup_end],
                         self.parent[old_lookup_start:old_lookup_end])
        self.assertEqual(lookup_end, reference.query_offsets_fingerprint_region(self.active)[0])
        for declaration in (
                b"pub(crate) fn build_provenance_fingerprint(",
                b"fn to_enterprise_audit_export_selected(",
                reference.CFG + reference.INDEX_BUILDER_DECLARATION,
                reference.CFG + reference.INDEX_PHASE_DECLARATION,
                b"pub(crate) fn validate_audit_export_index("):
            self.assertEqual(reference.converter_block(self.active, declaration),
                             reference.converter_block(self.parent, declaration))
        type_marker = b"pub(crate) struct AuditExportIndex {"
        at = self.active.index(type_marker)
        stop = self.active.index(b"\n}\n", at) + 3
        changed = self.mutate((at, stop), b"pub(crate) total_records: usize,",
                              b"pub(crate) total_records: u32,")
        self.assert_current_refuses(changed, "Retained twelfth-selected audit parent changed")
        start, end = reference.query_offsets_tests_region(self.active)
        tail = self.active[start:end]
        self.assertEqual(end, len(self.active))
        self.assertEqual((len(tail), sha256(tail).hexdigest()),
                         (10237, reference.QUERY_OFFSETS_TESTS_SHA256))
        names = re.findall(rb"(?m)^    fn (selected_audit_query_offsets_\w+)\(\)", tail)
        expected = (
            b"selected_audit_query_offsets_preserve_generic_task_rows_and_pointer_identity",
            b"selected_audit_query_offsets_preserve_generic_fingerprint_normalization_and_order",
            b"selected_audit_query_offsets_keep_100001_duplicate_unordered_hits",
            b"selected_audit_query_offsets_preserve_constructed_query_rows_and_independent_hits",
        )
        self.assertEqual(tuple(names), expected)
        for before, after in (
                (b"assert!(std::ptr::eq(*left, *right));", b"let _ = (left, right);"),
                (b"100_001", b"100_000"),
                (b"assert_eq!(out.hit_indexes.len(), 5);", b"assert_eq!(out.hit_indexes.len(), 3);"),
                (b"assert_eq!(out.records.len(), 3);", b"let _ = &out.records;"),
                (b"serde_json::to_string_pretty(&original).unwrap()",
                 b"serialize_constructed_query_audit_output(&original).unwrap()")):
            self.assert_current_refuses(self.mutate((start, end), before, after),
                                        "Selected audit query offsets tests bytes differ")
        self.assert_current_refuses(self.active[:start],
                                    "Selected audit query offsets tests boundary differs")

    def test_current_extractors_reject_changed_selection_before_compiler_or_native_work(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        for module in (scope, cells, preselection):
            self.assertIs(module.read_original_audit, reference.read_original_audit)
        changed = self.mutate(reference.query_offsets_fingerprint_region(self.active),
                              b"select(exports.len(), offsets)", b"select(0, offsets)")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Selected audit query offsets fingerprint bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Selected audit query offsets fingerprint bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()
            binary = directory / "worker"
            binary.write_bytes(b"current query offset guard executable identity")
            build = {"repository_inputs": {}, "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule") as native:
                with self.assertRaisesRegex(ValueError, "Selected audit query offsets fingerprint bytes differ"):
                    preselection.observe_original(binary, build, directory)
                native.assert_not_called()
            audit.write_bytes(self.active)
            self.assertEqual(reference.read_original_audit(audit), self.original)

    def test_native_boundary_kernel_and_module_declaration_are_bound(self):
        boundary = self.files[reference.QUERY_OFFSETS_BOUNDARY]
        native = self.files[reference.QUERY_OFFSETS_NATIVE]
        self.assertEqual((len(boundary), sha256(boundary).hexdigest()),
                         (7830, reference.QUERY_OFFSETS_BOUNDARY_SHA256))
        self.assertEqual((len(native), sha256(native).hexdigest()),
                         (6949, reference.QUERY_OFFSETS_NATIVE_SHA256))
        self.assertIn(b"trnm_worker_audit_query_offsets_hia_v1", boundary)
        self.assertIn(b"trnm_worker_audit_query_offsets_v1", native)
        self.assertEqual(self.active_lib.count(reference.QUERY_OFFSETS_LIB_ADDITION), 1)
        cases = ((reference.QUERY_OFFSETS_BOUNDARY, "boundary", boundary),
                 (reference.QUERY_OFFSETS_NATIVE, "native", native))
        for rel, label, raw in cases:
            for changed in (raw + b"\n", raw[:-1]):
                with self.subTest(path=rel, identity=sha256(changed).hexdigest()):
                    with tempfile.TemporaryDirectory() as temporary:
                        root = Path(temporary)
                        self.install_current(root, {rel: changed})
                        with self.assertRaisesRegex(ValueError,
                                "query offsets " + label + " source identity differs"):
                            reference.original_audit_binding(root)
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root)
                (root / rel).unlink()
                with self.assertRaisesRegex(ValueError,
                        "query offsets " + label + " source is missing or aliased"):
                    reference.original_audit_binding(root)
        declaration = reference.QUERY_OFFSETS_LIB_ADDITION.replace(
            b"#[cfg(worker_decisions_hia)]", b"#[cfg(not(worker_decisions_hia))]")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, {reference.JSONL_LIB:
                self.active_lib.replace(reference.QUERY_OFFSETS_LIB_ADDITION, declaration, 1)})
            with self.assertRaisesRegex(ValueError,
                    "Selected audit query offsets lib identity differs"):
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
                            "Historical twelfth fixture source is missing or aliased"):
                        history.historical_sources()

    def test_verified_twelfth_preserves_82_bodies_pins_and_all_exception_contexts(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        captured = history.historical_sources()
        self.assertEqual((len(captured["capsule"]), sha256(captured["capsule"]).hexdigest()),
                         (74413, history.CAPSULE_SHA256))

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
            captured["worker_audit_eleventh_parent_original.py"],
            captured["capsule"],
        )
        self.assertEqual([len(assignments(raw)) for raw in earlier],
                         [69, 94, 116, 147, 175, 206, 246])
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
                            ("provenance", 9), ("query", 9), ("index_validation", 9),
                            ("lookup", 9)):
            suite = history.verified_twelfth_suite(unittest.TestLoader(), kind=kind)
            self.assertEqual(suite.countTestCases(), count)
            context = suite.qualification_context
            self.assertEqual(context["scope"], "verified_twelfth_parent_only")
            self.assertEqual(context["guard_kind"], kind)
            self.assertEqual(context["current_active_file_bytes"], reference.QUERY_OFFSETS_ACTIVE_BYTES)
            self.assertEqual(context["current_active_file_sha256"],
                             reference.QUERY_OFFSETS_ACTIVE_SHA256)
            self.assertEqual(context["fixture_file_bytes"], 142392)
            self.assertEqual(context["fixture_file_sha256"], reference.LOOKUP_ACTIVE_SHA256)
            self.assertEqual(context["fixture_lib_bytes"], 5452)
            rosters[kind] = context["tests"]
            inner_contexts = []
            node = context
            prior = 142392
            for name, size, kinds in (
                    ("eleventh", 132606, {"original", "index", "jsonl", "provenance", "query", "index_validation"}),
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
            if kind == "lookup":
                self.assertTrue(all(name.startswith(history.HISTORICAL_LOOKUP_MODULE_NAME + ".")
                                    for name in context["tests"]))
            with patch.object(unittest.TestCase, "run",
                              side_effect=RuntimeError("twelfth nested exception restoration witness")):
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
        self.assertEqual(len(names), 82)
        self.assertEqual(len(set(names)), 82)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, {reference.AUDIT: self.parent, reference.JSONL_LIB: self.parent_lib})
            with patch.object(history.tempfile, "TemporaryDirectory") as constructor:
                for kind in history.PARENT_TESTS:
                    with self.assertRaisesRegex(ValueError, "Selected audit query offsets"):
                        history.verified_twelfth_suite(unittest.TestLoader(), kind=kind, root=root)
                constructor.assert_not_called()
        self.assertIs(reference.original_audit_binding()["query_offsets_projection_applied"], True)


if __name__ == "__main__":
    unittest.main()


def load_tests(loader, standard_tests, pattern):
    """Run the exact 9 query_offsets guards through the verified thirteenth parent."""
    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite
    return verified_thirteenth_suite(loader, Path(__file__), kind="query_offsets")
