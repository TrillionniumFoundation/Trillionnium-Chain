"""Finite source-policy tests. No legacy native/emission operation is executed."""
from __future__ import annotations
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock
import uuid

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
POLICY_DIR = "hia/platform/node_init_build_inputs_v1"
SOURCE = Path(os.environ.get("TRNM_NODE_BUILD_INPUT_FIXTURE_ROOT", ROOT)).resolve()


def load(path, prefix):
    spec = importlib.util.spec_from_file_location(prefix + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


POLICY_TEMPLATE = load(ROOT / POLICY_DIR / "build_inputs.py", "_policy_template_")


class DispatchStopped(RuntimeError):
    pass


class BuildInputSourceTests(unittest.TestCase):
    def setUp(self):
        # Defense in depth: this suite cannot spawn a legacy/native child even
        # if a route-specific interception below is accidentally omitted.
        process_guard = mock.patch("subprocess.Popen", side_effect=AssertionError(
            "process creation is forbidden in finite source-policy tests"))
        process_guard.start()
        self.addCleanup(process_guard.stop)
        self.temporary = tempfile.TemporaryDirectory(prefix="node-build-input-test-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "checkout"
        self.root.mkdir()
        names = set(POLICY_TEMPLATE.FROZEN_FILES) | {POLICY_TEMPLATE.BUILD, POLICY_TEMPLATE.C_INPUT,
                                                   POLICY_TEMPLATE.MANIFEST}
        for name in names:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((SOURCE / name).read_bytes())
        for name in POLICY_TEMPLATE.POLICY_FILES:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        self.policy = load(self.root / POLICY_DIR / "build_inputs.py", "_policy_case_")
        self.c_builds = load(self.root / POLICY_DIR / "c_builds.py", "_c_build_checks_")
        with mock.patch.dict(sys.modules, {"build_inputs": self.policy, "c_builds": self.c_builds}):
            self.controller = load(self.root / POLICY_DIR / "controller.py", "_controller_case_")
        self.original_manifest = json.loads((SOURCE / self.policy.MANIFEST).read_bytes())

    def output(self, name):
        return self.base / name

    def declared_manifest_fixture(self):
        # Synthetic added entries, real recovered sources and all retained metadata.
        # This is not emitter output or qualification evidence.
        before = self.policy.capture_policy_sources(self.root)
        manifest = copy.deepcopy(self.original_manifest)
        for rows in (manifest["caller_sources"], manifest["prior_three_manifest"]["caller_sources"]):
            for name in self.policy.MANDATORY_CALLERS:
                rows[name] = before[name]
        (self.root / self.policy.MANIFEST).write_text(json.dumps(manifest, sort_keys=True) + "\n")
        self.policy.publication_snapshot(self.root, before)
        return before, manifest

    def prepared_fixture(self, name="run"):
        before, _ = self.declared_manifest_fixture()
        inputs = self.base / "synthetic-plan"
        inputs.mkdir()
        run_output = self.output(name)
        contract = {"schema": self.policy.LEGACY_CONTRACT_SCHEMA,
                    "files": {**before, self.policy.MANIFEST:
                              self.policy.publication_snapshot(self.root, before)},
                    "environment": {}, "tools": {}, "git": {}}
        contract_id = self.controller.save(inputs / "source-contract.json", contract)
        command = [self.policy.fixed_python()["path"], str(self.root / self.policy.LEGACY_QUALIFIER),
                   "--root", str(self.root), "--output", str(run_output / "legacy-run"),
                   "--source-contract", contract_id["path"],
                   "--source-contract-sha256", contract_id["sha256"]]
        plan = {"run_command": command, "source_contract": contract_id}
        plan_id = self.controller.save(inputs / "legacy-plan.json", plan)
        prepared = {"schema": self.controller.PREPARED_SCHEMA, "root": str(self.root),
                    "run_output": str(run_output), "policy_sources": before,
                    "python": self.policy.fixed_python(),
                    "publication": self.policy.publication_snapshot(self.root, before),
                    "source_contract": contract_id, "legacy_plan": plan_id,
                    "current_execution": self.controller.current_execution(self.root, before, command),
                    "terminal_policy_result": str(inputs / "policy-result.json")}
        prepared_id = self.controller.save(inputs / "policy-prepared.json", prepared)
        # Synthetic terminal metadata for a dispatch boundary fixture only.
        # No original prepare or source admission is performed here.
        terminal = {"schema": self.controller.SCHEMA, "operation": "prepare-qualification",
                    "status": "PREPARED_NOT_EXECUTED", "root": str(self.root),
                    "output": str(inputs), "prepared": prepared_id,
                    "policy_interval_unchanged": True,
                    "original_native_qualification_attempted": False,
                    "current_native_qualification_attempted": False,
                    "next_command_must_use_outer_plan": True,
                    "policy_before": before, "policy_after": before,
                    "python_before": prepared["python"], "python_after": prepared["python"],
                    "publication_before": prepared["publication"],
                    "publication_after": prepared["publication"],
                    "legacy_command": {"returncode": 0}}
        self.controller.save(inputs / "policy-result.json", terminal)
        return run_output, prepared, prepared_id, plan

    def assert_publication_refuses_without_dispatch(self):
        output = self.output("rejected")
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaises((self.policy.PolicyError, FileNotFoundError)):
                self.controller.prepare_publication(self.root, output, Path("/unused/compiler"))
        dispatch.assert_not_called()
        self.assertEqual(json.loads((output / "policy-result.json").read_text())["status"], "FAIL")

    def test_real_recovered_c_and_frozen_import_sources_are_admitted(self):
        before = self.policy.capture_policy_sources(self.root)
        self.assertEqual(before[self.policy.C_INPUT], self.policy.C_PIN)
        self.assertEqual(len([x for x in self.policy.FROZEN_FILES if x.endswith(".py")]), 13)
        self.assertEqual(set(self.policy.POLICY_FILES) - set(before), set())

    def test_missing_c_is_refused_before_any_dispatch(self):
        (self.root / self.policy.C_INPUT).unlink()
        self.assert_publication_refuses_without_dispatch()

    def test_changed_c_same_size_is_refused_before_dispatch(self):
        path = self.root / self.policy.C_INPUT
        raw = path.read_bytes()
        path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        self.assert_publication_refuses_without_dispatch()

    def test_unreviewed_build_owner_is_refused_before_dispatch(self):
        path = self.root / self.policy.BUILD
        path.write_bytes(path.read_bytes() + b"\n")
        self.assert_publication_refuses_without_dispatch()

    def test_missing_policy_file_is_refused_before_dispatch(self):
        (self.root / self.policy.POLICY_FILES[-1]).unlink()
        self.assert_publication_refuses_without_dispatch()

    def test_changed_exact_qualifier_is_refused_before_dispatch(self):
        path = self.root / self.policy.LEGACY_QUALIFIER
        path.write_bytes(path.read_bytes() + b"\n")
        self.assert_publication_refuses_without_dispatch()

    def test_foreign_import_neighbor_is_refused_before_dispatch(self):
        (self.root / self.policy.LEGACY_DIRECTORIES[1] / "json.py").write_text("FOREIGN = True\n")
        self.assert_publication_refuses_without_dispatch()

    def test_manifest_without_c_cannot_gain_policy_acceptance(self):
        before = self.policy.capture_policy_sources(self.root)
        missing = copy.deepcopy(self.original_manifest)
        # Recovered cdd already lacks C. After genuine new publication, construct
        # the same negative boundary explicitly; do not demand an obsolete
        # installed manifest from a future integrated checkout.
        missing["caller_sources"].pop(self.policy.C_INPUT, None)
        missing["prior_three_manifest"]["caller_sources"].pop(self.policy.C_INPUT, None)
        with self.assertRaises(self.policy.PolicyError):
            self.policy.validate_manifest(json.dumps(missing).encode(), before)

    def test_foreign_import_package_is_refused_before_dispatch(self):
        package = self.root / self.policy.LEGACY_DIRECTORIES[1] / "qualification_common"
        package.mkdir()
        (package / "__init__.py").write_text("FOREIGN = True\n")
        self.assert_publication_refuses_without_dispatch()

    def test_current_and_prior_caller_maps_both_require_policy_inputs(self):
        before, manifest = self.declared_manifest_fixture()
        for group, name in (("current", self.policy.C_INPUT),
                            ("prior", self.policy.C_INPUT),
                            ("current", self.policy.POLICY_FILES[1]),
                            ("prior", self.policy.POLICY_FILES[0]),
                            ("current", self.policy.CURRENT_QUALIFIER),
                            ("prior", self.policy.CURRENT_QUALIFIER),
                            ("current", "hia/tests/test_node_init_build_inputs_qualifier_v1.py"),
                            ("prior", "hia/tests/test_node_init_build_inputs_qualifier_v1.py"),
                            ("current", self.policy.C_BUILD_CHECKER),
                            ("prior", self.policy.C_BUILD_CHECKER),
                            ("current", "hia/tests/test_node_init_c_builds_v1.py"),
                            ("prior", "hia/tests/test_node_init_c_builds_v1.py"),
                            ("current", self.policy.C_BUILD_FIXTURE),
                            ("prior", self.policy.C_BUILD_FIXTURE)):
            with self.subTest(group=group, name=name):
                changed = copy.deepcopy(manifest)
                rows = changed["caller_sources"] if group == "current" else changed["prior_three_manifest"]["caller_sources"]
                del rows[name]
                with self.assertRaises(self.policy.PolicyError):
                    self.policy.validate_manifest(json.dumps(changed).encode(), before)

    def test_source_contract_omitting_controller_is_refused(self):
        before, _ = self.declared_manifest_fixture()
        files = {**before, self.policy.MANIFEST: self.policy.publication_snapshot(self.root, before)}
        del files[self.policy.POLICY_FILES[1]]
        with self.assertRaises(self.policy.PolicyError):
            self.policy.validate_source_contract(self.root, json.dumps({
                "schema": self.policy.LEGACY_CONTRACT_SCHEMA, "files": files}).encode(), before)

    def test_original_publisher_really_accepts_mandatory_additional_callers(self):
        # Execute only the real old pure caller-selection function, never prepare.
        for name in ("trillionnium/crates/trnm-pon-node/src",
                     "trillionnium/crates/trnm-sqlite-io-boundary/src"):
            (self.root / name).mkdir(parents=True, exist_ok=True)
        publisher = load(self.root / self.policy.LEGACY_PUBLISHER, "_real_old_publisher_")
        ordinary = publisher.caller_sources(self.root)
        amended = publisher.caller_sources(self.root, self.policy.MANDATORY_CALLERS)
        self.assertNotIn(self.policy.C_INPUT, ordinary)
        self.assertTrue(set(self.policy.MANDATORY_CALLERS) <= set(amended))
        self.assertEqual(set(amended), set(ordinary) | set(self.policy.MANDATORY_CALLERS))

    def test_publication_routes_original_cli_additional_in_fresh_process(self):
        foreign = types.ModuleType("qualify")
        foreign.__file__ = "/foreign/qualify.py"
        with mock.patch.dict(sys.modules, {"qualify": foreign, "qualification_common": foreign,
                                          "node_init_elf": foreign, "store_original": foreign}):
            with mock.patch.object(self.controller.subprocess, "run",
                                   side_effect=DispatchStopped("before child creation")) as dispatch:
                with self.assertRaises(DispatchStopped):
                    self.controller.prepare_publication(self.root, self.output("publication"),
                                                        Path("/unused/compiler"))
        args, options = dispatch.call_args
        argv = args[0]
        self.assertEqual(argv[:2], [self.policy.fixed_python()["path"],
                                   str(self.root / self.policy.LEGACY_PUBLISHER)])
        callers = [argv[i + 1] for i, value in enumerate(argv) if value == "--caller-source"]
        self.assertEqual(callers, list(self.policy.MANDATORY_CALLERS))
        self.assertNotIn("--install", argv)
        self.assertNotIn("timeout", options)
        self.assertNotIn("PYTHONPATH", options["env"])
        self.assertNotIn("PYTHONHOME", options["env"])
        self.assertEqual(options["env"]["PYTHONDONTWRITEBYTECODE"], "1")
        self.assertTrue(Path(options["env"]["PYTHONPYCACHEPREFIX"]).is_relative_to(self.output("publication")))

    def test_prepare_dispatch_is_original_controller_with_unaltered_scope(self):
        self.declared_manifest_fixture()
        with mock.patch.object(self.controller.subprocess, "run", side_effect=DispatchStopped()) as dispatch:
            with self.assertRaises(DispatchStopped):
                self.controller.prepare_qualification(self.root, self.output("prepare"), self.output("run"))
        argv = dispatch.call_args.args[0]
        self.assertEqual(argv[:3], [self.policy.fixed_python()["path"],
                                   str(self.root / self.policy.LEGACY_CONTROLLER), "prepare"])
        self.assertEqual(argv[argv.index("--run-output") + 1], str(self.output("run") / "legacy-run"))
        self.assertFalse(any("test-filter" in value or "timeout" in value for value in argv))

    def test_outer_plan_routes_new_run_without_rewriting_legacy_plan(self):
        run_output, _, prepared_id, plan = self.prepared_fixture()
        prior = json.dumps(plan, sort_keys=True)
        outer = self.controller.make_outer_plan(self.root, self.output("prepared"), run_output, prepared_id)
        self.assertEqual(outer["run_command"][1:3],
                         [str(self.root / self.policy.POLICY_FILES[1]), "run"])
        self.assertIn(prepared_id["sha256"], outer["run_command"])
        self.assertEqual(json.dumps(plan, sort_keys=True), prior)
        self.assertTrue(outer["legacy_plan_not_rewritten"])

    def test_run_routes_current_qualifier_with_unchanged_legacy_contract(self):
        run_output, prepared, prepared_id, plan = self.prepared_fixture()
        original_plan = copy.deepcopy(plan)
        with mock.patch.object(self.controller.subprocess, "run", side_effect=DispatchStopped()) as dispatch:
            with self.assertRaises(DispatchStopped):
                self.controller.run_qualification(self.root, run_output,
                                                  Path(prepared_id["path"]), prepared_id["sha256"])
        expected = list(plan["run_command"])
        expected[1] = str(self.root / self.policy.CURRENT_QUALIFIER)
        self.assertEqual(dispatch.call_args.args[0], expected)
        self.assertEqual(plan, original_plan)
        self.assertEqual(prepared["current_execution"]["result_schema"], self.policy.CURRENT_RESULT_SCHEMA)
        self.assertNotIn("timeout", dispatch.call_args.kwargs)
        report = json.loads((run_output / "policy-result.json").read_bytes())
        self.assertFalse(report["original_native_qualification_attempted"])
        self.assertTrue(report["current_native_qualification_attempted"])
        self.assertFalse(report["legacy_qualifier_executed"])
        self.assertIn("current_command", report)

    def test_rehashed_plan_pointing_to_another_executor_is_refused(self):
        run_output, prepared, prepared_id, plan = self.prepared_fixture()
        plan["run_command"][1] = "/foreign/qualify.py"
        plan_path = Path(prepared["legacy_plan"]["path"])
        plan_path.write_text(json.dumps(plan, sort_keys=True) + "\n")
        prepared["legacy_plan"] = {"path": str(plan_path), **self.policy.identity(plan_path.read_bytes())}
        prepared_path = Path(prepared_id["path"])
        prepared_path.write_text(json.dumps(prepared, sort_keys=True) + "\n")
        digest = self.policy.identity(prepared_path.read_bytes())["sha256"]
        terminal_path = Path(prepared["terminal_policy_result"])
        terminal = json.loads(terminal_path.read_bytes())
        terminal["prepared"] = {"path": str(prepared_path), **self.policy.identity(prepared_path.read_bytes())}
        terminal_path.write_text(json.dumps(terminal, sort_keys=True) + "\n")
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaisesRegex(self.policy.PolicyError, "old execution binding differs"):
                self.controller.run_qualification(self.root, run_output, prepared_path, digest)
        dispatch.assert_not_called()

    def test_policy_source_change_before_acceptance_is_rejected(self):
        def action(root, output, before, report):
            path = root / self.policy.POLICY_FILES[-1]
            path.write_bytes(path.read_bytes() + b"\nchanged\n")
            return "PREPARED_NOT_EXECUTED"
        out = self.output("interval")
        with self.assertRaises(self.policy.PolicyError):
            self.controller.operation(self.root, out, "source-only-test", action)
        result = json.loads((out / "policy-result.json").read_text())
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("after_error", result)

    def test_c_change_does_not_mask_primary_executor_failure(self):
        def action(root, output, before, report):
            path = root / self.policy.C_INPUT
            path.write_bytes(path.read_bytes() + b"\n")
            raise RuntimeError("original executor refused")
        out = self.output("dual-failure")
        with self.assertRaisesRegex(RuntimeError, "original executor refused"):
            self.controller.operation(self.root, out, "source-only-test", action)
        result = json.loads((out / "policy-result.json").read_text())
        self.assertEqual(result["error"]["message"], "original executor refused")
        self.assertIn("after_error", result)
        self.assertEqual(result["status"], "FAIL")

    def test_symlink_and_hardlink_inputs_are_refused(self):
        path = self.root / self.policy.C_INPUT
        raw = path.read_bytes()
        path.unlink()
        path.symlink_to(SOURCE / self.policy.C_INPUT)
        with self.assertRaises(self.policy.PolicyError):
            self.policy.required_build_inputs(self.root)
        path.unlink()
        path.write_bytes(raw)
        os.link(path, self.base / "other-link.c")
        with self.assertRaises(self.policy.PolicyError):
            self.policy.required_build_inputs(self.root)

    def test_prepared_digest_change_is_refused_before_dispatch(self):
        run_output, _, prepared_id, _ = self.prepared_fixture()
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaisesRegex(self.policy.PolicyError, "receipt digest differs"):
                self.controller.run_qualification(self.root, run_output,
                                                  Path(prepared_id["path"]), "0" * 64)
        dispatch.assert_not_called()

    def test_policy_module_from_another_root_is_not_admitted(self):
        other = self.base / "another-checkout"
        other.mkdir()
        with self.assertRaisesRegex(self.policy.PolicyError, "does not belong"):
            self.policy.capture_policy_sources(other)

    def test_external_plan_drift_is_rejected_before_acceptance(self):
        external = self.base / "external-plan.json"
        external.write_bytes(b"{}\n")
        def action(root, output, before, report):
            self.controller.read_input(external, report)
            external.write_bytes(b'{"changed":true}\n')
            return "PREPARED_NOT_EXECUTED"
        output = self.output("external-drift")
        with self.assertRaisesRegex(self.policy.PolicyError, "external input changed"):
            self.controller.operation(self.root, output, "source-only-test", action)
        self.assertEqual(json.loads((output / "policy-result.json").read_text())["status"], "FAIL")

    def historical_transcript(self):
        name = "hia/qualification/node-init-cleanup-and-worker-compatibility-20261222/node-qualification.json"
        raw = (SOURCE / name).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "3f946b6bf0e652ce47d8221557fd078a47925a22bf37cbdc804d58d7d70e04c6")
        return json.loads(raw)

    def test_43_labels_match_real_historical_transcript(self):
        record = self.historical_transcript()
        self.assertEqual(tuple(row["label"] for row in record["commands"]),
                         self.policy.command_labels())
        self.assertEqual(len(self.policy.command_labels()), 43)
        # This checks only the reader of an old transcript. The old publication
        # is separately refused by the new C/self-source admission test.
        self.policy.validate_original_result(record, {}, record["source_before"])
        self.assertNotIn(self.policy.C_INPUT, record["source_before"])

    def test_historical_test_success_cannot_hide_clippy_failure(self):
        record = self.historical_transcript()
        next(row for row in record["commands"]
             if row["label"] == "selected-strict-clippy")["returncode"] = 101
        with self.assertRaisesRegex(self.policy.PolicyError, "original command failed"):
            self.policy.validate_original_result(record, {}, record["source_before"])

    def test_historical_command_omission_is_refused(self):
        record = self.historical_transcript()
        record["commands"].pop(17)
        with self.assertRaisesRegex(self.policy.PolicyError, "43-command roster differs"):
            self.policy.validate_original_result(record, {}, record["source_before"])

    def test_historical_scope_or_archive_claim_drift_is_refused(self):
        original = self.historical_transcript()
        for key, value in (("whole_node_qualified", True),
                           ("production_activation", True),
                           ("research_targets_executed", 1),
                           ("full_archive_members_verified", 4),
                           ("original_ignored_child_in_unit_roster", 0),
                           ("predecessor_three_members_unchanged", False)):
            with self.subTest(field=key):
                record = copy.deepcopy(original)
                record[key] = value
                with self.assertRaises(self.policy.PolicyError):
                    self.policy.validate_original_result(record, {}, record["source_before"])


    def test_failed_prepare_after_check_cannot_authorize_leftover_plan(self):
        run_output, prepared, _, _ = self.prepared_fixture()
        failed_output = self.output("failed-prepare")
        original_readme = (self.root / self.policy.POLICY_FILES[-1]).read_bytes()
        def preparation_action(root, output, before, report):
            value = copy.deepcopy(prepared)
            value["terminal_policy_result"] = str(output / "policy-result.json")
            receipt = self.controller.save(output / "policy-prepared.json", value)
            report.update(prepared=receipt, next_command_must_use_outer_plan=True,
                          publication_before=value["publication"],
                          legacy_command={"returncode": 0})
            # Pure fixture action only. Force the real outer after-check to fail.
            (root / self.policy.POLICY_FILES[-1]).write_bytes(original_readme + b"\nchanged\n")
            return "PREPARED_NOT_EXECUTED"
        with self.assertRaises(self.policy.PolicyError):
            self.controller.operation(self.root, failed_output, "prepare-qualification",
                                      preparation_action)
        terminal = json.loads((failed_output / "policy-result.json").read_bytes())
        self.assertEqual(terminal["status"], "FAIL")
        self.assertIn("after_error", terminal)
        # Restoring source bytes does not turn the failed preparation into PASS.
        (self.root / self.policy.POLICY_FILES[-1]).write_bytes(original_readme)
        prepared_path = failed_output / "policy-prepared.json"
        digest = self.policy.identity(prepared_path.read_bytes())["sha256"]
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaisesRegex(self.policy.PolicyError, "accepted terminal receipt"):
                self.controller.run_qualification(self.root, run_output, prepared_path, digest)
        dispatch.assert_not_called()

    def test_missing_prepare_terminal_receipt_is_refused(self):
        run_output, prepared, prepared_id, _ = self.prepared_fixture()
        Path(prepared["terminal_policy_result"]).unlink()
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaises(FileNotFoundError):
                self.controller.run_qualification(self.root, run_output,
                                                  Path(prepared_id["path"]), prepared_id["sha256"])
        dispatch.assert_not_called()

    def test_terminal_receipt_for_another_prepared_digest_is_refused(self):
        run_output, prepared, prepared_id, _ = self.prepared_fixture()
        path = Path(prepared["terminal_policy_result"])
        terminal = json.loads(path.read_bytes())
        terminal["prepared"]["sha256"] = "0" * 64
        path.write_text(json.dumps(terminal, sort_keys=True) + "\n")
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaisesRegex(self.policy.PolicyError, "accepted terminal receipt"):
                self.controller.run_qualification(self.root, run_output,
                                                  Path(prepared_id["path"]), prepared_id["sha256"])
        dispatch.assert_not_called()

    def test_terminal_source_interval_mismatch_is_refused(self):
        run_output, prepared, prepared_id, _ = self.prepared_fixture()
        path = Path(prepared["terminal_policy_result"])
        terminal = json.loads(path.read_bytes())
        terminal["policy_after"].pop(self.policy.C_INPUT)
        path.write_text(json.dumps(terminal, sort_keys=True) + "\n")
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaisesRegex(self.policy.PolicyError, "terminal interval/child result differs"):
                self.controller.run_qualification(self.root, run_output,
                                                  Path(prepared_id["path"]), prepared_id["sha256"])
        dispatch.assert_not_called()


    def test_missing_current_qualifier_is_refused_before_dispatch(self):
        (self.root / self.policy.CURRENT_QUALIFIER).unlink()
        self.assert_publication_refuses_without_dispatch()

    def test_missing_current_qualifier_test_is_refused_before_dispatch(self):
        (self.root / "hia/tests/test_node_init_build_inputs_qualifier_v1.py").unlink()
        self.assert_publication_refuses_without_dispatch()

    def test_source_contract_requires_both_new_current_files(self):
        before, _ = self.declared_manifest_fixture()
        files = {**before, self.policy.MANIFEST: self.policy.publication_snapshot(self.root, before)}
        for name in (self.policy.CURRENT_QUALIFIER,
                     "hia/tests/test_node_init_build_inputs_qualifier_v1.py",
                     self.policy.C_BUILD_CHECKER, "hia/tests/test_node_init_c_builds_v1.py",
                     self.policy.C_BUILD_FIXTURE):
            with self.subTest(source=name):
                changed = dict(files)
                del changed[name]
                with self.assertRaises(self.policy.PolicyError):
                    self.policy.validate_source_contract(self.root, json.dumps({
                        "schema": self.policy.LEGACY_CONTRACT_SCHEMA, "files": changed}).encode(), before)

    def test_current_qualifier_changed_since_prepare_is_refused(self):
        run_output, _, prepared_id, _ = self.prepared_fixture()
        path = self.root / self.policy.CURRENT_QUALIFIER
        path.write_bytes(path.read_bytes() + b"\n")
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaisesRegex(self.policy.PolicyError, "prepared source/tool differs"):
                self.controller.run_qualification(self.root, run_output,
                                                  Path(prepared_id["path"]), prepared_id["sha256"])
        dispatch.assert_not_called()

    def test_rehashed_current_route_cannot_fall_back_to_legacy_qualifier(self):
        run_output, prepared, prepared_id, _ = self.prepared_fixture()
        prepared["current_execution"]["argv"][1] = str(self.root / self.policy.LEGACY_QUALIFIER)
        path = Path(prepared_id["path"])
        path.write_text(json.dumps(prepared, sort_keys=True) + "\n")
        current_identity = {"path": str(path), **self.policy.identity(path.read_bytes())}
        terminal_path = Path(prepared["terminal_policy_result"])
        terminal = json.loads(terminal_path.read_bytes())
        terminal["prepared"] = current_identity
        terminal_path.write_text(json.dumps(terminal, sort_keys=True) + "\n")
        with mock.patch.object(self.controller.subprocess, "run") as dispatch:
            with self.assertRaisesRegex(self.policy.PolicyError, "current execution binding differs"):
                self.controller.run_qualification(self.root, run_output, path, current_identity["sha256"])
        dispatch.assert_not_called()

    def synthetic_current_transcript(self):
        # Metadata fixture for the current reader only. This is deliberately
        # not emitted as evidence of a current/native qualification.
        before, _ = self.declared_manifest_fixture()
        record = self.historical_transcript()
        files = {**record["source_before"], **before,
                 self.policy.MANIFEST: self.policy.publication_snapshot(self.root, before)}
        record.update(schema=self.policy.CURRENT_RESULT_SCHEMA,
                      source_before=files, source_after=copy.deepcopy(files),
                      executor_provenance={
                          "current_entry": self.policy.CURRENT_QUALIFIER,
                          "current_source": before[self.policy.CURRENT_QUALIFIER],
                          "retained_entry": self.policy.LEGACY_QUALIFIER,
                          "retained_source": before[self.policy.LEGACY_QUALIFIER],
                          "historical_acceptance_reused": False})
        return record, before, files

    def test_legacy_and_current_result_schemas_are_mutually_exclusive(self):
        current, before, files = self.synthetic_current_transcript()
        self.policy.validate_current_result(current, before, files)
        with self.assertRaisesRegex(self.policy.PolicyError, "original qualifier schema differs"):
            self.policy.validate_original_result(current, before, files)
        legacy = self.historical_transcript()
        with self.assertRaisesRegex(self.policy.PolicyError, "current qualifier schema differs"):
            self.policy.validate_current_result(legacy, before, files)

    def test_current_result_requires_exact_nonreused_executor_provenance(self):
        original, before, files = self.synthetic_current_transcript()
        edits = (
            ("current_entry", self.policy.LEGACY_QUALIFIER),
            ("current_source", before[self.policy.LEGACY_QUALIFIER]),
            ("retained_source", {"bytes": 26036, "sha256": "0" * 64}),
            ("historical_acceptance_reused", True),
            ("historical_acceptance_reused", 0),
            ("extra", "unreviewed"),
        )
        for key, value in edits:
            with self.subTest(field=key, value=value):
                changed = copy.deepcopy(original)
                changed["executor_provenance"][key] = value
                with self.assertRaisesRegex(self.policy.PolicyError, "current qualifier provenance differs"):
                    self.policy.validate_current_result(changed, before, files)


if __name__ == "__main__":
    unittest.main()
