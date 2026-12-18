#!/usr/bin/env python3
"""Explicit common readback and checkpoint execution on the V8/V42 Cargo graph.

The four feature axes and all 31 contexts are unchanged. Every selected native
context must execute both common components. Historical V44 scope and results
keep their own identities and cannot qualify this source domain.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[2]
DOCUMENT = "scripts/ci/hia_current_execution_scope_v45.json"
# The implementation may be reviewed before the final carrier is committed.
# An unfrozen draft is refused, including when an old V44 document is supplied.
DOCUMENT_SHA256 = 'd4688ae2b68ad9cb8307bf9d3a4a50290b893db87216cfcb443f373e53ddd158'
SCHEMA = "trnm.generation-current-execution-scope.v45"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.v45"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.v45"
SUCCESS = "CURRENT_V45_ALL_FOUR_FEATURE_COMBINATIONS_WITH_COMMON_READBACK_AND_CHECKPOINT_PASS"
GROUP_SUCCESS = "CURRENT_V45_REQUESTED_CONTEXT_GROUP_WITH_COMMON_READBACK_AND_CHECKPOINT_PASS"
CONTEXT_SUCCESS = "CURRENT_V45_SELECTED_CONTEXT_WITH_COMMON_READBACK_AND_CHECKPOINT_PASS_NOT_FULL_QUALIFICATION"
PROFILE_SUCCESS = "CURRENT_V45_RETAINED_PROFILE_WITH_COMMON_READBACK_AND_CHECKPOINT_PASS"
COMMON_COMPONENTS = ("readback", "checkpoint")
COMMON_COORDINATORS = {
    "readback": {
        "feature": "hia-generation-checked-bulk-fold-native", "entry": "trnm_g44_readback_step",
        "profile": "hia/platform/generation_streaming_readback_v44", "directory": "readback-v44",
        "receipt": "v44-native-build.json", "archive": "libtrnm_generation_readback_v44.a",
        "schema": "trnm.hia.generation-streaming-readback-static.v44",
        "qualification_schema": "trnm.generation-streaming-readback-qualification.v44",
        "qualification_status": "ACTUAL_NATIVE_READBACK_AND_MACHINE_READBACK_PASS", "cases": 60},
    "checkpoint": {
        "feature": "hia-generation-checked-bulk-fold-native", "entry": "trnm_g45_checkpoint_step",
        "profile": "hia/platform/generation_streaming_checkpoint_v45", "directory": "checkpoint-v45",
        "receipt": "v45-native-build.json", "archive": "libtrnm_generation_checkpoint_v45.a",
        "schema": "trnm.hia.generation-streaming-checkpoint-static.v45",
        "qualification_schema": "trnm.generation-streaming-checkpoint-qualification.v45",
        "qualification_status": "ACTUAL_NATIVE_CHECKPOINT_AND_MACHINE_READBACK_PASS", "cases": 96},
}
READER_SOURCES = (DOCUMENT, "scripts/ci/README-hia-current-execution-v45.md",
    "scripts/ci/hia_current_execution_scope_v45.py",
    "scripts/ci/test_hia_current_execution_scope_v45.py",
    "scripts/ci/run_generation_current_consumers_v45.py",
    "scripts/ci/join_generation_current_consumers_v45.py",
    "scripts/ci/test_hia_generation_current_consumers_v45.py",
    "scripts/ci/test_hia_generation_current_join_v45.py",
    "scripts/ci/test_hia_generation_current_observation_v45.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(actual, expected, message):
    require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def ordinary(root, relative):
    require(type(relative) is str and relative and "\\" not in relative
            and not relative.startswith("/")
            and all(part not in ("", ".", "..") for part in relative.split("/")),
            "Noncanonical V45 execution source")
    path = Path(root) / relative
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Linked or nonregular V45 execution source")
    return path.read_bytes()


def document(root=ROOT):
    require(type(DOCUMENT_SHA256) is str and re.fullmatch(r"[0-9a-f]{64}", DOCUMENT_SHA256),
            "V45 execution authority has not been frozen on the final carrier source")
    raw = ordinary(root, DOCUMENT)
    require(identity(raw)["sha256"] == DOCUMENT_SHA256,
            "V45 execution authority differs from its explicit reviewed identity")
    value = json.loads(raw)
    exact(value["schema"], "trnm.generation-current-execution-authority.v45", "Wrong execution authority namespace")
    exact(value["common_components"], list(COMMON_COMPONENTS), "A common component was removed or reordered")
    exact(value["components"], COMMON_COORDINATORS, "A common native component changed")
    return value


def common_tests(kind, root=ROOT):
    require(kind in ("m12", "node"), "Unknown V45 required test library")
    specifications = document(root)["required_common_tests"][kind]
    require(type(specifications) is list and specifications, "Missing common test source roster")
    names = []
    for spec in specifications:
        source = ordinary(root, spec["path"]).decode("utf-8")
        require(re.search(r"#\[\s*ignore(?:\s|\]|=)", source) is None,
                "A required common checkpoint or readback test was ignored")
        declared = re.findall(r"(?m)^\s*#\[test\]\s*\n\s*fn ([A-Za-z_][A-Za-z0-9_]*)\s*\(", source)
        require(len(declared) == source.count("#[test]") and len(declared) == len(set(declared)),
                "Unaccounted or duplicate common test declarations")
        observed = sorted(spec["selector"] + name for name in declared)
        exact(observed, spec["names"], "The complete common checkpoint or readback test roster changed")
        names.extend(observed)
    require(len(names) == len(set(names)), "Common component tests overlap")
    return sorted(names)


def declared_scope(root=ROOT):
    """A source-only declaration; all execution qualification flags stay false."""
    value = document(root)
    return {"schema": SCHEMA, "document": {"path": DOCUMENT, **identity(ordinary(root, DOCUMENT))},
            "cargo_input_schema": value["cargo_input_schema"],
            "cargo_graph_schema": value["cargo_graph_schema"],
            "feature_axes": value["feature_axes"], "unique_contexts": value["unique_contexts"],
            "common_components": value["common_components"], "components": value["components"],
            "required_common_tests": value["required_common_tests"],
            "cargo_authority_sha256": value["cargo_authority_sha256"],
            "retained_execution_sources": value["retained_execution_sources"],
            "source_sha256": value["source_sha256"],
            "reader_sources": {name: identity(ordinary(root, name)) for name in READER_SOURCES},
            "historical_execution_qualifies_current": False,
            "source_controls_are_native_qualification": False,
            "whole_chain_native": False, "production_activation": False}


def capture(source, root=ROOT):
    scope = declared_scope(root)
    require(type(source) is dict and type(source.get("sources")) is dict,
            "V45 scope needs the actual triggering source snapshot")
    for group in ("cargo_authority_sha256", "retained_execution_sources", "source_sha256", "reader_sources"):
        for relative, expected in scope[group].items():
            exact(identity(ordinary(root, relative)), expected,
                  "A V45 execution or unchanged authority source changed: " + relative)
            exact(source["sources"].get(relative), expected,
                  "A V45 execution input was omitted from the actual source interval: " + relative)
    for kind in ("m12", "node"):
        common_tests(kind, root)
    return scope


def admit(observed, root=ROOT):
    exact(observed, declared_scope(root), "Missing, altered or historically relabelled V45 execution scope")


def verify_original_test_profile(profile, kind):
    """Admit the actual original M12, Node and boundary unit-test profiles."""
    require(kind in ("m12", "node", "provider") and type(profile) is dict
            and profile.get("test") is True and profile.get("debug_assertions") is True
            and profile.get("overflow_checks") is True
            and type(profile.get("debuginfo")) is int and profile["debuginfo"] == 2
            and profile.get("opt_level") == ("3" if kind == "node" else "0"),
            "Actual retained library does not use its original complete test profile")


def fresh_components(output, env, source):
    """Execute both actual common producers for the retained V37/V39 profiles."""
    import run_generation_current_consumers_v45 as runner
    require(runner.ROOT == ROOT, "Foreign V45 current consumer reader")
    output = Path(output)
    specifications = document()["components"]
    result = {}
    for role in COMMON_COMPONENTS:
        spec = specifications[role]
        runner.inputs.run(output, "fresh-" + role + "-component-both-backends", [
            runner.sys.executable, "-B", ROOT / spec["profile"] / "qualify.py",
            "--output", output / (role + "-component"), "--compiler", env["HIA_NATIVE_COMPILER"],
            "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]], cwd=ROOT, env=env, timeout=1800)
        observed = json.loads((output / (role + "-component/result.json")).read_bytes())
        runner.check_component(role, observed, source)
        result[role] = observed
    return result


def common_archives(output, target, backend, source, env, prepare_archives, components):
    """Bind both actual Cargo archives to fresh execution and independent readback.

    The caller additionally checks complete text and exact relocations of every
    object in both executed M12/Node ELFs, preserving original refusal controls.
    """
    import run_generation_current_consumers_v45 as runner
    require(runner.ROOT == ROOT and backend in ("direct", "selfhost"), "Foreign or implicit V45 archive scope")
    exact(sorted(components), sorted(COMMON_COMPONENTS), "Both fresh common component executions are required")
    specifications = document()["components"]
    output, target = Path(output), Path(target)
    receipt_roster = {}
    for role in COMMON_COMPONENTS:
        spec = specifications[role]
        runner.check_component(role, components[role], source)
        receipts = sorted(target.glob("debug/build/trnm-generation-prepare-boundary-*/out/"
                                      + spec["directory"] + "/" + spec["receipt"]))
        require(receipts, "Actual Cargo omitted the common " + role + " archive")
        exact(sorted(str(path.parent.parent) for path in receipts),
              sorted(row["cargo_output"] for row in prepare_archives),
              "Common and fold archives came from different actual Cargo invocations")
        receipt_roster[role] = receipts
    reader = runner.module_at("hia.platform.generation_streaming_bulk_fold_v34.qualify_static")
    before = runner.native_reader_inputs(source)
    runner.inputs.save(output / "common-reader-inputs-before.json", before)
    result = {}
    with runner.reader_environment(env):
        for role in COMMON_COMPONENTS:
            component, spec = components[role], specifications[role]
            rows = []
            for index, path in enumerate(receipt_roster[role]):
                directory, actual = path.parent, json.loads(path.read_bytes())
                for key, value in (("schema", spec["schema"]), ("backend", backend), ("public", spec["entry"]),
                                   ("status", "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED"),
                                   ("production_activation", False)):
                    exact(actual.get(key), value, "Common V45 archive scope differs: " + key)
                runner.check_archive_sources(actual, spec["profile"], source)
                fresh = component["backends"][backend]["build"]
                for filename, key in ((role + "-raw.o", "raw_sha256"), (role + ".o", "object_sha256"),
                                      (spec["archive"], "archive_sha256")):
                    exact(runner.ordinary(directory / filename)["sha256"], fresh[key],
                          "Actual common Cargo artifact differs from fresh V45-scope execution")
                for field in ("source_sha256", "producer_sha256"):
                    exact(actual[field], fresh[field], "Common V45 archive source roster differs")
                checked = reader.object_readback(directory, role, spec["entry"],
                    actual["compiler_receipt"], directory / spec["archive"])
                row = {"receipt_path": str(path), "receipt": runner.ordinary(path),
                       "directory": str(directory), "cargo_output": str(directory.parent),
                       "archive": runner.ordinary(directory / spec["archive"]),
                       "object": runner.ordinary(directory / (role + ".o")), "independent_readback": checked}
                runner.inputs.save(output / (role + "-archive-" + str(index) + ".json"), row)
                rows.append(row)
            result[role] = rows
    after = runner.native_reader_inputs(source)
    runner.inputs.save(output / "common-reader-inputs-after.json", after)
    exact(after, before, "Actual common readers changed during archive validation")
    return result
