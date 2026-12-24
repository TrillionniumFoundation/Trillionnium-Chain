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
        self.assertEqual((len(self.members), len(self.directory_members)), (9, 2))
        self.assertEqual(self.elf.identity(self.archive), self.manifest["archive"])
        self.assertEqual(self.elf.identity(self.directory_archive), self.directory_manifest["archive"])
        self.assertEqual(self.manifest["archive_members"]["node_init_io_step.o"]["object"],
                         self.manifest["prior_eight_manifest"]["archive_members"]["node_init_io_step.o"]["object"])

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
            "tool_snapshot", "git_snapshot", "mutation_controls", "cargo_environment",
            "store_snapshot", "comparable_store", "cli_argv", "execute_cli", "require_interval",
        ):
            self.assertEqual(definition(CURRENT / "qualify.py", name),
                             definition(SCHEMA / "qualify.py", name), name)
        current_build = definition(CURRENT / "qualify.py", "initialization_build_binding")
        self.assertEqual(current_build.replace("def initialization_build_binding(", "def build_binding(", 1),
                         definition(SCHEMA / "qualify.py", "build_binding"))
        self.assertEqual((CURRENT / "node_init_elf.py").read_bytes(),
                         (SCHEMA / "node_init_elf.py").read_bytes())
        controller = self.modules["qualification_controller"]
        plan = controller.execution_plan(ROOT, Path("/explicit-fixture-output"), controller.DESKTOP_SETTINGS)
        self.assertEqual(plan["actual_command_count"], 44)
        self.assertEqual(plan["archive_members"], {"initialization": 9, "directory_sync": 2})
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
        self.assertEqual(proof["actual_parent"]["commit"], "8089632b9307882fdade69e20d951bcdcf6d3d15")
        self.assertEqual(proof["original_tests"], {
            "bytes": 17519, "sha256": "bd964d320f797adab4cc1cf8adbbdf2be13d98053c9bc7013ce57f799c94eb2b"})
        self.assertEqual(self.common.snapshot(ROOT, proof["sources"]), proof["sources"])
        self.assertEqual(self.common.mode_snapshot(ROOT, proof["sources"]), proof["source_modes"])
        init = {}
        for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
            init.update(self.manifest[group])
        self.assertEqual(init, self.common.directory_source_bindings(self.directory_manifest))
        self.assertTrue(set(proof["sources"]) <= set(init))

if __name__ == "__main__":
    unittest.main()
