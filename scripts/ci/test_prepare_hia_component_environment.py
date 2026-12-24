#!/usr/bin/env python3
"""Synthetic guard controls; native compiler recovery is a separate execution."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import prepare_hia_component_environment as setup

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/pon-throughput-evidence.yml"
FIXTURE = b"controlled E3 bytes; not a native compiler"
SUPPORTED_HOST = {"system": "Linux", "machine": "x86_64",
                  "pointer_bits": 64, "byteorder": "little"}


def receipt(directory):
    return {"schema": "trnm.exact-compiler-recovery.v1", "status": "EXACT_COMPILER_RECOVERED",
            "toolchain_commit": setup.HEPTA, "required_compiler_sha256": setup.COMPILER,
            "compiler_sha256": setup.COMPILER, "compiler_bytes": len(FIXTURE),
            "source_unchanged": True, "flat_fixed_point": True, "executable_fixed_point": True,
            "changed_inputs": [], "full_cold_qualification": False, "source_mutations": False,
            "negative_fixtures": False, "production_activation": False,
            "executable": str(directory / "E3.elf")}


class CompilerEnvironmentGuards(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hia-component-guards-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.compiler = self.root / "compiler"
        self.compiler.mkdir()
        self.executable = self.compiler / "E3.elf"
        self.executable.write_bytes(FIXTURE)
        self.executable.chmod(0o500)
        self.actual_compiler_host = setup.compiler_host
        # These parser/process controls do not execute the pinned compiler.
        # Fix their host input so they also exercise success on ARM test hosts.
        host = patch.object(setup, "compiler_host", return_value=SUPPORTED_HOST)
        host.start()
        self.addCleanup(host.stop)
        # Test-only identities allow positive parser controls without pretending
        # the synthetic bytes are the real independently pinned native compiler.
        for name, value in (("COMPILER", hashlib.sha256(FIXTURE).hexdigest()),
                            ("COMPILER_BYTES", len(FIXTURE))):
            change = patch.object(setup, name, value)
            change.start()
            self.addCleanup(change.stop)

    def test_real_pin_is_shared_with_the_original_exact_input_owner(self):
        from hia_exact_ci_inputs_v32 import COMPILER, HEPTA
        self.assertEqual(COMPILER, "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
        self.assertEqual(HEPTA, "f33d8da316de8fdf27b504371f1a5310997ff548")
        self.assertEqual(json.loads((ROOT / "hia/toolchain.lock.json").read_text())["revision"], HEPTA)

    def test_exact_synthetic_e3_and_report_pass_the_guard(self):
        result = setup.verify_recovery(self.compiler, receipt(self.compiler))
        self.assertEqual(result, {"path": str(self.executable), "bytes": len(FIXTURE),
                                  "sha256": hashlib.sha256(FIXTURE).hexdigest()})

    def test_failed_foreign_or_unqualified_recovery_is_refused(self):
        changes = {"schema": "foreign", "status": "FAIL", "toolchain_commit": "0" * 40,
                   "required_compiler_sha256": "0" * 64, "compiler_sha256": "0" * 64,
                   "compiler_bytes": True, "source_unchanged": False,
                   "flat_fixed_point": False, "executable_fixed_point": False,
                   "changed_inputs": ["changed.py"], "full_cold_qualification": True,
                   "source_mutations": True, "negative_fixtures": True,
                   "production_activation": True, "executable": str(self.root / "foreign.elf")}
        for name, value in changes.items():
            with self.subTest(field=name):
                report = receipt(self.compiler)
                report[name] = value
                with self.assertRaises(ValueError):
                    setup.verify_recovery(self.compiler, report)

    def test_actual_bytes_cannot_be_replaced_by_a_successful_receipt(self):
        self.executable.chmod(0o700)
        self.executable.write_bytes(b"x" * len(FIXTURE))
        self.executable.chmod(0o500)
        with self.assertRaisesRegex(ValueError, "actual E3 bytes"):
            setup.verify_recovery(self.compiler, receipt(self.compiler))

    def test_symlink_hardlink_and_writable_executable_are_refused(self):
        other = self.root / "original.elf"
        self.executable.rename(other)
        self.executable.symlink_to(other)
        with self.assertRaisesRegex(ValueError, "regular executable"):
            setup.verify_recovery(self.compiler, receipt(self.compiler))
        self.executable.unlink()
        os.link(other, self.executable)
        with self.assertRaisesRegex(ValueError, "regular executable"):
            setup.verify_recovery(self.compiler, receipt(self.compiler))
        other.unlink()
        self.executable.chmod(0o700)
        with self.assertRaisesRegex(ValueError, "regular executable"):
            setup.verify_recovery(self.compiler, receipt(self.compiler))

    def test_duplicate_receipt_fields_are_refused(self):
        path = self.root / "receipt.json"
        path.write_text('{"status":"FAIL","status":"EXACT_COMPILER_RECOVERED"}')
        with self.assertRaisesRegex(ValueError, "duplicate receipt"):
            setup.read_json(path)

    def test_environment_has_one_backend_and_rejects_newline_injection(self):
        compiler = setup.verify_recovery(self.compiler, receipt(self.compiler))
        values = setup.selected_environment(self.root, compiler, Path("/usr/bin/python3"))
        self.assertEqual(values["TRNM_HIA_PREPARE_BACKEND"], "selfhost")
        self.assertEqual(len(values), 5)
        compiler["path"] += "\nTRNM_HIA_PREPARE_BACKEND=direct"
        with self.assertRaisesRegex(ValueError, "environment value"):
            setup.selected_environment(self.root, compiler, Path("/usr/bin/python3"))

    def prepared_paths(self):
        chain = self.root / "chain"
        (chain / "hia").mkdir(parents=True)
        (chain / "hia/toolchain.lock.json").write_bytes((ROOT / "hia/toolchain.lock.json").read_bytes())
        runtime = self.root / "runtime"
        runtime.mkdir()
        toolchain = runtime / "upstream"
        toolchain.mkdir()
        github_env = runtime / "github-env"
        github_env.write_text("EXISTING=value\n")
        return chain, runtime, toolchain, github_env

    def test_failed_recovery_retains_logs_and_never_exports_environment(self):
        chain, runtime, toolchain, github_env = self.prepared_paths()

        def fail(command, **kwargs):
            self.assertEqual(command[1:3], ["-B", str(setup.RECOVERY)])
            kwargs["stdout"].write(b"original partial compiler output\n")
            kwargs["stderr"].write(b"original refusal\n")
            return subprocess.CompletedProcess(command, 17)

        output = runtime / "out"
        with patch.object(setup, "ROOT", chain), patch.object(setup.subprocess, "run", side_effect=fail):
            with self.assertRaisesRegex(ValueError, "original compiler recovery failed"):
                setup.prepare(toolchain, output, runtime, github_env)
        self.assertEqual(github_env.read_text(), "EXISTING=value\n")
        self.assertEqual((output / "recovery.stderr").read_bytes(), b"original refusal\n")
        report = json.loads((output / "result.json").read_text())
        self.assertEqual(report["recovery_exit"], 17)
        self.assertEqual(report["failure_code"], "COMPILER_RECOVERY_FAILED")
        self.assertEqual(report["recovery_diagnostic"], {"receipt": "missing"})
        self.assertTrue(report["recovery_started"])
        self.assertFalse((output / "environment.json").exists())

    def test_unsupported_host_is_a_retained_failure_without_recovery_or_exports(self):
        chain, runtime, toolchain, github_env = self.prepared_paths()
        changes = (("machine", "aarch64"), ("machine", "AMD64"),
                   ("system", "Darwin"), ("pointer_bits", 32), ("byteorder", "big"))
        for index, (key, value) in enumerate(changes):
            with self.subTest(field=key, value=value):
                host = {**SUPPORTED_HOST, key: value}
                output = runtime / f"unsupported-{index}"
                with patch.object(setup, "ROOT", chain), \
                        patch.object(setup, "compiler_host", return_value=host), \
                        patch.object(setup.subprocess, "run") as run:
                    with self.assertRaisesRegex(ValueError, "requires a Linux x86-64 LP64"):
                        setup.prepare(toolchain, output, runtime, github_env)
                    run.assert_not_called()
                report = json.loads((output / "result.json").read_text())
                self.assertEqual(report["status"], "FAIL")
                self.assertEqual(report["failure_code"], "UNSUPPORTED_COMPILER_HOST")
                self.assertEqual(report["compiler_host"], host)
                self.assertFalse(report["recovery_started"])
                self.assertFalse(report["whole_chain_native"])
                self.assertFalse((output / "environment.json").exists())
                self.assertFalse((output / "compiler").exists())
                self.assertFalse((output / "command.json").exists())
                self.assertEqual(github_env.read_text(), "EXISTING=value\n")

    def test_runner_labels_cannot_grant_compiler_host_support(self):
        with patch.object(setup.platform, "system", return_value="Linux"), \
                patch.object(setup.platform, "machine", return_value="aarch64"), \
                patch.dict(os.environ, {"RUNNER_ARCH": "X64", "RUNNER_OS": "Linux"}):
            host = self.actual_compiler_host()
        self.assertEqual(host["machine"], "aarch64")
        with self.assertRaisesRegex(ValueError, "requires a Linux x86-64 LP64"):
            setup.require_compiler_host(host)

    def test_original_failed_recovery_cause_is_visible_without_granting_readiness(self):
        chain, runtime, toolchain, github_env = self.prepared_paths()
        cause = "HIAProgramNativeRejected('E_HIA_PROGRAM_TARGET: original target refusal')"

        def fail(command, **kwargs):
            directory = Path(command[-1])
            directory.mkdir()
            report = receipt(directory)
            report.update(status="FAIL", failure=cause)
            (directory / "result.json").write_text(json.dumps(report))
            kwargs["stderr"].write(cause.encode())
            return subprocess.CompletedProcess(command, 23)

        output = runtime / "failed-cause"
        with patch.object(setup, "ROOT", chain), \
                patch.object(setup.subprocess, "run", side_effect=fail):
            with self.assertRaisesRegex(ValueError, "E_HIA_PROGRAM_TARGET.*exit 23"):
                setup.prepare(toolchain, output, runtime, github_env)
        report = json.loads((output / "result.json").read_text())
        self.assertEqual(report["recovery_diagnostic"]["failure"], cause)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["recovery_exit"], 23)
        self.assertIn(cause, report["failure"])
        self.assertIn(str(output / "recovery.stderr"), report["failure"])
        self.assertEqual(github_env.read_text(), "EXISTING=value\n")
        self.assertFalse((output / "environment.json").exists())

    def test_foreign_or_successful_diagnostic_cannot_replace_a_nonzero_recovery(self):
        for changes in ({"schema": "foreign"}, {"toolchain_commit": "0" * 40},
                        {"required_compiler_sha256": "0" * 64},
                        {"status": "EXACT_COMPILER_RECOVERED"}, {"failure": ""}):
            with self.subTest(changes=changes):
                report = receipt(self.compiler)
                report.update(status="FAIL", failure="original refusal")
                report.update(changes)
                (self.compiler / "result.json").write_text(json.dumps(report))
                diagnostic = setup.recovery_failure(self.compiler)
                self.assertIn("receipt_error", diagnostic)
                self.assertNotIn("failure", diagnostic)

    def test_prepare_exports_only_after_the_actual_output_passes(self):
        chain, runtime, toolchain, github_env = self.prepared_paths()

        def recover(command, **kwargs):
            directory = Path(command[-1])
            directory.mkdir()
            executable = directory / "E3.elf"
            executable.write_bytes(FIXTURE)
            executable.chmod(0o500)
            (directory / "result.json").write_text(json.dumps(receipt(directory)))
            return subprocess.CompletedProcess(command, 0)

        with patch.object(setup, "ROOT", chain), patch.object(setup.subprocess, "run", side_effect=recover):
            result = setup.prepare(toolchain, runtime / "out", runtime, github_env)
        self.assertEqual(result["status"], "READY_FOR_NATIVE_COMPONENT_BUILD")
        self.assertFalse(result["production_activation"])
        self.assertIn("TRNM_HIA_PREPARE_BACKEND=selfhost\n", github_env.read_text())
        self.assertIn("EXISTING=value\n", github_env.read_text())

    def test_existing_output_and_source_tree_inputs_are_refused_before_recovery(self):
        chain, runtime, toolchain, github_env = self.prepared_paths()
        output = runtime / "out"
        output.mkdir()
        with patch.object(setup, "ROOT", chain), patch.object(setup.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "fresh RUNNER_TEMP"):
                setup.prepare(toolchain, output, runtime, github_env)
            with self.assertRaisesRegex(ValueError, "RUNNER_TEMP checkout"):
                setup.prepare(chain, runtime / "new", self.root, github_env)
            run.assert_not_called()

    def test_node_init_io_profile_is_scoped_to_the_all_feature_lint(self):
        for name in ("pon-throughput-evidence.yml", "pon-recent-batch-acceptance.yml"):
            with self.subTest(workflow=name):
                lines = (WORKFLOW.parent / name).read_text().splitlines()
                setting = "TRNM_NODE_INIT_IO_PROFILE"
                selected = [line.strip() for line in lines if setting in line]
                self.assertEqual(len(selected), 1)
                self.assertTrue(selected[0].startswith(setting + "=selfhost cargo +1.95.0 clippy --locked "))
                self.assertIn("-p trnm-pon-node --all-targets --all-features -- -D warnings", selected[0])
                self.assertNotIn("||", selected[0])

    def test_workflow_preserves_full_feature_clippy_and_separate_default_measurement(self):
        text = WORKFLOW.read_text()
        prepare = text.index("      - name: Recover the pinned HIA compiler")
        clippy = text.index("cargo +1.95.0 clippy --locked --release")
        default = text.index("      - name: Build both default-feature libtest executables")
        self.assertLess(prepare, clippy)
        self.assertLess(clippy, default)
        self.assertIn("--all-targets --all-features -- -D warnings", text[clippy:default])
        self.assertIn("--lib --no-run --message-format=json", text[default:])
        self.assertNotIn("--all-features", text[default:])
        self.assertIn("origin " + setup.HEPTA, text[prepare:clippy])
        self.assertIn('hia_source="$RUNNER_TEMP/', text[prepare:clippy])
        self.assertIn("python3 -B scripts/ci/prepare_hia_component_environment.py", text[prepare:clippy])
        self.assertNotIn("continue-on-error: true", text)
        for artifact in ("v32-build.stdout", "v32-build.stderr", "v32-native-build.json",
                         "v33-build.stdout", "v33-build.stderr", "v33-native-build.json",
                         "v37-build.stdout", "v37-build.stderr", "v37-native-build.json"):
            self.assertIn(artifact, text[default:])
        for name, prefix in (
            ("pon-original-workspace-large-state-cpu.yml", "original-workspace"),
            ("pon-legacy-reorg-cost-20261104.yml", "legacy-reorg"),
        ):
            with self.subTest(workflow=name):
                retained = (WORKFLOW.parent / name).read_text()
                provider = retained.index("bash scripts/ci/prepare_pq_provider.sh")
                compiler = retained.index("name: Recover the pinned HIA compiler")
                build = retained.index("cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features --no-run")
                self.assertLess(provider, compiler)
                self.assertLess(compiler, build)
                selected = retained[compiler:build]
                self.assertIn('hia_source="$RUNNER_TEMP/' + prefix + '-hia-toolchain-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"', selected)
                self.assertIn("origin " + setup.HEPTA, selected)
                self.assertIn("python3 -B scripts/ci/prepare_hia_component_environment.py", selected)
                self.assertIn('--output "$TRNM_CI_RECEIPT_DIR/hia-compiler"', selected)
                self.assertNotIn("continue-on-error", selected)
                if prefix == "original-workspace":
                    # Unsupported ARM qualification must remain visible; do not
                    # remove the runner or turn its native refusal into a skip.
                    self.assertIn("- ubuntu-24.04-arm", retained)
                else:
                    self.assertIn("steps.hia_compiler.outcome == 'success'", selected)


if __name__ == "__main__":
    unittest.main()
