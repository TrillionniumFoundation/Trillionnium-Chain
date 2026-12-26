"""Finite checks for the merged Node qualifier using explicit local fixtures."""
from __future__ import annotations
import ast
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CURRENT = ROOT / "hia/platform/node_initialization_current_v1"
SCHEMA = ROOT / "hia/platform/node_init_schema_validation_v1"
RETAINED_BINDING_TEST_NAMES = ('test_identical_duplicate_retains_actual_event', 'test_distinct_paths_and_alias_spellings_are_refused', 'test_extra_duplicate_missing_witness_and_default_are_refused', 'test_exact_single_search_is_preserved', 'test_actual_archives_keep_nine_plus_two_members', 'test_directory_manifest_refuses_stale_emission_or_modified_archive', 'test_generated_outputs_cannot_enter_shared_input_map', 'test_original_process_scope_and_implementation_are_retained', 'test_selected_build_binds_both_real_archives_without_rewriting_event', 'test_changed_directory_link_and_distinct_search_are_refused', 'test_default_build_refuses_directory_archive_selection', 'test_merged_binding_names_real_remote_parent_and_original_tests', 'test_metadata_step_transport_and_private_cache_contract_are_bound', 'test_metadata_manifest_rejects_old_or_unbound_inputs', 'test_metadata_manifest_rejects_transport_and_symbol_changes', 'test_metadata_consumer_binding_refuses_changed_or_unselected_sources', 'test_open_step_transport_and_owned_descriptor_contract_are_bound', 'test_open_manifest_rejects_old_or_unbound_inputs', 'test_open_manifest_rejects_transport_symbols_or_wrong_members', 'test_open_consumer_binding_refuses_changed_or_unselected_sources', 'test_path_metadata_step_transport_and_no_follow_contract_are_bound', 'test_path_metadata_manifest_rejects_old_or_unbound_inputs', 'test_path_metadata_manifest_rejects_transport_symbols_or_wrong_members', 'test_path_metadata_consumer_and_original_test_injection_are_bound', 'test_owner_step_transport_and_owned_writer_contract_are_bound', 'test_owner_manifest_rejects_old_or_unbound_inputs', 'test_owner_manifest_rejects_transport_symbols_or_wrong_members', 'test_owner_consumer_preserves_original_routes_and_error_split', 'test_create_step_transport_and_exclusive_marker_contract_are_bound', 'test_create_manifest_rejects_old_or_unbound_inputs', 'test_create_manifest_rejects_transport_symbols_or_wrong_members', 'test_create_consumer_preserves_original_creation_and_followup_order', 'test_exists_step_transport_and_following_metadata_contract_are_bound', 'test_exists_manifest_rejects_old_or_unbound_inputs', 'test_exists_manifest_rejects_transport_symbols_or_wrong_members', 'test_exists_consumer_preserves_original_false_and_ordinary_routes')

RETAINED_JOINT27_BINDING_TEST_NAMES = ("test_identical_duplicate_retains_actual_event", "test_distinct_paths_and_alias_spellings_are_refused", "test_extra_duplicate_missing_witness_and_default_are_refused", "test_exact_single_search_is_preserved", "test_actual_archives_keep_nine_plus_two_members", "test_directory_manifest_refuses_stale_emission_or_modified_archive", "test_generated_outputs_cannot_enter_shared_input_map", "test_original_process_scope_and_implementation_are_retained", "test_selected_build_binds_both_real_archives_without_rewriting_event", "test_changed_directory_link_and_distinct_search_are_refused", "test_default_build_refuses_directory_archive_selection", "test_merged_binding_names_real_remote_parent_and_original_tests", "test_metadata_step_transport_and_private_cache_contract_are_bound", "test_metadata_manifest_rejects_old_or_unbound_inputs", "test_metadata_manifest_rejects_transport_and_symbol_changes", "test_metadata_consumer_binding_refuses_changed_or_unselected_sources", "test_open_step_transport_and_owned_descriptor_contract_are_bound", "test_open_manifest_rejects_old_or_unbound_inputs", "test_open_manifest_rejects_transport_symbols_or_wrong_members", "test_open_consumer_binding_refuses_changed_or_unselected_sources", "test_path_metadata_step_transport_and_no_follow_contract_are_bound", "test_path_metadata_manifest_rejects_old_or_unbound_inputs", "test_path_metadata_manifest_rejects_transport_symbols_or_wrong_members", "test_path_metadata_consumer_and_original_test_injection_are_bound", "test_owner_step_transport_and_owned_writer_contract_are_bound", "test_owner_manifest_rejects_old_or_unbound_inputs", "test_owner_manifest_rejects_transport_symbols_or_wrong_members", "test_owner_consumer_preserves_original_routes_and_error_split", "test_create_step_transport_and_exclusive_marker_contract_are_bound", "test_create_manifest_rejects_old_or_unbound_inputs", "test_create_manifest_rejects_transport_symbols_or_wrong_members", "test_create_consumer_preserves_original_creation_and_followup_order", "test_exists_step_transport_and_following_metadata_contract_are_bound", "test_exists_manifest_rejects_old_or_unbound_inputs", "test_exists_manifest_rejects_transport_symbols_or_wrong_members", "test_exists_consumer_preserves_original_false_and_ordinary_routes", "test_directory_permissions_step_transport_and_source_chain_are_bound", "test_directory_permissions_manifest_rejects_old_or_unbound_inputs", "test_directory_permissions_manifest_rejects_transport_symbols_or_wrong_members", "test_directory_permissions_consumer_preserves_complete_ordinary_source_inverse", "test_directory_create_all_step_transport_and_source_chain_are_bound", "test_directory_create_all_manifest_rejects_old_or_unbound_inputs", "test_directory_create_all_manifest_rejects_transport_symbols_or_wrong_members", "test_directory_create_all_consumer_preserves_complete_ordinary_source_inverse", "test_directory_metadata_step_transport_and_source_chain_are_bound", "test_directory_metadata_manifest_rejects_old_or_unbound_inputs", "test_directory_metadata_manifest_rejects_transport_symbols_or_wrong_members", "test_directory_metadata_consumer_preserves_complete_ordinary_source_inverse",)

def exact_error(case, operation, diagnostic):
    with case.assertRaises(ValueError) as caught:
        operation()
    case.assertEqual(str(caught.exception), diagnostic)

def definition(path, name):
    text = path.read_text()
    tree = ast.parse(text, filename=str(path))
    rows = [node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name]
    if len(rows) != 1:
        raise ValueError("retained definition is missing or duplicated")
    return ast.get_source_segment(text, rows[0])

class CurrentInitializationQualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "_current_qualification_fixture", CURRENT / "qualification_test_fixtures.py")
        fixtures = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixtures)
        cls.context = fixtures.loaded_modules(ROOT)
        cls.modules = cls.context.__enter__()
        cls.addClassCleanup(cls.context.__exit__, None, None, None)
        cls.common = cls.modules["qualification_common"]
        cls.qualifier = cls.modules["qualify"]
        cls.directory = cls.modules["directory_archive"]
        cls.elf = cls.modules["node_init_elf"]
        cls.manifest = json.loads((ROOT / cls.common.MANIFEST).read_bytes())
        cls.directory_manifest = json.loads((ROOT / cls.common.DIRECTORY_MANIFEST).read_bytes())
        cls.encoded = (ROOT / cls.common.HEX).read_bytes()
        cls.directory_encoded = (ROOT / cls.common.DIRECTORY_HEX).read_bytes()
        cls.archive, cls.members = cls.elf.validate_archive(cls.encoded, cls.manifest)
        cls.twentyseven_manifest = cls.manifest["prior_twentyseven_manifest"]
        cls.twentyone_manifest = cls.twentyseven_manifest["prior_twentyone_manifest"]
        cls.create_manifest = cls.twentyone_manifest["prior_nineteen_manifest"]
        cls.create_members = {name: cls.members[name] for name in cls.elf.NINETEEN.MEMBERS}
        cls.owner_manifest = cls.create_manifest["prior_seventeen_manifest"]
        cls.owner_members = {name: cls.members[name] for name in cls.elf.SEVENTEEN.MEMBERS}
        cls.path_metadata_manifest = cls.owner_manifest["prior_fifteen_manifest"]
        cls.path_metadata_members = {name: cls.members[name] for name in cls.elf.FIFTEEN.MEMBERS}
        cls.open_manifest = cls.path_metadata_manifest["prior_thirteen_manifest"]
        cls.open_members = {name: cls.members[name] for name in cls.elf.THIRTEEN.MEMBERS}
        cls.metadata_manifest = cls.open_manifest["prior_eleven_manifest"]
        cls.metadata_members = {name: cls.members[name] for name in cls.elf.ELEVEN.MEMBERS}
        cls.directory_archive, cls.directory_members = cls.directory.validate_directory_archive(
            cls.directory_encoded, cls.directory_manifest)

    def build_fixture(self, root):
        target = root / "targets/selected"
        output = target / "ordinary/build/boundary/out"
        output.mkdir(parents=True)
        evidence = root / "binding"
        evidence.mkdir()
        directory_library = "trnm_node_directory_sync_hia_" + self.directory_manifest["archive"]["sha256"][:16]
        init_library = self.qualifier.LIBRARY
        (output / ("lib" + init_library + ".a")).write_bytes(self.archive)
        directory_path = output / ("lib" + directory_library + ".a")
        directory_path.write_bytes(self.directory_archive)
        lines = [
            "cargo:rustc-cfg=node_init_io_hia",
            "cargo:metadata=node_init_io=selfhost",
            "cargo:rustc-link-lib=static=" + init_library,
            "cargo:rustc-link-lib=static=" + directory_library,
            "cargo:rustc-link-lib=static=trnm_sqlite_layout_witness",
            "cargo:rustc-link-search=native=" + str(output),
            "cargo:rustc-link-search=native=" + str(output),
        ]
        (output.parent / "output").write_text("\n".join(lines) + "\n")
        event = {
            "reason": "build-script-executed", "package_id": "explicit-fixture-boundary",
            "out_dir": str(output), "linked_paths": ["native=" + str(output)] * 2,
            "linked_libs": ["static=" + init_library, "static=" + directory_library,
                            "static=trnm_sqlite_layout_witness"],
            "cfgs": ["node_init_io_hia", "trnm_sqlite_layout_witness"],
        }
        return target, output, evidence, directory_path, event

    def bind(self, fixture, mode="selected"):
        target, output, evidence, directory_path, event = fixture
        return self.qualifier.build_binding(
            [event], {"boundary": "explicit-fixture-boundary"}, mode,
            target, self.archive, evidence, self.directory_archive, self.directory_manifest)

    def test_actual_archives_keep_nine_plus_two_members(self):
        self.assertEqual(tuple(self.members), self.elf.MEMBERS)
        self.assertEqual(tuple(self.directory_members), self.directory.DIRECTORY_MEMBERS)
        self.assertEqual((len(self.elf.NINE.MEMBERS), len(self.directory_members)), (9, 2))
        self.assertEqual(tuple(self.members)[:9], self.elf.NINE.MEMBERS)
        self.assertEqual(self.metadata_manifest["prior_nine_manifest"]["archive"],
                         {"bytes": self.elf.NINE.ARCHIVE_PIN[0], "sha256": self.elf.NINE.ARCHIVE_PIN[1]})
        self.assertEqual(self.elf.identity(self.archive), self.manifest["archive"])
        self.assertEqual(self.elf.identity(self.directory_archive), self.directory_manifest["archive"])
        self.assertEqual(self.manifest["archive_members"]["node_init_io_step.o"]["object"],
                         self.metadata_manifest["prior_nine_manifest"]["prior_eight_manifest"]["archive_members"]["node_init_io_step.o"]["object"])

    def test_directory_manifest_refuses_stale_emission_or_modified_archive(self):
        for encoded in (self.directory_encoded.upper(), self.directory_encoded + b"\n"):
            exact_error(self, lambda value=encoded: self.directory.validate_directory_archive(
                value, self.directory_manifest), "directory archive hex framing differs")
        changed = bytearray(self.directory_archive)
        changed[-1] ^= 1
        encoded = bytes(changed).hex().encode() + b"\n"
        exact_error(self, lambda: self.directory.validate_directory_archive(encoded, self.directory_manifest),
                    "reviewed directory archive hex differs")
        changed_manifest = copy.deepcopy(self.directory_manifest)
        changed_manifest["step_receipt"]["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        exact_error(self, lambda: self.directory.validate_directory_archive(
            self.directory_encoded, changed_manifest),
            "directory emission does not bind its complete current source closure")

    def test_generated_outputs_cannot_enter_shared_input_map(self):
        census = self.modules["source_census"]
        names = census.caller_sources(ROOT)
        self.assertEqual(len(census.GENERATED), 24)
        retained = {
            self.common.BOUNDARY + "/native/" + stem + suffix
            for stem in ("node_init_io", "node_directory_sync", "node_db_metadata_statx",
                         "node_owner_metadata_statx", "node_path_primitives", "node_existing_owner_lock")
            for suffix in ("_selfhost.hex", "_selfhost.manifest.json", "_binding.rs")
        }
        additional = {
            self.common.BOUNDARY + "/native/tcp_frame_io_" + suffix
            for suffix in ("archive.hex", "manifest.json", "binding.rs")
        } | {
            "trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_" + suffix
            for suffix in ("archive.hex", "manifest.json", "binding.rs")
        }
        self.assertEqual(set(census.GENERATED), retained | additional)
        self.assertEqual(len(retained), 18)
        self.assertEqual(len(additional), 6)
        self.assertFalse(set(names) & set(census.GENERATED))
        for name in census.GENERATED:
            exact_error(self, lambda path=name: self.common.directory_source_bindings({
                "sources": {path: {"bytes": 0, "sha256": "0" * 64}}}),
                "generated native publication entered a directory source closure")
        for name in ("../outside", "/absolute", "a//b", "a/./b"):
            exact_error(self, lambda path=name: self.common.directory_source_bindings({
                "sources": {path: {"bytes": 0, "sha256": "0" * 64}}}),
                "noncanonical directory native source path")

    def test_original_process_scope_and_implementation_are_retained(self):
        for name in (
            "regular", "source_path", "file_identity", "snapshot", "save",
            "package_manifests", "manifest_source_paths", "_rust_include_literal",
            "_rust_include_tokens", "_rust_include_argument", "_rust_include_closure",
            "events", "artifact_event",
            "listed_tests", "require_roster", "require_test_pass", "Commands", "validate_status",
        ):
            self.assertEqual(definition(CURRENT / "qualification_common.py", name),
                             definition(SCHEMA / "qualification_common.py", name), name)
        raw = (CURRENT / "combined4fa_qualification_core_inverse.json").read_bytes()
        self.assertEqual(self.elf.identity(raw), {'bytes': 25015, 'sha256': '0f9c09bcf61b860364a4b7f80ce527c688484d0d80783e1b110993583467e521'})
        inverse = json.loads(raw)
        self.assertEqual(inverse["schema"], "trnm.fixed4fa.node-process-core-inverse.v1")
        self.assertEqual(set(inverse["functions"]), {"environment", "cargo_argv", "metadata_contract"})
        for name, row in inverse["functions"].items():
            old = definition(SCHEMA / "qualification_common.py", name).encode()
            new = definition(CURRENT / "qualification_common.py", name).encode()
            self.assertEqual(bytes.fromhex(row["before_hex"]), old)
            self.assertEqual(bytes.fromhex(row["after_hex"]), new)
            self.assertEqual(self.elf.identity(old), row["before"])
            self.assertEqual(self.elf.identity(new), row["after"])
            forward, backward, old_cursor, new_cursor = [], [], 0, 0
            for edit in row["edits"]:
                before, after = bytes.fromhex(edit["before_hex"]), bytes.fromhex(edit["after_hex"])
                old_at, new_at = edit["before_offset"], edit["after_offset"]
                self.assertGreaterEqual(old_at, old_cursor)
                self.assertGreaterEqual(new_at, new_cursor)
                self.assertEqual(old[old_at:old_at + len(before)], before)
                self.assertEqual(new[new_at:new_at + len(after)], after)
                self.assertEqual(old[old_cursor:old_at], new[new_cursor:new_at])
                forward.extend((old[old_cursor:old_at], after))
                backward.extend((new[new_cursor:new_at], before))
                old_cursor, new_cursor = old_at + len(before), new_at + len(after)
            self.assertEqual(b"".join(forward) + old[old_cursor:], new)
            self.assertEqual(b"".join(backward) + new[new_cursor:], old)
        settings = self.modules["qualification_controller"].DESKTOP_SETTINGS
        for mode in ("default", "selected"):
            env = self.common.environment(settings, Path("/explicit-fixture-output"), mode)
            self.assertEqual(env.get(self.common.TCP_PROFILE), "selfhost" if mode == "selected" else None)
            self.assertEqual(env.get(self.common.PROFILE), "selfhost" if mode == "selected" else None)
            for action in ("ordinary-build", "unit-build", "integration-build", "clippy"):
                argv = self.common.cargo_argv(ROOT, settings["rust_bin"], mode, action)
                if mode == "selected":
                    self.assertEqual(set(argv[argv.index("--features") + 1].split(",")),
                                     {self.common.FEATURE, self.common.TCP_FEATURE})
                else:
                    self.assertNotIn("--features", argv)
        for name in (
            "tool_snapshot", "git_snapshot", "cargo_environment",
            "store_snapshot", "comparable_store", "cli_argv", "execute_cli", "require_interval",
        ):
            self.assertEqual(definition(CURRENT / "qualify.py", name),
                             definition(SCHEMA / "qualify.py", name), name)
        current_build = definition(CURRENT / "qualify.py", "initialization_build_binding")
        self.assertEqual(current_build.replace("def initialization_build_binding(", "def build_binding(", 1),
                         definition(SCHEMA / "qualify.py", "build_binding"))
        retained = definition(CURRENT / "qualify.py", "nine_mutation_controls")
        retained = retained.replace("def nine_mutation_controls(", "def mutation_controls(", 1)
        retained = retained.replace("    Elf, inspect_elf = NINE.Elf, NINE.inspect_elf\n    MEMBERS, PUBLIC, CALLS = NINE.MEMBERS, NINE.PUBLIC, NINE.CALLS\n    STEP, CLEANUP_STEP = NINE.STEP, NINE.CLEANUP_STEP\n    MARKER_ENTRY, PATH_ENTRY = NINE.MARKER_ENTRY, NINE.PATH_ENTRY\n    GUARD_ENTRY, SCHEMA_ENTRY = NINE.GUARD_ENTRY, NINE.SCHEMA_ENTRY\n", "", 1)
        self.assertEqual(retained, definition(SCHEMA / "qualify.py", "mutation_controls"))
        reader = ROOT / self.elf.NINE_READER_PATH
        self.assertEqual(reader.read_bytes(), (SCHEMA / "node_init_elf.py").read_bytes())
        self.assertEqual(self.elf.identity(reader.read_bytes()),
                         {"bytes": 41799, "sha256": "2daa9f63cfc0b3f075cc5d3f6ed7148837118c6dd187b57659a92f498be4fa80"})
        self.assertIs(self.elf.Elf, self.elf.NINE.Elf)
        self.assertIs(self.elf.manifest_state, self.elf.NINE.manifest_state)
        controller = self.modules["qualification_controller"]
        plan = controller.execution_plan(ROOT, Path("/explicit-fixture-output"), controller.DESKTOP_SETTINGS)
        self.assertEqual(plan["actual_command_count"], 44)
        self.assertEqual(plan["additional_tcp_scope"]["commands"], 20)
        self.assertEqual(plan["additional_tcp_scope"]["new_native_objects"], 2)
        self.assertEqual(len(plan["additional_tcp_scope"]["tests_per_mode"]), 8)
        self.assertFalse(plan["additional_tcp_scope"]["original_44_command_scope_changed"])
        self.assertEqual(plan["archive_members"], {"initialization": 29, "directory_sync": 2, "database_metadata": 2, "owner_metadata": 2, "path_primitives": 12, "existing_owner_lock": 2})
        self.assertEqual(len(plan["cli"]), 8)
        self.assertEqual(set(plan["profiles"]), {"default", "selected"})
        for profile in plan["profiles"].values():
            self.assertEqual(len(profile["original_tests"]), 5)
            self.assertEqual(len(profile["directly_executed_unit_list"]), 4)
            self.assertEqual(profile["ignored_child"]["name"], self.common.UNIT_CHILD)
            self.assertFalse(any(self.common.UNIT_CHILD in command for command in profile["original_tests"]))
            targets = [profile["cargo_env"][action]["CARGO_TARGET_DIR"] for action in
                       ("ordinary-build", "unit-build", "integration-build", "clippy")]
            self.assertEqual(len(set(targets)), 4)

    def test_selected_build_binds_both_real_archives_without_rewriting_event(self):
        with tempfile.TemporaryDirectory(prefix="trnm-current-binding-") as name:
            fixture = self.build_fixture(Path(name).resolve())
            before = copy.deepcopy(fixture[-1])
            record = self.bind(fixture)
            self.assertEqual(fixture[-1], before)
            self.assertEqual(record["event"], before)
            self.assertEqual(record["link_search_provenance"]["actual"], before["linked_paths"])
            self.assertEqual(record["link_search_provenance"]["unique"], before["linked_paths"][:1])
            self.assertEqual(Path(record["archive"]["captured_path"]).read_bytes(), self.archive)
            self.assertEqual(Path(record["directory_sync"]["archive"]["captured_path"]).read_bytes(),
                             self.directory_archive)

    def test_changed_directory_link_and_distinct_search_are_refused(self):
        with tempfile.TemporaryDirectory(prefix="trnm-current-binding-") as name:
            fixture = self.build_fixture(Path(name).resolve())
            raw = bytearray(self.directory_archive)
            raw[-1] ^= 1
            fixture[3].write_bytes(raw)
            exact_error(self, lambda: self.bind(fixture), "actual linked directory-sync archive differs")
        with tempfile.TemporaryDirectory(prefix="trnm-current-binding-") as name:
            fixture = self.build_fixture(Path(name).resolve())
            fixture[-1]["linked_paths"][1] = "native=/different-fixture-output"
            exact_error(self, lambda: self.bind(fixture),
                        "unreviewed repeated or distinct Cargo link search path")

    def test_default_build_refuses_directory_archive_selection(self):
        with tempfile.TemporaryDirectory(prefix="trnm-current-binding-") as name:
            fixture = self.build_fixture(Path(name).resolve())
            event = fixture[-1]
            event["cfgs"] = []
            event["linked_libs"] = [event["linked_libs"][1]]
            event["linked_paths"] = event["linked_paths"][:1]
            (fixture[1].parent / "output").write_text(
                "cargo:rustc-link-lib=" + event["linked_libs"][0] + "\n")
            exact_error(self, lambda: self.bind(fixture, "default"),
                        "default build selected directory-sync native archive")

    def test_merged_binding_names_real_remote_parent_and_original_tests(self):
        proof = self.common.current_binding(ROOT)
        self.assertIsInstance(self.common.BASE_COMMIT, str)
        self.assertEqual(proof["actual_parent"]["commit"], self.common.BASE_COMMIT)
        self.assertEqual(proof["original_tests"], {
            "bytes": 17519, "sha256": "bd964d320f797adab4cc1cf8adbbdf2be13d98053c9bc7013ce57f799c94eb2b"})
        self.assertEqual(self.common.snapshot(ROOT, proof["sources"]), proof["sources"])
        self.assertEqual(self.common.mode_snapshot(ROOT, proof["sources"]), proof["source_modes"])
        init = {}
        for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
            init.update(self.manifest[group])
        self.assertEqual(init, self.common.directory_source_bindings(self.directory_manifest))
        self.assertTrue(set(proof["sources"]) <= set(init))


    def test_metadata_step_transport_and_private_cache_contract_are_bound(self):
        self.assertEqual((len(self.metadata_members), len(self.directory_members)), (11, 2))
        self.assertEqual(tuple(self.metadata_members)[9:], self.elf.METADATA_MEMBERS)
        self.assertEqual(self.elf.ELEVEN.PUBLIC, self.elf.NINE.PUBLIC + (self.elf.METADATA_ENTRY,))
        self.assertEqual(self.elf.ELEVEN.STEPS, self.elf.NINE.STEPS + (self.elf.METADATA_STEP,))
        for name in self.elf.METADATA_MEMBERS:
            obj = self.elf.Elf(self.members[name])
            expected = self.elf.METADATA_TEXT_PINS[name]
            self.assertEqual(self.elf.identity(obj.bytes(obj.section(".text"))),
                             {"bytes": expected[0], "sha256": expected[1]})
            relocations = obj.relocations(obj.section(".text"))
            self.assertEqual(relocations, [] if name == self.elf.METADATA_MEMBERS[0] else [
                {"offset": 87, "type": 4, "symbol": self.elf.METADATA_STEP, "addend": -4}])
        binding = self.common.metadata_consumer_binding(ROOT)
        self.assertTrue(binding["borrowed_file_observation"])
        self.assertTrue(binding["original_open_flags_and_prepare_drop_finish_order_preserved"])
        self.assertTrue(binding["default_and_original_test_helpers_preserved"])
        self.assertFalse(binding["std_private_cache_shared"])
        self.assertFalse(binding["whole_process_std_error_history_equivalent"])
        self.assertEqual(set(binding["sources"]), set(self.common.METADATA_CONSUMER_PINS))

    def test_metadata_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.NINE.SCHEMA
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["prior_nine_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "nine-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.METADATA_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "metadata executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_marker_metadata_statx_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["build_records"]["node_marker_metadata_statx_step"]["receipt"] = copy.deepcopy(receipt)
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "metadata emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "static metadata emission makes a published-parent claim")

    def test_metadata_manifest_rejects_transport_and_symbol_changes(self):
        changed = copy.deepcopy(self.manifest)
        changed["transport_calls"][self.elf.METADATA_MEMBERS[1]]["offset"] = 88
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.METADATA_ENTRY if field == "public_symbols"
                                  else self.elf.METADATA_STEP)
            exact_error(self, lambda value=changed: self._validate_retained_mutation(self.encoded, value),
                        "native symbol contract differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["prior_nine_manifest"]["transport_calls"].pop(self.elf.NINE.MEMBERS[4])
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "nine-member predecessor symbol/relocation differs")
        changed = copy.deepcopy(self.manifest)
        name = self.elf.METADATA_MEMBERS[0]
        changed["archive_members"][name]["text"]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["archive_members"][name]["text"]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["archive_members"][name]["text"]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["archive_members"][name]["text"]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["archive_members"][name]["text"]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["archive_members"][name]["text"]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "native object manifest text differs: " + name)

    def test_metadata_consumer_binding_refuses_changed_or_unselected_sources(self):
        originals = {name: (ROOT / name).read_bytes() for name in self.common.METADATA_CONSUMER_PINS}
        with tempfile.TemporaryDirectory(prefix="trnm-metadata-consumer-") as name:
            root = Path(name).resolve()
            for relative, raw in originals.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            self.assertEqual(self.common.metadata_consumer_binding(root)["sources"],
                             self.common.metadata_consumer_binding(ROOT)["sources"])
            for relative, raw in originals.items():
                path = root / relative
                changed = raw.replace(b"node_marker_metadata_statx", b"node_marker_metadata_other", 1)
                self.assertNotEqual(raw, changed)
                path.write_bytes(changed)
                exact_error(self, lambda: self.common.metadata_consumer_binding(root),
                            "metadata consumer source identity differs: " + relative)
                path.write_bytes(raw)
            self.assertEqual(self.common.metadata_consumer_binding(root)["sources"],
                             self.common.metadata_consumer_binding(ROOT)["sources"])


    def test_open_step_transport_and_owned_descriptor_contract_are_bound(self):
        self.assertEqual((len(self.open_members), len(self.directory_members)), (13, 2))
        self.assertEqual(tuple(self.members)[:11], self.elf.ELEVEN.MEMBERS)
        self.assertEqual(tuple(self.open_members)[11:], self.elf.OPEN_MEMBERS)
        self.assertEqual(self.elf.THIRTEEN.PUBLIC, self.elf.ELEVEN.PUBLIC + (self.elf.OPEN_ENTRY,))
        self.assertEqual(self.elf.THIRTEEN.STEPS, self.elf.ELEVEN.STEPS + (self.elf.OPEN_STEP,))
        reader = ROOT / self.elf.ELEVEN_READER_PATH
        self.assertEqual(self.elf.identity(reader.read_bytes()), {
            "bytes": 18475, "sha256": "5510bae0d9ffb8f24c08ed76a0ccd4168b5ae4091adbc4441da2aa3872e7eb51"})
        self.assertIs(self.elf.Elf, self.elf.ELEVEN.Elf)
        self.assertEqual(self.metadata_manifest["archive"], {
            "bytes": self.elf.ELEVEN.ARCHIVE_PIN[0], "sha256": self.elf.ELEVEN.ARCHIVE_PIN[1]})
        for name in self.elf.OPEN_MEMBERS:
            obj = self.elf.Elf(self.members[name])
            expected = self.elf.OPEN_TEXT_PINS[name]
            self.assertEqual(self.elf.identity(obj.bytes(obj.section(".text"))),
                             {"bytes": expected[0], "sha256": expected[1]})
            self.assertEqual(obj.relocations(obj.section(".text")), [] if name == self.elf.OPEN_MEMBERS[0] else [
                {"offset": 122, "type": 4, "symbol": self.elf.OPEN_STEP, "addend": -4}])
        binding = self.common.open_consumer_binding(ROOT)
        self.assertEqual(set(binding["sources"]), set(self.common.OPEN_CONSUMER_PINS))
        self.assertTrue(binding["original_open_flags_preserved"])
        self.assertTrue(binding["single_owned_file_and_error_mapping_preserved"])
        self.assertTrue(binding["metadata_prepare_drop_finish_order_preserved"])
        self.assertTrue(binding["default_and_original_test_helpers_preserved"])
        self.assertFalse(binding["libc_interposition_equivalence_claimed"])
        self.assertFalse(binding["pthread_cancellation_equivalence_claimed"])
        self.assertEqual(tuple(self.qualifier.BINDING_TEST_NAMES[:20]),
                         RETAINED_BINDING_TEST_NAMES[:20])

    def test_open_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.ELEVEN.SCHEMA
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "eleven-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.OPEN_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "open executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_marker_open_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["build_records"]["node_marker_open_step"]["receipt"] = copy.deepcopy(receipt)
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "open emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "static open emission makes a published-parent claim")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["source_files"][self.elf.OPEN_SOURCE_PREFIX + "mock.o"] = {
            "bytes": 0, "sha256": "0" * 64}
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "eleven-member predecessor source binding was changed or reduced")

    def test_open_manifest_rejects_transport_symbols_or_wrong_members(self):
        transport = self.elf.OPEN_MEMBERS[1]
        for key, value in (("offset", 123), ("addend", 0), ("target", self.elf.METADATA_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][transport][key] = value
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.OPEN_ENTRY if field == "public_symbols"
                                  else self.elf.OPEN_STEP)
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native symbol contract differs")
        for name, other in zip(self.elf.OPEN_MEMBERS, self.elf.METADATA_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native object manifest text differs: " + name)
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["transport_calls"][self.elf.METADATA_MEMBERS[1]]["offset"] = 88
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "eleven-member predecessor symbol/relocation differs")

    def test_open_consumer_binding_refuses_changed_or_unselected_sources(self):
        originals = {name: (ROOT / name).read_bytes() for name in self.common.OPEN_CONSUMER_PINS}
        with tempfile.TemporaryDirectory(prefix="trnm-open-consumer-") as name:
            root = Path(name).resolve()
            for relative, raw in originals.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            self.assertEqual(self.common.open_consumer_binding(root)["sources"],
                             self.common.open_consumer_binding(ROOT)["sources"])
            for relative, raw in originals.items():
                path = root / relative
                path.write_bytes(raw + b"\n")
                exact_error(self, lambda: self.common.open_consumer_binding(root),
                            "open consumer source identity differs: " + relative)
                path.write_bytes(raw)
            self.assertEqual(self.common.open_consumer_binding(root)["sources"],
                             self.common.open_consumer_binding(ROOT)["sources"])


    def test_path_metadata_step_transport_and_no_follow_contract_are_bound(self):
        self.assertEqual((len(self.path_metadata_members), len(self.directory_members)), (15, 2))
        self.assertEqual(tuple(self.path_metadata_members)[:13], self.elf.THIRTEEN.MEMBERS)
        self.assertEqual(tuple(self.path_metadata_members)[13:], self.elf.PATH_METADATA_MEMBERS)
        self.assertEqual(self.elf.FIFTEEN.PUBLIC, self.elf.THIRTEEN.PUBLIC + (self.elf.PATH_METADATA_ENTRY,))
        self.assertEqual(self.elf.FIFTEEN.STEPS, self.elf.THIRTEEN.STEPS + (self.elf.PATH_METADATA_STEP,))
        reader = ROOT / self.elf.THIRTEEN_READER_PATH
        self.assertEqual(self.elf.identity(reader.read_bytes()), {
            "bytes": 18927, "sha256": "54318fb01ea5870f8ae0250a90b214b431d5c84498f3f166b4e097e7875e4960"})
        self.assertIs(self.elf.Elf, self.elf.THIRTEEN.Elf)
        self.assertIs(self.elf.ELEVEN, self.elf.THIRTEEN.ELEVEN)
        self.assertEqual(self.open_manifest["archive"], {
            "bytes": self.elf.THIRTEEN.ARCHIVE_PIN[0], "sha256": self.elf.THIRTEEN.ARCHIVE_PIN[1]})
        for name in self.elf.PATH_METADATA_MEMBERS:
            obj = self.elf.Elf(self.members[name])
            expected = self.elf.PATH_METADATA_TEXT_PINS[name]
            self.assertEqual(self.elf.identity(obj.bytes(obj.section(".text"))),
                             {"bytes": expected[0], "sha256": expected[1]})
            self.assertEqual(obj.relocations(obj.section(".text")), [] if name == self.elf.PATH_METADATA_MEMBERS[0] else [
                {"offset": 119, "type": 4, "symbol": self.elf.PATH_METADATA_STEP, "addend": -4}])
        binding = self.common.path_metadata_consumer_binding(ROOT)
        self.assertEqual(set(binding["sources"]), set(self.common.PATH_METADATA_CONSUMER_PINS))
        for name in ("original_plain_and_nonordinary_routes_preserved", "single_no_follow_observation",
                     "original_not_found_and_namespace_verdicts_preserved",
                     "original_error_move_after_classifier_preserved",
                     "standalone_error_injection_retained", "standalone_success_uses_actual_path_bridge"):
            self.assertTrue(binding[name], name)
        self.assertEqual(binding["availability_cache_owner"], "node_path_metadata_statx::AVAILABILITY")
        self.assertFalse(binding["std_private_cache_shared"])
        self.assertFalse(binding["whole_process_std_error_history_equivalent"])
        self.assertFalse(binding["libc_interposition_equivalence_claimed"])
        self.assertFalse(binding["pthread_cancellation_equivalence_claimed"])
        self.assertEqual(tuple(self.qualifier.BINDING_TEST_NAMES[:24]),
                         RETAINED_BINDING_TEST_NAMES[:24])

    def test_path_metadata_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.THIRTEEN.SCHEMA
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "thirteen-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.PATH_METADATA_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "pathname-metadata executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_path_metadata_statx_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["build_records"]["node_path_metadata_statx_step"]["receipt"] = copy.deepcopy(receipt)
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "pathname-metadata emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "static pathname-metadata emission makes a published-parent claim")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["source_files"][self.elf.PATH_METADATA_SOURCE_PREFIX + "mock.o"] = {
            "bytes": 0, "sha256": "0" * 64}
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "thirteen-member predecessor source binding was changed or reduced")

    def test_path_metadata_manifest_rejects_transport_symbols_or_wrong_members(self):
        transport = self.elf.PATH_METADATA_MEMBERS[1]
        for key, value in (("offset", 120), ("addend", 0), ("target", self.elf.OPEN_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][transport][key] = value
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.PATH_METADATA_ENTRY if field == "public_symbols"
                                  else self.elf.PATH_METADATA_STEP)
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native symbol contract differs")
        for name, other in zip(self.elf.PATH_METADATA_MEMBERS, self.elf.OPEN_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native object manifest text differs: " + name)
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["prior_thirteen_manifest"]["transport_calls"][self.elf.OPEN_MEMBERS[1]]["offset"] = 123
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "thirteen-member predecessor symbol/relocation differs")

    def test_path_metadata_consumer_and_original_test_injection_are_bound(self):
        binding = self.common.path_metadata_consumer_binding(ROOT)
        helper = (ROOT / self.common.PATH_METADATA_HELPER).read_text()
        self.assertEqual(helper, self.common.PATH_METADATA_ORIGINAL_PLAIN + "\n"
                         + self.common.PATH_METADATA_SELECTED_HELPER)
        harness = (ROOT / self.common.PATH_METADATA_HARNESS).read_text()
        self.assertEqual(harness.count("#[test]"), 7)
        self.assertIn("super::native_path_metadata_statx::observe(path)", harness)
        self.assertIn("super::observed_fs::pathname_metadata(path)", harness)
        self.assertIn("assert!(Arc::ptr_eq(&payload.token, &token));", harness)
        self.assertIn("payload as *const Payload, original_payload,", harness)
        self.assertIn("observed_fs::path_bridge_count() - before_path_bridge, 0", harness)
        self.assertIn("observed_fs::path_bridge_count() - path_bridge_before, 1", harness)
        originals = {name: (ROOT / name).read_bytes() for name in self.common.PATH_METADATA_CONSUMER_PINS}
        with tempfile.TemporaryDirectory(prefix="trnm-pathname-metadata-consumer-") as name:
            root = Path(name).resolve()
            for relative, raw in originals.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            self.assertEqual(self.common.path_metadata_consumer_binding(root)["sources"], binding["sources"])
            for relative, raw in originals.items():
                path = root / relative
                path.write_bytes(raw + b"\n")
                exact_error(self, lambda: self.common.path_metadata_consumer_binding(root),
                            "pathname-metadata consumer source identity differs: " + relative)
                path.write_bytes(raw)
            self.assertEqual(self.common.path_metadata_consumer_binding(root)["sources"], binding["sources"])

    def _retained_owner_contract(self):
        """Validate v1 only against its completely recovered source view."""
        _, history, _ = self.common.merged_projection._context(ROOT)
        stage = "retained_joint17"
        legacy = history.module(
            "hia/platform/node_initialization_current_v1/qualification_common.py", stage)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for relative, pin in legacy.OWNER_LOCK_CONSUMER_PINS.items():
                raw, mode = history.at(relative, stage)
                self.assertEqual(self.elf.identity(raw),
                                 {"bytes": pin[0], "sha256": pin[1]})
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                path.chmod(mode)
            binding = legacy.owner_lock_consumer_binding(root)
        history.check()
        evidence = history.evidence()
        self.assertTrue(evidence["complete_observed_source_inverses_verified"])
        self.assertFalse(evidence["historical_bytes_used_as_compilation_inputs"])
        self.assertFalse(evidence["unpublished_stages_used_as_git_parents"])
        self.assertFalse(evidence["old_qualification_used_as_current"])
        return binding, legacy.OWNER_LOCK_SELECTED_HELPER

    def test_owner_step_transport_and_owned_writer_contract_are_bound(self):
        self.assertEqual((len(self.owner_members), len(self.directory_members)), (17, 2))
        self.assertEqual(tuple(self.members)[:15], self.elf.FIFTEEN.MEMBERS)
        self.assertEqual(tuple(self.owner_members)[15:], self.elf.OWNER_LOCK_MEMBERS)
        self.assertEqual(self.elf.SEVENTEEN.PUBLIC, self.elf.FIFTEEN.PUBLIC + (self.elf.OWNER_LOCK_ENTRY,))
        self.assertEqual(self.elf.SEVENTEEN.STEPS, self.elf.FIFTEEN.STEPS + (self.elf.OWNER_LOCK_STEP,))
        reader = ROOT / self.elf.FIFTEEN_READER_PATH
        self.assertEqual(self.elf.identity(reader.read_bytes()), {
            "bytes": 20187, "sha256": "2d1a84c8b81308ebd049df13ccfa33e831888911c164b6278edf9fc1ea08219d"})
        self.assertIs(self.elf.Elf, self.elf.FIFTEEN.Elf)
        self.assertIs(self.elf.THIRTEEN, self.elf.FIFTEEN.THIRTEEN)
        self.assertIs(self.elf.ELEVEN, self.elf.FIFTEEN.ELEVEN)
        self.assertEqual(self.path_metadata_manifest["archive"], {
            "bytes": self.elf.FIFTEEN.ARCHIVE_PIN[0], "sha256": self.elf.FIFTEEN.ARCHIVE_PIN[1]})
        for name in self.elf.OWNER_LOCK_MEMBERS:
            obj = self.elf.Elf(self.members[name])
            expected = self.elf.OWNER_LOCK_TEXT_PINS[name]
            self.assertEqual(self.elf.identity(obj.bytes(obj.section(".text"))),
                             {"bytes": expected[0], "sha256": expected[1]})
            self.assertEqual(obj.relocations(obj.section(".text")), [] if name == self.elf.OWNER_LOCK_MEMBERS[0] else [
                {"offset": 131, "type": 4, "symbol": self.elf.OWNER_LOCK_STEP, "addend": -4}])
        binding = self.common.owner_lock_consumer_binding(ROOT)
        self.assertEqual(set(binding["sources"]), set(self.common.OWNER_LOCK_CONSUMER_PINS))
        self.assertEqual(binding["schema"], "trnm.node-owner-lock.consumer-binding.v2")
        self.assertEqual(binding["selected_creating_condition"], "ordinary || !existing_owner_only")
        self.assertEqual(binding["selected_existing_only_condition"], "!ordinary && existing_owner_only")
        for name in ("selected_original_priority_preserved",
                     "original_default_open_flock_body_preserved",
                     "original_open_error_and_writer_busy_mapping_preserved",
                     "original_db_owner_declaration_order_preserved",
                     "one_nonblocking_exclusive_flock", "only_interrupted_open_retries",
                     "unique_owned_file_transfer", "failed_flock_closes_only_its_owned_descriptor_once"):
            self.assertTrue(binding[name], name)
        historical, historical_helper = self._retained_owner_contract()
        self.assertEqual(historical["schema"], "trnm.node-owner-lock.consumer-binding.v1")
        for name in ("ordinary_initialization_only",
                     "original_default_and_nonordinary_open_flock_body_preserved",
                     "original_open_error_and_writer_busy_mapping_preserved",
                     "original_db_owner_declaration_order_preserved",
                     "one_nonblocking_exclusive_flock", "only_interrupted_open_retries",
                     "unique_owned_file_transfer", "failed_flock_closes_only_its_owned_descriptor_once"):
            self.assertTrue(historical[name], name)
        self.assertFalse(binding["libc_interposition_equivalence_claimed"])
        self.assertFalse(binding["pthread_cancellation_equivalence_claimed"])
        self.assertEqual(tuple(self.qualifier.BINDING_TEST_NAMES[:28]),
                         RETAINED_BINDING_TEST_NAMES[:28])

    def test_owner_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.FIFTEEN.SCHEMA
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "fifteen-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.OWNER_LOCK_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "owner-lock executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_owner_lock_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["build_records"]["node_owner_lock_step"]["receipt"] = copy.deepcopy(receipt)
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "owner-lock emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "static owner-lock emission makes a published-parent claim")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["source_files"][self.elf.OWNER_LOCK_SOURCE_PREFIX + "mock.o"] = {
            "bytes": 0, "sha256": "0" * 64}
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "fifteen-member predecessor source binding was changed or reduced")

    def test_owner_manifest_rejects_transport_symbols_or_wrong_members(self):
        transport = self.elf.OWNER_LOCK_MEMBERS[1]
        for key, value in (("offset", 132), ("addend", 0), ("target", self.elf.PATH_METADATA_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][transport][key] = value
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.OWNER_LOCK_ENTRY if field == "public_symbols"
                                  else self.elf.OWNER_LOCK_STEP)
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native symbol contract differs")
        for name, other in zip(self.elf.OWNER_LOCK_MEMBERS, self.elf.PATH_METADATA_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native object manifest text differs: " + name)
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["prior_fifteen_manifest"]["transport_calls"][self.elf.PATH_METADATA_MEMBERS[1]]["offset"] = 120
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "fifteen-member predecessor symbol/relocation differs")

    def test_owner_consumer_preserves_original_routes_and_error_split(self):
        binding = self.common.owner_lock_consumer_binding(ROOT)
        historical, historical_helper = self._retained_owner_contract()
        self.assertEqual(historical["schema"], "trnm.node-owner-lock.consumer-binding.v1")
        self.assertIn("if ordinary {", historical_helper)
        helper = self.common.OWNER_LOCK_SELECTED_HELPER
        creating = "    if ordinary || !existing_owner_only {\n"
        creating_call = "return acquire(lock).map_err(|error| match error {"
        existing_call = "        acquire_existing(lock).map_err(|error| match error {"
        self.assertEqual(helper.count(creating), 1)
        self.assertEqual(helper.count(creating_call), 1)
        self.assertEqual(helper.count(existing_call), 1)
        self.assertLess(helper.index(creating), helper.index(creating_call))
        self.assertLess(helper.index(creating_call), helper.index(existing_call))
        for ordinary, existing_owner_only, route in (
                (False, False, "creating"), (False, True, "existing-only"),
                (True, False, "creating"), (True, True, "creating")):
            with self.subTest(ordinary=ordinary, existing_owner_only=existing_owner_only):
                self.assertEqual(ordinary or not existing_owner_only, route == "creating")
                self.assertEqual(not ordinary and existing_owner_only, route == "existing-only")
        default_guard = '    #[cfg(not(feature = "hia-node-init-io-native"))]\n'
        self.assertEqual(historical_helper.count(default_guard), 1)
        self.assertEqual(helper.count(default_guard), 1)
        historical_default = historical_helper.split(default_guard, 1)[1]
        self.assertTrue(historical_default.endswith("}\n"))
        historical_body = historical_default[:-2]
        wrapped_default = ("    {\n"
                           + "".join("    " + line for line in historical_body.splitlines(keepends=True))
                           + "    }\n}\n")
        self.assertEqual(helper.split(default_guard, 1)[1], wrapped_default)
        self.assertIn("OwnerLockError::Io(error) => error.into(),", self.common.OWNER_LOCK_SELECTED_HELPER)
        self.assertIn('OwnerLockError::Busy => Error::from("WRITER_BUSY"),', self.common.OWNER_LOCK_SELECTED_HELPER)
        self.assertIn(".create(!existing_owner_only)", self.common.OWNER_LOCK_SELECTED_HELPER)
        self.assertIn(".try_lock_exclusive()", self.common.OWNER_LOCK_SELECTED_HELPER)
        self.assertIn("!existing_owner_only", self.common.OWNER_LOCK_ORDINARY_SELECTION)
        self.assertIn("!observation_only", self.common.OWNER_LOCK_ORDINARY_SELECTION)
        self.assertIn("StateBackend::Legacy | StateBackend::AuthenticatedV1", self.common.OWNER_LOCK_ORDINARY_SELECTION)
        bridge = (ROOT / self.common.BOUNDARY / "src/node_owner_lock.rs").read_text()
        self.assertEqual(bridge.count("File::from_raw_fd("), 1)
        self.assertIn("WRITER_BUSY => Err(OwnerLockError::Busy)", bridge)
        self.assertIn("words[1] != UNWRITTEN", bridge)
        self.assertNotIn("OpenOptions::", bridge)
        self.assertNotIn("try_lock_exclusive", bridge)
        originals = {name: (ROOT / name).read_bytes() for name in self.common.OWNER_LOCK_CONSUMER_PINS}
        with tempfile.TemporaryDirectory(prefix="trnm-owner-lock-consumer-") as name:
            root = Path(name).resolve()
            for relative, raw in originals.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            self.assertEqual(self.common.owner_lock_consumer_binding(root)["sources"], binding["sources"])
            for relative, raw in originals.items():
                path = root / relative
                path.write_bytes(raw + b"\n")
                exact_error(self, lambda: self.common.owner_lock_consumer_binding(root),
                            "owner-lock consumer source identity differs: " + relative)
                path.write_bytes(raw)
            self.assertEqual(self.common.owner_lock_consumer_binding(root)["sources"], binding["sources"])

    def test_create_step_transport_and_exclusive_marker_contract_are_bound(self):
        self.assertEqual((len(self.create_members), len(self.directory_members)), (19, 2))
        self.assertEqual(tuple(self.members)[:17], self.elf.SEVENTEEN.MEMBERS)
        self.assertEqual(tuple(self.create_members)[17:], self.elf.CREATE_MEMBERS)
        self.assertEqual(self.elf.NINETEEN.PUBLIC, self.elf.SEVENTEEN.PUBLIC + (self.elf.CREATE_ENTRY,))
        self.assertEqual(self.elf.NINETEEN.STEPS, self.elf.SEVENTEEN.STEPS + (self.elf.CREATE_STEP,))
        reader = ROOT / self.elf.SEVENTEEN_READER_PATH
        self.assertEqual(self.elf.identity(reader.read_bytes()), {
            "bytes": 20717, "sha256": "b58db2144ae0506596ade78406f7c8c8c841b7a39163dc1c86811f5f44110bdd"})
        self.assertIs(self.elf.Elf, self.elf.SEVENTEEN.Elf)
        self.assertIs(self.elf.FIFTEEN, self.elf.SEVENTEEN.FIFTEEN)
        self.assertEqual(self.owner_manifest["archive"], {
            "bytes": self.elf.SEVENTEEN.ARCHIVE_PIN[0], "sha256": self.elf.SEVENTEEN.ARCHIVE_PIN[1]})
        for name in self.elf.CREATE_MEMBERS:
            obj = self.elf.Elf(self.members[name])
            expected = self.elf.CREATE_TEXT_PINS[name]
            self.assertEqual(self.elf.identity(obj.bytes(obj.section(".text"))),
                             {"bytes": expected[0], "sha256": expected[1]})
            self.assertEqual(obj.relocations(obj.section(".text")), [] if name == self.elf.CREATE_MEMBERS[0] else [
                {"offset": 122, "type": 4, "symbol": self.elf.CREATE_STEP, "addend": -4}])
        binding = self.common.create_consumer_binding(ROOT)
        self.assertEqual(set(binding["sources"]), set(self.common.CREATE_CONSUMER_PINS))
        for name in ("ordinary_initialization_only",
                     "original_default_and_nonordinary_create_body_preserved",
                     "exclusive_write_no_follow_cloexec_mode_0600",
                     "original_error_conversion_preserved",
                     "original_write_sync_directory_sync_and_cut_order_preserved",
                     "unique_owned_file_transfer", "only_interrupted_open_retries",
                     "partial_transport_failure_does_not_unlink_created_path"):
            self.assertTrue(binding[name], name)
        self.assertFalse(binding["libc_interposition_equivalence_claimed"])
        self.assertFalse(binding["pthread_cancellation_equivalence_claimed"])
        self.assertEqual(tuple(self.qualifier.BINDING_TEST_NAMES[:36]), RETAINED_BINDING_TEST_NAMES)

    def test_create_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.SEVENTEEN.SCHEMA
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "seventeen-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.CREATE_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "marker-create executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_marker_create_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["build_records"]["node_marker_create_step"]["receipt"] = copy.deepcopy(receipt)
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "marker-create emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "static marker-create emission makes a published-parent claim")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["source_files"][self.elf.CREATE_SOURCE_PREFIX + "mock.o"] = {
            "bytes": 0, "sha256": "0" * 64}
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "seventeen-member predecessor source binding was changed or reduced")

    def test_create_manifest_rejects_transport_symbols_or_wrong_members(self):
        transport = self.elf.CREATE_MEMBERS[1]
        for key, value in (("offset", 123), ("addend", 0), ("target", self.elf.OWNER_LOCK_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][transport][key] = value
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.CREATE_ENTRY if field == "public_symbols"
                                  else self.elf.CREATE_STEP)
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native symbol contract differs")
        for name, other in zip(self.elf.CREATE_MEMBERS, self.elf.OWNER_LOCK_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native object manifest text differs: " + name)
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["prior_seventeen_manifest"]["transport_calls"][self.elf.OWNER_LOCK_MEMBERS[1]]["offset"] = 132
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "seventeen-member predecessor symbol/relocation differs")

    def test_create_consumer_preserves_original_creation_and_followup_order(self):
        binding = self.common.create_consumer_binding(ROOT)
        self.assertIn('#[cfg(feature = "hia-node-init-io-native")]', self.common.CREATE_SELECTED_HELPER)
        self.assertIn("if ordinary_initialization_precheck {", self.common.CREATE_SELECTED_DISPATCH)
        self.assertIn(".write(true)", self.common.CREATE_SELECTED_DISPATCH)
        self.assertIn(".create_new(true)", self.common.CREATE_SELECTED_DISPATCH)
        self.assertIn(".mode(0o600)", self.common.CREATE_SELECTED_DISPATCH)
        self.assertIn("libc::O_NOFOLLOW | libc::O_CLOEXEC", self.common.CREATE_SELECTED_DISPATCH)
        self.assertTrue(self.common.CREATE_SELECTED_DISPATCH.endswith(self.common.CREATE_ORIGINAL_STATEMENT))
        self.assertIn("!existing_owner_only", self.common.OWNER_LOCK_ORDINARY_SELECTION)
        self.assertIn("!observation_only", self.common.OWNER_LOCK_ORDINARY_SELECTION)
        self.assertIn("StateBackend::Legacy | StateBackend::AuthenticatedV1", self.common.OWNER_LOCK_ORDINARY_SELECTION)
        store = (ROOT / self.common.NODE / "src/store.rs").read_text()
        self.assertEqual(store.count(self.common.CREATE_SELECTED_DISPATCH + "\n" + self.common.CREATE_FOLLOWUP), 1)
        self.assertIn("node_init_io::write_all_sync(&mut intent, &expected)?;", self.common.CREATE_FOLLOWUP)
        self.assertTrue(self.common.CREATE_FOLLOWUP.endswith('sync_dir(&directory)?;\n            cut(&mut hook, "init-intent")?;'))
        bridge = (ROOT / self.common.BOUNDARY / "src/node_marker_create.rs").read_text()
        self.assertEqual(bridge.count("File::from_raw_fd("), 1)
        self.assertIn("words[1] != UNWRITTEN", bridge)
        self.assertIn("file name contained an unexpected NUL byte", bridge)
        self.assertIn("1..=4095 => Err(io::Error::from_raw_os_error(status as i32))", bridge)
        self.assertNotIn("OpenOptions::", bridge)
        self.assertNotIn("unlink", bridge)
        originals = {name: (ROOT / name).read_bytes() for name in self.common.CREATE_CONSUMER_PINS}
        with tempfile.TemporaryDirectory(prefix="trnm-marker-create-consumer-") as name:
            root = Path(name).resolve()
            for relative, raw in originals.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            self.assertEqual(self.common.create_consumer_binding(root)["sources"], binding["sources"])
            for relative, raw in originals.items():
                path = root / relative
                path.write_bytes(raw + b"\n")
                exact_error(self, lambda: self.common.create_consumer_binding(root),
                            "marker-create consumer source identity differs: " + relative)
                path.write_bytes(raw)
            self.assertEqual(self.common.create_consumer_binding(root)["sources"], binding["sources"])

    def test_exists_step_transport_and_following_metadata_contract_are_bound(self):
        self.assertEqual((len(self.members), len(self.directory_members)), (29, 2))
        self.assertEqual(tuple(self.members)[:19], self.elf.NINETEEN.MEMBERS)
        self.assertEqual(tuple(self.members)[19:21], self.elf.EXISTS_MEMBERS)
        self.assertEqual(self.elf.TWENTYONE.PUBLIC, self.elf.NINETEEN.PUBLIC + (self.elf.EXISTS_ENTRY,))
        self.assertEqual(self.elf.TWENTYONE.STEPS, self.elf.NINETEEN.STEPS + (self.elf.EXISTS_STEP,))
        reader = ROOT / self.elf.NINETEEN_READER_PATH
        self.assertEqual(self.elf.identity(reader.read_bytes()), {
            "bytes": 21821, "sha256": "450fe2e4df803ebfbba0465366298a6c772abb69b540679625e07aa16775e32e"})
        self.assertIs(self.elf.Elf, self.elf.NINETEEN.Elf)
        self.assertIs(self.elf.SEVENTEEN, self.elf.NINETEEN.SEVENTEEN)
        self.assertEqual(self.create_manifest["archive"], {
            "bytes": self.elf.NINETEEN.ARCHIVE_PIN[0], "sha256": self.elf.NINETEEN.ARCHIVE_PIN[1]})
        for name in self.elf.EXISTS_MEMBERS:
            obj = self.elf.Elf(self.members[name])
            expected = self.elf.EXISTS_TEXT_PINS[name]
            self.assertEqual(self.elf.identity(obj.bytes(obj.section(".text"))),
                             {"bytes": expected[0], "sha256": expected[1]})
            self.assertEqual(obj.relocations(obj.section(".text")), [] if name == self.elf.EXISTS_MEMBERS[0] else [
                {"offset": 119, "type": 4, "symbol": self.elf.EXISTS_STEP, "addend": -4}])
        binding = self.common.exists_consumer_binding(ROOT)
        self.assertEqual(set(binding["sources"]), set(self.common.EXISTS_CONSUMER_PINS))
        for name in ("complete_store_and_library_inverse", "ordinary_initialization_only",
                     "original_boolean_short_circuit_order_preserved",
                     "original_default_and_nonordinary_exists_calls_preserved",
                     "observation_marker_exists_call_unchanged", "follow_symlinks",
                     "ordinary_metadata_errors_return_false", "embedded_nul_returns_false",
                     "non_utf8_path_bytes_preserved", "no_eintr_retry",
                     "statx_probe_fallback_and_private_cache_protocol_bound",
                     "internal_abi_error_propagated", "ffi_output_slot_ownership_checked"):
            self.assertTrue(binding[name], name)
        self.assertEqual(binding["production_expressions_changed"], 5)
        self.assertFalse(binding["shared_std_statx_cache_claimed"])
        self.assertFalse(binding["libc_interposition_equivalence_claimed"])
        self.assertEqual(tuple(self.qualifier.BINDING_TEST_NAMES[:36]), RETAINED_BINDING_TEST_NAMES)

    def test_exists_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.NINETEEN.SCHEMA
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "nineteen-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.EXISTS_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "path-exists executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_path_exists_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "path-exists emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "static path-exists emission makes a published-parent claim")
        changed = copy.deepcopy(self.manifest)
        changed["source_files"][self.elf.EXISTS_SOURCE_PREFIX + "mock.o"] = {
            "bytes": 0, "sha256": "0" * 64}
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "nineteen-member predecessor source binding was changed or reduced")

    def test_exists_manifest_rejects_transport_symbols_or_wrong_members(self):
        transport = self.elf.EXISTS_MEMBERS[1]
        for key, value in (("offset", 120), ("addend", 0), ("target", self.elf.CREATE_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][transport][key] = value
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.EXISTS_ENTRY if field == "public_symbols"
                                  else self.elf.EXISTS_STEP)
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native symbol contract differs")
        for name, other in zip(self.elf.EXISTS_MEMBERS, self.elf.CREATE_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self._validate_retained_mutation(self.encoded, data),
                        "native object manifest text differs: " + name)
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["prior_nineteen_manifest"]["transport_calls"][self.elf.CREATE_MEMBERS[1]]["offset"] = 123
        exact_error(self, lambda: self._validate_retained_mutation(self.encoded, changed),
                    "nineteen-member predecessor symbol/relocation differs")

    def test_exists_consumer_preserves_original_false_and_ordinary_routes(self):
        binding = self.common.exists_consumer_binding(ROOT)
        self.assertIn('#[cfg(feature = "hia-node-init-io-native")]', self.common.EXISTS_SELECTED_APPENDIX)
        self.assertIn("if ordinary {", self.common.EXISTS_SELECTED_APPENDIX)
        self.assertIn("return Ok(trnm_sqlite_io_boundary::node_path_exists::exists(path)?);",
                      self.common.EXISTS_SELECTED_APPENDIX)
        self.assertIn("Ok(path.exists())", self.common.EXISTS_SELECTED_APPENDIX)
        self.assertIn("!existing_owner_only", self.common.OWNER_LOCK_ORDINARY_SELECTION)
        self.assertIn("!observation_only", self.common.OWNER_LOCK_ORDINARY_SELECTION)
        self.assertIn("StateBackend::Legacy | StateBackend::AuthenticatedV1",
                      self.common.OWNER_LOCK_ORDINARY_SELECTION)
        self.assertEqual(len(self.common.EXISTS_SELECTED_EDITS), 4)
        self.assertEqual(sum(new.count(b"initialization_exists(")
                             for old, new in self.common.EXISTS_SELECTED_EDITS), 5)
        bridge = (ROOT / self.common.BOUNDARY / "src/node_path_exists.rs").read_text()
        self.assertIn("storage.as_mut_ptr().add(GUARD).cast_const()", bridge)
        self.assertIn("0 => Ok(false)", bridge)
        self.assertIn("1 => Ok(true)", bridge)
        self.assertIn("words[1] != UNWRITTEN", bridge)
        self.assertIn("AtomicU8::new(0)", bridge)
        self.assertNotIn("fs::metadata(", bridge)
        self.assertNotIn("fs::symlink_metadata(", bridge)
        self.assertNotIn("io::Error::from_raw_os_error(status", bridge)
        originals = {name: (ROOT / name).read_bytes() for name in self.common.EXISTS_CONSUMER_PINS}
        with tempfile.TemporaryDirectory(prefix="trnm-path-exists-consumer-") as name:
            root = Path(name).resolve()
            self._copy_existingio49_context(root)
            for relative, raw in originals.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            self.assertEqual(self.common.exists_consumer_binding(root)["sources"], binding["sources"])
            for relative, raw in originals.items():
                path = root / relative
                path.write_bytes(raw + b"\n")
                exact_error(self, lambda: self.common.exists_consumer_binding(root),
                            "path-exists consumer source identity differs: " + relative)
                path.write_bytes(raw)
            self.assertEqual(self.common.exists_consumer_binding(root)["sources"], binding["sources"])

    def _propagate_retained_rows(self, changed, chains):
        """Propagate only deliberately changed old rows into new envelopes.

        This operates on a deep copy of a negative fixture. The actual manifest
        and supplied argument remain untouched, and no product is executed.
        """
        mutant = copy.deepcopy(changed)
        for chain in chains:
            prior, original_prior = mutant, self.manifest
            for field in chain:
                prior, original_prior = prior[field], original_prior[field]
            for group in ("source_files", "archive_members", "build_records"):
                for name in set(self.manifest[group]) | set(changed[group]):
                    if name not in original_prior[group] and name in self.manifest[group]:
                        continue
                    old = self.manifest[group].get(name)
                    new = changed[group].get(name)
                    if new != old:
                        if name in changed[group]:
                            prior[group][name] = copy.deepcopy(new)
                        else:
                            prior[group].pop(name, None)
        return mutant

    def _validate_joint27_mutation(self, encoded, changed):
        mutant = self._propagate_retained_rows(changed, (("prior_twentyseven_manifest",),))
        return self.elf.validate_archive(encoded, mutant)

    def _validate_retained_mutation(self, encoded, changed):
        mutant = self._propagate_retained_rows(changed, (
            ("prior_twentyseven_manifest",),
            ("prior_twentyseven_manifest", "prior_twentyone_manifest"),
        ))
        return self.elf.validate_archive(encoded, mutant)

    def _directory_leaf(self, name):
        leaves = [row for row in self.elf.DIRECTORY_LEAVES if row["name"] == name]
        self.assertEqual(len(leaves), 1)
        return leaves[0]

    def _directory_positive(self, name):
        leaf = self._directory_leaf(name)
        self.assertEqual((len(self.members), len(self.directory_members)), (29, 2))
        self.assertEqual(tuple(self.members)[:21], self.elf.TWENTYONE.MEMBERS)
        self.assertEqual(self.manifest["prior_twentyseven_manifest"]["prior_twentyone_manifest"], self.twentyone_manifest)
        self.assertEqual(self.elf.identity(self.archive), self.manifest["archive"])
        self.assertEqual(self.twentyseven_manifest["three_directory_leaves_freshly_emitted"],
                         ["permissions", "mkdir", "metadata"])
        self.assertEqual(len(self.twentyseven_manifest["source_files"]), 57)
        self.assertEqual(len(self.twentyseven_manifest["build_records"]), 16)
        for member in leaf["members"]:
            parsed = self.elf.Elf(self.members[member])
            text = parsed.section(".text")
            pin = self.elf.DIRECTORY_TEXT_PINS[member]
            self.assertEqual(self.elf.identity(parsed.bytes(text)),
                             {"bytes": pin[0], "sha256": pin[1]})
            self.assertEqual(parsed.relocations(text), [] if member == leaf["members"][0] else [
                {"offset": leaf["call"]["offset"], "type": 4,
                 "symbol": leaf["step"], "addend": -4}])
        current = self.common.directory_consumer_binding(ROOT, name)
        self.assertEqual(current["actual_parent"]["commit"], self.common.BASE_COMMIT)
        self.assertTrue(current["actual_current_source_bytes_bound"])
        self.assertFalse(current["retained_proof_is_current_qualification"])
        proof = current["retained_source_only_proof"]
        self.assertEqual(proof["leaf"], name)
        self.assertEqual(current["actual_parent"]["intermediate_published_parents"], [])
        self.assertFalse(current["actual_parent"]["retained_snapshot_is_actual_parent"])
        self.assertTrue(proof["source_interval_unchanged"])
        self.assertFalse(proof["unpublished_views_are_git_parents"])
        self.assertEqual(proof["derived_stage"]["name"], name)
        self.assertFalse(proof["derived_stage"]["is_git_parent"])
        for key, count in (("joint27", 3), ("names29", 1)):
            stages = proof[key]
            self.assertEqual(len(stages["derived_stages"]), count)
            self.assertTrue(stages["complete_source_roundtrip_verified"])
            self.assertIsNone(stages["actual_published_parent"])
            self.assertFalse(stages["intermediate_published_parent_claimed"])
            self.assertTrue(stages["source_only"])
            self.assertFalse(stages["product_qualification_claimed"])
        for fact in self.common.directory_qualification.LEAF_FACTS[name]:
            self.assertTrue(proof[fact], fact)
        self.assertFalse(proof["product_qualification_claim"])
        self.assertEqual(len(self.qualifier.BINDING_TEST_NAMES), 52)

    def _directory_input_refusals(self, name):
        leaf = self._directory_leaf(name)
        changed = copy.deepcopy(self.manifest)
        source = leaf["prefix"] + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_joint27_mutation(self.encoded, changed),
                    "directory executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["prior_twentyone_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_joint27_mutation(self.encoded, changed),
                    "twenty-one-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        changed["build_records"][leaf["stem"]]["receipt"]["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_joint27_mutation(self.encoded, changed),
                    "directory emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["build_records"][leaf["stem"]]["receipt"]["compiler_sha256"] = "0" * 64
        exact_error(self, lambda: self._validate_joint27_mutation(self.encoded, changed),
                    "directory HIA emission receipt differs")

    def _directory_symbol_refusals(self, name):
        leaf = self._directory_leaf(name)
        for key, value in (("offset", leaf["call"]["offset"] + 1),
                           ("addend", 0), ("target", self.elf.EXISTS_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][leaf["members"][1]][key] = value
            exact_error(self, lambda value=changed: self._validate_joint27_mutation(self.encoded, value),
                        "native transport call contract differs")
        for field, symbol in (("public_symbols", leaf["entry"]),
                              ("private_step_symbols", leaf["step"])):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(symbol)
            exact_error(self, lambda value=changed: self._validate_joint27_mutation(self.encoded, value),
                        "native symbol contract differs")
        for member, other in zip(leaf["members"], self.elf.EXISTS_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][member] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda value=changed: self._validate_joint27_mutation(self.encoded, value),
                        "native object manifest text differs: " + member)

    def _copy_existingio49_context(self, root):
        """Preserve every actual source input and reversible history in negative fixtures."""
        proof = self.common.current_binding(ROOT)
        for name, wanted in proof["sources"].items():
            original = ROOT / name
            raw = original.read_bytes()
            self.assertEqual(self.elf.identity(raw), wanted)
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            self.assertFalse(target.exists())
            target.write_bytes(raw)
            target.chmod(proof["source_modes"][name])
            self.assertEqual(self.elf.identity(target.read_bytes()), wanted)
        self.assertEqual(self.common.snapshot(ROOT, proof["sources"]), proof["sources"])
        self.assertEqual(self.common.mode_snapshot(ROOT, proof["sources"]), proof["source_modes"])

    def _directory_consumer_refusals(self, name):
        leaf = self._directory_leaf(name)
        module = self.common.merged_projection
        proof = module.directory_consumer_binding(ROOT, name)
        originals = {relative: (ROOT / relative).read_bytes() for relative in proof["sources"]}
        with tempfile.TemporaryDirectory(prefix="trnm-directory-joint27-consumer-") as directory:
            root = Path(directory).resolve()
            self._copy_existingio49_context(root)
            for relative, raw in originals.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                path.chmod(proof["source_modes"][relative])
            self.assertEqual(module.directory_consumer_binding(root, name)["sources"], proof["sources"])
            namespace = leaf["prefix"].rstrip("/").rsplit("/", 1)[1].removesuffix("_v1")
            targets = (leaf["prefix"] + "step.hepta", leaf["prefix"] + "linux_x64.S",
                       self.common.BOUNDARY + "/src/" + namespace + ".rs")
            for relative in targets:
                path = root / relative
                path.write_bytes(originals[relative] + b"\n")
                with self.assertRaises(ValueError) as caught:
                    module.directory_consumer_binding(root, name)
                self.assertIn(relative, str(caught.exception))
                path.write_bytes(originals[relative])
            self.assertEqual(module.directory_consumer_binding(root, name)["sources"], proof["sources"])

    def test_directory_permissions_step_transport_and_source_chain_are_bound(self):
        self._directory_positive("permissions")

    def test_directory_permissions_manifest_rejects_old_or_unbound_inputs(self):
        self._directory_input_refusals("permissions")

    def test_directory_permissions_manifest_rejects_transport_symbols_or_wrong_members(self):
        self._directory_symbol_refusals("permissions")

    def test_directory_permissions_consumer_preserves_complete_ordinary_source_inverse(self):
        self._directory_consumer_refusals("permissions")

    def test_directory_create_all_step_transport_and_source_chain_are_bound(self):
        self._directory_positive("mkdir")

    def test_directory_create_all_manifest_rejects_old_or_unbound_inputs(self):
        self._directory_input_refusals("mkdir")

    def test_directory_create_all_manifest_rejects_transport_symbols_or_wrong_members(self):
        self._directory_symbol_refusals("mkdir")

    def test_directory_create_all_consumer_preserves_complete_ordinary_source_inverse(self):
        self._directory_consumer_refusals("mkdir")

    def test_directory_metadata_step_transport_and_source_chain_are_bound(self):
        self._directory_positive("metadata")

    def test_directory_metadata_manifest_rejects_old_or_unbound_inputs(self):
        self._directory_input_refusals("metadata")

    def test_directory_metadata_manifest_rejects_transport_symbols_or_wrong_members(self):
        self._directory_symbol_refusals("metadata")

    def test_directory_metadata_consumer_preserves_complete_ordinary_source_inverse(self):
        self._directory_consumer_refusals("metadata")

    def test_directory_names_step_transport_and_source_chain_are_bound(self):
        self.assertEqual((len(self.members), len(self.directory_members)), (29, 2))
        self.assertEqual(tuple(self.members)[:27], self.elf.TWENTYSEVEN.MEMBERS)
        self.assertEqual(tuple(self.members)[27:], self.elf.NAMES_MEMBERS)
        self.assertEqual(self.manifest["prior_twentyseven_manifest"], self.twentyseven_manifest)
        self.assertTrue(self.manifest["prior_twentyseven_archive_unchanged"])
        self.assertTrue(self.manifest["directory_names_freshly_emitted"])
        self.assertEqual(len(self.manifest["source_files"]), 61)
        self.assertEqual(len(self.manifest["build_records"]), 17)
        capsule = ROOT / self.elf.TWENTYSEVEN_READER_PATH
        self.assertEqual(self.elf.identity(capsule.read_bytes()), {
            "bytes": 29127, "sha256": "7f6cdbe1995edb5e7cd931438580f2425a659ee4f18fb59f59084632c249ca15"})
        for member in self.elf.NAMES_MEMBERS:
            parsed = self.elf.Elf(self.members[member])
            text = parsed.section(".text")
            pin = self.elf.NAMES_TEXT_PINS[member]
            self.assertEqual(self.elf.identity(parsed.bytes(text)), {"bytes": pin[0], "sha256": pin[1]})
            self.assertEqual(parsed.relocations(text), [] if member == self.elf.NAMES_MEMBERS[0] else [
                {"offset": 192, "type": 4, "symbol": self.elf.NAMES_STEP, "addend": -4}])
        original = (ROOT / self.elf.NAMES_SOURCE_PREFIX / "step.hepta").read_bytes()
        composed = original.rstrip() + b"\n"
        self.assertEqual(original, composed)
        self.assertEqual(self.elf.identity(original), {
            "bytes": 47478, "sha256": "3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a"})
        retained_original = original + b"\n"
        self.assertEqual(self.elf.identity(retained_original), {
            "bytes": 47479, "sha256": "d17a885d7504e85d5dc5b7432c22f1c90be87843f6d1fd08b337f4e0727cd7c4"})
        self.assertNotEqual(retained_original, composed)
        self.assertEqual(retained_original.rstrip() + b"\n", composed)
        receipt = self.manifest["build_records"]["node_directory_names_step"]["receipt"]
        self.assertEqual(receipt["chain_migration"]["source_sha256"], self.elf.identity(original)["sha256"])
        self.assertEqual(receipt["chain_migration"]["composed_source_sha256"], self.elf.identity(composed)["sha256"])
        current = self.common.directory_names_consumer_binding(ROOT)
        self.assertEqual(current["actual_parent"]["commit"], self.common.BASE_COMMIT)
        self.assertTrue(current["actual_current_source_bytes_bound"])
        self.assertFalse(current["retained_proof_is_current_qualification"])
        self.assertEqual(current["actual_parent"]["intermediate_published_parents"], [])
        self.assertFalse(current["actual_parent"]["retained_snapshot_is_actual_parent"])
        history = self.common.merged_projection.source_history_binding(ROOT)
        self.assertFalse(history["fresh_qualification_claimed"])
        self.assertEqual(history["actual_parent"], current["actual_parent"])
        for kind, count in (("existing_io", 3), ("existing_owner", 18),
                            ("path_primitives", 49), ("owner_metadata", 15)):
            component = history["components"][kind]
            retained = component["retained_source_only_proof"]
            self.assertEqual(len(retained["sources"]), count)
            self.assertTrue(retained["complete_source_inverses_verified"])
            self.assertTrue(component["complete_source_inverses_verified"])
            self.assertTrue(component["actual_current_source_bytes_bound"])
            self.assertFalse(component["retained_proof_is_current_qualification"])
            self.assertEqual(component["actual_parent"], current["actual_parent"])
            self.assertTrue(set(component["sources"]) <= set(history["history"]["sources"]))
        binding = current["retained_source_only_proof"]
        self.assertEqual(binding["leaf"], "names")
        self.assertFalse(binding["unpublished_views_are_git_parents"])
        for key, count in (("joint27", 3), ("names29", 1)):
            stages = binding[key]
            self.assertEqual(len(stages["derived_stages"]), count)
            self.assertTrue(stages["complete_source_roundtrip_verified"])
            self.assertIsNone(stages["actual_published_parent"])
            self.assertFalse(stages["intermediate_published_parent_claimed"])
            self.assertFalse(stages["product_qualification_claimed"])
        for fact in self.common.directory_qualification.NAMES_FACTS:
            self.assertTrue(binding[fact], fact)
        self.assertFalse(binding["product_qualification_claim"])
        self.assertEqual(tuple(self.qualifier.BINDING_TEST_NAMES[:48]), RETAINED_JOINT27_BINDING_TEST_NAMES)
        self.assertEqual(len(self.qualifier.BINDING_TEST_NAMES), 52)

    def test_directory_names_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.TWENTYSEVEN.SCHEMA
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_twentyseven_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "twenty-seven-member predecessor archive identity differs")
        source = self.elf.NAMES_SOURCE_PREFIX + "step.hepta"
        changed = copy.deepcopy(self.manifest)
        changed["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "Names executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        retained_original = (ROOT / source).read_bytes() + b"\n"
        retained_identity = self.elf.identity(retained_original)
        self.assertEqual(retained_identity, {
            "bytes": 47479, "sha256": "d17a885d7504e85d5dc5b7432c22f1c90be87843f6d1fd08b337f4e0727cd7c4"})
        changed["build_records"]["node_directory_names_step"]["receipt"]["chain_migration"][
            "composed_source_sha256"] = retained_identity["sha256"]
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "Names emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["build_records"]["node_directory_names_step"]["receipt"]["compiler_sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "Names HIA emission receipt differs")
        changed = copy.deepcopy(self.manifest)
        changed["directory_names_freshly_emitted"] = False
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "Names leaf fresh-emission evidence absent")

    def test_directory_names_manifest_rejects_transport_symbols_or_wrong_members(self):
        for key, value in (("offset", 193), ("addend", 0), ("target", self.elf.DIRECTORY_METADATA_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][self.elf.NAMES_MEMBERS[1]][key] = value
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native transport call contract differs")
        for field, symbol in (("public_symbols", self.elf.NAMES_ENTRY),
                              ("private_step_symbols", self.elf.NAMES_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(symbol)
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native symbol contract differs")
        for member, other in zip(self.elf.NAMES_MEMBERS, self.elf.DIRECTORY_METADATA_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][member] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native object manifest text differs: " + member)

    def test_directory_names_consumer_preserves_complete_ordinary_source_inverse(self):
        module = self.common.merged_projection
        info, source_history, _ = module._context(ROOT)
        proof = module.names_consumer_binding(ROOT)
        originals = {relative: (ROOT / relative).read_bytes() for relative in proof["sources"]}
        consumers = {relative: originals[relative] for relative in
                     (self.common.NODE + "/src/store.rs", self.common.BOUNDARY + "/src/lib.rs")}
        stage_names = (
            "existing_io49_source_history", "existing49_source_history", "path47_source_history",
            "owner35_source_history", "database33_source_history", "directory_names29_source_history",
            "directory_joint27_source_history", "path_exists21_source_history",
        )
        for stage in stage_names:
            recovered = {name: source_history.at(name, stage, raw=raw)[0]
                         for name, raw in consumers.items()}
            self.assertEqual(set(recovered), set(consumers))
        joint = module._derive_directory(source_history, "joint27")
        names = module._derive_directory(source_history, "names29")
        self.assertEqual(joint["source_after"], names["source_before"])
        self.assertEqual(len(joint["derived_stages"]), 3)
        self.assertEqual(len(names["derived_stages"]), 1)
        self.assertTrue(joint["complete_source_roundtrip_verified"])
        self.assertTrue(names["complete_source_roundtrip_verified"])
        recovered21 = module.recover_twentyone_consumers(consumers, root=ROOT)
        source_history.check()
        self.assertEqual({name: self.elf.identity(raw) for name, raw in recovered21.items()},
                         {name: {key: pin[key] for key in ("bytes", "sha256")}
                          for name, pin in joint["source_before"].items()})
        self.assertTrue(source_history.evidence()["verified_inverses"])
        self.assertIsNone(joint["actual_published_parent"])
        self.assertIsNone(names["actual_published_parent"])
        with tempfile.TemporaryDirectory(prefix="trnm-directory-names29-consumer-") as directory:
            root = Path(directory).resolve()
            self._copy_existingio49_context(root)
            for relative, raw in originals.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                path.chmod(proof["source_modes"][relative])
            self.assertEqual(module.names_consumer_binding(root)["sources"], proof["sources"])
            targets = (
                self.elf.NAMES_SOURCE_PREFIX + "step.hepta",
                self.elf.NAMES_SOURCE_PREFIX + "linux_x64.S",
                self.common.BOUNDARY + "/src/node_directory_names.rs",
                self.elf.DIRECTORY_METADATA_SOURCE_PREFIX + "step.hepta",
            )
            for relative in targets:
                path = root / relative
                path.write_bytes(originals[relative] + b"\n")
                with self.assertRaises(ValueError) as caught:
                    module.names_consumer_binding(root)
                self.assertIn(relative, str(caught.exception))
                path.write_bytes(originals[relative])
            self.assertEqual(module.names_consumer_binding(root)["sources"], proof["sources"])

if __name__ == "__main__":
    unittest.main()
