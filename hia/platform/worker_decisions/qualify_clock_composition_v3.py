"""Qualify complete retry/Markdown decisions, native task state and separate clock.

The independently supplied v5 PASS report and exact Git commit bind the whole
ordinary-source domain and all fourteen archive members. Artifact roles retain
thirteen mandatory decisions in production and fourteen in the unit-test ELF.
Historical verifiers, publications, original suites and CLI cases are unchanged.
"""
from __future__ import annotations

import argparse
from functools import wraps
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import traceback

from hia.platform.worker_clock import ordinary_qualify as clock_observer
from hia.platform.worker_clock import static_build as clock_native
from hia.platform.worker_journal_write.contract import elf
from . import audit_cli
from . import qualify_composition as legacy
from . import qualify_clock_composition_v2 as prior

single, native = legacy.single, legacy.native
ROOT, WORKSPACE, AGENT = legacy.ROOT, legacy.WORKSPACE, legacy.AGENT
require, identity, save = legacy.require, legacy.identity, legacy.save
FEATURES, PROFILES, SUITES = legacy.FEATURES, legacy.PROFILES, legacy.SUITES
SCHEMA = "trnm.worker-decisions-complete-clock-state-composition.v3"
REFERENCE_SCHEMA = "trnm.worker-decisions-complete-retry-markdown-audit-consumer-qualification.v5"
PRIOR_IDENTITY = {"bytes": 39130, "sha256":
    "9dd2eeb962d29f8e1a5160ffa55d2137b4ccbcf5f5883ee542bd4636403c9fff"}
PURE_ROLES = (
    "model_output", "assigned_eligibility", "adapter_retry_policy", "workflow_templates",
    "adapter_error_truncate_v2", "ack_flush_verdict", "adapter_terminal_strip",
    "adapter_retry_config_v2", "adapter_attempt_transition", "audit_reputation_projection",
    "llm_attempt_transition", "audit_active_table_tokens", "audit_cell_fragment",
    "audit_reputation_fragment",
)
MARKDOWN_SYMBOLS = (
    "trnm_worker_audit_table_tokens_hia_v1", "trnm_worker_audit_cell_fragment_hia_v1",
    "trnm_worker_audit_reputation_fragment_hia_v1",
)
AUDIT_COUNTS = {"mixed": (193, 184), "all-excluded": (9, 0),
                "empty": (0, 0), "oversized": (4, 3)}
OWN_FILES = (*prior.OWN_FILES,
    "hia/platform/worker_decisions/qualify_clock_composition_v3.py",
    "hia/platform/worker_decisions/COMPLETE_CLOCK_COMPOSITION_V3.md",
    "hia/tests/test_worker_complete_clock_composition_v3.py")
ORIGINAL_BINDINGS = (
    "complete_original_worker_main", "complete_original_worker_audit",
    "complete_original_flush_submission", "complete_original_proof_adapter",
    "retained_numeric_configuration", "complete_original_worker_journal",
)


def schema_errors(function):
    """Malformed parser fixtures refuse as ValueError, never as successful proof."""
    @wraps(function)
    def checked(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (KeyError, TypeError, IndexError, AttributeError, OSError) as error:
            raise ValueError("Malformed " + function.__name__ + " evidence") from error
    return checked


def valid_identity(value):
    return (isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] >= 0
            and isinstance(value["sha256"], str)
            and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None)


def canonical_source(name):
    if not isinstance(name, str) or any(c in name for c in "\0\r\n\t"):
        return False
    path = Path(name)
    return bool(path.parts and not path.is_absolute() and ".." not in path.parts
                and path.as_posix() == name)


@schema_errors
def validate_source_bindings(before, after, current, committed, *, required=()):
    require(isinstance(before, dict) and before
            and all(canonical_source(name) and valid_identity(row) for name, row in before.items()),
            "Formal reference source identity map is invalid")
    require(before == after, "Formal reference source changed during qualification")
    require(before == current, "Formal reference source bytes differ from this checkout")
    require(before == committed, "Formal reference source bytes differ from the exact Git commit")
    require(set(required) <= set(before), "Formal reference omitted a required source input")
    if isinstance(required, dict):
        require(all(before[name] == row for name, row in required.items()),
                "Formal reference changed a required source input")
    return dict(sorted(before.items()))


@schema_errors
def git_source_identities(root, commit, paths):
    """Read actual committed blobs in one batch, with replacement objects disabled."""
    require(isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit) is not None,
            "An exact forty-hex reference Git commit is required")
    root = Path(root).resolve(strict=True)
    names = list(paths)
    require(names and len(names) == len(set(names)) and all(canonical_source(p) for p in names),
            "Git source path roster is invalid")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    resolved = subprocess.run(["git", "--no-replace-objects", "-C", root, "rev-parse", "--verify",
                               commit + "^{commit}"], env=env, capture_output=True, timeout=30)
    require(resolved.returncode == 0 and resolved.stdout == (commit + "\n").encode(),
            "Reference Git commit is absent or resolves to another object")
    tree = subprocess.run(["git", "--no-replace-objects", "--literal-pathspecs", "-C", root,
                           "ls-tree", "-r", "-z", "--full-tree", commit, "--", *names],
                          env=env, capture_output=True, timeout=60)
    require(tree.returncode == 0 and not tree.stderr, "Could not read reference Git source modes")
    entries = {}
    for record in tree.stdout.split(b"\0"):
        if not record:
            continue
        fields, separator, encoded_name = record.partition(b"\t")
        values, name = fields.split(), encoded_name.decode("utf-8")
        require(separator and len(values) == 3 and values[0] in (b"100644", b"100755")
                and values[1] == b"blob" and re.fullmatch(rb"[0-9a-f]{40}", values[2]) is not None,
                "Reference Git source is not a regular file blob: " + name)
        require(name not in entries, "Reference Git source path is duplicated")
        entries[name] = values[2]
    require(set(entries) == set(names), "Reference Git source path roster is incomplete")
    request = b"".join(entries[name] + b"\n" for name in names)
    process = subprocess.run(["git", "--no-replace-objects", "-C", root, "cat-file", "--batch"],
                             input=request, env=env, capture_output=True, timeout=120)
    require(process.returncode == 0 and not process.stderr,
            "Could not read exact reference Git source blobs")
    at, result = 0, {}
    for name in names:
        end = process.stdout.find(b"\n", at)
        require(end >= at, "Reference Git blob batch is incomplete")
        header = process.stdout[at:end].split()
        require(len(header) == 3 and header[1] == b"blob" and header[2].isdigit()
                and header[0] == entries[name],
                "Reference Git source is missing or is not a blob: " + name)
        length = int(header[2])
        start, at = end + 1, end + 1 + length
        require(at < len(process.stdout) and process.stdout[at:at + 1] == b"\n",
                "Reference Git blob extent is incomplete")
        result[name] = identity(process.stdout[start:at])
        at += 1
    require(at == len(process.stdout), "Reference Git blob batch has undeclared bytes")
    return result


@schema_errors
def validate_decision_roster(rows, *, artifact_role):
    require(artifact_role in ("ordinary", "unit-test"), "Unknown Worker artifact role")
    require(tuple(row[0] for row in native.ENTRIES) == PURE_ROLES,
            "Composition requires the exact fourteen decision archive owners")
    expected = {row[2] for row in native.ENTRIES}
    required = expected - {native.TEST_ONLY_POLICY} if artifact_role == "ordinary" else expected
    require(isinstance(rows, list) and all(valid_identity(row["code"]) and row["code"]["bytes"] > 0
                                          for row in rows),
            "Decision inspection code identities are invalid")
    observed = [row["symbol"] for row in rows]
    require(len(observed) == len(set(observed)) and required <= set(observed) <= expected
            and (artifact_role == "ordinary" or set(observed) == expected),
            "Decision inspection roster differs for artifact role: " + artifact_role)
    return {"artifact_role": artifact_role, "required_symbols": sorted(required),
            "optional_retained_policy": sorted(set(observed) - required),
            "required_decisions": len(required), "observed_decisions": len(observed)}


@schema_errors
def validate_archive_bindings(decisions_manifest, native_before, native_after,
                              clock_manifest, clock_before, clock_after, source_before):
    require(native_before == native_after, "Formal decisions inputs changed during qualification")
    require(clock_before == clock_after, "Formal clock inputs changed during qualification")
    for manifest, schema in ((decisions_manifest, "trnm.worker-decisions-static.v1"),
                              (clock_manifest, "trnm.worker-clock-static.v1")):
        require(manifest["schema"] == schema and manifest["backend"] == "selfhost"
                and manifest["compiler_sha256"] == native.COMPILER
                and manifest["toolchain_commit"] == native.TOOLCHAIN
                and manifest["target"] == "x86_64-unknown-linux-gnu"
                and manifest["self_hosted"] is True and manifest["fallback_used"] is False
                and valid_identity(manifest["archive"]), "Formal native manifest identity differs")
        require(manifest["sources"] and all(source_before.get(name) == row
                    for name, row in manifest["sources"].items()),
                "Formal source closure omitted a native manifest input")
    objects = decisions_manifest["objects"]
    require([(row["role"], row["source"], row["symbol"]) for row in objects] == list(native.ENTRIES)
            and tuple(row["role"] for row in objects) == PURE_ROLES
            and [row["object_name"] for row in objects] == [role + ".o" for role in PURE_ROLES],
            "Formal decisions manifest does not contain all fourteen exact archive owners")
    expected = set(native.PUBLICATION) | {"libtrnm_worker_decisions_hia.a"}
    expected.update(row["object_name"] for row in objects)
    require(set(native_before) == expected and all(valid_identity(row) for row in native_before.values())
            and native_before["libtrnm_worker_decisions_hia.a"] == decisions_manifest["archive"]
            and all(native_before[row["object_name"]] == row["object"] for row in objects),
            "Formal decisions archive or complete object identities differ")
    clock_objects = clock_manifest["objects"]
    require([(row["role"], row["object_name"], row["symbol"]) for row in clock_objects]
            == [(role, name, symbol) for role, name, symbol, _ in clock_native.OBJECTS]
            and all(row["object"]["sha256"] == pinned[3]
                    for row, pinned in zip(clock_objects, clock_native.OBJECTS)),
            "Formal clock object roster differs")
    clock_expected = set(clock_native.PUBLICATION) | {clock_native.ARCHIVE_NAME, "owner/build.json"}
    clock_expected.update(row["object_name"] for row in clock_objects)
    require(set(clock_before) == clock_expected and all(valid_identity(row) for row in clock_before.values())
            and clock_before[clock_native.ARCHIVE_NAME] == clock_manifest["archive"] == prior.CLOCK_ARCHIVE
            and clock_before[clock_native.PUBLICATION[2]] == clock_manifest["archive_hex"]
            and clock_before["owner/build.json"] == clock_manifest["owner_build"]
            and all(clock_before[row["object_name"]] == row["object"] for row in clock_objects),
            "Formal separate clock archive or object identities differ")
    for publication, inputs in ((native.PUBLICATION, native_before), (clock_native.PUBLICATION, clock_before)):
        for name in publication:
            path = (native.BOUNDARY / "native" / name).relative_to(ROOT).as_posix()
            require(source_before.get(path) == inputs[name],
                    "Formal publication is not bound by the complete committed source map")
    return {"decisions_archive": decisions_manifest["archive"], "clock_archive": clock_manifest["archive"]}


def frozen_inputs():
    for path, expected in ((Path(legacy.__file__), prior.LEGACY_IDENTITY),
                           (Path(prior.__file__), PRIOR_IDENTITY),
                           (ROOT / "hia/platform/worker_decisions/qualify_clock_composition.py",
                            prior.CLOCK_COMPOSITION_IDENTITY)):
        require(single.file_identity(path, source=True) == expected,
                "A retained composition verifier changed")
    require(tuple(row[0] for row in native.ENTRIES) == PURE_ROLES
            and len(native.required_symbols("ordinary")) == 13
            and len(native.required_symbols("unit-test")) == 14,
            "Composition requires the exact fourteen decision archive owners")
    require(all(single.file_identity(ROOT / name, source=True) == row
                for name, row in prior.CLI_PINS.items()),
            "An unchanged 25-process task-state CLI helper changed")
    journal = (AGENT / "src/worker_journal.rs").read_bytes()
    require(journal.count(b"let deadline = std::time::Instant::now() + std::time::Duration::from_millis(500);") == 1,
            "Original 500ms journal lock deadline changed")
    return legacy.baseline_rosters()


def formal_control_cases():
    return ({"ordinary-missing-" + symbol for symbol in native.required_symbols("ordinary")}
            | {"ordinary-complete-markdown-text-drift-" + symbol for symbol in MARKDOWN_SYMBOLS}
            | {"unit-test-missing-retained-policy", "ordinary-complete-llm-text-drift",
               "optional-retained-policy-text-drift", "ordinary-executable-mapping-drift",
               "default-forbids-" + native.TEST_ONLY_POLICY,
               "default-forbids-trnm_worker_llm_attempt_transition_hia_v1", "unknown-artifact-role"})


@schema_errors
def audit_metadata(observed):
    require(observed["schema"] == audit_cli.SCHEMA and observed["mode"] in ("default", "selfhost")
            and observed["invocations"] == audit_cli.INVOCATIONS_PER_MODE == 8
            and set(observed["scenarios"]) == set(AUDIT_COUNTS) == set(audit_cli.SCENARIOS)
            and observed["worker_before"] == observed["worker_after"]
            and valid_identity(observed["worker_before"]),
            "Actual audit CLI observation roster or executable identity differs")
    for name, counts in AUDIT_COUNTS.items():
        row = observed["scenarios"][name]
        require((row["input_records"], row["selected_records"]) == counts,
                "Actual audit CLI attendance differs: " + name)
    large = observed["scenarios"]["oversized"]["oversized"]
    require(large["maximum_selected_text_cell_bytes"] > 1 << 20
            and large["markdown_bytes"] > 2 << 20 and large["header_occurrences"] == 1,
            "Actual audit CLI omitted the complete oversized Markdown observation")


@schema_errors
def reference_rosters(report):
    """Validate v5 observation structure; baseline additionally reopens all evidence."""
    fifth = legacy.baseline_rosters()
    require(report["schema"] == REFERENCE_SCHEMA == single.SCHEMA
            and report["status"] == "PASS" and report["source_unchanged"] is True
            and report["native_artifacts_unchanged"] is True and report["clock_inputs_unchanged"] is True
            and report["all_six_full_suites_executed"] is True and report["locked_cargo_commands"] is True
            and report["fmt"]["status"] == "PASS" and report["commands"]
            and all(row["exit_code"] == 0 and row["timed_out"] is False for row in report["commands"]),
            "Reference is not a complete actual v5 retry/Markdown qualification")
    require(set(report["modes"]) == {"default", "selfhost"}, "Reference mode roster differs")
    require(report["selected_added_tests"] == sorted(single.ADDED_TESTS) and len(single.ADDED_TESTS) == 13,
            "Reference omitted an exact selected native test")
    for mode, value in report["modes"].items():
        require(value["status"] == "PASS" and value["strict_clippy"]["status"] == "PASS"
                and value["selected_profiles"] == ({} if mode == "default" else {single.PROFILE: "selfhost"})
                and set(value["suites"]) == set(SUITES),
                "Reference ordinary profile or strict gate differs: " + mode)
        clock = value["clock_observations"]
        require(clock["status"] == "PASS" and clock["inputs_unchanged"] is True
                and clock["actual_crate_root_function"] == "now_ms"
                and [row["request"] for row in clock["observations"]] == clock_observer.vectors()
                and len(clock["observations"]) == 52
                and all(row["clock_gettime_calls"] == 1 for row in clock["observations"]),
                "Reference did not execute every original clock input exactly once: " + mode)
        audit_metadata(value["audit_cli_observations"])
        require(value["audit_cli_observations"]["mode"] == mode, "Reference audit CLI mode differs")
        for name, row in value["suites"].items():
            execution = row["execution"]
            require(row["roster"] and row["roster"] == sorted(set(row["roster"]))
                    and row["filtered"] is False and execution["status"] == "PASS"
                    and execution["complete_roster_executed"] is True
                    and execution["passed"] == len(row["roster"]) and execution["failed"] == 0
                    and execution["exit_code"] == 0 and execution["timed_out"] is False,
                    "Reference did not execute its exact complete roster: " + mode + "/" + name)
    single.compare_rosters(report["modes"])
    for field, expected in (
        ("retry_comparisons_in_both_profiles", single.RETRY_TESTS),
        ("diagnostic_comparisons_in_both_profiles", single.TRUNCATION_TESTS),
        ("terminal_comparisons_in_both_profiles", single.TERMINAL_TESTS),
        ("clock_comparisons_in_both_profiles", single.CLOCK_TESTS),
        ("numeric_comparisons_in_both_profiles", single.NUMERIC_TESTS),
        ("journal_directory_sync_tests_in_both_profiles", single.JOURNAL_TESTS),
    ):
        require(report.get(field) == sorted(expected), "Reference omitted actual comparisons: " + field)
    require(report.get("complete_original_worker_journal") == single.journal_binding(),
            "Reference journal current/original source binding differs")
    require(report["clock_comparison"] == clock_observer.compare(report["modes"]),
            "Reference clock comparisons differ from its actual paired observations")
    controls = report["entry_role_controls"]
    require(controls["schema"] == "trnm.worker-decisions-entry-roles.v2" and controls["status"] == "PASS"
            and controls["inputs_unchanged"] is True and controls["mutated_images_executed"] is False
            and len(controls["refusals"]) == 23
            and {row["case"] for row in controls["refusals"]} == formal_control_cases()
            and all(row["status"] == "PASS" for row in controls["refusals"]),
            "Reference omitted an actual artifact-role refusal control")
    selected = report["modes"]["selfhost"]["suites"]
    for name, names in fifth["suites"].items():
        require(set(names) <= set(selected[name]["roster"]),
                "Published v5 qualification removed a frozen fifth test: " + name)
    return {name: row["roster"] for name, row in selected.items()}


def required_reference_sources():
    """Enumerate the entire ordinary Cargo domain without importing new v3 files into v5."""
    result = native.source_map()
    for name, row in clock_native.source_map().items():
        require(name not in result or result[name] == row, "Native source snapshots disagree")
        result[name] = row
    paths = {ROOT / "rust-toolchain.toml", WORKSPACE / "Cargo.toml", WORKSPACE / "Cargo.lock",
             Path(single.__file__), Path(audit_cli.__file__), ROOT / "scripts/project-preflight.sh",
             ROOT / "scripts/ci/project_boundary.py"}
    paths.update((WORKSPACE / "crates").glob("*/Cargo.toml"))
    for package in single.PACKAGES:
        directory = WORKSPACE / "crates" / package
        paths.add(directory / "Cargo.toml")
        paths.update(directory.glob("*.rs"))
        for child in ("src", "tests", "examples", "native"):
            paths.update(path for path in (directory / child).rglob("*") if path.is_file())
    paths.update(path for path in (ROOT / "config/pon").rglob("*") if path.is_file())
    for path in paths:
        result[path.relative_to(ROOT).as_posix()] = single.file_identity(path, source=True)
    return dict(sorted(result.items()))


@schema_errors
def audit_files(observed):
    """Reopen complete inputs and outputs; identities alone never replace byte comparison."""
    audit_metadata(observed)
    directory = Path(observed["directory"])
    require(directory.is_absolute() and directory.resolve(strict=True) == directory,
            "Use canonical actual audit CLI evidence directories")
    result = {}
    fixtures = audit_cli.fixtures()
    for name in audit_cli.SCENARIOS:
        observation = observed["scenarios"][name]
        raw = {item: audit_cli.read_artifact(directory / name / item)
               for item in ("ingress.jsonl", *audit_cli.ARTIFACTS)}
        rows, expected = fixtures[name]
        require(raw["ingress.jsonl"] == audit_cli.encode(rows)
                and observation["input"] == observation["input_after"] == identity(raw["ingress.jsonl"])
                and set(observation["artifacts"]) == set(audit_cli.ARTIFACTS)
                and set(observation["commands"]) == {"jsonl", "md"}
                and all(observation["artifacts"][item] == identity(raw[item]) for item in audit_cli.ARTIFACTS),
                "Actual audit CLI complete input or artifact identity changed: " + name)
        exports = [json.loads(line) for line in raw["export.jsonl"].splitlines()]
        require([(row["request_id"], row["task_id"], row["status"]) for row in exports] == expected,
                "Actual audit CLI attendance or ordering changed: " + name)
        require(raw["export.jsonl.index.json"] == raw["export.md.index.json"]
                and json.loads(raw["export.md.index.json"])["total_records"] == len(expected),
                "Actual audit CLI index differs between formats")
        markdown = raw["export.md"]
        require(markdown, "Actual audit CLI omitted its Markdown header")
        if name == "oversized":
            first_line = markdown.split(b"\n", 1)[0] + b"\n"
            actual = {"maximum_selected_text_cell_bytes": max(len(row[0].encode()) for row in expected),
                      "markdown_bytes": len(markdown), "header_occurrences": markdown.count(first_line)}
            require(observation["oversized"] == actual and actual["header_occurrences"] == 1,
                    "Actual oversized audit metadata differs from complete bytes")
        result[name] = raw
    return result


def compare_audit_reference(observed, reference_modes):
    require(set(reference_modes) == {"default", "selfhost"}, "Formal audit mode roster differs")
    actual = audit_files(observed)
    references = {mode: audit_files(row) for mode, row in reference_modes.items()}
    require(all(actual == rows for rows in references.values()),
            "Composed audit CLI differs from formal full input or output bytes")
    return {"status": "PASS", "actual_composed_cli_processes": 8,
            "formal_reference_modes": ["default", "selfhost"], "full_input_and_output_bytes_equal": True,
            "actual_composed_profiles": dict(PROFILES),
            "scenarios": {name: {"input_records": AUDIT_COUNTS[name][0],
                "selected_records": AUDIT_COUNTS[name][1],
                "files": {item: identity(raw) for item, raw in rows.items()}}
                for name, rows in actual.items()},
            "oversized": observed["scenarios"]["oversized"]["oversized"]}


def compare_clock_reference(observed, reference_modes):
    return prior.compare_clock_reference(observed, reference_modes)


def expect_refusal(name, operation, diagnostic):
    try:
        operation()
    except ValueError as error:
        message = str(error)
        require(message == diagnostic, "Composition control refused for another reason: " + name
                + "; expected=" + diagnostic + "; observed=" + message)
        return {"status": "PASS", "refusal": message, "expected_diagnostic": diagnostic}
    raise ValueError("Composition verifier accepted altered evidence: " + name)


@schema_errors
def baseline(reference, report_sha, commit, reference_clock):
    require(isinstance(report_sha, str) and re.fullmatch(r"[0-9a-f]{64}", report_sha) is not None
            and isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit) is not None,
            "Actual v5 report SHA256 and exact published Git commit are required")
    reference, reference_clock = Path(reference).absolute(), Path(reference_clock).absolute()
    require(reference.resolve(strict=True) == reference
            and reference_clock.resolve(strict=True) == reference_clock,
            "Use canonical actual reference evidence paths")
    files = {name: reference / name for name in (
        "result.json", "source-before.json", "source-after.json", "native-before.json",
        "native-after.json", "clock-before.json", "clock-after.json")}
    files["clock-owner-build.json"] = reference_clock / "owner/build.json"
    identities = {name: single.file_identity(path, source=True) for name, path in files.items()}
    initial_identities = dict(identities)
    require(identities["result.json"]["sha256"] == report_sha,
            "Actual v5 qualification report identity differs")
    report = json.loads(files["result.json"].read_bytes())
    rosters = reference_rosters(report)
    before = json.loads(files["source-before.json"].read_bytes())
    require(isinstance(before, dict) and before and all(canonical_source(name) for name in before),
            "Formal reference source identity map is invalid")
    current = {name: single.file_identity(ROOT / name, source=True) for name in before}
    committed = git_source_identities(ROOT, commit, sorted(before))
    validate_source_bindings(before, json.loads(files["source-after.json"].read_bytes()), current,
                             committed, required=required_reference_sources())
    extra_paths = set(prior.CLI_PINS) | {legacy.STATE_SOURCE.relative_to(ROOT).as_posix(),
        (native.BOUNDARY / "native/selfhost.hex").relative_to(ROOT).as_posix()}
    extra_current = {name: single.file_identity(ROOT / name, source=True) for name in sorted(extra_paths)}
    require(extra_current == git_source_identities(ROOT, commit, sorted(extra_paths)),
            "Retained task-state inputs differ from the exact Git commit")
    pure_before = json.loads(files["native-before.json"].read_bytes())
    clock_before = json.loads(files["clock-before.json"].read_bytes())
    decision_manifest = json.loads((native.BOUNDARY / "native" / native.PUBLICATION[0]).read_bytes())
    clock_manifest = json.loads((native.BOUNDARY / "native" / clock_native.PUBLICATION[0]).read_bytes())
    archives = validate_archive_bindings(decision_manifest, pure_before,
        json.loads(files["native-after.json"].read_bytes()), clock_manifest, clock_before,
        json.loads(files["clock-after.json"].read_bytes()), before)
    for publication, expected in ((native.PUBLICATION, pure_before), (clock_native.PUBLICATION, clock_before)):
        require(all(single.file_identity(native.BOUNDARY / "native" / name, source=True) == expected[name]
                    for name in publication), "Formal native publication bytes differ")
    for publication, expected in ((native.PUBLICATION, archives["decisions_archive"]),
                                  (clock_native.PUBLICATION, archives["clock_archive"])):
        encoded = (native.BOUNDARY / "native" / publication[2]).read_text("ascii")
        require(identity(bytes.fromhex(encoded)) == expected, "Formal encoded archive bytes differ")
    require(single.clock_inputs(reference_clock) == clock_before, "Formal clock native inputs differ")
    require(identities["clock-owner-build.json"] == clock_manifest["owner_build"]
            and json.loads(files["clock-owner-build.json"].read_bytes())["status"] == "PASS",
            "Formal clock owner did not retain its actual PASS receipt")
    expected_codes = {row["symbol"]: row["code"] for row in decision_manifest["objects"]}
    selected = report["modes"]["selfhost"]
    inspections = ((selected["worker_dev"], "ordinary"),
                   (selected["worker_test_profile"], "ordinary"),
                   (selected["suites"]["trnm-worker-agent"]["inspection"], "unit-test"))
    for inspection, role in inspections:
        observed = validate_decision_roster(inspection["objects"], artifact_role=role)
        require(inspection["selected"] is True and inspection["artifact_role"] == role
                and inspection["required_symbols"] == observed["required_symbols"]
                and inspection["retained_test_only_symbols"] == observed["optional_retained_policy"]
                and all(row["code"] == expected_codes[row["symbol"]] for row in inspection["objects"]),
                "Formal executable decision identities differ from the complete archive")
        clock = inspection["clock"]
        require([(row["symbol"], row["code"]) for row in clock["objects"]]
                == [(row["symbol"], row["code"]) for row in clock_manifest["objects"]]
                and clock["full_genuine_conversion_text"] is True
                and clock["undeclared_instruction_changes"] is False
                and [row["symbol"] for row in clock["calls"]]
                == ["clock_gettime", "wnow_millis_hia", "__errno_location"],
                "Formal executable separate clock identities or call edges differ")
    unit_objects = selected["suites"]["trnm-worker-agent"]["inspection"]["objects"]
    require([(row["symbol"], row["code"]) for row in unit_objects]
            == [(row["symbol"], row["code"]) for row in decision_manifest["objects"]],
            "Formal unit-test executable does not bind every archive member in order")
    audit_modes = {mode: value["audit_cli_observations"] for mode, value in report["modes"].items()}
    require(report["audit_cli_comparison"] == audit_cli.compare(report["modes"]),
            "Formal audit CLI comparison differs from its actual complete artifacts")
    for mode, observed in audit_modes.items():
        require(Path(observed["directory"]) == reference / mode / "audit-cli",
                "Formal audit evidence is outside its qualification directory")
        audit_files(observed)
        binary = reference / mode / "artifacts/worker-test-profile"
        require(single.file_identity(binary, source=True) == observed["worker_before"]
                == report["modes"][mode]["worker_test_profile"]["artifact"],
                "Formal audit CLI binary differs from the actual inspected ordinary Worker")
        files[mode + "/audit-worker"] = binary
        for scenario in audit_cli.SCENARIOS:
            for name in ("ingress.jsonl", *audit_cli.ARTIFACTS):
                files[mode + "/audit/" + scenario + "/" + name] = Path(observed["directory"]) / scenario / name
    for name in clock_before:
        files["clock-native/" + name] = reference_clock / name
    identities = {name: single.file_identity(path, source=True) for name, path in files.items()}
    require(all(identities[name] == value for name, value in initial_identities.items()),
            "A formal reference file changed while validating its exact identities")
    return {"base_commit": commit, "source_report": identities["result.json"], "suites": rosters,
            "reference_files": files, "reference_identities": identities,
            "source_identities": committed, "extra_commit_sources": extra_current,
            "native_objects": unit_objects, "later_published_baseline": True,
            "decisions_archive": archives["decisions_archive"], "decisions_inputs": pure_before,
            "reference_clock_directory": reference_clock, "clock_inputs": clock_before,
            "clock_modes": {mode: value["clock_observations"] for mode, value in report["modes"].items()},
            "audit_modes": audit_modes, "original_bindings": {name: report[name] for name in ORIGINAL_BINDINGS}}


def sources(reference):
    result = legacy.sources(reference)
    require(all(result["@baseline/" + name] == expected
                for name, expected in reference["reference_identities"].items()),
            "A validated formal reference file changed")
    for name in (*OWN_FILES, *prior.CLI_PINS):
        result[name] = single.file_identity(ROOT / name, source=True)
    for name, expected in reference["extra_commit_sources"].items():
        result[name] = single.file_identity(ROOT / name, source=True)
        require(result[name] == expected, "Retained committed task-state input changed")
    return dict(sorted(result.items()))


def checkout_guard(commands, label, reference, *, expected_head=None):
    commit = reference["base_commit"]
    git_env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    head = commands.run(label + "-head", ["git", "rev-parse", "HEAD"],
                        env=git_env, timeout=30).stdout.decode().strip()
    require(re.fullmatch(r"[0-9a-f]{40}", head) is not None and (expected_head is None or head == expected_head),
            "Composition checkout commit changed during qualification")
    commands.run(label + "-reference-ancestor", ["git", "--no-replace-objects", "merge-base", "--is-ancestor",
                                               commit, head], env=git_env, timeout=30)
    names = sorted(set(reference["source_identities"]) | set(reference["extra_commit_sources"]))
    differences = commands.run(label + "-reference-source-diff",
        ["git", "--no-replace-objects", "--literal-pathspecs", "diff", "--name-only", commit, "--", *names],
        env=git_env, timeout=60).stdout
    require(not differences, "Formal committed Worker sources changed in the composition checkout")
    return {"head": head, "reference_commit": commit, "reference_is_ancestor": True,
            "formal_source_changes": [], "new_composition_files_bound_separately": True}


def archive_roster(native_directory, clock_directory, reference):
    decisions = single.file_identity(native_directory / "libtrnm_worker_decisions_hia.a")
    state = single.file_identity(native_directory / legacy.STATE_ARCHIVE)
    clock = single.file_identity(clock_directory / clock_native.ARCHIVE_NAME)
    require(decisions == reference["decisions_archive"] and state == legacy.STATE_ARCHIVE_IDENTITY
            and clock == reference["clock_inputs"][clock_native.ARCHIVE_NAME] == prior.CLOCK_ARCHIVE,
            "Composed archive identities differ from the committed formal reference")
    return {"libtrnm_worker_decisions_hia_" + decisions["sha256"][:16] + ".a": decisions,
            legacy.STATE_ARCHIVE: state,
            "libtrnm_worker_clock_hia_" + clock["sha256"][:16] + ".a": clock}


@schema_errors
def selection_guard(events, package_ids, target, archives):
    require(isinstance(archives, dict) and len(archives) == 3
            and all(valid_identity(row) for row in archives.values()),
            "Composed archive declaration roster differs")
    decision_names = [name for name in archives if name.startswith("libtrnm_worker_decisions_hia_")]
    clock_names = [name for name in archives if name.startswith("libtrnm_worker_clock_hia_")]
    require(len(decision_names) == len(clock_names) == 1 and legacy.STATE_ARCHIVE in archives
            and decision_names[0] == "libtrnm_worker_decisions_hia_" + archives[decision_names[0]]["sha256"][:16] + ".a"
            and clock_names[0] == "libtrnm_worker_clock_hia_" + archives[clock_names[0]]["sha256"][:16] + ".a",
            "Composed archive declaration roster differs")
    expected_cfg = {
        "trnm-worker-agent": {"worker_decisions_hia", "worker_task_state_hia", "worker_log_consumer_tests"},
        "trnm-worker-task-state-boundary": {"worker_decisions_hia", "worker_task_state_hia", "worker_clock_hia"},
    }
    target = Path(target)
    expected_links = sorted("static=" + name.removeprefix("lib").removesuffix(".a") for name in archives)
    observed = {}
    for package, cfgs in expected_cfg.items():
        rows = [row for row in events if row.get("reason") == "build-script-executed"
                and row["package_id"] == package_ids[package]]
        require(len(rows) == 1 and len(rows[0]["cfgs"]) == len(cfgs) and set(rows[0]["cfgs"]) == cfgs,
                "Actual Cargo build did not select every composed owner: " + package)
        row, out = rows[0], Path(rows[0]["out_dir"])
        require(out.resolve(strict=True) == out and out.is_relative_to(target),
                "Actual build-script output escaped the private Cargo target")
        if package == "trnm-worker-task-state-boundary":
            require(sorted(row["linked_libs"]) == expected_links and row["linked_paths"]
                    and all(path == "native=" + str(out) for path in row["linked_paths"]),
                    "Actual Cargo boundary did not link exactly the three declared archives")
            staged = {name: single.file_identity(out / name) for name in archives}
            require(staged == archives, "Actual staged native archives differ from published bytes")
            observed[package] = {"event": row, "staged_archives": staged}
        else:
            require(not row["linked_libs"] and not row["linked_paths"],
                    "Ordinary Worker selected an unrelated archive")
            observed[package] = {"event": row}
    return observed


@schema_errors
def artifact_guard(event, *, tests, target):
    name = event["target"]["name"]
    binary = Path(event["executable"])
    source = AGENT / ("src/main.rs" if name == "trnm-worker-agent" else "tests/" + name + ".rs")
    require(event["reason"] == "compiler-artifact" and name in SUITES
            and event["manifest_path"] == str(AGENT / "Cargo.toml") and event["profile"]["test"] is tests
            and event["target"]["src_path"] == str(source)
            and event["target"]["kind"] == (["bin"] if name == "trnm-worker-agent" else ["test"])
            and event["features"] == list(FEATURES)
            and binary.is_file() and binary.resolve(strict=True) == binary
            and binary.is_relative_to(Path(target)),
            "Actual composed artifact target, features or source differ")
    return name, binary


def build_artifacts(commands, cargo, target, env, package_ids, archives, *, tests=False):
    label = "composition-" + ("complete-tests-build" if tests else "ordinary-worker-build")
    args = [cargo, "test" if tests else "build", "--locked", "--offline", "--manifest-path",
            WORKSPACE / "Cargo.toml", "-p", "trnm-worker-agent", "--target-dir", target,
            "--features", ",".join(FEATURES), "--message-format=json"]
    args += ["--no-run"] if tests else ["--bin", "trnm-worker-agent"]
    single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
    process = commands.run(label, args, env=env, cwd=WORKSPACE, timeout=600)
    single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
    events = [json.loads(line) for line in process.stdout.splitlines()]
    require(events and events[-1] == {"reason": "build-finished", "success": True},
            "Actual composed Cargo build did not finish successfully")
    selected = selection_guard(events, package_ids, target, archives)
    outputs, artifacts = {}, {}
    for event in events:
        if (event.get("reason") != "compiler-artifact" or not event.get("executable")
                or event["manifest_path"] != str(AGENT / "Cargo.toml") or event["profile"]["test"] is not tests):
            continue
        name, binary = artifact_guard(event, tests=tests, target=target)
        require(name not in outputs, "Actual composed artifact target is duplicated")
        outputs[name], artifacts[name] = binary, event
    require(set(outputs) == (set(SUITES) if tests else {"trnm-worker-agent"}),
            "Actual complete ordinary Worker artifact roster differs")
    save(commands.output / (label + "-artifacts.json"), artifacts)
    save(commands.output / (label + "-selection.json"), selected)
    return outputs, selected


def inspect_image_bytes(raw, native_directory, clock_directory, *, artifact_role):
    result = single.inspect_image_bytes(raw, native_directory, True, clock_directory,
                                        artifact_role=artifact_role)
    roster = validate_decision_roster(result["objects"], artifact_role=artifact_role)
    state = legacy.inspect_state(raw, (Path(native_directory) / "task_state.o").read_bytes())
    pure_and_state = [*result["objects"], state]
    for row in pure_and_state:
        segment = row["load_segment"]
        offset = segment["file_offset"] + row["text_address"] - segment["address"]
        require(identity(raw[offset:offset + row["code"]["bytes"]]) == row["code"],
                "Actual executable segment differs from the complete zero-relocation owner")
    clock = result["clock"]
    require(len(clock["objects"]) == 2 and [row["symbol"] for row in clock["calls"]]
            == ["clock_gettime", "wnow_millis_hia", "__errno_location"]
            and clock["full_genuine_conversion_text"] is True
            and clock["undeclared_instruction_changes"] is False,
            "Separate clock complete objects or actual call edges differ")
    all_objects = [*pure_and_state, *clock["objects"]]
    ranges = sorted((row["text_address"], row["text_address"] + row["code"]["bytes"]) for row in all_objects)
    require(all(left[1] <= right[0] for left, right in zip(ranges, ranges[1:])),
            "Composed native owners have overlapping complete text")
    required_count = roster["required_decisions"] + 3
    require(required_count == (16 if artifact_role == "ordinary" else 17),
            "Composed required native-object count differs by artifact role")
    result.update(objects=pure_and_state, decision_roster=roster,
                  exact_pure_decisions=roster["observed_decisions"], exact_task_state=1, exact_clock_objects=2,
                  required_native_objects=required_count, complete_native_objects=len(all_objects),
                  complete_text_compared=True, pure_library_zero_imports_preserved=True)
    return result


def inspect_image(binary, native_directory, clock_directory, *, artifact_role):
    return inspect_image_bytes(Path(binary).read_bytes(), native_directory, clock_directory,
                                artifact_role=artifact_role)


def integrity_controls(binary, unit_binary, native_directory, clock_directory, selected,
                       package_ids, target, archives, test_artifact):
    """Mutate actual ELF evidence in memory; require the intended exact refusal."""
    raw, unit_raw = Path(binary).read_bytes(), Path(unit_binary).read_bytes()
    before = {str(binary): identity(raw), str(unit_binary): identity(unit_raw)}
    ordinary = inspect_image_bytes(raw, native_directory, clock_directory, artifact_role="ordinary")
    inspect_image_bytes(unit_raw, native_directory, clock_directory, artifact_role="unit-test")
    state_object = (Path(native_directory) / "task_state.o").read_bytes()
    state = legacy.inspect_state(raw, state_object)
    clock = ordinary["clock"]
    header, _, _, _ = elf(raw)
    controls = {}

    def refuse(name, operation, diagnostic):
        require(name not in controls, "Composition control name is duplicated")
        controls[name] = expect_refusal(name, operation, diagnostic)

    def hide(image, symbol):
        _, sections, symbols, _ = elf(image)
        indexes = [i for i, row in enumerate(symbols(".symtab")) if row["name"] == symbol and row["section"]]
        require(len(indexes) == 1, "Composition missing-entry control lacks one actual symbol")
        offset = sections[".symtab"]["offset"] + 24 * indexes[0]
        changed = bytearray(image)
        require(changed[offset:offset + 4] != bytes(4), "Composition symbol mutation has no change")
        changed[offset:offset + 4] = bytes(4)
        return changed

    for symbol in sorted(native.required_symbols("ordinary")):
        changed = hide(raw, symbol)
        refuse("ordinary-missing-" + symbol,
               lambda changed=changed: inspect_image_bytes(changed, native_directory, clock_directory,
                                                            artifact_role="ordinary"),
               "Worker decisions entry is absent or duplicated")
    missing_policy = hide(unit_raw, native.TEST_ONLY_POLICY)
    refuse("unit-missing-retained-policy",
           lambda: inspect_image_bytes(missing_policy, native_directory, clock_directory,
                                       artifact_role="unit-test"),
           "Worker decisions entry is absent or duplicated")
    by_symbol = {row["symbol"]: row for row in ordinary["objects"]}
    for symbol in ("trnm_worker_adapter_retry_config_hia_v2", "trnm_worker_llm_attempt_transition_hia_v1",
                   *MARKDOWN_SYMBOLS):
        row = by_symbol[symbol]
        segment = row["load_segment"]
        offset = segment["file_offset"] + row["text_address"] - segment["address"]
        changed = bytearray(raw)
        changed[offset + row["code"]["bytes"] - 1] ^= 1
        refuse("decision-full-text-" + symbol,
               lambda changed=changed: inspect_image_bytes(changed, native_directory, clock_directory,
                                                            artifact_role="ordinary"),
               "Worker consumer changed the complete native decision text")
    changed_state = bytearray(raw)
    changed_state[state["text_file_offset"] + state["code"]["bytes"] - 1] ^= 1
    refuse("state-full-helper-text", lambda: legacy.inspect_state(changed_state, state_object),
           "Ordinary Worker changed the complete native task-state text")
    changed_flags = bytearray(raw)
    struct.pack_into("<I", changed_flags, header[5] + state["load_segment"]["index"] * header[9] + 4, 7)
    refuse("state-writable-load", lambda: legacy.inspect_state(changed_flags, state_object),
           "Native task-state text is not in one read-only executable load segment")
    changed_offset = bytearray(raw)
    struct.pack_into("<Q", changed_offset, header[5] + state["load_segment"]["index"] * header[9] + 8,
                     state["load_segment"]["file_offset"] + 8)
    refuse("state-file-mapping", lambda: legacy.inspect_state(changed_offset, state_object),
           "Native task-state executable segment does not map its verified section bytes")
    for row in clock["objects"]:
        changed = bytearray(raw)
        segment = row["load_segment"]
        offset = segment["file_offset"] + row["text_address"] - segment["address"]
        changed[offset + row["code"]["bytes"] - 1] ^= 1
        refuse(row["role"] + "-full-text",
               lambda changed=changed: clock_native.inspect_linked_text(changed, clock_directory),
               "Linking changed undeclared clock instructions")
    for edge in clock["calls"]:
        changed = bytearray(raw)
        segment = legacy.executable_segment(raw, header, edge["call_address"], 5)
        at = segment["file_offset"] + edge["call_address"] - segment["address"] + 1
        displacement = struct.unpack_from("<i", changed, at)[0]
        struct.pack_into("<i", changed, at, displacement + 1)
        diagnostic = ("Clock does not call the linked genuine HIA conversion" if edge["symbol"] == "wnow_millis_hia"
                      else "Clock external call is not the declared GNU PLT jump")
        refuse("clock-call-" + edge["symbol"],
               lambda changed=changed: clock_native.inspect_linked_text(changed, clock_directory), diagnostic)
    for package, cfg in (("trnm-worker-agent", "worker_task_state_hia"),
                         ("trnm-worker-task-state-boundary", "worker_clock_hia")):
        events = [json.loads(json.dumps(row["event"])) for row in selected.values()]
        for event in events:
            if event["package_id"] == package_ids[package]:
                event["cfgs"].remove(cfg)
        refuse("missing-" + cfg,
               lambda events=events: selection_guard(events, package_ids, target, archives),
               "Actual Cargo build did not select every composed owner: " + package)
    events = [json.loads(json.dumps(row["event"])) for row in selected.values()]
    for event in events:
        if event["package_id"] == package_ids["trnm-worker-task-state-boundary"]:
            event["linked_libs"] = [name for name in event["linked_libs"] if "worker_clock" not in name]
    refuse("missing-clock-archive", lambda: selection_guard(events, package_ids, target, archives),
           "Actual Cargo boundary did not link exactly the three declared archives")
    changed_artifact = json.loads(json.dumps(test_artifact))
    changed_artifact["features"].remove("worker-task-state-candidate")
    refuse("missing-task-state-feature", lambda: artifact_guard(changed_artifact, tests=True, target=target),
           "Actual composed artifact target, features or source differ")
    refuse("unknown-artifact-role",
           lambda: inspect_image_bytes(raw, native_directory, clock_directory, artifact_role="unknown"),
           "Unknown Worker artifact role")
    require(len(controls) == 32, "Composition exact refusal-control roster differs")
    require(before == {name: single.file_identity(Path(name)) for name in before},
            "Actual Worker artifacts changed during in-memory composition controls")
    return {"status": "PASS", "refusals": controls, "exact_diagnostics": True,
            "inputs_unchanged": True, "mutated_images_executed": False,
            "ordinary_policy_not_required": True, "unit_policy_required": True}


def qualify(output, target, temporary, reference_directory, report_sha, commit, reference_clock):
    require(Path.cwd().resolve() == ROOT == single.retained.ROOT,
            "Run from the actual published composition checkout")
    output, target, temporary = (Path(p).absolute() for p in (output, target, temporary))
    paths = (output, target, temporary)
    require(all(path.resolve() == path and not path.is_relative_to(ROOT) for path in paths)
            and len(set(paths)) == 3 and not output.exists() and not temporary.exists()
            and all(not a.is_relative_to(b) for a in paths for b in paths if a != b),
            "Use distinct new external evidence and short temporary paths")
    inherited = os.umask(0o077)
    output.mkdir(parents=True)
    temporary.mkdir(mode=0o700)
    target_existed = target.exists()
    target.mkdir(parents=True, exist_ok=True)
    commands = single.Commands(output / "commands")
    native_directory, clock_directory = output / "native", output / "clock-native"
    before = native_before = clock_before = reference = None
    result = {"schema": SCHEMA, "status": "FAIL", "reference_commit": commit,
              "selected_profiles": PROFILES, "features": list(FEATURES),
              "source_unchanged": False, "native_artifacts_unchanged": False, "clock_inputs_unchanged": False,
              "cargo_target_preexisting": target_existed, "temporary_directory": str(temporary),
              "inherited_umask": oct(inherited), "effective_umask": "0o077", "suites": {},
              "whole_worker_native": False, "production_activation": False, "package_retirement_accepted": False,
              "internal_concurrency_changed": False, "journal_deadline_changed": False}
    try:
        commands.run("project-preflight", ["bash", ROOT / "scripts/project-preflight.sh", "--dev"], timeout=60)
        native.pinned_toolchain()
        frozen_inputs()
        cargo, env, runtime = single.retained.fixed_toolchain(commands)
        single.retry_reference.active_functions((ROOT / single.retry_reference.WORKER_MAIN).read_bytes())
        single.truncate_reference.original_functions((ROOT / single.truncate_reference.MAIN).read_bytes())
        originals = {
            "complete_original_worker_main": single.main_reference.original_main_binding(ROOT),
            "complete_original_worker_audit": single.audit_reference.original_audit_binding(ROOT),
            "complete_original_flush_submission": single.ack_reference.original_ack_binding(ROOT),
            "complete_original_proof_adapter": single.terminal_reference.original_terminal_binding(ROOT),
            "retained_numeric_configuration": single.numeric_reference.binding(ROOT),
            "complete_original_worker_journal": single.journal_binding(),
        }
        reference = baseline(reference_directory, report_sha, commit, reference_clock)
        require(originals == reference["original_bindings"], "Original-source binding differs from formal reference")
        result.update(originals)
        result["baseline_report"] = reference["source_report"]
        result["checkout_before"] = checkout_guard(commands, "before", reference)
        result["reference_binding"] = {"commit": commit, "source_report": reference["source_report"],
            "git_source_identities": reference["source_identities"],
            "extra_committed_task_state_sources": reference["extra_commit_sources"],
            "decisions_archive": reference["decisions_archive"],
            "clock_archive": reference["clock_inputs"][clock_native.ARCHIVE_NAME],
            "archive_decision_members": 14, "formal_reference_files": reference["reference_identities"]}
        before = sources(reference)
        save(output / "source-before.json", before)
        env = {key: value for key, value in env.items()
               if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        env.update(PROFILES)
        env.update(CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true", RUSTDOC=str(cargo.parent / "rustdoc"),
                   PATH=str(cargo.parent) + ":/usr/bin:/bin", TMPDIR=str(temporary),
                   LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")
        runtime.update(TMPDIR=str(temporary), LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")
        require({key: value for key, value in env.items() if key.startswith("TRNM_") and key.endswith("_PROFILE")}
                == PROFILES, "Composition inherited an unrelated profile")
        save(output / "build-environment.json", {key: env[key] for key in (
            "PATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
            "CARGO_PROFILE_DEV_DEBUG", "CARGO_TARGET_DIR", "RUSTC", "RUSTDOC", "LD_LIBRARY_PATH", "TMPDIR",
            *PROFILES) if key in env})
        result["published_archives"] = legacy.materialize_archives(commands, native_directory, env, reference)
        result["published_clock_archive"] = prior.materialize_clock(commands, clock_directory, env, reference)
        native_before, clock_before = legacy.native_inputs(native_directory), single.clock_inputs(clock_directory)
        require(native_before == {**reference["decisions_inputs"],
                    legacy.STATE_ARCHIVE: legacy.STATE_ARCHIVE_IDENTITY, "task_state.o": legacy.STATE_OBJECT_IDENTITY},
                "Materialized complete decision/state archives differ from the formal inputs")
        require(clock_before == reference["clock_inputs"], "Materialized separate clock differs from formal inputs")
        save(output / "native-before.json", native_before)
        save(output / "clock-before.json", clock_before)
        archives = archive_roster(native_directory, clock_directory, reference)
        args = [cargo, "metadata", "--locked", "--offline", "--format-version=1", "--manifest-path",
                WORKSPACE / "Cargo.toml", "--features", ",".join("trnm-worker-agent/" + name for name in FEATURES)]
        single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
        metadata = json.loads(commands.run("composition-locked-metadata", args, env=env,
                                           cwd=WORKSPACE, timeout=60).stdout)
        single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
        require(metadata["workspace_root"] == str(WORKSPACE) and metadata.get("resolve"),
                "Actual composition metadata describes another workspace")
        result["locked_workspace_members"] = len(metadata["workspace_members"])
        result["local_dependency_roster"] = single.local_dependency_roster(metadata)
        package_ids = {row["name"]: row["id"] for row in metadata["packages"]
                       if row["source"] is None and row["name"] in single.PACKAGES}
        workers, _ = build_artifacts(commands, cargo, target, env, package_ids, archives)
        worker = workers["trnm-worker-agent"]
        result["worker_dev"] = inspect_image(worker, native_directory, clock_directory, artifact_role="ordinary")
        artifacts = output / "artifacts"
        artifacts.mkdir()
        shutil.copyfile(worker, artifacts / "worker-dev")
        tests, selected = build_artifacts(commands, cargo, target, env, package_ids, archives, tests=True)
        result["worker_test_profile"] = inspect_image(worker, native_directory, clock_directory, artifact_role="ordinary")
        shutil.copyfile(worker, artifacts / "worker-test-profile")
        worker_before = single.file_identity(worker)
        test_artifact = json.loads((commands.output / "composition-complete-tests-build-artifacts.json").read_bytes())
        result["integrity_controls"] = integrity_controls(worker, tests["trnm-worker-agent"], native_directory,
            clock_directory, selected, package_ids, target, archives, test_artifact["trnm-worker-agent"])
        for name in SUITES:
            binary = tests[name]
            binary_before = single.file_identity(binary)
            shutil.copyfile(binary, artifacts / name)
            inspection = (inspect_image(binary, native_directory, clock_directory, artifact_role="unit-test") if name == "trnm-worker-agent"
                          else {"artifact": binary_before, "role": "ordinary integration harness"})
            roster = single.retained.test_roster(commands, "composition-" + name, binary, runtime)
            require(roster == reference["suites"][name],
                    "Composition changed the exact complete published test roster: " + name)
            process = commands.run("composition-" + name + "-full-suite",
                [binary, "--test-threads=1", "--format=pretty", "--show-output"],
                env=runtime, cwd=AGENT, timeout=240, succeeds=False, keep_timeout=True)
            observation = single.retained.suite_observation(process.stdout, roster,
                process.returncode, commands.records[-1]["timed_out"])
            require(single.file_identity(binary) == binary_before and single.file_identity(worker) == worker_before,
                    "Actual Worker or complete test executable changed during execution")
            result["suites"][name] = {"roster": roster, "exact_baseline_roster": True,
                                      "inspection": inspection, "execution": observation, "filtered": False}
            save(output / "result.json", result)
        cli = commands.run("composition-actual-task-state-cli",
            [sys.executable, "-B", "-m", "hia.platform.worker_decisions.qualify_clock_composition_v3",
             "--run-cli", worker, "--cli-output", temporary / "state-cli"],
            env=runtime, timeout=180, succeeds=False, keep_timeout=True)
        result["task_state_cli"] = ({"status": "FAIL", "exit_code": cli.returncode}
                                   if cli.returncode else json.loads(cli.stdout))
        require(single.file_identity(worker) == worker_before, "Actual Worker changed during normal CLI cases")
        fixture = clock_observer.prepare(commands, output / "clock-fixture")
        actual_clock = clock_observer.observe(commands, output / "clock-observations",
            tests["trnm-worker-agent"], runtime, "composition", fixture)
        result["clock_observations"] = actual_clock
        result["clock_reference_comparison"] = compare_clock_reference(actual_clock, reference["clock_modes"])
        # The retained audit helper uses selfhost as its profile label; actual
        # combined cfg/features and both profiles are independently proved above.
        actual_audit = audit_cli.observe(commands, output / "audit-cli", worker, runtime, "selfhost")
        result["audit_cli_observations"] = actual_audit
        result["audit_reference_comparison"] = compare_audit_reference(actual_audit, reference["audit_modes"])
        require(single.file_identity(worker) == worker_before,
                "Actual combined Worker changed during audit CLI observations")
        clippy = [cargo, "clippy", "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
                  "-p", "trnm-worker-agent", "--target-dir", target, "--all-targets",
                  "--features", ",".join(FEATURES), "--", "-D", "warnings"]
        result["strict_clippy"] = single.command_gate(commands, "composition-strict-clippy", clippy, env, 600)
        result["fmt"] = single.command_gate(commands, "workspace-rustfmt",
            [cargo, "fmt", "--manifest-path", WORKSPACE / "Cargo.toml", "--all", "--", "--check"], env, 60)
        require(result["strict_clippy"]["status"] == result["fmt"]["status"] == "PASS"
                and all(row["execution"]["status"] == "PASS" for row in result["suites"].values())
                and result["task_state_cli"]["status"] == "PASS"
                and result["task_state_cli"]["processes"] == 25
                and result["task_state_cli"]["internal_parallel_workers"] == 8
                and result["task_state_cli"]["journal_deadline_changed"] is False
                and result["task_state_cli"]["unchanged_cli_cases"] is True
                and result["task_state_cli"]["no_source_splice"] is True
                and result["clock_reference_comparison"]["status"] == "PASS"
                and result["audit_reference_comparison"]["status"] == "PASS",
                "A complete original suite, actual CLI, clock/audit comparison or strict gate failed")
        require(all(row["exit_code"] == 0 and not row["timed_out"] for row in commands.records),
                "Composition contains an unsuccessful actual command")
        result.update(status="PASS", complete_three_suites_executed=True,
                      exact_baseline_test_count=sum(map(len, reference["suites"].values())),
                      native_fallback_used=False, locked_cargo_commands=True,
                      archive_decision_members=14, required_native_objects={"ordinary": 16, "unit-test": 17},
                      actual_task_state_cli_processes=25, internal_parallel_workers=8, journal_lock_deadline_ms=500,
                      actual_clock_observations=52, actual_audit_cli_processes=8,
                      formal_audit_cli_processes=16, runtime_failure_relabelled_as_pass=False)
        result["journal_directory_sync_tests"] = sorted(single.JOURNAL_TESTS)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = sources(reference)
                save(output / "source-after.json", after)
                result["source_unchanged"] = before == after
                result["checkout_after"] = checkout_guard(commands, "after", reference,
                    expected_head=result["checkout_before"]["head"])
                require(before == after, "A composition source or formal reference changed")
                if native_before is not None:
                    native_after, clock_after = legacy.native_inputs(native_directory), single.clock_inputs(clock_directory)
                    save(output / "native-after.json", native_after)
                    save(output / "clock-after.json", clock_after)
                    result["native_artifacts_unchanged"] = native_before == native_after
                    result["clock_inputs_unchanged"] = clock_before == clock_after
                    require(native_before == native_after and clock_before == clock_after,
                            "A published native input changed during composition")
            except Exception as error:
                result.update(status="FAIL", source_failure=repr(error))
        result["commands"] = commands.records
        save(output / "result.json", result)
        os.umask(inherited)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--temporary-dir", type=Path)
    parser.add_argument("--reference-qualification", type=Path)
    parser.add_argument("--reference-report-sha256")
    parser.add_argument("--reference-commit")
    parser.add_argument("--reference-clock-native", type=Path)
    parser.add_argument("--run-cli", type=Path)
    parser.add_argument("--cli-output", type=Path)
    args = parser.parse_args()
    if args.run_cli:
        require(args.cli_output is not None, "Actual CLI evidence path is required")
        frozen_inputs()
        print(json.dumps(legacy.execute_cli(args.run_cli, args.cli_output), sort_keys=True))
    else:
        require(all((args.output, args.target_dir, args.temporary_dir, args.reference_qualification,
                     args.reference_report_sha256, args.reference_commit, args.reference_clock_native)),
                "Actual v5 reference identities, native clock receipt and private output paths are required")
        report = qualify(args.output, args.target_dir, args.temporary_dir, args.reference_qualification,
                         args.reference_report_sha256, args.reference_commit, args.reference_clock_native)
        print(json.dumps({name: report[name] for name in ("schema", "status", "source_unchanged")}, sort_keys=True))
        raise SystemExit(0 if report["status"] == "PASS" else 1)
