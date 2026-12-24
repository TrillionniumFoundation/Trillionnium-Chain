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
        cls.path_metadata_manifest = cls.manifest["prior_fifteen_manifest"]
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
        self.assertEqual(len(census.GENERATED), 6)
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
            "environment", "cargo_argv", "metadata_contract", "events", "artifact_event",
            "listed_tests", "require_roster", "require_test_pass", "Commands", "validate_status",
        ):
            self.assertEqual(definition(CURRENT / "qualification_common.py", name),
                             definition(SCHEMA / "qualification_common.py", name), name)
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
        self.assertEqual(plan["archive_members"], {"initialization": 17, "directory_sync": 2})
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
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["prior_nine_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "nine-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.METADATA_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "metadata executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_marker_metadata_statx_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["build_records"]["node_marker_metadata_statx_step"]["receipt"] = copy.deepcopy(receipt)
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "metadata emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "static metadata emission makes a published-parent claim")

    def test_metadata_manifest_rejects_transport_and_symbol_changes(self):
        changed = copy.deepcopy(self.manifest)
        changed["transport_calls"][self.elf.METADATA_MEMBERS[1]]["offset"] = 88
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.METADATA_ENTRY if field == "public_symbols"
                                  else self.elf.METADATA_STEP)
            exact_error(self, lambda value=changed: self.elf.validate_archive(self.encoded, value),
                        "native symbol contract differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["prior_nine_manifest"]["transport_calls"].pop(self.elf.NINE.MEMBERS[4])
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "nine-member predecessor symbol/relocation differs")
        changed = copy.deepcopy(self.manifest)
        name = self.elf.METADATA_MEMBERS[0]
        changed["archive_members"][name]["text"]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["archive_members"][name]["text"]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["archive_members"][name]["text"]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["archive_members"][name]["text"]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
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
        self.assertEqual(len(self.qualifier.BINDING_TEST_NAMES[:-8]), 20)

    def test_open_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.ELEVEN.SCHEMA
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "eleven-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.OPEN_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "open executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_marker_open_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["build_records"]["node_marker_open_step"]["receipt"] = copy.deepcopy(receipt)
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "open emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "static open emission makes a published-parent claim")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["source_files"][self.elf.OPEN_SOURCE_PREFIX + "mock.o"] = {
            "bytes": 0, "sha256": "0" * 64}
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "eleven-member predecessor source binding was changed or reduced")

    def test_open_manifest_rejects_transport_symbols_or_wrong_members(self):
        transport = self.elf.OPEN_MEMBERS[1]
        for key, value in (("offset", 123), ("addend", 0), ("target", self.elf.METADATA_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][transport][key] = value
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.OPEN_ENTRY if field == "public_symbols"
                                  else self.elf.OPEN_STEP)
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native symbol contract differs")
        for name, other in zip(self.elf.OPEN_MEMBERS, self.elf.METADATA_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_fifteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native object manifest text differs: " + name)
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["prior_eleven_manifest"]["transport_calls"][self.elf.METADATA_MEMBERS[1]]["offset"] = 88
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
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
        self.assertEqual(len(self.qualifier.BINDING_TEST_NAMES[:-4]), 24)

    def test_path_metadata_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.THIRTEEN.SCHEMA
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "thirteen-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.PATH_METADATA_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "pathname-metadata executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_path_metadata_statx_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        changed["prior_fifteen_manifest"]["build_records"]["node_path_metadata_statx_step"]["receipt"] = copy.deepcopy(receipt)
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "pathname-metadata emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "static pathname-metadata emission makes a published-parent claim")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["source_files"][self.elf.PATH_METADATA_SOURCE_PREFIX + "mock.o"] = {
            "bytes": 0, "sha256": "0" * 64}
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "thirteen-member predecessor source binding was changed or reduced")

    def test_path_metadata_manifest_rejects_transport_symbols_or_wrong_members(self):
        transport = self.elf.PATH_METADATA_MEMBERS[1]
        for key, value in (("offset", 120), ("addend", 0), ("target", self.elf.OPEN_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][transport][key] = value
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.PATH_METADATA_ENTRY if field == "public_symbols"
                                  else self.elf.PATH_METADATA_STEP)
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native symbol contract differs")
        for name, other in zip(self.elf.PATH_METADATA_MEMBERS, self.elf.OPEN_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            changed["prior_fifteen_manifest"]["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native object manifest text differs: " + name)
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["prior_thirteen_manifest"]["transport_calls"][self.elf.OPEN_MEMBERS[1]]["offset"] = 123
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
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

    def test_owner_step_transport_and_owned_writer_contract_are_bound(self):
        self.assertEqual((len(self.members), len(self.directory_members)), (17, 2))
        self.assertEqual(tuple(self.members)[:15], self.elf.FIFTEEN.MEMBERS)
        self.assertEqual(tuple(self.members)[15:], self.elf.OWNER_LOCK_MEMBERS)
        self.assertEqual(self.elf.PUBLIC, self.elf.FIFTEEN.PUBLIC + (self.elf.OWNER_LOCK_ENTRY,))
        self.assertEqual(self.elf.STEPS, self.elf.FIFTEEN.STEPS + (self.elf.OWNER_LOCK_STEP,))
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
        for name in ("ordinary_initialization_only",
                     "original_default_and_nonordinary_open_flock_body_preserved",
                     "original_open_error_and_writer_busy_mapping_preserved",
                     "original_db_owner_declaration_order_preserved",
                     "one_nonblocking_exclusive_flock", "only_interrupted_open_retries",
                     "unique_owned_file_transfer", "failed_flock_closes_only_its_owned_descriptor_once"):
            self.assertTrue(binding[name], name)
        self.assertFalse(binding["libc_interposition_equivalence_claimed"])
        self.assertFalse(binding["pthread_cancellation_equivalence_claimed"])
        self.assertEqual(len(self.qualifier.BINDING_TEST_NAMES), 28)

    def test_owner_manifest_rejects_old_or_unbound_inputs(self):
        changed = copy.deepcopy(self.manifest)
        changed["schema"] = self.elf.FIFTEEN.SCHEMA
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "native manifest schema or emission status differs")
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["archive"]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "fifteen-member predecessor archive identity differs")
        changed = copy.deepcopy(self.manifest)
        source = self.elf.OWNER_LOCK_SOURCE_PREFIX + "step.hepta"
        changed["source_files"][source]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "owner-lock executable source identity differs: " + source)
        changed = copy.deepcopy(self.manifest)
        receipt = changed["build_records"]["node_owner_lock_step"]["receipt"]
        receipt["chain_migration"]["inputs"][1]["sha256"] = "0" * 64
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "owner-lock emission does not bind its complete current source closure")
        changed = copy.deepcopy(self.manifest)
        changed["actual_published_parent"] = "8089632b9307882fdade69e20d951bcdcf6d3d15"
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "static owner-lock emission makes a published-parent claim")
        changed = copy.deepcopy(self.manifest)
        changed["source_files"][self.elf.OWNER_LOCK_SOURCE_PREFIX + "mock.o"] = {
            "bytes": 0, "sha256": "0" * 64}
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "fifteen-member predecessor source binding was changed or reduced")

    def test_owner_manifest_rejects_transport_symbols_or_wrong_members(self):
        transport = self.elf.OWNER_LOCK_MEMBERS[1]
        for key, value in (("offset", 132), ("addend", 0), ("target", self.elf.PATH_METADATA_STEP)):
            changed = copy.deepcopy(self.manifest)
            changed["transport_calls"][transport][key] = value
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native transport call contract differs")
        for field in ("public_symbols", "private_step_symbols"):
            changed = copy.deepcopy(self.manifest)
            changed[field].remove(self.elf.OWNER_LOCK_ENTRY if field == "public_symbols"
                                  else self.elf.OWNER_LOCK_STEP)
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native symbol contract differs")
        for name, other in zip(self.elf.OWNER_LOCK_MEMBERS, self.elf.PATH_METADATA_MEMBERS):
            changed = copy.deepcopy(self.manifest)
            changed["archive_members"][name] = copy.deepcopy(changed["archive_members"][other])
            exact_error(self, lambda data=changed: self.elf.validate_archive(self.encoded, data),
                        "native object manifest text differs: " + name)
        changed = copy.deepcopy(self.manifest)
        changed["prior_fifteen_manifest"]["transport_calls"][self.elf.PATH_METADATA_MEMBERS[1]]["offset"] = 120
        exact_error(self, lambda: self.elf.validate_archive(self.encoded, changed),
                    "fifteen-member predecessor symbol/relocation differs")

    def test_owner_consumer_preserves_original_routes_and_error_split(self):
        binding = self.common.owner_lock_consumer_binding(ROOT)
        self.assertIn("if ordinary {", self.common.OWNER_LOCK_SELECTED_HELPER)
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

if __name__ == "__main__":
    unittest.main()
