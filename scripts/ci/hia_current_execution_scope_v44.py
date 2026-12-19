#!/usr/bin/env python3
"""Explicit V44 execution scope above the unchanged V8/V42 Cargo authority.

The four feature axes still define 31 contexts. Readback is an additional
required component of their existing checked-bulk-fold dependency. This source
contract is not an execution receipt and cannot promote a prior V42 result.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[2]
DOCUMENT = "scripts/ci/hia_current_execution_scope_v44.json"
DOCUMENT_SHA256 = "a82c9ce75db7c92e1a22190ffee114f49550cb3a234cc49126dfc0db833c07f9"
SCHEMA = "trnm.generation-current-execution-scope.v44"
REPORT_SCHEMA = "trnm.generation-current-consumers-public-ci.v44"
JOIN_SCHEMA = "trnm.generation-current-consumers-joined.v44"
SUCCESS = "CURRENT_V44_ALL_FOUR_FEATURE_COMBINATIONS_WITH_COMMON_READBACK_PASS"
GROUP_SUCCESS = "CURRENT_V44_REQUESTED_CONTEXT_GROUP_WITH_COMMON_READBACK_PASS"
CONTEXT_SUCCESS = "CURRENT_V44_SELECTED_CONTEXT_WITH_COMMON_READBACK_PASS_NOT_FULL_QUALIFICATION"
PROFILE_SUCCESS = "CURRENT_V44_RETAINED_PROFILE_WITH_COMMON_READBACK_PASS"
READER_SOURCES = (DOCUMENT, "scripts/ci/hia_current_execution_scope_v44.py",
                  "scripts/ci/test_hia_current_execution_scope_v44.py")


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
            "Noncanonical V44 execution source")
    path = Path(root) / relative
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Linked or nonregular V44 execution source")
    return path.read_bytes()


def document(root=ROOT):
    raw = ordinary(root, DOCUMENT)
    require(identity(raw)["sha256"] == DOCUMENT_SHA256,
            "V44 execution authority differs from its explicit reviewed identity")
    return json.loads(raw)


def common_tests(kind, root=ROOT):
    require(kind in ("m12", "node"), "Unknown V44 required test library")
    spec = document(root)["required_common_tests"][kind]
    source = ordinary(root, spec["path"]).decode("utf-8")
    require(re.search(r"#\[\s*ignore(?:\s|\]|=)", source) is None,
            "A required common readback test was ignored")
    declared = re.findall(r"(?m)^\s*#\[test\]\s*\n\s*fn ([A-Za-z_][A-Za-z0-9_]*)\s*\(", source)
    require(len(declared) == source.count("#[test]") and len(declared) == len(set(declared)),
            "Unaccounted or duplicate common readback test declarations")
    names = sorted(spec["selector"] + name for name in declared)
    exact(names, spec["names"], "The exact nine M12 / five Node common readback tests changed")
    return names


def declared_scope(root=ROOT):
    """A source-only declaration; all execution qualification flags stay false."""
    value = document(root)
    return {"schema": SCHEMA, "document": {"path": DOCUMENT,
                **identity(ordinary(root, DOCUMENT))},
            "cargo_input_schema": value["cargo_input_schema"],
            "cargo_graph_schema": value["cargo_graph_schema"],
            "feature_axes": value["feature_axes"], "unique_contexts": value["unique_contexts"],
            "common_component": value["common_component"], "component": value["component"],
            "required_common_tests": value["required_common_tests"],
            "cargo_authority_sha256": value["cargo_authority_sha256"],
            "source_sha256": value["source_sha256"],
            "reader_sources": {name: identity(ordinary(root, name)) for name in READER_SOURCES},
            "historical_execution_qualifies_current": False,
            "source_controls_are_native_qualification": False,
            "whole_chain_native": False, "production_activation": False}


def capture(source, root=ROOT):
    scope = declared_scope(root)
    require(type(source) is dict and type(source.get("sources")) is dict,
            "V44 scope needs the actual triggering source snapshot")
    for group in ("cargo_authority_sha256", "source_sha256", "reader_sources"):
        for relative, expected in scope[group].items():
            exact(identity(ordinary(root, relative)), expected,
                  "A V44 execution or unchanged Cargo authority source changed: " + relative)
            exact(source["sources"].get(relative), expected,
                  "A V44 execution input was omitted from the actual source interval: " + relative)
    for kind in ("m12", "node"):
        common_tests(kind, root)
    return scope


def admit(observed, root=ROOT):
    exact(observed, declared_scope(root),
          "Missing, altered or historically relabelled V44 execution scope")


def fresh_component(output, env, source):
    """Run the actual common producer for the retained current V37/V39 profiles."""
    import run_generation_current_consumers_v42 as runner
    require(runner.ROOT == ROOT, "Foreign V44 current consumer reader")
    output = Path(output)
    spec = document()["component"]
    runner.inputs.run(output, "fresh-readback-component-both-backends", [
        runner.sys.executable, "-B", ROOT / spec["profile"] / "qualify.py",
        "--output", output / "readback-component", "--compiler", env["HIA_NATIVE_COMPILER"],
        "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]], cwd=ROOT, env=env, timeout=1800)
    path = output / "readback-component/result.json"
    observed = json.loads(path.read_bytes())
    runner.check_component("readback", observed, source)
    return observed


def common_archives(output, target, backend, source, env, prepare_archives, component):
    """Bind actual Cargo archives to fresh V44 execution and independent readback.

    The caller also checks every object's complete text and relocations in both
    actually executed M12/Node ELFs, including its original corruption controls.
    """
    import run_generation_current_consumers_v42 as runner
    require(runner.ROOT == ROOT and backend in ("direct", "selfhost"),
            "Foreign or implicit V44 archive scope")
    runner.check_component("readback", component, source)
    output, target = Path(output), Path(target)
    spec = document()["component"]
    receipts = sorted(target.glob("debug/build/trnm-generation-prepare-boundary-*/out/"
                                  + spec["directory"] + "/" + spec["receipt"]))
    require(receipts, "Actual Cargo omitted the common V44 archive")
    exact(sorted(str(path.parent.parent) for path in receipts),
          sorted(row["cargo_output"] for row in prepare_archives),
          "The common readback and fold archives came from different actual Cargo invocations")
    reader = runner.module_at("hia.platform.generation_streaming_bulk_fold_v34.qualify_static")
    before = runner.native_reader_inputs(source)
    runner.inputs.save(output / "readback-reader-inputs-before.json", before)
    result = []
    with runner.reader_environment(env):
        for index, path in enumerate(receipts):
            directory, actual = path.parent, json.loads(path.read_bytes())
            for key, value in (("schema", spec["schema"]), ("backend", backend),
                               ("public", spec["entry"]),
                               ("status", "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED"),
                               ("production_activation", False)):
                exact(actual.get(key), value, "Common V44 archive scope differs: " + key)
            runner.check_archive_sources(actual, spec["profile"], source)
            fresh = component["backends"][backend]["build"]
            for filename, key in (("readback-raw.o", "raw_sha256"), ("readback.o", "object_sha256"),
                                  (spec["archive"], "archive_sha256")):
                exact(runner.ordinary(directory / filename)["sha256"], fresh[key],
                      "Actual common Cargo artifact differs from the fresh V44 execution")
            for field in ("source_sha256", "producer_sha256"):
                exact(actual[field], fresh[field], "Common V44 archive source roster differs")
            checked = reader.object_readback(directory, "readback", spec["entry"],
                actual["compiler_receipt"], directory / spec["archive"])
            row = {"receipt_path": str(path), "receipt": runner.ordinary(path),
                   "directory": str(directory), "cargo_output": str(directory.parent),
                   "archive": runner.ordinary(directory / spec["archive"]),
                   "object": runner.ordinary(directory / "readback.o"),
                   "independent_readback": checked}
            runner.inputs.save(output / ("readback-archive-" + str(index) + ".json"), row)
            result.append(row)
    after = runner.native_reader_inputs(source)
    runner.inputs.save(output / "readback-reader-inputs-after.json", after)
    exact(after, before, "Actual common readback readers changed during archive validation")
    return result
