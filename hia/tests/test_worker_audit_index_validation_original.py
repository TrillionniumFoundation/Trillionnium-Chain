"""Bind active eleven; keep all 64 earlier guard bodies on verified parents."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as reference
from hia.tests import worker_audit_verified_tenth_parent as history


class AuditIndexValidationRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = (
            reference.AUDIT, reference.JSONL_LIB,
            reference.INDEX_VALIDATION_BOUNDARY, reference.INDEX_VALIDATION_NATIVE,
            reference.QUERY_BOUNDARY, reference.PROVENANCE_BOUNDARY,
            reference.PROVENANCE_NATIVE, *(row[0] for row in reference.QUERY_NATIVE_SOURCES),
        )
        cls.files = {rel: (reference.ROOT / rel).read_bytes() for rel in paths}
        cls.active = cls.files[reference.AUDIT]
        cls.active_lib = cls.files[reference.JSONL_LIB]
        cls.parent = reference.recover_index_validation_parent(cls.active)
        cls.parent_lib = reference.recover_index_validation_lib_parent(cls.active_lib)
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
            reference.recover_index_validation_parent(raw)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "audit.rs"
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, diagnostic):
                reference.read_original_audit(path)

    def test_active_eleventh_and_all_recovered_parents_have_explicit_identities(self):
        binding = reference.original_audit_binding()
        self.assertEqual((len(self.active), sha256(self.active).hexdigest()),
                         (132606, reference.INDEX_VALIDATION_ACTIVE_SHA256))
        self.assertEqual((len(self.parent), sha256(self.parent).hexdigest()),
                         (120491, reference.QUERY_ACTIVE_SHA256))
        self.assertEqual((len(self.parent_lib), sha256(self.parent_lib).hexdigest()),
                         (5338, reference.QUERY_LIB_ACTIVE_SHA256))
        self.assertEqual((len(self.original), sha256(self.original).hexdigest()),
                         (21031, reference.ORIGINAL_SHA256))
        self.assertEqual(binding["active_file_bytes"], 132606)
        self.assertEqual(binding["active_file_sha256"], reference.INDEX_VALIDATION_ACTIVE_SHA256)
        for name in ("index_validation_projection_applied", "query_projection_applied",
                     "provenance_projection_applied", "jsonl_projection_applied",
                     "index_projection_applied"):
            self.assertIs(binding[name], True)
        self.assertEqual(binding["index_validation_parent_file_bytes"], 120491)
        self.assertEqual(binding["index_validation_lib_file_bytes"], 5400)
        self.assertEqual(binding["index_validation_parent_lib_bytes"], 5338)
        self.assertEqual(binding["index_validation_original_validator_bytes"], 1442)
        self.assertEqual(binding["index_validation_selected_region_bytes"], 2818)
        self.assertEqual(binding["index_validation_selected_source"], "active_file")
        self.assertEqual(binding["query_selected_source"], "verified_index_validation_parent")
        self.assertEqual(binding["query_lib_file_bytes"], 5338)
        self.assertEqual(binding["provenance_selected_source"], "verified_query_parent")
        self.assertEqual(binding["provenance_lib_file_bytes"], 5287)
        self.assertEqual(binding["jsonl_lib_file_bytes"], 5231)
        self.assertEqual(binding["index_validation_native_sha256"],
                         reference.INDEX_VALIDATION_NATIVE_SHA256)
        ninth = reference.recover_query_parent(self.parent)
        eighth = reference.recover_provenance_parent(ninth)
        seventh = reference.recover_jsonl_parent(eighth)
        sixth = reference.recover_index_parent(seventh)
        for raw, count, digest in (
                (ninth, 106753, reference.PROVENANCE_ACTIVE_SHA256),
                (eighth, 92075, reference.JSONL_ACTIVE_SHA256),
                (seventh, 71752, reference.INDEX_ACTIVE_SHA256),
                (sixth, 57890, reference.DISPLAY_ACTIVE_SHA256)):
            self.assertEqual((len(raw), sha256(raw).hexdigest()), (count, digest))
            self.assertEqual(reference.recover_original_audit(raw), self.original)
        self.assertEqual(reference.recover_original_audit(self.parent), self.original)
        self.assertEqual(reference.read_original_audit(), self.original)

    def test_historical_files_extra_bytes_and_old_lib_cannot_bind_as_current(self):
        ninth = reference.recover_query_parent(self.parent)
        eighth = reference.recover_provenance_parent(ninth)
        seventh = reference.recover_jsonl_parent(eighth)
        sixth = reference.recover_index_parent(seventh)
        fifth = reference.recover_display_parent(sixth)
        fourth = reference.recover_selection_parent(fifth)
        third = reference.recover_markdown_parent(fourth)
        for raw in (self.parent, ninth, eighth, seventh, sixth, fifth, fourth, third, self.original):
            self.assert_current_refuses(raw, "Selected audit index validation region boundary differs")
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root, {reference.AUDIT: raw})
                with self.assertRaisesRegex(ValueError, "Selected audit index validation"):
                    reference.original_audit_binding(root)
        for raw in (b"\n" + self.active, self.active + b"\n", self.active[:-1]):
            self.assert_current_refuses(raw, "audit")
        for lib in (self.parent_lib, self.active_lib + b"\n",
                    self.active_lib.replace(reference.INDEX_VALIDATION_LIB_ADDITION, b"", 1)):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root, {reference.JSONL_LIB: lib})
                with self.assertRaisesRegex(ValueError, "Selected audit index validation lib identity differs"):
                    reference.original_audit_binding(root)

    def test_dispatch_native_mapping_error_result_and_retained_body_are_exact(self):
        bounds = reference.index_validation_selected_region(self.active)
        region = self.active[bounds[0]:bounds[1]]
        selected = reference.converter_block(region, reference.INDEX_VALIDATION_SELECTED_DECLARATION)
        retained = reference.converter_block(region, reference.INDEX_VALIDATION_RETAINED_DECLARATION)
        self.assertEqual((len(retained), sha256(retained).hexdigest()),
                         (1440, reference.INDEX_VALIDATION_RETAINED_SHA256))
        original = retained.replace(reference.INDEX_VALIDATION_RETAINED_DECLARATION,
                                    reference.INDEX_VALIDATION_REGION_START, 1)
        self.assertEqual((len(original), sha256(original).hexdigest()),
                         (1442, reference.INDEX_VALIDATION_ORIGINAL_SHA256))
        self.assertIn(reference.CFG + reference.INDEX_VALIDATION_RETAINED_DECLARATION, region)
        labels = ("by_task_id", "by_status", "by_status_phase", "by_provider",
                  "by_model", "by_agent_protocol", "by_compliance_profile",
                  "by_provenance_fingerprint")
        positions = [selected.index(("&index." + label + ",").encode()) for label in labels]
        self.assertEqual(positions, sorted(positions))
        for forbidden in (b".sort(", b".trim(", b"for ", b"if index.version",
                          b"if index.total_records", b"validate_audit_export_index_original("):
            self.assertNotIn(forbidden, selected)
        self.assertEqual(selected.count(
            b"trnm_worker_task_state_boundary::audit_index_validation::validate("), 1)
        self.assertIn(b"None => Ok(()),", selected)
        self.assertIn(b"Some(message) => Err(anyhow::anyhow!(message)),", selected)
        mutations = (
            (b"validate_audit_export_index_original(index, exports_len)",
             b"validate_audit_export_index_selected(index, exports_len)"),
            (b"validate_audit_export_index_selected(index, exports_len)",
             b"validate_audit_export_index_original(index, exports_len)"),
            (b"#[cfg(not(worker_decisions_hia))]", b"#[cfg(worker_decisions_hia)]"),
            (b"#[cfg(worker_decisions_hia)]", b"#[cfg(not(worker_decisions_hia))]"),
            (b"calls.get() + 1", b"calls.get() + 0"),
            (b"trnm_worker_task_state_boundary::audit_index_validation::validate(",
             b"trnm_worker_task_state_boundary::audit_index_validation::validate_changed("),
            (b"        index.total_records,\n        exports_len,",
             b"        exports_len,\n        index.total_records,"),
            (b"            &index.by_provider,\n            &index.by_model,",
             b"            &index.by_model,\n            &index.by_provider,"),
            (b"None => Ok(()),", b'None => Err(anyhow::anyhow!("changed")),'),
            (b"Some(message) => Err(anyhow::anyhow!(message)),", b"Some(_message) => Ok(()),"),
            (b"    )?;\n    match error", b'    ).unwrap_or(None);\n    match error'),
            (b"if index.version != 1 {", b"if index.version != 2 {"),
            (b"if *idx >= index.total_records {", b"if *idx > index.total_records {"),
            (b" key={} idx={}", b" key={:?} idx={}"),
        )
        for before, after in mutations:
            with self.subTest(mutation=before):
                self.assert_current_refuses(
                    self.mutate(bounds, before, after),
                    "Selected audit index validation region bytes differ")

    def test_query_parse_validation_lookup_and_print_order_remain_original(self):
        start, end = reference.query_handler_region(self.active)
        handler = self.active[start:end]
        old_start, old_end = reference.query_handler_region(self.parent)
        self.assertEqual(handler, self.parent[old_start:old_end])
        self.assertEqual((len(handler), sha256(handler).hexdigest()),
                         (2539, reference.QUERY_HANDLER_SHA256))
        sequence = (
            b"if task_id.is_some() == provenance_fingerprint.is_some()",
            b"if !index_file.exists()",
            b"if detect_audit_export_format(&output_file) != AuditExportFormat::Jsonl",
            b"for line in artifact::read(&output_file)?.lines()",
            b"exports.push(serde_json::from_str::<EnterpriseAuditExportRecord>(line)?)",
            b"let index: AuditExportIndex = serde_json::from_str(&artifact::read(&index_file)?)?",
            b"validate_audit_export_index(&index, exports.len())?",
            b"let (hit_indexes, records, normalized_fp)",
            b"normalize_provenance_fingerprint_lookup(raw.as_str())",
            b"records: records.into_iter().map(QueryAuditRecord::from).collect()",
            b'println!("{}", serialize_constructed_query_audit_output(&out)?)',
        )
        locations = [handler.index(part) for part in sequence]
        self.assertEqual(locations, sorted(locations))
        mutations = (
            (b"validate_audit_export_index(&index, exports.len())?;",
             b"validate_audit_export_index_original(&index, exports.len())?;"),
            (b"validate_audit_export_index(&index, exports.len())?;",
             b"validate_audit_export_index(&index, index.total_records)?;"),
            (b"    validate_audit_export_index(&index, exports.len())?;\n", b""),
            (b"serde_json::from_str(&artifact::read(&index_file)?)?",
             b"serde_json::from_str(&artifact::read(&output_file)?)?"),
            (b"normalize_provenance_fingerprint_lookup(raw.as_str())",
             b"normalize_provenance_fingerprint_lookup(raw.trim())"),
            (b"serialize_constructed_query_audit_output(&out)?", b"serde_json::to_string_pretty(&out)?"),
        )
        for before, after in mutations:
            self.assert_current_refuses(self.mutate((start, end), before, after),
                                        "Selected audit query handler bytes differ")
        call = b"    validate_audit_export_index(&index, exports.len())?;\n"
        self.assertEqual(handler.count(call), 1)
        moved = handler.replace(call, b"", 1)
        marker = b"    let out = QueryAuditOutput {"
        self.assertEqual(moved.count(marker), 1)
        moved = moved.replace(marker, call + marker, 1)
        self.assert_current_refuses(self.active[:start] + moved + self.active[end:],
                                    "Selected audit query handler bytes differ")

    def test_original_type_neighbors_and_new_test_tail_cannot_drift(self):
        type_marker = b"pub(crate) struct AuditExportIndex {"
        self.assertEqual(self.active.count(type_marker), 1)
        self.assertEqual(self.parent.count(type_marker), 1)
        a = self.active.index(type_marker)
        b = self.active.index(b"\n}\n", a) + 3
        p = self.parent.index(type_marker)
        q = self.parent.index(b"\n}\n", p) + 3
        self.assertEqual(self.active[a:b], self.parent[p:q])
        self.assertIn(b"pub(crate) total_records: usize,", self.active[a:b])
        changed = self.active[:a] + self.active[a:b].replace(
            b"pub(crate) total_records: usize,", b"pub(crate) total_records: u32,", 1) + self.active[b:]
        self.assert_current_refuses(changed, "Retained tenth-selected audit parent changed")
        for declaration in (b"pub(crate) fn build_provenance_fingerprint(",
                            b"fn to_enterprise_audit_export_selected(",
                            b"#[cfg(not(worker_decisions_hia))]\n"
                            b"pub(crate) fn render_enterprise_audit_markdown(",
                            b"#[cfg(worker_decisions_hia)]\n"
                            b"pub(crate) fn render_enterprise_audit_markdown("):
            self.assertEqual(reference.converter_block(self.active, declaration),
                             reference.converter_block(self.parent, declaration))
        # A neighboring blank is also undeclared; no neighbor's implementation
        # is normalized, reconstructed, or modified by this projection.
        boundary = reference.INDEX_VALIDATION_REGION_END
        self.assertEqual(self.active.count(boundary), 1)
        changed = self.active.replace(boundary, b"\n" + boundary, 1)
        self.assert_current_refuses(changed, "Selected audit index validation region bytes differ")
        start, end = reference.index_validation_tests_region(self.active)
        tail = self.active[start:end]
        self.assertEqual(end, len(self.active))
        self.assertEqual((len(tail), sha256(tail).hexdigest()),
                         (10740, reference.INDEX_VALIDATION_TESTS_SHA256))
        names = re.findall(rb"(?m)^    fn (selected_audit_index_validation_\w+)\(\)", tail)
        self.assertEqual(len(names), 4)
        expected = (
            b"selected_audit_index_validation_preserves_priority_and_full_usize",
            b"selected_audit_index_validation_preserves_all_map_and_raw_key_error_order",
            b"selected_audit_index_validation_covers_100001_rows_and_late_generic_map_errors",
            b"selected_audit_index_validation_actual_query_keeps_parse_and_filter_error_order",
        )
        self.assertEqual(tuple(names), expected)
        for before, after in (
                (b"for version in [0, 1, 2, u8::MAX]", b"for version in [1]"),
                (b"let count = 100_001;", b"let count = 100_000;"),
                (b"vec![1, 0, usize::MAX, 2]", b"vec![1, 0, 2]"),
                (b"expected_calls + 2", b"expected_calls + 1"),
                (b"assert_eq!(std::fs::read(&artifact).unwrap(), original_artifact);",
                 b"let _ = original_artifact;")):
            self.assert_current_refuses(self.mutate((start, end), before, after),
                                        "Selected audit index validation tests bytes differ")
        self.assert_current_refuses(self.active[:start],
                                    "Selected audit index validation tests boundary differs")

    def test_current_extractors_reject_changed_validation_before_compiler_or_native_work(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        for module in (scope, cells, preselection):
            self.assertIs(module.read_original_audit, reference.read_original_audit)
        changed = self.mutate(reference.index_validation_selected_region(self.active),
                              b"        index.total_records,\n        exports_len,",
                              b"        exports_len,\n        index.total_records,")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Selected audit index validation region bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Selected audit index validation region bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()
            binary = directory / "worker"
            binary.write_bytes(b"current index validation guard executable identity")
            build = {"repository_inputs": {}, "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule") as native:
                with self.assertRaisesRegex(ValueError, "Selected audit index validation region bytes differ"):
                    preselection.observe_original(binary, build, directory)
                native.assert_not_called()
            audit.write_bytes(self.active)
            self.assertEqual(reference.read_original_audit(audit), self.original)

    def test_native_boundary_kernel_and_module_declaration_are_bound(self):
        boundary = self.files[reference.INDEX_VALIDATION_BOUNDARY]
        native = self.files[reference.INDEX_VALIDATION_NATIVE]
        self.assertEqual((len(boundary), sha256(boundary).hexdigest()),
                         (9418, reference.INDEX_VALIDATION_BOUNDARY_SHA256))
        self.assertEqual((len(native), sha256(native).hexdigest()),
                         (30017, reference.INDEX_VALIDATION_NATIVE_SHA256))
        self.assertIn(b"trnm_worker_audit_index_validate_hia_v1", boundary)
        self.assertIn(b"trnm_worker_audit_index_validation_v1", native)
        self.assertEqual(self.active_lib.count(reference.INDEX_VALIDATION_LIB_ADDITION), 1)
        cases = ((reference.INDEX_VALIDATION_BOUNDARY, "boundary", boundary),
                 (reference.INDEX_VALIDATION_NATIVE, "native", native))
        for rel, label, raw in cases:
            for changed in (raw + b"\n", raw[:-1]):
                with self.subTest(path=rel, identity=sha256(changed).hexdigest()):
                    with tempfile.TemporaryDirectory() as temporary:
                        root = Path(temporary)
                        self.install_current(root, {rel: changed})
                        with self.assertRaisesRegex(ValueError,
                                "index validation " + label + " source identity differs"):
                            reference.original_audit_binding(root)
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root)
                (root / rel).unlink()
                with self.assertRaisesRegex(ValueError,
                        "index validation " + label + " source is missing or aliased"):
                    reference.original_audit_binding(root)
        declaration = reference.INDEX_VALIDATION_LIB_ADDITION.replace(
            b"#[cfg(worker_decisions_hia)]", b"#[cfg(not(worker_decisions_hia))]")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, {reference.JSONL_LIB:
                self.active_lib.replace(reference.INDEX_VALIDATION_LIB_ADDITION, declaration, 1)})
            with self.assertRaisesRegex(ValueError,
                    "Selected audit index validation lib identity differs"):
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
                            "Historical tenth fixture source is missing or aliased"):
                        history.historical_sources()

    def test_verified_tenth_preserves_64_bodies_pins_and_all_exception_contexts(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        captured = history.historical_sources()
        self.assertEqual((len(captured["capsule"]), sha256(captured["capsule"]).hexdigest()),
                         (54735, history.CAPSULE_SHA256))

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
            captured["capsule"],
        )
        self.assertEqual([len(assignments(raw)) for raw in earlier[:4]], [69, 94, 116, 147])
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
                            ("provenance", 9), ("query", 9)):
            suite = history.verified_tenth_suite(unittest.TestLoader(), kind=kind)
            self.assertEqual(suite.countTestCases(), count)
            context = suite.qualification_context
            self.assertEqual(context["scope"], "verified_tenth_parent_only")
            self.assertEqual(context["guard_kind"], kind)
            self.assertEqual(context["current_active_file_bytes"], 132606)
            self.assertEqual(context["current_active_file_sha256"],
                             reference.INDEX_VALIDATION_ACTIVE_SHA256)
            self.assertEqual(context["fixture_file_bytes"], 120491)
            self.assertEqual(context["fixture_file_sha256"], reference.QUERY_ACTIVE_SHA256)
            self.assertEqual(context["fixture_lib_bytes"], 5338)
            rosters[kind] = context["tests"]
            inner_contexts = []
            if kind in {"original", "index", "jsonl", "provenance"}:
                ninth = context["inner_ninth_context"]
                inner_contexts.append(ninth)
                self.assertEqual(ninth["scope"], "verified_ninth_parent_only")
                self.assertEqual(ninth["current_active_file_bytes"], 120491)
                self.assertEqual(ninth["fixture_file_bytes"], 106753)
                if kind in {"original", "index", "jsonl"}:
                    eighth = ninth["inner_eighth_context"]
                    inner_contexts.append(eighth)
                    self.assertEqual(eighth["scope"], "verified_eighth_parent_only")
                    self.assertEqual(eighth["current_active_file_bytes"], 106753)
                    self.assertEqual(eighth["fixture_file_bytes"], 92075)
                    if kind in {"original", "index"}:
                        seventh = eighth["inner_seventh_context"]
                        inner_contexts.append(seventh)
                        self.assertEqual(seventh["scope"], "verified_seventh_parent_only")
                        self.assertEqual(seventh["current_active_file_bytes"], 92075)
                        self.assertEqual(seventh["fixture_file_bytes"], 71752)
                        if kind == "original":
                            sixth = seventh["inner_sixth_context"]
                            inner_contexts.append(sixth)
                            self.assertEqual(sixth["scope"], "verified_sixth_parent_only")
                            self.assertEqual(sixth["current_active_file_bytes"], 71752)
                            self.assertEqual(sixth["fixture_file_bytes"], 57890)
            else:
                self.assertTrue(all(name.startswith(history.HISTORICAL_QUERY_MODULE_NAME + ".")
                                    for name in context["tests"]))
            with patch.object(unittest.TestCase, "run",
                              side_effect=RuntimeError("tenth nested exception restoration witness")):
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
        self.assertEqual(len(names), 64)
        self.assertEqual(len(set(names)), 64)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, {reference.AUDIT: self.parent, reference.JSONL_LIB: self.parent_lib})
            with patch.object(history.tempfile, "TemporaryDirectory") as constructor:
                for kind in history.PARENT_TESTS:
                    with self.assertRaisesRegex(ValueError, "Selected audit index validation"):
                        history.verified_tenth_suite(unittest.TestLoader(), kind=kind, root=root)
                constructor.assert_not_called()
        self.assertIs(reference.original_audit_binding()["index_validation_projection_applied"], True)




def load_tests(loader, standard_tests, pattern):
    """Run the exact 9 index_validation guards through the verified thirteenth parent."""
    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite
    return verified_thirteenth_suite(loader, Path(__file__), kind="index_validation")

if __name__ == "__main__":
    unittest.main()
