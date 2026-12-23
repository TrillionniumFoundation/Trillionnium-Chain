"""Bind active ten; keep all 55 earlier guard bodies on verified parents."""
import ast
from hashlib import sha256
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_original as reference
from hia.tests import worker_audit_verified_ninth_parent as history


class AuditQueryRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = (
            reference.AUDIT, reference.JSONL_LIB, reference.QUERY_BOUNDARY,
            reference.PROVENANCE_BOUNDARY, reference.PROVENANCE_NATIVE,
            *(row[0] for row in reference.QUERY_NATIVE_SOURCES),
        )
        cls.files = {rel: (reference.ROOT / rel).read_bytes() for rel in paths}
        cls.active = cls.files[reference.AUDIT]
        cls.active_lib = cls.files[reference.JSONL_LIB]
        cls.parent = reference.recover_query_parent(cls.active)
        cls.parent_lib = reference.recover_query_lib_parent(cls.active_lib)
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
            reference.recover_query_parent(raw)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "audit.rs"
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, diagnostic):
                reference.read_original_audit(path)

    def test_active_tenth_and_every_inverse_layer_have_explicit_identities(self):
        binding = reference.original_audit_binding()
        self.assertEqual((len(self.active), sha256(self.active).hexdigest()),
                         (120491, reference.QUERY_ACTIVE_SHA256))
        self.assertEqual((len(self.parent), sha256(self.parent).hexdigest()),
                         (106753, reference.PROVENANCE_ACTIVE_SHA256))
        self.assertEqual((len(self.parent_lib), sha256(self.parent_lib).hexdigest()),
                         (5287, reference.PROVENANCE_LIB_ACTIVE_SHA256))
        self.assertEqual((len(self.original), sha256(self.original).hexdigest()),
                         (21031, reference.ORIGINAL_SHA256))
        self.assertEqual(binding["active_file_bytes"], 120491)
        self.assertEqual(binding["active_file_sha256"], reference.QUERY_ACTIVE_SHA256)
        for name in ("query_projection_applied", "provenance_projection_applied",
                     "jsonl_projection_applied", "index_projection_applied"):
            self.assertIs(binding[name], True)
        self.assertEqual(binding["query_parent_file_bytes"], 106753)
        self.assertEqual(binding["query_lib_file_bytes"], 5338)
        self.assertEqual(binding["provenance_lib_file_bytes"], 5287)
        self.assertEqual(binding["jsonl_lib_file_bytes"], 5231)
        self.assertEqual(binding["query_selected_source"], "active_file")
        self.assertEqual(binding["provenance_selected_source"], "verified_query_parent")
        self.assertEqual(binding["jsonl_selected_helper_source"], "verified_provenance_parent")
        self.assertEqual(binding["query_native_sources"], [
            {"path": path, "bytes": count, "sha256": digest}
            for path, count, digest in reference.QUERY_NATIVE_SOURCES
        ])
        eighth = reference.recover_provenance_parent(self.parent)
        seventh = reference.recover_jsonl_parent(eighth)
        sixth = reference.recover_index_parent(seventh)
        self.assertEqual((len(eighth), sha256(eighth).hexdigest()),
                         (92075, reference.JSONL_ACTIVE_SHA256))
        self.assertEqual((len(seventh), sha256(seventh).hexdigest()),
                         (71752, reference.INDEX_ACTIVE_SHA256))
        self.assertEqual((len(sixth), sha256(sixth).hexdigest()),
                         (57890, reference.DISPLAY_ACTIVE_SHA256))
        for raw in (self.parent, eighth, seventh, sixth):
            self.assertEqual(reference.recover_original_audit(raw), self.original)
        self.assertEqual(reference.read_original_audit(), self.original)

    def test_historical_files_and_undeclared_bytes_cannot_bind_as_current(self):
        ninth = self.parent
        eighth = reference.recover_provenance_parent(ninth)
        seventh = reference.recover_jsonl_parent(eighth)
        sixth = reference.recover_index_parent(seventh)
        fifth = reference.recover_display_parent(sixth)
        fourth = reference.recover_selection_parent(fifth)
        third = reference.recover_markdown_parent(fourth)
        for raw in (ninth, eighth, seventh, sixth, fifth, fourth, third, self.original):
            self.assert_current_refuses(raw, "Selected audit query bridge boundary differs")
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root, {reference.AUDIT: raw})
                with self.assertRaisesRegex(ValueError, "Selected audit query bridge boundary differs"):
                    reference.original_audit_binding(root)
        for raw in (b"\n" + self.active, self.active + b"\n", self.active[:-1]):
            self.assert_current_refuses(raw, "audit")
        for lib in (self.parent_lib, self.active_lib + b"\n",
                    self.active_lib.replace(reference.QUERY_LIB_ADDITION, b"", 1)):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root, {reference.JSONL_LIB: lib})
                with self.assertRaisesRegex(ValueError, "Selected audit query lib identity differs"):
                    reference.original_audit_binding(root)

    def test_every_borrowed_field_and_native_default_branch_is_strict(self):
        bounds = reference.query_bridge_region(self.active)
        start, end = bounds
        bridge = self.active[start:end]
        strings = ("provider_request_id", "provenance_schema_version",
                   "provenance_fingerprint", "provider", "model", "adapter",
                   "agent_protocol", "compliance_profile", "reputation_label")
        pairs = [("request_id", "status"), ("status", "request_id")]
        pairs += list(zip(strings, (*strings[1:], strings[0]), strict=True))
        pairs += [("reputation_delta", "reputation_score_bps"),
                  ("reputation_score_bps", "reputation_gap_bps_from_best"),
                  ("reputation_gap_bps_from_best", "reputation_delta"),
                  ("reputation_tier", "reputation_rank_ordinal"),
                  ("reputation_rank_ordinal", "reputation_tier")]
        changes = [(f"{field}: record.{field}".encode(),
                    f"{field}: record.{other}".encode()) for field, other in pairs]
        changes += [
            (b"task_id: record.task_id,", b"task_id: record.task_id.wrapping_add(1),"),
            (b"reputation_weight_bps: record.reputation_weight_bps,",
             b"reputation_weight_bps: record.reputation_weight_bps.map(|v| v.wrapping_add(1)),"),
        ]
        self.assertEqual(len(changes), 18)
        for before, after in changes:
            self.assert_current_refuses(self.mutate(bounds, before, after),
                                        "Selected audit query bridge bytes differ")
        for before, after in (
            (b"#[cfg(not(worker_decisions_hia))]", b"#[cfg(worker_decisions_hia)]"),
            (b"#[cfg(worker_decisions_hia)]", b"#[cfg(not(worker_decisions_hia))]"),
            (b"u64::try_from(ordinal)", b"u64::try_from(ordinal / 2)"),
            (b".hit_indexes\n            .iter()", b".hit_indexes\n            .iter().rev()"),
            (b".records\n            .iter()", b".records\n            .iter().rev()"),
            (b"encode_output(&hits, &records, out.provenance_fingerprint.as_deref())",
             b"encode_output(&hits, &records, None)"),
            (b"Ok(serde_json::to_string_pretty(out)?)", b'Ok(String::from("{}"))'),
            (b"calls.get() + 1", b"calls.get()"),
        ):
            self.assert_current_refuses(self.mutate(bounds, before, after),
                                        "Selected audit query bridge bytes differ")
        self.assertEqual(bridge.count(b"encode_output(&hits, &records,"), 1)
        self.assertEqual(bridge.count(b"serde_json::to_string_pretty(out)"), 1)
        self.assertLess(bridge.index(b"u64::try_from(ordinal)"), bridge.index(b"AuditQueryRow {"))
        self.assertLess(bridge.index(b"AuditQueryRow {"), bridge.index(b"encode_output(&hits"))

    def test_actual_handler_keeps_complete_read_validate_lookup_and_single_print_order(self):
        bounds = reference.query_handler_region(self.active)
        handler = self.active[slice(*bounds)]
        self.assertEqual(handler.count(b"println!"), 1)
        phases = [
            b"if task_id.is_some() == provenance_fingerprint.is_some()",
            b"if !index_file.exists()",
            b"detect_audit_export_format(&output_file)",
            b"artifact::read(&output_file)?",
            b"artifact::read(&index_file)?",
            b"validate_audit_export_index(&index, exports.len())?",
            b"let (hit_indexes, records, normalized_fp)",
            b"let out = QueryAuditOutput {",
            reference.QUERY_SELECTED_EXPRESSION,
            b"Ok(())",
        ]
        positions = [handler.index(marker) for marker in phases]
        self.assertEqual(positions, sorted(positions))
        original = handler.replace(reference.QUERY_SELECTED_EXPRESSION,
                                   reference.QUERY_ORIGINAL_EXPRESSION, 1)
        self.assertEqual((len(original), sha256(original).hexdigest()),
                         (2527, reference.QUERY_ORIGINAL_HANDLER_SHA256))
        self.assertEqual(original, reference.converter_block(self.parent,
                         reference.QUERY_HANDLER_DECLARATION))
        for before, after in (
            (reference.QUERY_SELECTED_EXPRESSION, reference.QUERY_ORIGINAL_EXPRESSION),
            (b'println!("{}",', b'eprintln!("{}",'),
            (b"artifact::read(&output_file)?", b"artifact::read(&index_file)?"),
            (b"line.trim().is_empty()", b"line.is_empty()"),
            (b"validate_audit_export_index(&index, exports.len())?",
             b"validate_audit_export_index(&index, 0)?"),
            (b"normalize_provenance_fingerprint_lookup(raw.as_str())", b"Some(raw.clone())"),
            (b"records.into_iter().map(QueryAuditRecord::from)",
             b"records.into_iter().rev().map(QueryAuditRecord::from)"),
            (b"    Ok(())\n", b'    println!("extra");\n    Ok(())\n'),
        ):
            self.assert_current_refuses(self.mutate(bounds, before, after),
                                        "Selected audit query handler bytes differ")

    def test_original_generic_types_earlier_bodies_and_new_test_tail_are_unchanged(self):
        types_pattern = (
            rb"(?ms)^#\[derive\(Debug, Serialize\)\]\npub\(crate\) struct QueryAuditRecord \{\n"
            rb".*?^pub\(crate\) struct QueryAuditOutput \{\n.*?^\}\n\n")
        active_types, = re.findall(types_pattern, self.active)
        parent_types, = re.findall(types_pattern, self.parent)
        self.assertEqual(active_types, parent_types)
        self.assertEqual((len(active_types), sha256(active_types).hexdigest()),
                         (867, "f4b36231d719b9f51ed2fabd8a62c27dab97b3ffaddf65680e8f4216ded71857"))
        for before, after in (
            (b"let settlement_status = record.status.clone();",
             b"let settlement_status = record.request_id.clone();"),
            (b"proof_type: None,", b'proof_type: Some("changed".into()),'),
            (b"timestamp_unix_ms: None,", b"timestamp_unix_ms: Some(0),"),
            (b'    #[serde(skip_serializing_if = "Option::is_none")]\n', b""),
            (b"    #[serde(flatten)]\n", b""),
        ):
            self.assertIn(before, active_types)
            changed_types = active_types.replace(before, after, 1)
            changed = self.active.replace(active_types, changed_types, 1)
            self.assert_current_refuses(changed, "Retained ninth-selected audit parent changed")
        tests_bounds = reference.query_tests_region(self.active)
        test_source = self.active[slice(*tests_bounds)]
        self.assertEqual(re.findall(rb"(?m)^    fn (selected_query_output_[A-Za-z0-9_]+)\(", test_source), [
            b"selected_query_output_preserves_generic_fields_options_and_fixed_decorators",
            b"selected_query_output_keeps_duplicate_unsorted_hits_and_noncovering_generic_maps",
            b"selected_query_output_duplicate_rows_expand_beyond_artifact_and_old_native_caps",
            b"selected_query_output_actual_handler_preserves_read_validation_lookup_and_print_order",
        ])
        for before, after in (
            (b"for mask in 0u32..512", b"for mask in 0u32..2"),
            (b"for mask in 0u8..64", b"for mask in 0u8..2"),
            (b"text.len() > 64 << 20", b"text.len() > 6 << 20"),
            (b"assert_eq!(selected, original);", b"assert_eq!(selected, selected);"),
            ("非ASCII".encode(), b"***"),
        ):
            self.assert_current_refuses(self.mutate(tests_bounds, before, after),
                                        "Selected audit query tests bytes differ")
        before = b"fn selected_audit_provenance_options_limits_aliases_and_v2_gating_match_original()"
        self.assertEqual(self.active.count(before), 1)
        self.assert_current_refuses(self.active.replace(before, before.replace(b"match_original", b"changed"), 1),
                                    "Retained ninth-selected audit parent changed")

    def test_current_extractors_reject_changed_query_before_compiler_or_native_work(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        for module in (scope, cells, preselection):
            self.assertIs(module.read_original_audit, reference.read_original_audit)
        changed = self.mutate(reference.query_bridge_region(self.active),
                              b"status: record.status.as_str()", b"status: record.request_id.as_str()")
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            worker = (reference.ROOT / reference.AUDIT).parent
            for name in ("main.rs", "dispatch.rs"):
                (directory / name).write_bytes((worker / name).read_bytes())
            audit = directory / "audit.rs"
            audit.write_bytes(changed)
            with patch.object(scope, "WORKER", directory):
                with self.assertRaisesRegex(ValueError, "Selected audit query bridge bytes differ"):
                    scope.active_fixture()
            with patch.object(cells, "ACTIVE_RUST", audit), patch.object(cells.subprocess, "run") as compiler:
                with self.assertRaisesRegex(ValueError, "Selected audit query bridge bytes differ"):
                    cells.original_reference(directory)
                compiler.assert_not_called()
            binary = directory / "worker"
            binary.write_bytes(b"current query guard executable identity")
            build = {"repository_inputs": {}, "executable_sha256": sha256(binary.read_bytes()).hexdigest()}
            with patch.object(preselection, "original_inputs", return_value={}), \
                    patch.object(preselection, "ORIGINAL_AUDIT", audit), \
                    patch.object(preselection, "NativeModule") as native:
                with self.assertRaisesRegex(ValueError, "Selected audit query bridge bytes differ"):
                    preselection.observe_original(binary, build, directory)
                native.assert_not_called()
            audit.write_bytes(self.active)
            self.assertEqual(reference.read_original_audit(audit), self.original)

    def test_native_boundary_four_kernels_and_module_declaration_are_bound(self):
        boundary = self.files[reference.QUERY_BOUNDARY]
        self.assertEqual((len(boundary), sha256(boundary).hexdigest()),
                         (14948, reference.QUERY_BOUNDARY_SHA256))
        for name in ("row", "row_measure", "layout", "layout_measure"):
            self.assertIn(("trnm_worker_audit_query_" + name + "_hia_v1").encode(), boundary)
        self.assertEqual(self.active_lib.count(reference.QUERY_LIB_ADDITION), 1)
        self.assertEqual(len(reference.QUERY_NATIVE_SOURCES), 4)
        cases = [(reference.QUERY_BOUNDARY, "boundary", boundary)]
        for rel, count, digest in reference.QUERY_NATIVE_SOURCES:
            raw = self.files[rel]
            self.assertEqual((len(raw), sha256(raw).hexdigest()), (count, digest))
            cases.append((rel, "native", raw))
        for rel, label, raw in cases:
            for changed in (raw + b"\n", raw[:-1]):
                with self.subTest(path=rel, identity=sha256(changed).hexdigest()):
                    with tempfile.TemporaryDirectory() as temporary:
                        root = Path(temporary)
                        self.install_current(root, {rel: changed})
                        with self.assertRaisesRegex(ValueError, "query " + label + " source identity differs"):
                            reference.original_audit_binding(root)
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.install_current(root)
                (root / rel).unlink()
                with self.assertRaisesRegex(ValueError, "query " + label + " source is missing or aliased"):
                    reference.original_audit_binding(root)
        declaration = reference.QUERY_LIB_ADDITION.replace(
            b"#[cfg(worker_decisions_hia)]", b"#[cfg(not(worker_decisions_hia))]")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, {reference.JSONL_LIB:
                self.active_lib.replace(reference.QUERY_LIB_ADDITION, declaration, 1)})
            with self.assertRaisesRegex(ValueError, "Selected audit query lib identity differs"):
                reference.original_audit_binding(root)

    def test_aliased_active_inputs_and_readers_are_rejected(self):
        paths = (reference.AUDIT, reference.JSONL_LIB, reference.QUERY_BOUNDARY,
                 *(row[0] for row in reference.QUERY_NATIVE_SOURCES))
        for rel in paths:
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

    def test_verified_ninth_preserves_55_bodies_pins_and_nested_exception_contexts(self):
        from hia.tests import test_worker_audit_active_scope as scope
        from hia.tests import test_worker_audit_cell_fragment as cells
        from hia.tests import test_worker_audit_export_preselection as preselection
        captured = history.historical_sources()
        self.assertEqual((len(captured["capsule"]), sha256(captured["capsule"]).hexdigest()),
                         (46413, history.CAPSULE_SHA256))

        def assignments(raw):
            text = raw.decode()
            return {tuple(target.id for target in node.targets if isinstance(target, ast.Name)):
                    ast.get_source_segment(text, node)
                    for node in ast.parse(text).body if isinstance(node, ast.Assign)}

        current = assignments(Path(reference.__file__).read_bytes())
        earlier = (
            captured["worker_audit_sixth_parent_original.py"],
            captured["worker_audit_seventh_parent_original.py"],
            captured["worker_audit_eighth_parent_original.py"],
            captured["capsule"],
        )
        self.assertEqual([len(assignments(raw)) for raw in earlier[:3]], [69, 94, 116])
        for raw in earlier:
            for names, source in assignments(raw).items():
                self.assertEqual(current.get(names), source)
        for kind, (_, length, digest, count) in history.PARENT_TESTS.items():
            self.assertEqual((len(captured[kind]), sha256(captured[kind]).hexdigest()),
                             (length, digest))
            methods = [node for node in ast.walk(ast.parse(captured[kind].decode()))
                       if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
            self.assertEqual(len(methods), count)
            active_hook, parent_hook = history.HOOKS[kind]
            self.assertEqual(captured[kind + "_live"].replace(active_hook, parent_hook, 1),
                             captured[kind])
        modules = (scope, cells, preselection)
        readers = [module.read_original_audit for module in modules]
        paths = (scope.WORKER, cells.ACTIVE_RUST, preselection.ORIGINAL_AUDIT)
        rosters = {}
        for kind, count in (("original", 29), ("index", 9), ("jsonl", 8), ("provenance", 9)):
            suite = history.verified_ninth_suite(unittest.TestLoader(), kind=kind)
            self.assertEqual(suite.countTestCases(), count)
            context = suite.qualification_context
            self.assertEqual(context["scope"], "verified_ninth_parent_only")
            self.assertEqual(context["guard_kind"], kind)
            self.assertEqual(context["current_active_file_bytes"], 120491)
            self.assertEqual(context["current_active_file_sha256"], reference.QUERY_ACTIVE_SHA256)
            self.assertEqual(context["fixture_file_bytes"], 106753)
            self.assertEqual(context["fixture_file_sha256"], reference.PROVENANCE_ACTIVE_SHA256)
            self.assertEqual(context["fixture_lib_bytes"], 5287)
            rosters[kind] = context["tests"]
            inner_contexts = []
            if kind in {"original", "index", "jsonl"}:
                eighth = context["inner_eighth_context"]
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
                self.assertTrue(all(name.startswith(history.HISTORICAL_PROVENANCE_MODULE_NAME + ".")
                                    for name in context["tests"]))
            # Interrupt at a leaf after all outer suites have entered their
            # contexts. This exercises every nested finally, not only the top.
            with patch.object(unittest.TestCase, "run",
                              side_effect=RuntimeError("ninth nested exception restoration witness")):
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
        self.assertEqual(len(names), 55)
        self.assertEqual(len(set(names)), 55)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.install_current(root, {reference.AUDIT: self.parent, reference.JSONL_LIB: self.parent_lib})
            with patch.object(history.tempfile, "TemporaryDirectory") as constructor:
                for kind in history.PARENT_TESTS:
                    with self.assertRaisesRegex(ValueError, "Selected audit query"):
                        history.verified_ninth_suite(unittest.TestLoader(), kind=kind, root=root)
                constructor.assert_not_called()
        self.assertIs(reference.original_audit_binding()["query_projection_applied"], True)


def load_tests(loader, standard_tests, pattern):
    """Run the exact 9 query guards through the verified thirteenth parent."""
    from hia.tests.worker_audit_verified_thirteenth_parent import verified_thirteenth_suite
    return verified_thirteenth_suite(loader, Path(__file__), kind="query")



if __name__ == "__main__":
    unittest.main()
