"""Pure scope/evidence regressions; never execute Cargo, Node, or ELF mutants."""
from __future__ import annotations
import copy
import importlib.util
import json
import os
from pathlib import Path
import signal
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
PLATFORM = ROOT / "hia/platform/node_init_schema_validation_v1"
_FIXTURE_SPEC = importlib.util.spec_from_file_location("_node_schema_test_fixtures",
                                                    PLATFORM / "qualification_test_fixtures.py")
fixtures = importlib.util.module_from_spec(_FIXTURE_SPEC)
_FIXTURE_SPEC.loader.exec_module(fixtures)
_HELPERS = fixtures.private_modules(ROOT, 20)
elf = _HELPERS["node_init_elf"]
common = _HELPERS["qualification_common"]
controller = _HELPERS["qualification_controller"]
runner = _HELPERS["qualify"]

def load_fixtures():
    publication = Path(os.environ.get("TRNM_NODE_INIT_SCHEMA_TEST_PUBLICATION",
                                      str(ROOT / common.BOUNDARY / "native")))
    manifest = json.loads((publication / "node_init_io_selfhost.manifest.json").read_bytes())
    encoded = (publication / "node_init_io_selfhost.hex").read_bytes()
    archive, members = elf.validate_archive(encoded, manifest)
    real = os.environ.get("TRNM_NODE_INIT_SCHEMA_TEST_ELF")
    if not real:
        raise ValueError("pure ELF regressions require an explicit already-built selected ELF; they never build one")
    raw = common.regular(Path(real), single_link=False).read_bytes()
    elf.inspect_elf(raw, members, "selected")
    store = Path(os.environ.get("TRNM_NODE_INIT_SCHEMA_TEST_STORE",
                                str(ROOT / common.NODE / "src/store.rs")))
    return manifest, encoded, archive, members, raw, store.read_bytes()

class NodeSchemaQualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.encoded, cls.archive, cls.members, cls.real_elf, cls.store = load_fixtures()
        cls.inverse = json.loads((PLATFORM / "store_inverse.json").read_bytes())
        cls.fixture_identities = (elf.identity(cls.encoded), elf.identity(cls.real_elf), elf.identity(cls.store))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="node-init-qualification-pure-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / "checkout"
        self.root.mkdir()
        self.output = self.base / "output"
        self.settings = dict(controller.DESKTOP_SETTINGS)

    def metadata(self, selected=False):
        node_id, boundary_id, other_id = "node", "boundary", "other"
        features = ["default", common.FEATURE] if selected else ["default"]
        def package(name, package_id, relative, targets):
            return {"id": package_id, "name": name, "source": None,
                    "manifest_path": str(self.root / relative / "Cargo.toml"), "targets": targets}
        node = package("trnm-pon-node", node_id, common.NODE,
                       [{"kind": ["lib"], "name": "trnm_pon_node", "src_path": str(self.root / common.NODE / "src/lib.rs")}])
        boundary = package("trnm-sqlite-io-boundary", boundary_id, common.BOUNDARY,
                           [{"kind": ["custom-build"], "name": "build-script-build",
                             "src_path": str(self.root / common.BOUNDARY / "build.rs")}])
        other = package("trnm-generation-prepare-boundary", other_id,
                        "trillionnium/crates/trnm-generation-prepare-boundary",
                        [{"kind": ["custom-build"], "name": "build-script-build",
                          "src_path": str(self.root / "trillionnium/crates/trnm-generation-prepare-boundary/build.rs")}])
        return {"packages": [node, boundary, other], "resolve": {"nodes": [
            {"id": node_id, "features": features, "deps": [{"pkg": boundary_id, "dep_kinds": [{"kind": None}]}]},
            {"id": boundary_id, "features": features, "deps": [{"pkg": other_id, "dep_kinds": [{"kind": None}]}]},
            {"id": other_id, "features": ["default"], "deps": []},
        ]}}

    def test_plan_is_exact_benign_scope_and_cross_profile_reopen(self):
        plan = controller.execution_plan(self.root, self.output, self.settings)
        self.assertEqual(len(plan["cli"]), 8)
        self.assertEqual({row["operation"] for row in plan["cli"]}, {"status", "recover"})
        self.assertEqual({row["backend"] for row in plan["cli"]}, set(runner.CLI_BACKENDS))
        for mode, row in plan["profiles"].items():
            self.assertEqual(len(row["original_tests"]), 5)
            self.assertEqual(row["directly_executed_unit_list"], list(common.UNIT_ACTIVE))
            self.assertEqual(row["integration_list"], [common.INTEGRATION])
            for action, argv in row["cargo"].items():
                self.assertNotIn("--all-targets", argv)
                self.assertNotIn("--all-features", argv)
                self.assertNotIn("--examples", argv)
                self.assertIn("--locked", argv)
                self.assertIn("--offline", argv)
                if action.endswith("-build") and action != "ordinary-build":
                    self.assertIn("--no-run", argv)
                if action == "clippy":
                    self.assertEqual(argv[-3:], ["--", "-D", "warnings"])
                self.assertEqual("--features" in argv, mode == "selected")
            self.assertEqual(common.PROFILE in row["env"], mode == "selected")
        for backend in runner.CLI_BACKENDS:
            rows = [row for row in plan["cli"] if row["backend"] == backend]
            self.assertEqual([(row["mode"], row["operation"]) for row in rows],
                             [("default", "status"), ("selected", "recover"),
                              ("selected", "status"), ("default", "recover")])
        self.assertIn("skip_children=true", plan["rustfmt"])

    def test_clean_environment_drops_ambient_profiles_and_flags(self):
        with patch.dict(os.environ, {"TRNM_W1_LINK_PROFILE": "unrelated", "RUSTFLAGS": "injected",
                                     "TRNM_HIA_PREPARE_BACKEND": "unrelated", common.PROFILE: "invalid"}):
            default = common.environment(self.settings, self.output, "default")
            selected = common.environment(self.settings, self.output, "selected")
        for key in ("TRNM_W1_LINK_PROFILE", "RUSTFLAGS", "TRNM_HIA_PREPARE_BACKEND"):
            self.assertNotIn(key, default)
            self.assertNotIn(key, selected)
        self.assertNotIn(common.PROFILE, default)
        self.assertEqual(selected[common.PROFILE], "selfhost")
        self.assertNotEqual(default["CARGO_TARGET_DIR"], selected["CARGO_TARGET_DIR"])
        self.assertTrue(default["TMPDIR"].startswith(str(self.output)))
        with self.assertRaisesRegex(ValueError, "environment contract keys differ"):
            common.environment({**self.settings, "extra": "no"}, self.output, "default")

    def test_original_roster_rejects_omission_duplicate_and_extra(self):
        wanted = (*common.UNIT_ACTIVE, common.UNIT_CHILD)
        raw = "".join(name + ": test\n" for name in wanted).encode()
        self.assertEqual(set(common.require_roster(raw, wanted)), set(wanted))
        for bad in (b"", raw.splitlines(keepends=True)[0], raw + b"unrelated: test\n",
                    raw + (wanted[0] + ": test\n").encode()):
            with self.assertRaises(ValueError):
                common.require_roster(bad, wanted)

    def test_real_libtest_interleaving_and_zero_test_refusal(self):
        name = common.UNIT_ACTIVE[-1]
        raw = ("running 1 test\ntest " + name + " ... \nrunning 1 test\ntest " + common.UNIT_CHILD +
               " ... ok\n\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 100 filtered out; finished in 0.01s\n"
               "ok\n\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 99 filtered out; finished in 0.02s\n").encode()
        common.require_test_pass(raw, name)
        for bad in (b"test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 100 filtered out; finished in 0.00s\n",
                    raw.replace(b"1 passed; 0 failed", b"0 passed; 1 failed"),
                    raw.replace(name.encode(), b"another_test")):
            with self.assertRaisesRegex(ValueError, "exact original test did not execute successfully"):
                common.require_test_pass(bad, name)

    def test_process_cut_witnesses_must_be_complete_and_ordered(self):
        prefix = "running 1 test\ntest " + common.INTEGRATION + " ... "
        suffix = "ok\n\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 99 filtered out; finished in 0.02s\n"
        def output(cuts):
            return (prefix + "".join("actual child exit86 at " + cut + "\n" for cut in cuts) + suffix).encode()
        common.require_test_pass(output(common.CUTS), common.INTEGRATION)
        for cuts in (common.CUTS[:-1], tuple(reversed(common.CUTS)), common.CUTS + common.CUTS[:1]):
            with self.assertRaisesRegex(ValueError, "original process-cut witness roster differs"):
                common.require_test_pass(output(cuts), common.INTEGRATION)

    def test_metadata_requires_both_package_feature_selections(self):
        for mode in ("default", "selected"):
            data = self.metadata(mode == "selected")
            common.metadata_contract(self.root, data, mode)
            for index in (0, 1):
                bad = copy.deepcopy(data)
                bad["resolve"]["nodes"][index]["features"] = (
                    ["default"] if mode == "selected" else ["default", common.FEATURE])
                with self.assertRaisesRegex(ValueError, "feature/profile selection differs"):
                    common.metadata_contract(self.root, bad, mode)

    def test_metadata_refuses_unreviewed_build_helper_or_generation_native(self):
        data = self.metadata()
        data["packages"][-1]["targets"][0]["src_path"] = str(self.root / "unreviewed/build.rs")
        with self.assertRaisesRegex(ValueError, "unreviewed Cargo build helper"):
            common.metadata_contract(self.root, data, "default")
        data = self.metadata()
        data["resolve"]["nodes"][-1]["features"].append("native")
        with self.assertRaisesRegex(ValueError, "unrelated generation native build feature became active"):
            common.metadata_contract(self.root, data, "default")

    def test_actual_artifact_role_source_and_features_are_required(self):
        target = self.base / "target"
        target.mkdir()
        binary = target / "node"
        binary.write_bytes(b"fixture only; not executed")
        metadata = {"node": "node", "features": ["default", common.FEATURE]}
        row = {"reason": "compiler-artifact", "package_id": "node", "executable": str(binary),
               "target": {"name": "trnm-pon-node", "kind": ["bin"], "src_path": str(self.root / common.NODE / "src/main.rs")},
               "profile": {"test": False}, "features": metadata["features"]}
        path, _ = common.artifact_event(self.root, [row], metadata, "selected", "ordinary", target)
        self.assertEqual(path, binary)
        for field, value in (("features", ["default"]), ("profile", {"test": True}),
                             ("target", {**row["target"], "src_path": str(self.root / "other.rs")})):
            bad = copy.deepcopy(row)
            bad[field] = value
            with self.assertRaises(ValueError):
                common.artifact_event(self.root, [bad], metadata, "selected", "ordinary", target)
        with self.assertRaises(ValueError):
            common.artifact_event(self.root, [row, row], metadata, "selected", "ordinary", target)
        with self.assertRaises(ValueError):
            common.artifact_event(self.root, [row], metadata, "selected", "integration", target)
        with self.assertRaisesRegex(ValueError, "Node artifact feature list differs"):
            common.artifact_event(self.root, [row], metadata, "default", "ordinary", target)
        unrelated = copy.deepcopy(row)
        unrelated["executable"] = None
        unrelated["target"]["name"] = "unreviewed"
        with self.assertRaisesRegex(ValueError, "unapproved Node target was compiled"):
            common.artifact_event(self.root, [row, unrelated], metadata, "selected", "ordinary", target)

    def test_selected_build_needs_actual_archive_cfg_and_profile_metadata(self):
        target = self.base / "target"
        out = target / "debug/build/boundary/out"
        out.mkdir(parents=True)
        archive = out / ("lib" + runner.LIBRARY + ".a")
        archive.write_bytes(self.archive)
        output = out.parent / "output"
        output.write_text("\n".join(("cargo:rustc-cfg=node_init_io_hia",
                                   "cargo:metadata=node_init_io=selfhost",
                                   "cargo:rustc-link-lib=static=" + runner.LIBRARY)) + "\n")
        row = {"reason": "build-script-executed", "package_id": "boundary", "out_dir": str(out),
               "cfgs": ["node_init_io_hia"], "linked_libs": ["static=" + runner.LIBRARY],
               "linked_paths": ["native=" + str(out)]}
        def check(value, mode="selected"):
            evidence = self.base / ("evidence-" + str(len(list(self.base.glob("evidence-*")))))
            evidence.mkdir()
            return runner.build_binding([value], {"boundary": "boundary"}, mode, target, self.archive, evidence)
        check(row)
        bad = copy.deepcopy(row)
        bad["cfgs"] = []
        with self.assertRaisesRegex(ValueError, "selected build cfg or native library differs"):
            check(bad)
        with self.assertRaisesRegex(ValueError, "default build selected Node native initialization"):
            check(row, "default")
        archive.write_bytes(self.archive[:-1] + bytes([self.archive[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "actual linked archive differs"):
            check(row)

    def test_frozen_archive_and_manifest_cannot_silently_shrink(self):
        actual, members = elf.validate_archive(self.encoded, self.manifest)
        self.assertEqual(actual, self.archive)
        self.assertEqual(tuple(members), elf.MEMBERS)
        for changed in ("schema", "member_order", "compiler"):
            bad = copy.deepcopy(self.manifest)
            if changed == "schema":
                bad[changed] += ".wrong"
            elif changed == "member_order":
                bad[changed] = bad[changed][:-1]
            else:
                bad[changed]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                elf.validate_archive(self.encoded, bad)
        bad = bytearray(self.encoded)
        bad[10] = ord("0") if bad[10] != ord("0") else ord("1")
        with self.assertRaises(ValueError):
            elf.validate_archive(bytes(bad), self.manifest)

    def test_real_selected_elf_full_text_and_twenty_two_exact_controls(self):
        before = elf.identity(self.real_elf)
        result = elf.inspect_elf(self.real_elf, self.members, "selected")
        self.assertEqual([row["member"] for row in result["objects"]], list(elf.MEMBERS))
        controls = runner.mutation_controls(self.real_elf, self.members)
        self.assertEqual(len(controls["cases"]), 24)
        self.assertEqual(controls["mutants_executed"], 0)
        self.assertTrue(all(row["status"] == "PASS" for row in controls["cases"]))
        self.assertEqual(elf.identity(self.real_elf), before)

    def test_negative_control_rejects_unrelated_exception_and_false_success(self):
        def unrelated():
            raise ValueError("other failure")
        def non_value():
            raise RuntimeError("unrelated")
        with self.assertRaisesRegex(ValueError, "unrelated diagnostic"):
            elf.exact_refusal(unrelated, "target")
        with self.assertRaises(RuntimeError):
            elf.exact_refusal(non_value, "target")
        with self.assertRaisesRegex(ValueError, "negative control was accepted"):
            elf.exact_refusal(lambda: None, "target")

    def test_strict_inverse_restores_whole_original_and_refuses_region_mutation(self):
        original = common.recover_original_store(self.store, self.inverse)
        self.assertEqual(elf.identity(original), {
            "bytes": 394623, "sha256": "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820"})
        parent = _HELPERS["store_original"].recover_store(self.store)
        self.assertEqual(elf.identity(parent), self.inverse["original"])
        locations = {0, len(self.store) - 1}
        locations.update(self.store.index(bytes.fromhex(row["after_hex"])) for row in self.inverse["regions"])
        for location in sorted(locations):
            changed = bytearray(self.store); changed[location] ^= 1
            with self.assertRaisesRegex(ValueError, "^Complete guard store differs$"):
                common.recover_original_store(bytes(changed), self.inverse)
        with self.assertRaisesRegex(ValueError, "^Complete guard store differs$"):
            common.recover_original_store(parent, self.inverse)
        changed = copy.deepcopy(self.inverse)
        changed["regions"][0]["after_hex"] += "20"
        with self.assertRaisesRegex(ValueError, "^guard inverse contract content differs$"):
            common.recover_original_store(self.store, changed)

    def test_source_contract_refusal_precedes_any_process_launch(self):
        native = self.root / common.BOUNDARY / "native"
        native.mkdir(parents=True)
        (native / "node_init_io_selfhost.hex").write_bytes(self.encoded)
        (native / "node_init_io_selfhost.manifest.json").write_text(json.dumps(self.manifest))
        contract = self.base / "contract.json"
        contract.write_text(json.dumps({"schema": "wrong", "environment": self.settings, "files": {}}))
        with patch.object(runner, "__file__", str(self.root / common.PLATFORM / "qualify.py")), \
             patch.object(common.subprocess, "Popen") as process:
            with self.assertRaisesRegex(ValueError, "source contract schema differs"):
                runner.qualify(self.root, self.output, contract, elf.identity(contract.read_bytes())["sha256"])
        process.assert_not_called()
        report = json.loads((self.output / "result.json").read_bytes())
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["commands"], [])

    def test_timeout_racing_zero_exit_is_recorded_as_failure(self):
        self.output.mkdir()
        commands = common.Commands(self.root, self.output)
        class RacingChild:
            pid = 123456
            calls = 0
            def wait(self, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise subprocess.TimeoutExpired(["fixture"], timeout)
                return 0
        with patch.object(common.subprocess, "Popen", return_value=RacingChild()), \
             patch.object(common.os, "killpg") as signaler:
            with self.assertRaisesRegex(ValueError, "command timed out"):
                commands.run("timeout-race", ["not-executed"], {}, timeout=0.1)
        self.assertEqual(signaler.call_args.args[1], signal.SIGTERM)
        self.assertEqual(commands.records[0]["returncode"], 0)
        self.assertTrue(commands.records[0]["timed_out"])
        self.assertTrue((self.output / "commands/000-timeout-race/command.json").is_file())

    def test_launch_failure_and_changed_command_streams_never_pass(self):
        self.output.mkdir()
        commands = common.Commands(self.root, self.output)
        with patch.object(common.subprocess, "Popen", side_effect=FileNotFoundError("fixture")):
            with self.assertRaisesRegex(ValueError, "command launch failed"):
                commands.run("missing", ["not-executed"], {})
        self.assertIsNone(commands.records[0]["returncode"])
        self.assertIn("FileNotFoundError", commands.records[0]["launch_error"])
        # A separate successful metadata fixture checks the final reread, without a child.
        output = self.base / "successful"
        output.mkdir()
        commands = common.Commands(self.root, output)
        class Finished:
            def wait(self, timeout):
                return 0
        with patch.object(common.subprocess, "Popen", return_value=Finished()):
            commands.run("fixture", ["not-executed"], {})
        commands.reread()
        Path(commands.records[0]["stdout"]["path"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "original command stream changed"):
            commands.reread()

    def test_declared_source_closure_retains_all_groups_and_rejects_cycles(self):
        value = {"bytes": 1, "sha256": "a" * 64}
        manifest = {
            "source_files": {"hia/platform/native.hepta": dict(value)},
            "support_files": {"config/migration.json": dict(value)},
            "tooling_files": {"hia/tools/driver.py": dict(value)},
            "caller_sources": {"caller.rs": dict(value), "config/migration.json": dict(value)},
        }
        self.assertEqual(set(common.manifest_source_paths(manifest)),
                         {"hia/platform/native.hepta", "config/migration.json", "hia/tools/driver.py", "caller.rs"})
        bad = copy.deepcopy(manifest)
        bad["caller_sources"]["config/migration.json"]["bytes"] = 2
        with self.assertRaisesRegex(ValueError, "native source groups disagree"):
            common.manifest_source_paths(bad)
        bad = copy.deepcopy(manifest)
        bad["caller_sources"][common.MANIFEST] = dict(value)
        with self.assertRaisesRegex(ValueError, "generated native publication"):
            common.manifest_source_paths(bad)
        bad = copy.deepcopy(manifest)
        bad["caller_sources"]["../outside"] = dict(value)
        with self.assertRaisesRegex(ValueError, "noncanonical native source path"):
            common.manifest_source_paths(bad)
        # Use the complete current nine-member contract fixture to exercise
        # the qualifier's real source census, including inherited Rust data.
        publication = Path(os.environ["TRNM_NODE_INIT_SCHEMA_TEST_PUBLICATION"])
        fixture_manifest = publication / "node_init_io_selfhost.manifest.json"
        original_source_path = common.source_path
        def source_with_manifest(root, relative):
            if Path(root) == ROOT and relative == common.MANIFEST:
                return fixture_manifest
            return original_source_path(root, relative)
        with patch.object(common, "source_path", side_effect=source_with_manifest):
            current = set(common.source_census(ROOT))
        self.assertLessEqual(
            set(common.manifest_source_paths(self.manifest)), current)
        self.assertTrue({common.HEX, common.MANIFEST, common.BINDING} <= current)


    def test_status_full_schema_and_interval_equality_are_required(self):
        value = {"network": "opaque", "parameters": "opaque", "genesis": "g", "tip": "g",
                 "height": 0, "chainwork_hex": "opaque", "state_root": "opaque", "generation": 0,
                 "state_keys": 1, "stored_blocks": 1, "events": 0, "authenticated_sessions": 0,
                 "authenticated_pending": 0, "authenticated_audit_rows": 0,
                 "authenticated_outbox_sessions": 0, "authenticated_outbox_pending": 0,
                 "production_activation": False}
        wrapper = {"result": value, "clock_scope": "logical-test", "production_activation": False}
        common.validate_status(json.dumps(wrapper).encode() + b"\n")
        for key in ("state_root", "events"):
            bad = copy.deepcopy(wrapper)
            del bad["result"][key]
            with self.assertRaises(ValueError):
                common.validate_status(json.dumps(bad).encode() + b"\n")
        with self.assertRaisesRegex(ValueError, "interval changed"):
            runner.require_interval({"source": "old"}, {"source": "new"}, "interval changed")

    def test_store_lifecycle_snapshot_refuses_remaining_marker_or_links(self):
        store = self.base / "store"
        store.mkdir()
        (store / "native.sqlite").write_bytes(b"only a pure file-contract fixture")
        (store / "owner.lock").write_bytes(b"")
        initial = runner.store_snapshot(store, self.base / "copy")
        self.assertEqual(set(initial), {"native.sqlite", "owner.lock"})
        (store / "initializing.json").write_bytes(b"unfinished")
        with self.assertRaisesRegex(ValueError, "marker lifecycle"):
            runner.store_snapshot(store)
        (store / "initializing.json").unlink()
        (store / "alias").symlink_to("native.sqlite")
        with self.assertRaisesRegex(ValueError, "symlink"):
            runner.store_snapshot(store)

    def test_shared_module_export_and_complete_library_inverse_are_required(self):
        raw = (ROOT / common.BOUNDARY / "src/lib.rs").read_bytes()
        original = common.schema_source_chain.recover_initialization_library(raw)
        self.assertEqual(elf.identity(original), {
            "bytes": 2845, "sha256": "411ee8ce672f2fb6b8139be89339a6d76d0c06c7bb654a42a2391157fbe326df"})
        parent = _HELPERS["store_original"].recover_library(raw)
        self.assertEqual(elf.identity(parent), self.inverse["library"]["original"])
        self.assertEqual(raw, bytes.fromhex(self.inverse["library"]["after_hex"]))
        self.assertEqual(parent, bytes.fromhex(self.inverse["library"]["before_hex"]))
        declaration = b'#[cfg(all(feature = "hia-node-init-io-native", node_init_io_hia))]\npub mod node_init_schema_validation;\n'
        self.assertEqual(raw.count(declaration), 1)
        self.assertNotIn(b"pub mod node_init_schema_validation;", parent)
        for at in (0, raw.index(declaration), raw.index(b"pub mod node_init_schema_validation;"), len(raw)-1):
            changed = bytearray(raw); changed[at] ^= 1
            with self.assertRaisesRegex(ValueError, "^Whole schema library inverse differs$"):
                common.schema_source_chain.recover_initialization_library(bytes(changed))
        with self.assertRaisesRegex(ValueError, "^Whole schema library inverse differs$"):
            common.schema_source_chain.recover_initialization_library(original)

    def test_predecessors_and_two_transport_contracts_cannot_be_reduced(self):
        elf.validate_archive(self.encoded, self.manifest)
        changes = []
        row = copy.deepcopy(self.manifest); row["private_step_symbols"].pop(); changes.append(row)
        row = copy.deepcopy(self.manifest); del row["transport_calls"][elf.MEMBERS[4]]; changes.append(row)
        row = copy.deepcopy(self.manifest); row["transport_calls"][elf.MEMBERS[4]]["offset"] = 122; changes.append(row)
        row = copy.deepcopy(self.manifest); row["prior_eight_archive_unchanged"] = False; changes.append(row)
        row = copy.deepcopy(self.manifest); row["prior_eight_manifest"]["archive"]["sha256"] = "0"*64; changes.append(row)
        row = copy.deepcopy(self.manifest); row["prior_eight_manifest"]["archive_members"].pop(elf.MEMBERS[0]); changes.append(row)
        row = copy.deepcopy(self.manifest)
        key = next(iter(row["prior_eight_manifest"]["source_files"]))
        row["prior_eight_manifest"]["source_files"][key]["bytes"] += 1
        changes.append(row)
        row = copy.deepcopy(self.manifest)
        key = next(iter(row["prior_eight_manifest"]["caller_sources"]))
        row["prior_eight_manifest"]["caller_sources"].pop(key)
        changes.append(row)
        row = copy.deepcopy(self.manifest)
        row["prior_eight_manifest"]["prior_seven_manifest"]["prior_six_manifest"]["prior_five_manifest"]["prior_three_archive_unchanged"] = False
        changes.append(row)
        row = copy.deepcopy(self.manifest)
        row["prior_eight_manifest"]["prior_seven_manifest"]["prior_six_manifest"]["prior_five_manifest"]["prior_three_manifest"]["archive_members"].pop(elf.MEMBERS[0])
        changes.append(row)
        for row in changes:
            with self.assertRaises(ValueError):
                elf.validate_archive(self.encoded, row)

    def test_selected_inspection_requires_all_eight_members(self):
        for count in (3, 5, 6, 7, 8):
            old = {name:self.members[name] for name in elf.MEMBERS[:count]}
            for mode in ("default", "selected"):
                with self.assertRaisesRegex(ValueError, "^complete nine-member inspection roster differs$"):
                    elf.inspect_elf(self.real_elf, old, mode)

    def test_historical_source_pins_and_full_inverse_chain_remain_exact(self):
        for name, expected in common.PARENT_RUNNER_PINS.items():
            self.assertEqual(elf.identity((ROOT/name).read_bytes()),
                             {"bytes":expected[0],"sha256":expected[1]})
        chain = common.schema_source_chain
        proof = chain.current_binding(ROOT)
        for name, expected in proof["sources"].items():
            raw = (ROOT/name).read_bytes()
            self.assertEqual(elf.identity(raw), expected)
            target = self.root/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        self.assertEqual(elf.identity(chain.read_original_store(self.root)), proof["store_chain"]["original"])
        context = chain._context(ROOT)
        owner, current = chain, context
        fixed_sources = {}
        while True:
            prefix = ("schema chain fixed input differs: " if owner is chain else
                      "guard chain fixed input differs: " if getattr(owner, "PREFIX", None) == "hia/platform/node_init_guard_validation_v1/" else
                      "pathname chain fixed input differs: " if getattr(owner, "PREFIX", None) == "hia/platform/node_init_path_validation_v1/" else
                      "source-chain fixed input differs: ")
            for name in owner.SOURCE_PINS:
                fixed_sources.setdefault(name, prefix)
            if "prior" not in current:
                break
            owner, current = current["prior"], current["prior_context"]
        chain._close(context)
        for name, prefix in fixed_sources.items():
            target = self.root/name
            original = target.read_bytes()
            target.write_bytes(original+b" ")
            try:
                with self.assertRaisesRegex(ValueError, "^"+re.escape(prefix+name)+"$"):
                    chain.read_original_store(self.root)
            finally:
                target.write_bytes(original)


class NodeSchemaArtifactOutputIsolationTests(unittest.TestCase):
    def test_action_environments_match_plan_without_expanding_scope(self):
        fixtures.assert_artifact_role_environments(self, ROOT, 20)

    def test_original_and_copied_artifacts_survive_integration_implicit_bin(self):
        fixtures.assert_artifact_overwrite_isolation(self, ROOT, 20)

    def test_artifact_from_another_build_role_is_refused(self):
        fixtures.assert_artifact_role_escape(self, ROOT, 20)

if __name__ == "__main__":
    unittest.main()
