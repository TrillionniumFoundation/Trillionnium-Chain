"""Mandatory CI lineage and closed receipt regressions for actual Node ingress.

Small synthetic bundle fixtures only exercise admission rejection. They are
never executed and are never reported as native runtime qualification.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

# The existing mandatory source job discovers this module only. Keep the
# current successor's exact admission controls in the same executable roster.
from test_node_authenticated_ingress_ready_ci import ReadyIngressSuccessorTests
from test_node_authenticated_ingress_ready_v2 import ReadyIngressSerde157SuccessorTests

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/hia-native-migration.yml"
PREPARE = ROOT / "scripts/ci/prepare_node_authenticated_ingress.sh"
STAGES = ("original", "default", "native", "compare")
PREFIX = "native-node-authenticated-ingress-"
HEADER = re.compile(r"(?m)^  ([a-z0-9][a-z0-9_-]*):[ \t]*(?:#[^\n]*)?$")
CHECKOUT = "actions/checkout@11d5960a326750d5838078e36cf38b85af677262"
UPLOAD = "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02"
DOWNLOAD = "actions/download-artifact@634f93cb2916e3fdff6788551b99b062d0335ce0"
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
SOURCE = "source scripts/ci/bind_native_component_source.sh"
SETUP = "source scripts/ci/prepare_node_authenticated_ingress.sh"
BOOTSTRAP = "source scripts/ci/bootstrap_native_hia_compiler.sh"
HISTORICAL_COMMAND = "python3 -B -m hia.platform.node_authenticated_ingress.qualify"
PREVIOUS_COMMAND = "python3 -B -m hia.platform.node_authenticated_ingress.ready_ci"
COMMAND = "python3 -B -m hia.platform.node_authenticated_ingress.ready_v2"
PREVIOUS_WORKFLOW = 'b11af5de1032a6aa6f5b3e8ff42b56c5e4ef4c41'
PREVIOUS_WORKFLOW_SHA = 'b17dba60d0c40f648d525467c5a9cb69b45ceec386313e7b8dba01e537d2755c'
HISTORICAL_WORKFLOW = "3c6d6da586a1bad0d72612fc9495b2b8ea934548"
HISTORICAL_WORKFLOW_SHA = "334b197c3e698bcd16a44904bbfafbc54e12c6a1776f37adde80f04df2ac5f43"
SOURCE_TEST = "python3 -B -m unittest discover -s scripts/ci -p 'test_node_authenticated_ingress_ci.py' -v"


def expression(value):
    return "$" + "{{ " + value + " }}"


def artifact(profile):
    return ("hia-node-ingress-bundle-" + profile + "-" + expression("env.TRNM_EXPECTED_SOURCE_SHA")
            + "-" + expression("github.run_id") + "-" + expression("github.run_attempt"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def jobs(text):
    headers = list(HEADER.finditer(text, text.index("\njobs:\n")))
    names = [match[1] for match in headers]
    require(len(names) == len(set(names)), "duplicate workflow job")
    return {match[1]: text[match.start():headers[i + 1].start() if i + 1 < len(headers) else len(text)]
            for i, match in enumerate(headers)}


def validate_workflow(text, *, command=COMMAND):
    require(command in (COMMAND, PREVIOUS_COMMAND, HISTORICAL_COMMAND), "unknown exact Node route")
    other_commands = {COMMAND, PREVIOUS_COMMAND, HISTORICAL_COMMAND} - {command}
    roster = jobs(text)
    expected = {PREFIX + stage for stage in STAGES}
    require({name for name in roster if name.startswith(PREFIX)} == expected, "mandatory Node stage roster")
    require(roster["source-and-archive"].count(SOURCE_TEST) == 1, "mandatory Node source and receipt controls")
    for stage in STAGES:
        body = roster[PREFIX + stage]
        # GitHub evaluates job env before it assigns a runner. Only the
        # documented job-env contexts can appear here; runner/steps/job/env
        # are available at different scopes and reject the whole workflow.
        header = body.split("    steps:\n", 1)[0]
        env_match = re.search(r"(?m)^    env:\n((?:      [^\n]*\n)+)", header)
        require(env_match is not None, "mandatory Node job environment")
        allowed = {"github", "needs", "strategy", "matrix", "vars", "secrets", "inputs"}
        for value in re.findall(r"\$\{\{(.*?)\}\}", env_match[1]):
            contexts = set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*(?:\.|\[)", value))
            require(contexts <= allowed, "unavailable job-level environment context")
        require(body.count("    timeout-minutes: 20\n") == 1, "unchanged twenty-minute stage")
        require(body.count("if:") == (3 if stage == "compare" else 2), "no optional qualification steps")
        require(body.count("    runs-on: ubuntu-24.04\n") == 1, "same hosted platform")
        require(body.count("      CARGO_BUILD_JOBS: \"1\"\n") == 1
                and body.count("      CARGO_INCREMENTAL: \"0\"\n") == 1, "actual compiler resources")
        for forbidden in ("continue-on-error:", "|| true", "--skip", "CARGO_PROFILE_", "RUSTFLAGS:",
                          "RUSTC_WRAPPER:", "RUSTC_WORKSPACE_WRAPPER:", "CARGO_ENCODED_RUSTFLAGS:"):
            require(forbidden not in body, "weakened mandatory Node stage")
        require(body.count(CHECKOUT) == 2 and body.count("          fetch-depth: 0\n") == 1,
                "exact source and complete frozen history")
        require("          ref: " + expression("env.TRNM_EXPECTED_SOURCE_SHA") + "\n" in body
                and "          ref: " + TOOLCHAIN + "\n" in body, "exact candidate/compiler revisions")
        for item in (SOURCE, SETUP, BOOTSTRAP):
            require(body.count("        run: " + item + "\n") == 1, "mandatory preparation step")
        entry = command + " --stage " + stage
        require(body.count(entry + " \\\n") == 1 and body.count(command) == 1 and all(other not in body for other in other_commands),
                "exact actual qualifier entry")
        require(body.index(SOURCE) < body.index(SETUP) < body.index(BOOTSTRAP) < body.index(entry),
                "source admission before preparation and execution")
        require("            --output \"$RUNNER_TEMP/hia-node-ingress-" + stage + "\" \\\n" in body,
                "fresh separate stage output")
        require("      - name: Verify exact Node candidate sources after success or failure\n"
                "        if: always()\n" in body, "mandatory final source check")
        recheck = body.index("      - name: Verify exact Node candidate sources")
        require(body.index(entry) < recheck, "final source check ordering")
        require("      - name: Retain complete Node observations and original failures\n"
                "        if: always()\n        uses: " + UPLOAD + "\n" in body,
                "unconditional original failure artifact")
        raw = body[body.index("      - name: Retain complete Node observations"):]
        for path in ("hia-observations/", "hia-node-ingress-observations/",
                     "hia-bootstrap/bootstrap.json", "hia-node-ingress-" + stage + "/"):
            require("            " + expression("runner.temp") + "/" + path + "\n" in raw,
                    "complete success and failure observations")
        require("          include-hidden-files: true\n" in raw
                and "          if-no-files-found: error\n" in raw
                and "          retention-days: 30\n" in raw, "failure artifact admission")
        require("            !" + expression("runner.temp") + "/hia-node-ingress-" + stage + "/stages" not in raw,
                "actual command receipts retained")
        if stage != "compare":
            require("    if:" not in body.split("    steps:\n", 1)[0], "unconditional producer job")
            require(DOWNLOAD not in body, "producer cannot consume a prebuilt Node")
            require("            --cargo-target \"$RUNNER_TEMP/hia-node-ingress-cargo-" + stage + "\" \\\n" in body,
                    "independent actual Cargo target")
            require(body.count("          name: " + artifact(stage) + "\n") == 1,
                    "exact producer artifact lineage")
            require("          path: " + expression("runner.temp") + "/hia-node-ingress-" + stage + "/bundle/\n"
                    "          if-no-files-found: error\n          compression-level: 0\n" in body,
                    "complete producer bundle upload")
        else:
            needs = "    needs: [" + ", ".join(PREFIX + role for role in STAGES[:3]) + "]\n"
            require(needs in body and "    if: " + expression("always()") + "\n" in body,
                    "consumer requires every producer including default")
            require("--cargo-target" not in body, "consumer does not replace producer compilation")
            require(body.count(DOWNLOAD) == 3, "exact three downloads")
            for role in STAGES[:3]:
                require(body.count("          name: " + artifact(role) + "\n") == 1
                        and "          path: " + expression("runner.temp") + "/hia-node-ingress-bundle-" + role + "\n" in body,
                        "exact consumer artifact lineage")
                require("            --" + role + "-bundle \"$RUNNER_TEMP/hia-node-ingress-bundle-" + role + "\" \\\n" in body,
                        "complete producer passed to actual consumer")
                require('          test "$' + role.upper() + '_RESULT" = success\n' in body,
                        "failed or skipped producer refused")
            for forbidden in ("github-token:", "run-id:", "repository:", "merge-multiple:"):
                # The one compiler checkout repository is required above.
                if forbidden == "repository:":
                    require(body.count(forbidden) == 1, "cross-repository artifact override")
                else:
                    require(forbidden not in body, "cross-run artifact override")
        provider = "        run: bash scripts/ci/prepare_pq_provider.sh\n"
        require(body.count(provider) == int(stage == "native"), "retained all-features provider preparation")
        if stage == "native":
            require(body.index(provider) < body.index(entry), "provider before complete all-features compilation")
    # Check semantic guards even for a mutated fixture that also exceeds the
    # tight hosted byte budget. A structurally valid oversize workflow still
    # fails the same unchanged hard limit.
    require(len(text.encode()) <= 490_000, "hosted workflow byte limit")
    return roster


class NodeIngressWorkflowGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text()

    def test_actual_mandatory_four_stage_contract(self):
        self.assertEqual(set(validate_workflow(self.text)) & {PREFIX + s for s in STAGES},
                         {PREFIX + s for s in STAGES})

    def test_immutable_historical_four_stage_workflow_remains_admitted(self):
        # Historical workflow and receipt schemas remain readable. This is a
        # source/contract assertion, not a claim that its different graph is
        # currently qualified or that an old producer may satisfy current CI.
        raw = subprocess.check_output(["git", "-C", str(ROOT), "show",
            HISTORICAL_WORKFLOW + ":.github/workflows/hia-native-migration.yml"], timeout=15)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), HISTORICAL_WORKFLOW_SHA)
        self.assertEqual(set(validate_workflow(raw.decode(), command=HISTORICAL_COMMAND))
                         & {PREFIX + stage for stage in STAGES}, {PREFIX + stage for stage in STAGES})
        with self.assertRaisesRegex(ValueError, "exact actual qualifier entry"):
            validate_workflow(raw.decode())

    def test_immutable_previous_V8_ready_workflow_remains_historical(self):
        raw = subprocess.check_output(["git", "-C", str(ROOT), "show",
            PREVIOUS_WORKFLOW + ":.github/workflows/hia-native-migration.yml"], timeout=15)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PREVIOUS_WORKFLOW_SHA)
        self.assertEqual(set(validate_workflow(raw.decode(), command=PREVIOUS_COMMAND))
                         & {PREFIX + stage for stage in STAGES}, {PREFIX + stage for stage in STAGES})
        with self.assertRaisesRegex(ValueError, "exact actual qualifier entry"):
            validate_workflow(raw.decode())

    def test_current_route_refuses_legacy_or_mixed_stage(self):
        for stage in STAGES:
            body = jobs(self.text)[PREFIX + stage]
            for prior in (HISTORICAL_COMMAND, PREVIOUS_COMMAND):
                altered = body.replace(COMMAND + " --stage " + stage,
                                       prior + " --stage " + stage, 1)
                with self.subTest(stage=stage, prior=prior), self.assertRaisesRegex(ValueError, "exact actual qualifier entry"):
                    validate_workflow(self.text.replace(body, altered, 1))

    def test_exact_hosted_byte_cap_and_overflow_refused(self):
        remaining = 490_000 - len(self.text.encode())
        self.assertGreaterEqual(remaining, 0)
        # Trailing spaces preserve the same workflow and mandatory contracts.
        exact = self.text + " " * remaining
        self.assertEqual(len(exact.encode()), 490_000)
        validate_workflow(exact)
        with self.assertRaisesRegex(ValueError, "hosted workflow byte limit"):
            validate_workflow(exact + " ")

    def test_current_driver_has_exact_staged_cli(self):
        import sys
        argv = [sys.executable, "-B", "-m", "hia.platform.node_authenticated_ingress.ready_v2"]
        help = subprocess.run(argv + ["--help"], cwd=ROOT, capture_output=True, timeout=15, check=True)
        text = help.stdout.decode()
        self.assertIn("{original,default,native,compare}", text)
        for flag in ("--stage", "--output", "--cargo-target", "--original-bundle",
                     "--default-bundle", "--native-bundle"):
            self.assertIn(flag, text)
        bad = subprocess.run(argv + ["--stage", "not-a-stage"], cwd=ROOT, capture_output=True, timeout=15)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn(b"invalid choice", bad.stderr)

    def test_runner_and_step_contexts_are_refused_before_job_start(self):
        for stage in STAGES:
            body = jobs(self.text)[PREFIX + stage]
            for context in ("runner.temp", "steps.setup.outputs.path", "job.status", "env.PATH"):
                changed = body.replace("    env:\n",
                    "    env:\n      TRNM_CI_RECEIPT_DIR: " + expression(context) + "\n", 1)
                with self.subTest(stage=stage, context=context), self.assertRaisesRegex(
                        ValueError, "job-level environment context"):
                    validate_workflow(self.text.replace(body, changed, 1))

    def test_missing_default_producer_is_refused(self):
        body = jobs(self.text)[PREFIX + "default"]
        with self.assertRaisesRegex(ValueError, "stage roster"):
            validate_workflow(self.text.replace(body, "", 1))

    def test_changed_download_lineage_is_refused(self):
        name = artifact("default")
        body = jobs(self.text)[PREFIX + "compare"]
        altered = body.replace("          name: " + name + "\n", "          name: unrelated-default\n", 1)
        with self.assertRaisesRegex(ValueError, "consumer artifact lineage"):
            validate_workflow(self.text.replace(body, altered, 1))

    def test_relaxed_limits_and_optional_execution_are_refused(self):
        body = jobs(self.text)[PREFIX + "native"]
        for changed in (body.replace("timeout-minutes: 20", "timeout-minutes: 45", 1),
                        body.replace("    runs-on:", "    continue-on-error: true\n    runs-on:", 1),
                        body.replace(COMMAND + " --stage native", COMMAND + " --stage default", 1)):
            with self.subTest(change=changed[:100]), self.assertRaises(ValueError):
                validate_workflow(self.text.replace(body, changed, 1))

    def test_failure_logs_cannot_be_success_only(self):
        body = jobs(self.text)[PREFIX + "compare"]
        altered = body.replace("original failures\n        if: always()", "original failures\n        if: success()", 1)
        with self.assertRaisesRegex(ValueError, "unconditional original failure"):
            validate_workflow(self.text.replace(body, altered, 1))

    def test_helper_keeps_exact_source_branch_and_actual_compiler(self):
        text = PREPARE.read_text()
        subprocess.run(["bash", "-n", str(PREPARE)], check=True, timeout=5)
        ordered = ("verify_ci_source.py --kind head", "git switch -c ", "bash scripts/project-preflight.sh\n",
                   "rustup toolchain install 1.95.0 --profile minimal",
                   "rustup which --toolchain 1.95.0-x86_64-unknown-linux-gnu rustc")
        self.assertEqual(sorted(text.index(item) for item in ordered), [text.index(item) for item in ordered])
        runner_export = "printf 'TRNM_CI_RECEIPT_DIR=%s/hia-node-ingress-observations\\n' "
        self.assertEqual(text.count(runner_export), 1)
        self.assertIn(runner_export + '"$RUNNER_TEMP" >> "$GITHUB_ENV"', text)
        self.assertLess(text.index('mkdir "$RUNNER_TEMP/hia-node-ingress-observations"'),
                        text.index(runner_export))
        for forbidden in ("CARGO_PROFILE_", "RUSTFLAGS", "RUSTC_WRAPPER", "git reset", "--audit", "|| true"):
            self.assertNotIn(forbidden, text)

    def test_unknown_stage_refuses_before_preparation(self):
        env = dict(os.environ, TRNM_NODE_AUTH_STAGE="not-a-stage")
        result = subprocess.run(["bash", str(PREPARE)], env=env, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"unknown mandatory Node qualification stage", result.stderr)


class NodeIngressReceiptGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q = importlib.import_module("hia.platform.node_authenticated_ingress.qualify")

    def make_bundle(self, root):
        bundle = root / "bundle"
        bundle.mkdir()
        contents = {"node-tests": b"synthetic admission fixture; never execute\n",
                    "producer.json": b'{"synthetic_fixture_not_native_evidence":true}\n',
                    "stdout.raw": b"synthetic\n", "stderr.raw": b"", "source.json": b"{}\n"}
        for name, raw in contents.items():
            (bundle / name).write_bytes(raw)
        manifest = {"schema": "trnm.node-ingress-producer-bundle.v1", "profile": "native",
                    "baseline": self.q.BASELINE, "current_source_set_sha256": "0" * 64,
                    "files": {name: self.q.identity(raw) for name, raw in contents.items()}}
        (bundle / "bundle.json").write_text(json.dumps(manifest))
        return bundle

    def test_complete_regular_fixture_only_exercises_receipt_parser(self):
        with tempfile.TemporaryDirectory() as temporary:
            bundle = self.make_bundle(Path(temporary))
            manifest, producer = self.q.bundle_contents(bundle, "native")
            self.assertEqual(len(manifest["files"]), 5)
            self.assertIs(producer["synthetic_fixture_not_native_evidence"], True)

    def test_changed_bytes_and_missing_or_extra_files_refuse(self):
        for mutation in ("changed", "missing", "extra"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                bundle = self.make_bundle(Path(temporary))
                if mutation == "changed":
                    (bundle / "node-tests").write_bytes(b"damaged\n")
                elif mutation == "missing":
                    (bundle / "stdout.raw").unlink()
                else:
                    (bundle / "extra").write_bytes(b"unbound")
                with self.assertRaises(ValueError):
                    self.q.bundle_contents(bundle, "native")

    def test_symlink_and_duplicate_json_fields_refuse(self):
        for mutation in ("symlink", "duplicate"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                bundle = self.make_bundle(Path(temporary))
                if mutation == "symlink":
                    (bundle / "node-tests").unlink()
                    (bundle / "node-tests").symlink_to(bundle / "stdout.raw")
                else:
                    (bundle / "bundle.json").write_bytes(b'{"profile":"native","profile":"native"}')
                with self.assertRaises(ValueError):
                    self.q.bundle_contents(bundle, "native")

    def test_profile_role_cannot_be_substituted(self):
        with tempfile.TemporaryDirectory() as temporary:
            bundle = self.make_bundle(Path(temporary))
            with self.assertRaisesRegex(ValueError, "Wrong producer bundle"):
                self.q.bundle_contents(bundle, "default")

    def test_inherited_compilation_overrides_even_empty_refuse(self):
        for name in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                     "RUSTC_WORKSPACE_WRAPPER", "RUSTC_BOOTSTRAP",
                     "CARGO_PROFILE_TEST_DEBUG", "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS",
                     "CARGO_BUILD_RUSTC", "LD_PRELOAD", "LD_AUDIT"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "compilation override"):
                self.q.validate_environment({name: ""})
        self.q.validate_environment({"CARGO_HOME": "/tmp/example", "CARGO_BUILD_JOBS": "1",
                                     "CARGO_TARGET_DIR": "/tmp/target", "CARGO_INCREMENTAL": "0"})

    def test_actual_cargo_config_files_and_dangling_links_refuse(self):
        for location, filename, kind in (("home", "config", "file"), ("home", "config.toml", "file"),
                                         ("ancestor", "config", "file"), ("ancestor", "config.toml", "file"),
                                         ("ancestor", "config.toml", "symlink")):
            with self.subTest(location=location, filename=filename, kind=kind), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                home, cwd = root / "cargo-home", root / "child" / "build"
                home.mkdir()
                cwd.mkdir(parents=True)
                config = (home if location == "home" else root / ".cargo") / filename
                config.parent.mkdir(exist_ok=True)
                if kind == "symlink":
                    config.symlink_to(root / "deliberately-absent")
                else:
                    config.write_bytes(b'[build]\nrustflags=["-C","opt-level=0"]\n')
                with self.assertRaisesRegex(ValueError, "Disallowed Cargo configuration file") as caught:
                    self.q.validate_cargo_configuration({"CARGO_HOME": str(home)}, [cwd])
                self.assertIn(str(config), str(caught.exception))
                self.assertNotIn("opt-level", str(caught.exception))

    def test_retained_ignored_and_zero_match_summaries_refuse(self):
        name = "actual::retained"
        good = (f"running 1 test\ntest {name} ... ok\n\ntest result: ok. 1 passed; "
                "0 failed; 0 ignored; 0 measured; 12 filtered out; finished in 0.01s\n").encode()
        self.assertEqual(self.q.retained_observation(name, good)["passed"], 1)
        for raw in (good.replace(b"1 passed; 0 failed; 0 ignored", b"0 passed; 0 failed; 1 ignored"),
                    good.replace(b"1 passed;", b"0 passed;"), good.replace(name.encode(), b"another::method")):
            with self.assertRaisesRegex(ValueError, "did not execute once without ignore"):
                self.q.retained_observation(name, raw)

    def test_fixed_image_matches_actual_embedded_admission(self):
        relative = "trillionnium/crates/trnm-pon-node/src/ingress/"
        adapter = (ROOT / (relative + "hia_classical_auth.rs")).read_bytes()
        size = re.findall(rb"const IMAGE_BYTES: usize = ([0-9_]+);", adapter)
        digest = re.findall(rb'const IMAGE_SHA256: &str = "([0-9a-f]{64})";', adapter)
        self.assertEqual((len(size), len(digest)), (1, 1))
        raw = (ROOT / (relative + "native/authenticated_request.elf")).read_bytes()
        self.assertEqual(len(raw), int(size[0].replace(b"_", b"")))
        self.assertEqual(hashlib.sha256(raw).hexdigest(), digest[0].decode())
        self.assertNotIn(b"TRNM_HIA_CLASSICAL_AUTH_IMAGE", adapter)


    def test_current_ready_image_manifest_and_selected_embedded_admission(self):
        # This is physical source/image admission only. The actual current
        # staged qualification must independently rebuild and execute them.
        relative = ROOT / "trillionnium/crates/trnm-pon-node/src/ingress"
        adapter = (relative / "hia_classical_auth.rs").read_bytes()
        self.assertEqual(adapter.count(b'include_bytes!("native/authenticated_request_ready_v1.elf")'), 1)
        size = re.findall(rb"const READY_IMAGE_BYTES: usize = ([0-9_]+);", adapter)
        digest = re.findall(rb'const READY_IMAGE_SHA256: &str = "([0-9a-f]{64})";', adapter)
        self.assertEqual((len(size), len(digest)), (1, 1))
        native = relative / "native"
        manifest = json.loads((native / "entry_ready_v1_manifest.json").read_bytes())
        self.assertEqual(manifest["schema"], "trnm.node-authenticated-ingress-entry-ready-v1")
        self.assertEqual(manifest["status"], "EMITTED_NOT_NODE_QUALIFIED")
        self.assertIs(manifest["production_activation"], False)
        self.assertIs(manifest["original_complete_elf_reconstructable"], True)
        self.assertEqual(manifest["entry_marker"], self.q.identity(b"R"))
        self.assertEqual(set(manifest["images"]), {"authenticated_request","test_only_hang","test_only_io"})
        for name, row in manifest["images"].items():
            original = (native / (name + ".elf")).read_bytes()
            ready = (native / (name + "_ready_v1.elf")).read_bytes()
            self.assertEqual(self.q.identity(original), row["original"])
            self.assertEqual(self.q.identity(ready), row["ready"])
            self.assertEqual(len(ready) - len(original), manifest["carrier"]["bytes"])
        selected = manifest["images"]["authenticated_request"]["ready"]
        self.assertEqual(selected, {"bytes":int(size[0].replace(b"_", b"")),
                                    "sha256":digest[0].decode()})
        self.assertEqual(adapter.count(b"sealed(READY_IMAGE, true)"), 1)
        self.assertNotIn(b"sealed(IMAGE, true)", adapter)


if __name__ == "__main__":
    unittest.main()
