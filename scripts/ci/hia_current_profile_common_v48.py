#!/usr/bin/env python3
"""Actual common-component execution for the retained V48 profile adapters.

The adapters retain their own original suites and native relocation controls.
This helper adds the two recovery digests, including complete text readback for
Selfhost objects whose internal calls were resolved without link relocations.
"""
from __future__ import annotations

import hashlib
import importlib
import json
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[2]
HELPER = "scripts/ci/hia_current_profile_common_v48.py"
STREAM_COMPONENTS = ("readback", "checkpoint")
DIGEST_COMPONENTS = ("recovery_context", "recovery_checkpoint")
COMMON_COMPONENTS = (*STREAM_COMPONENTS, *DIGEST_COMPONENTS)
FRESH_COMPONENTS = (*STREAM_COMPONENTS, "recovery_digests")
LIBRARIES = ("m12", "node", "provider")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(actual, expected, message):
    require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _runner():
    # Delayed import avoids a scope -> helper -> runner -> scope import cycle.
    runner = importlib.import_module("run_generation_current_consumers_v48")
    require(Path(runner.__file__).resolve(strict=True) ==
            ROOT / "scripts/ci/run_generation_current_consumers_v48.py"
            and runner.ROOT == ROOT, "Foreign V48 current consumer reader")
    exact(list(runner.COMMON_COMPONENTS), list(COMMON_COMPONENTS),
          "The V48 common component roster changed")
    exact(list(runner.DIGEST_COMPONENTS), list(DIGEST_COMPONENTS),
          "The V48 recovery component roster changed")
    return runner


def _bound_helper(source):
    path = ROOT / HELPER
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1, "Noncanonical V48 profile helper")
    require(type(source) is dict and type(source.get("sources")) is dict
            and type(source["sources"].get(HELPER)) is dict,
            "V48 profile helper is missing from the actual source interval")
    observed = identity(path.read_bytes())
    exact(observed, {key: source["sources"][HELPER].get(key) for key in ("bytes", "sha256")},
          "V48 profile helper differs from the triggering source")
    return observed


def _bytes(runner, path):
    before = runner.ordinary(path)
    raw = path.read_bytes()
    exact(identity(raw), before, "Actual artifact changed while being read")
    exact(runner.ordinary(path), before, "Actual artifact changed while being captured")
    return raw


def verify_original_test_profile(profile, kind):
    """Preserve the original M12, Node and boundary unit-test profiles."""
    require(kind in LIBRARIES and type(profile) is dict
            and profile.get("test") is True and profile.get("debug_assertions") is True
            and profile.get("overflow_checks") is True
            and type(profile.get("debuginfo")) is int and profile["debuginfo"] == 2
            and profile.get("opt_level") == ("3" if kind == "node" else "0"),
            "Actual retained library does not use its original complete test profile")


def fresh_components(output, env, source):
    """Execute V44/V45 and both V47 roles through both genuine backends."""
    runner, output = _runner(), Path(output)
    before = _bound_helper(source)
    result = {}
    for role in STREAM_COMPONENTS:
        spec = runner.COORDINATORS[role]
        runner.inputs.run(output, "fresh-" + role + "-component-both-backends", [
            runner.sys.executable, "-B", ROOT / spec["profile"] / "qualify.py",
            "--output", output / (role + "-component"), "--compiler", env["HIA_NATIVE_COMPILER"],
            "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]], cwd=ROOT, env=env, timeout=1800)
        observed = json.loads(_bytes(runner, output / (role + "-component/result.json")))
        runner.check_component(role, observed, source)
        result[role] = observed
    directory = output / "recovery-digests-component"
    runner.inputs.run(output, "fresh-recovery-digests-component-both-backends", [
        runner.sys.executable, "-B", ROOT / "hia/platform/generation_recovery_digests_v47/qualify.py",
        "--output", directory, "--compiler", env["HIA_NATIVE_COMPILER"],
        "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]], cwd=ROOT, env=env, timeout=1800)
    observed = json.loads(_bytes(runner, directory / "result.json"))
    runner.check_digest_component(observed, source)
    runner.check_digest_case_streams(observed, lambda relative: _bytes(runner, directory / relative))
    result["recovery_digests"] = observed
    exact(_bound_helper(source), before, "V48 profile helper changed during component execution")
    return result


def _receipt_roster(runner, target, prepare_archives):
    require(type(prepare_archives) is list and prepare_archives
            and all(type(row) is dict and type(row.get("cargo_output")) is str
                    and Path(row["cargo_output"]).is_absolute() for row in prepare_archives),
            "Actual fold Cargo output roster is missing")
    expected = sorted(row["cargo_output"] for row in prepare_archives)
    require(len(expected) == len(set(expected)), "Actual fold Cargo outputs are duplicated")
    result = {}
    for role in COMMON_COMPONENTS:
        spec = runner.COORDINATORS[role]
        receipts = sorted(Path(target).glob("debug/build/trnm-generation-prepare-boundary-*/out/"
                                           + spec["directory"] + "/" + spec["receipt"]))
        require(receipts, "Actual Cargo omitted the common " + role + " archive")
        exact(sorted(str(path.parent.parent) for path in receipts), expected,
              "Common and fold archives came from different actual Cargo invocations")
        result[role] = receipts
    return result


def common_archives(output, target, backend, source, env, prepare_archives, components):
    """Bind all four real Cargo archives to fresh execution and machine readback."""
    runner, output = _runner(), Path(output)
    require(backend in ("direct", "selfhost"), "An explicit common archive backend is required")
    require(type(components) is dict, "Fresh common components are missing")
    exact(sorted(components), sorted(FRESH_COMPONENTS), "All fresh common executions are required")
    helper_before = _bound_helper(source)
    for role in STREAM_COMPONENTS:
        runner.check_component(role, components[role], source)
    runner.check_digest_component(components["recovery_digests"], source)
    receipts = _receipt_roster(runner, target, prepare_archives)
    fold_reader = runner.module_at("hia.platform.generation_streaming_bulk_fold_v34.qualify_static")
    digest_reader = runner.module_at("hia.platform.generation_recovery_digests_v47.readback")
    before = runner.native_reader_inputs(source)
    runner.inputs.save(output / "common-reader-inputs-before.json", before)
    result, captured = {}, {}
    with runner.reader_environment(env):
        for role in COMMON_COMPONENTS:
            spec, rows = runner.COORDINATORS[role], []
            stem = runner.object_stem(role)
            for index, path in enumerate(receipts[role]):
                directory = path.parent
                names = (spec["receipt"], stem + "-raw.o", stem + ".o", spec["archive"])
                actual_bytes = {name: _bytes(runner, directory / name) for name in names}
                captured.update({directory / name: raw for name, raw in actual_bytes.items()})
                actual = json.loads(actual_bytes[spec["receipt"]])
                for key, value in (("schema", spec["schema"]), ("backend", backend), ("public", spec["entry"]),
                                   ("status", "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED"),
                                   ("production_activation", False)):
                    exact(actual.get(key), value, "Common V48 archive scope differs: " + key)
                if role in DIGEST_COMPONENTS:
                    fresh = runner.check_digest_archive(actual, components["recovery_digests"],
                                                        source, directory, backend, role)
                    for name, key in ((stem + "-raw.o", "raw_identity"), (stem + ".o", "object_identity"),
                                      (spec["archive"], "archive_identity")):
                        exact(identity(actual_bytes[name]), fresh[key],
                              "Actual common recovery artifact differs from fresh execution")
                    kwargs = {} if backend == "direct" else {
                        "compiler": env["TRNM_HIA_PREPARE_COMPILER"],
                        "compiler_sha256": env["TRNM_HIA_PREPARE_COMPILER_SHA256"]}
                    checked = digest_reader.archive(ROOT, directory, output / (role + "-readback-" + str(index)),
                                                    backend, stem, **kwargs)
                    runner.check_digest_archive_readback(checked, source, backend, role, before)
                    runner.check_digest_readback_artifacts(checked, role, actual_bytes)
                else:
                    runner.check_archive_sources(actual, spec["profile"], source)
                    fresh = components[role]["backends"][backend]["build"]
                    for name, key in ((stem + "-raw.o", "raw_sha256"), (stem + ".o", "object_sha256"),
                                      (spec["archive"], "archive_sha256")):
                        exact(identity(actual_bytes[name])["sha256"], fresh[key],
                              "Actual common Cargo artifact differs from fresh execution")
                    for field in ("source_sha256", "producer_sha256"):
                        exact(actual[field], fresh[field], "Common archive source roster differs")
                    checked = fold_reader.object_readback(directory, stem, spec["entry"],
                                                          actual["compiler_receipt"], directory / spec["archive"])
                row = {"receipt_path": str(path), "receipt": identity(actual_bytes[spec["receipt"]]),
                       "directory": str(directory), "cargo_output": str(directory.parent),
                       "raw_object": identity(actual_bytes[stem + "-raw.o"]),
                       "object": identity(actual_bytes[stem + ".o"]),
                       "archive": identity(actual_bytes[spec["archive"]]), "independent_readback": checked}
                runner.inputs.save(output / (role + "-archive-" + str(index) + ".json"), row)
                rows.append(row)
            result[role] = rows
    for path, raw in captured.items():
        exact(identity(_bytes(runner, path)), identity(raw), "Common Cargo artifact changed during readback")
    after = runner.native_reader_inputs(source)
    runner.inputs.save(output / "common-reader-inputs-after.json", after)
    exact(after, before, "Actual common readers changed during archive validation")
    exact(_bound_helper(source), helper_before, "V48 profile helper changed during archive validation")
    return result


def _recovery_objects(runner, archives):
    require(type(archives) is dict, "Actual common archives are missing")
    exact(sorted(archives), sorted(COMMON_COMPONENTS), "All common archive rosters are required")
    rosters = {}
    for role, rows in archives.items():
        require(type(rows) is list and rows and all(type(row) is dict
                and type(row.get("cargo_output")) is str for row in rows),
                "A common archive roster is missing")
        rosters[role] = sorted(row["cargo_output"] for row in rows)
        require(len(rosters[role]) == len(set(rosters[role])), "A common Cargo output is duplicated")
    for role in COMMON_COMPONENTS:
        exact(rosters[role], rosters["readback"], "Common roles use different actual Cargo outputs")
    objects, captured = {}, {}
    for role in DIGEST_COMPONENTS:
        spec, stem = runner.COORDINATORS[role], runner.object_stem(role)
        for row in archives[role]:
            directory = Path(row["directory"])
            require(directory.is_absolute() and directory == Path(row["cargo_output"]) / spec["directory"]
                    and row["receipt_path"] == str(directory / spec["receipt"]),
                    "Recovery archive is detached from its actual Cargo output")
            checked = row["independent_readback"]
            require(checked.get("status") == "PASS" and checked.get("role") == stem
                    and checked.get("artifact_directory") == str(directory)
                    and checked.get("recorded_producer_directory") == str(directory),
                    "Recovery archive lacks its actual directory readback")
            names = ((spec["receipt"], "receipt"), (stem + "-raw.o", "raw_object"),
                     (stem + ".o", "object"), (spec["archive"], "archive"))
            exact(sorted(checked["artifacts"]), sorted(name for name, _ in names),
                  "Recovery readback artifact roster changed")
            for name, field in names:
                path = directory / name
                raw = _bytes(runner, path)
                observed = identity(raw)
                exact(observed, row[field], "Actual recovery artifact changed before linked readback")
                exact(observed, checked["artifacts"][name], "Recovery artifact differs from independent readback")
                captured[path] = observed
                if field == "object":
                    if stem in objects:
                        require(objects[stem] == raw, "Cargo invocations supplied different recovery objects")
                    objects[stem] = raw
    return objects, captured


def _native_roster(runner, reader, raw, kind, permitted):
    linked = reader.link_readback.Image(raw, 3)
    definitions = [row for rows in linked.tables.values() for row in rows
                   if row[2] and runner.native_entry(row[0])]
    actual = {row[0] for row in definitions}
    require(actual <= permitted and all(row[1] == 18 for row in definitions),
            "Actual library contains an unselected or nonglobal native function")
    required = ({runner.COORDINATORS[role]["entry"] for role in DIGEST_COMPONENTS}
                if kind == "provider" else permitted)
    require(required <= actual, "Actual library omitted a required native function")


def linked_recovery(context, suites, archives, permitted):
    """Read both complete digest texts in each exact executed library ELF."""
    runner, context = _runner(), Path(context)
    require(type(suites) is dict, "Actual library suites are missing")
    exact(sorted(suites), sorted(LIBRARIES), "M12, Node and boundary executions are all required")
    require(type(permitted) in (set, frozenset) and permitted
            and all(type(name) is str and runner.native_entry(name) for name in permitted)
            and {runner.COORDINATORS[role]["entry"] for role in DIGEST_COMPONENTS} <= permitted,
            "The explicit admitted native entry roster must include both recovery digests")
    objects, captured = _recovery_objects(runner, archives)
    reader = runner.module_at("hia.platform.generation_recovery_digests_v47.readback")
    result = {}
    for kind in LIBRARIES:
        suite = suites[kind]
        executable = Path(suite["executable"])
        exact(runner.ordinary(executable), suite["identity"], "Executed library changed before recovery readback")
        raw = _bytes(runner, executable)
        exact(identity(raw), suite["identity"], "Recovery reader received another library image")
        reader.require_executable(raw)
        _native_roster(runner, reader, raw, kind, permitted)
        observed = reader.linked_image(raw, objects)
        exact(observed["image"], suite["identity"], "Recovery readback image differs from the executed library")
        require(len(observed["rejected_data_controls"]) == 6
                and all(row.get("rejected") is True for row in observed["rejected_data_controls"])
                and observed["altered_images_executed"] is False
                and observed["consumer_executed_by_this_reader"] is False
                and observed["rust_rebuilt"] is False,
                "Recovery linked-image refusal controls are incomplete or overclaimed")
        exact(runner.ordinary(executable), suite["identity"], "Executed library changed during recovery readback")
        result[kind] = {"executable": str(executable), "identity": suite["identity"],
                        "linked_image": observed, "executed_by_this_reader": False}
    for path, expected in captured.items():
        exact(runner.ordinary(path), expected, "Recovery Cargo artifact changed during linked readback")
    runner.inputs.save(context / "linked-recovery-readback.json", result)
    return result
