"""Current-source ARM publication for the Executor scheduling source transition.

Admission requires the independent, frozen executor source-history
contract and its real committed V61 parent.  This module never creates a
historical commit or treats an old qualification as a new native execution.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import traceback

from hia.platform.worker_proc_arm_source_v1 import publish as arm
from hia.platform.worker_collector_aarch64_v1 import distance as journal_distance
from hia.platform.worker_ingress_flush_update_aarch64_v1 import cargo as flush

ROOT = Path(__file__).resolve().parents[3]
LOADED = Path(__file__).read_bytes()
HERE = "hia/platform/executor_schedule_arm_source_v1/"
MODULE = "hia.platform.executor_schedule_arm_source_v1.publish"
OWN = (HERE + "publish.py", HERE + "README.md",
       "hia/tests/test_executor_schedule_arm_source_publication.py")
SHARED = (
    "hia/platform/executor_schedule_source_v1/source_history.py",
    "hia/platform/executor_schedule_source_v1/source-transition.json",
    "hia/platform/executor_schedule_source_v1/publish.py",
    "hia/platform/executor_schedule_source_v1/README.md",
    "hia/tests/test_executor_schedule_source_publication.py",
)
OWNER_PATHS = (
    "trillionnium/crates/trnm-executor/Cargo.toml",
    "trillionnium/crates/trnm-executor/src/lib.rs",
)
ABSENT_PATHS = (
    "trillionnium/crates/trnm-executor/build.rs",
    "trillionnium/crates/trnm-executor/build_schedule_native.rs",
    "trillionnium/crates/trnm-executor/src/schedule_native.rs",
)
AFFECTED = ("ack", "log", "flush")
JOURNAL = ("ack", "log")
JOURNAL_FILES = tuple(sorted(
    prefix + name
    for profile in JOURNAL
    for prefix, *names in (arm.PROFILES[profile],)
    for name in names
))
CHANGED_FILES = tuple(sorted(
    prefix + name
    for profile in AFFECTED
    for prefix, *names in (arm.PROFILES[profile],)
    for name in names
))
PRESERVED_FILES = tuple(sorted(set(arm.OUTPUTS) - set(CHANGED_FILES)))
FIELD = "executor_schedule_current_arm_source"
SCHEMA = "trnm.executor-schedule-current-arm-source.v1"
EXECUTION_VIEW = "exact-executor-parent-then-worker-three-owner-files"


def admitted(root):
    from hia.platform.executor_schedule_source_v1 import source_history as history
    from hia.platform.executor_schedule_native_v1 import publish as schedule
    from hia.platform.worker_proc_source_v1 import source_history as worker_history
    root = Path(root)
    arm.need(arm.read(ROOT / HERE / "publish.py")[0] == LOADED, "loaded Executor ARM publisher changed")
    arm.need(root.is_absolute() and root.resolve(strict=True) == root
             and root == ROOT == arm.ROOT == arm.closure.ROOT == schedule.ROOT,
             "canonical single current Executor ARM source root")
    value = history.contract(root)
    arm.need(set(value) == {"schema", "parent_commit", "parent_tree", "files",
                            "absent_in_parent", "original_publishers"}
             and tuple(history.PATHS) == OWNER_PATHS
             and tuple(value["files"]) == OWNER_PATHS
             and tuple(history.absent_paths(value)) == ABSENT_PATHS
             and set(value["absent_in_parent"]) == set(ABSENT_PATHS),
             "exact two Executor owner leaves and three historical absences")
    schedule.verify_existing(root)
    worker = worker_history.contract(root)
    return history, schedule, worker_history, value, worker


def parent_file(root, parent, name):
    arm.name(name)
    arm.need(re.fullmatch("[0-9a-f]{40}", parent) is not None,
             "real complete Git parent identity")
    entry = arm.git(root, "ls-tree", "-z", parent, "--", name)
    arm.need(entry.endswith(b"\0") and entry.count(b"\0") == 1,
             "one exact historical Git leaf: " + name)
    metadata, filename = entry[:-1].split(b"\t", 1)
    mode, kind, oid = metadata.decode("ascii").split(" ")
    arm.need(filename.decode("utf-8") == name and kind == "blob"
             and mode in ("100644", "100755")
             and re.fullmatch("[0-9a-f]{40}", oid) is not None,
             "historical ordinary Git file and mode")
    raw = arm.git(root, "cat-file", "blob", oid)
    arm.need(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == oid,
             "complete historical Git blob identity")
    return raw, int(mode[-3:], 8), oid


def predecessor(root, value):
    """Derive original rosters and all 30 outputs from the real fixed Git tree."""
    parent = value["parent_commit"]
    tree = arm.git(root, "rev-parse", parent + "^{tree}").decode().strip()
    arm.need(tree == value["parent_tree"], "actual committed predecessor tree")
    for name in arm.OWN:
        raw, mode, unused = parent_file(root, parent, name)
        arm.need(arm.read(root / name) == (raw, mode),
                 "the original ARM publisher and controls remain unchanged")
    files, records, manifests = {}, {}, {}
    for name in arm.OUTPUTS:
        raw, mode, oid = parent_file(root, parent, name)
        arm.need(mode == 0o644, "canonical historical ARM output mode")
        files[name] = raw
        records[name] = {"identity": arm.identity(raw), "mode": mode, "git_blob": oid}
    for profile in arm.ORDER:
        prefix, manifest, encoded_name, binding, *scripts = arm.PROFILES[profile]
        raw = files[prefix + manifest]
        current = arm.decode(raw)
        arm.need(arm.encoded(current) == raw and FIELD not in current,
                 "canonical original ARM predecessor without this successor")
        arm.check_source_roster(profile, current["sources"])
        arm.validate_archive(profile, current, files[prefix + encoded_name],
                             files[prefix + encoded_name])
        arm.need(files[prefix + binding] == arm.typed(profile, current, raw, files),
                 "actual historical complete typed ARM binding")
        manifests[profile] = current
    arm.need(len(files) == 30 and len(CHANGED_FILES) == 10
             and len(PRESERVED_FILES) == 20 and len(JOURNAL_FILES) == 7,
             "exact three affected and six preserved ARM carrier rosters")
    return files, records, manifests


def physical_inputs(root, captured, schedule):
    names = set(OWN) | set(SHARED) | set(schedule.source_names(root))
    names.update(schedule.OUTPUTS)
    names, imported = arm.closure.python_inputs(names)
    arm.need(set(names).issubset(captured)
             and all(arm.read(root / name)[0] == raw for name, raw in imported.items()),
             "complete unchanged Executor ARM publisher import closure")
    arm.need(not set(names).intersection(arm.OUTPUTS)
             and not any(name.startswith(arm.NODE_NATIVE) for name in names),
             "native generated ARM and Node outputs cannot enter the new input closure")
    return set(names)


def expected_sources(profile, prior, extra):
    arm.check_source_roster(profile, prior[profile]["sources"])
    return set(prior[profile]["sources"]) | set(extra)


def private_view(root, destination, captured, value, history):
    """Create a private copy with two exact inverses and three actual absences."""
    destination = arm.fresh(destination, root)
    destination.mkdir(parents=True, mode=0o700)
    absent = set(history.absent_paths(value))
    changed = {}
    for name, expected in captured.items():
        raw, mode = arm.read(root / name)
        arm.need({**arm.identity(raw), "mode": mode} == expected,
                 "current input changed before Executor private copy")
        if name in absent:
            arm.need(arm.identity(raw) == value["absent_in_parent"][name],
                     "complete excluded new Rust source")
            continue
        body = history.inverse(name, raw, value) if name in history.PATHS else raw
        arm.put(destination / name, body, mode)
        if body != raw:
            changed[name] = {"physical": arm.identity(raw), "prior": arm.identity(body), "mode": mode}
    arm.need(set(changed) == set(OWNER_PATHS), "exactly two Executor source inverses")
    arm.git(destination, "init", "-q", "-b", "feature/chain-hia-native")
    origin = arm.git(root, "remote", "get-url", "origin").decode().strip()
    arm.git(destination, "remote", "add", "origin", origin)
    objects = Path(arm.git(root, "rev-parse", "--git-path", "objects").decode().strip())
    if not objects.is_absolute():
        objects = root / objects
    objects = objects.resolve(strict=True)
    arm.put(destination / ".git/objects/info/alternates", (str(objects) + "\n").encode())
    head = arm.git(root, "rev-parse", "HEAD").decode().strip()
    arm.need(re.fullmatch("[0-9a-f]{40}", head) is not None, "actual physical Git HEAD")
    arm.git(destination, "update-ref", "refs/heads/feature/chain-hia-native", head)
    verify_private(root, destination, captured, value, history)
    arm.unchanged(root, captured)
    return {"source_head": head, "source_objects": str(objects), "overrides": changed,
            "excluded_new_files": {name: captured[name] for name in sorted(absent)},
            "source_files": len(captured) - len(absent), "new_git_commit_created": False,
            "cargo_auto_discovered_build_rs_absent": True}


def verify_private(root, view, captured, value, history):
    absent = set(history.absent_paths(value))
    history.verify_private(view, value)
    for name, expected in captured.items():
        raw, mode = arm.read(root / name)
        arm.need({**arm.identity(raw), "mode": mode} == expected,
                 "physical source interval changed while checking the Executor view")
        if name in absent:
            arm.need(not os.path.lexists(view / name), "historically absent Rust file appeared")
            continue
        body = history.inverse(name, raw, value) if name in history.PATHS else raw
        arm.need(arm.read(view / name) == (body, mode), "unexpected Executor private-view delta")
    arm.need(set(arm.materialized_sources(view)) == set(captured) - absent,
             "private source namespace differs beyond the three admitted absences")


def reference_shape(value):
    arm.need(isinstance(value, dict) and set(value) == {"path", "bytes", "sha256", "mode"}
             and isinstance(value["path"], str) and Path(value["path"]).is_absolute()
             and ".." not in Path(value["path"]).parts
             and type(value["bytes"]) is int and 0 < value["bytes"] < 134217728
             and value["mode"] == 0o644
             and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
             "complete immutable native evidence reference")


def source_proof(root, profile, value, worker, records, prior, raw, original,
                 rows, captured, evidence):
    prefix, manifest, *_ = arm.PROFILES[profile]
    return {
        "schema": SCHEMA,
        "parent_commit": value["parent_commit"], "parent_tree": value["parent_tree"],
        "exact_executor_transition": arm.identity(arm.encoded(value)),
        "exact_worker_transition": arm.identity(arm.encoded(worker)),
        "predecessor_manifest": records[prefix + manifest],
        "predecessor_source_map": arm.identity(arm.encoded(prior[profile]["sources"])),
        "historical_proc_source_binding": arm.identity(arm.encoded(prior[profile][arm.FIELD])),
        "actual_native_manifest": arm.identity(raw),
        "actual_native_source_map": arm.identity(arm.encoded(original["sources"])),
        "physical_current_source_map": arm.identity(arm.encoded(rows)),
        "publisher": {"path": HERE + "publish.py", **captured[HERE + "publish.py"]},
        "native_evidence": evidence,
        "source_execution_view": EXECUTION_VIEW,
        "original_producers_or_readers_changed": False,
        "historical_results_used_as_current_qualification": False,
        "native_archive_bytes_unchanged": True,
        "ordinary_current_arm_worker_executed": False,
        "executor_schedule_arm_implementation_qualified": False,
    }


def validate_current(root, files, captured, extra, value, worker, historical, records, prior):
    """Validate all current bytes using independent, committed predecessor rosters."""
    arm.need(set(files) == set(arm.OUTPUTS) and all(isinstance(raw, bytes) for raw in files.values()),
             "complete current nine-carrier byte roster")
    arm.need(all(files[name] == historical[name] for name in PRESERVED_FILES),
             "one of six unrelated ARM carriers changed")
    sources, seen = {}, set()
    for profile in arm.ORDER:
        prefix, manifest, encoded_name, binding, *scripts = arm.PROFILES[profile]
        raw = files[prefix + manifest]
        current = arm.decode(raw)
        arm.need(arm.encoded(current) == raw and current["target"] == "aarch64-unknown-linux-gnu"
                 and current["profile"] == "aarch64-direct", "canonical current ARM profile")
        arm.validate_archive(profile, current, files[prefix + encoded_name], historical[prefix + encoded_name])
        if profile in AFFECTED:
            arm.need(set(current["sources"]) == expected_sources(profile, prior, extra),
                     "complete independent Executor ARM source-name roster: " + profile)
            proof = current[FIELD]
            required = {
                "schema", "parent_commit", "parent_tree", "exact_executor_transition", "exact_worker_transition",
                "predecessor_manifest", "predecessor_source_map", "historical_proc_source_binding",
                "actual_native_manifest", "actual_native_source_map", "physical_current_source_map", "publisher",
                "native_evidence", "source_execution_view", "original_producers_or_readers_changed",
                "historical_results_used_as_current_qualification", "native_archive_bytes_unchanged",
                "ordinary_current_arm_worker_executed", "executor_schedule_arm_implementation_qualified",
            }
            arm.need(set(proof) == required and proof["schema"] == SCHEMA
                     and proof["parent_commit"] == value["parent_commit"]
                     and proof["parent_tree"] == value["parent_tree"]
                     and proof["exact_executor_transition"] == arm.identity(arm.encoded(value))
                     and proof["exact_worker_transition"] == arm.identity(arm.encoded(worker))
                     and proof["predecessor_manifest"] == records[prefix + manifest]
                     and proof["predecessor_source_map"] == arm.identity(arm.encoded(prior[profile]["sources"]))
                     and current[arm.FIELD] == prior[profile][arm.FIELD]
                     and proof["historical_proc_source_binding"] == arm.identity(arm.encoded(prior[profile][arm.FIELD]))
                     and proof["physical_current_source_map"] == arm.identity(arm.encoded(current["sources"]))
                     and proof["publisher"] == {"path": HERE + "publish.py", **captured[HERE + "publish.py"]}
                     and proof["source_execution_view"] == EXECUTION_VIEW
                     and proof["original_producers_or_readers_changed"] is False
                     and proof["historical_results_used_as_current_qualification"] is False
                     and proof["native_archive_bytes_unchanged"] is True
                     and proof["ordinary_current_arm_worker_executed"] is False
                     and proof["executor_schedule_arm_implementation_qualified"] is False,
                     "complete Executor ARM source transition proof")
            for field in ("actual_native_manifest", "actual_native_source_map"):
                item = proof[field]
                arm.need(set(item) == {"bytes", "sha256"} and type(item["bytes"]) is int
                         and 0 < item["bytes"] < 134217728
                         and re.fullmatch("[0-9a-f]{64}", item["sha256"]) is not None,
                         "complete native publication evidence identity")
            reference_shape(proof["native_evidence"])
        else:
            arm.need(raw == historical[prefix + manifest] and FIELD not in current,
                     "preserved carrier metadata changed")
        arm.need(files[prefix + binding] == arm.typed(profile, current, raw, files),
                 "actual complete original ARM typed binding")
        for name, expected in current["sources"].items():
            arm.name(name)
            arm.need(not name.startswith(arm.NODE_NATIVE), "Node output in ARM source closure")
            if name in files:
                arm.need(name in seen, "nonpreceding generated ARM input")
                actual = {**arm.identity(files[name]), "mode": 0o644}
            else:
                arm.need(name in captured, "uncaptured current ARM input")
                actual = arm.pin(root / name)
                arm.need(actual == captured[name], "current source changed during ARM validation")
                arm.need(name not in sources or sources[name] == actual, "inconsistent current source union")
                sources[name] = actual
            arm.need(actual == arm.source_pin(profile, expected), "complete current ARM source bytes or mode differ: " + name)
        if scripts:
            script = files[prefix + scripts[0]]
            expected = arm.identity(script) if profile == "snapshot" else {"path": prefix + scripts[0], **arm.identity(script)}
            arm.need(current["linker_script"] == expected, "complete original ARM linker script")
        if profile == "log":
            ack_prefix, ack_manifest, *_ = arm.PROFILES["ack"]
            ack_raw = files[ack_prefix + ack_manifest]
            ack = arm.decode(ack_raw)
            arm.need(all(current["shared_ack"][key] == expected for key, expected in
                         (("manifest", arm.identity(ack_raw)), ("archive", ack["archive"]),
                          ("reader", ack["reader"]), ("linker_script", ack["linker_script"]))),
                     "exact current Log-to-Ack dependency")
        seen.update(prefix + name for name in arm.PROFILES[profile][1:])
    arm.need(set(extra).issubset(sources), "complete new Executor ARM source closure")
    return {
        "sources": {name: {key: row[key] for key in ("bytes", "sha256")} for name, row in sorted(sources.items())},
        "source_modes": {name: row["mode"] for name, row in sorted(sources.items())},
        "outputs": {name: arm.identity(raw) for name, raw in sorted(files.items())},
        "output_modes": {name: 0o644 for name in sorted(files)},
        "carrier_count": 9, "file_count": 30, "regenerated_carriers": list(AFFECTED),
        "regenerated_file_count": 10, "preserved_file_count": 20,
        "ordinary_current_arm_worker_executed": False,
        "executor_schedule_arm_implementation_qualified": False,
        "execution_repeated_by_this_verification": False,
    }


def verify_existing(root=ROOT):
    history, schedule, worker_history, value, worker = admitted(root)
    historical, records, prior = predecessor(root, value)
    captured = arm.materialized_sources(root)
    extra = physical_inputs(root, captured, schedule)
    before = {name: arm.read(root / name) for name in arm.OUTPUTS}
    arm.need(all(mode == 0o644 for unused, mode in before.values()), "canonical current ARM modes")
    files = {name: raw for name, (raw, unused) in before.items()}
    verified = validate_current(root, files, captured, extra, value, worker, historical, records, prior)
    arm.unchanged(root, captured)
    arm.need(history.contract(root) == value and worker_history.contract(root) == worker
             and all(arm.read(root / name) == row for name, row in before.items()),
             "complete current Executor ARM verification interval")
    schedule.verify_existing(root)
    return verified


def rebind(production, baseline, captured, extra, value, worker, historical, records, prior, evidence):
    result = arm.decode(arm.read(production / "result.json")[0])
    arm.need(result["status"] == "THREE_ORIGINAL_ARM_NATIVE_PIPELINES_EXECUTED"
             and set(result["files"]) == set(CHANGED_FILES), "actual complete three-carrier native result")
    original_files = {name: arm.read(production / "publication" / name) for name in CHANGED_FILES}
    arm.need(all(mode == 0o644 and arm.identity(raw) == result["files"][name]
                 for name, (raw, mode) in original_files.items()), "actual native products changed")
    files = dict(historical)
    for profile in AFFECTED:
        prefix, manifest, encoded_name, binding, *scripts = arm.PROFILES[profile]
        raw = original_files[prefix + manifest][0]
        original = arm.decode(raw)
        arm.validate_archive(profile, original, original_files[prefix + encoded_name][0],
                             historical[prefix + encoded_name])
        expected = expected_sources(profile, prior, extra)
        arm.need(set(original["sources"]).issubset(expected),
                 "unadmitted new source in retained native producer output")
        current = copy.deepcopy(original)
        rows = {}
        for name in sorted(expected):
            if name in arm.OUTPUTS:
                arm.need(name in {p + f for earlier in AFFECTED[:AFFECTED.index(profile)]
                                   for p, *fs in (arm.PROFILES[earlier],) for f in fs},
                         "three-carrier generated dependency must precede its consumer")
                body, mode = files[name], 0o644
            else:
                body, mode = arm.read(ROOT / name)
                arm.need({**arm.identity(body), "mode": mode} == captured[name],
                         "physical Executor source changed during rebind")
            rows[name] = arm.source_row(profile, body, mode)
        current["sources"] = rows
        current[arm.FIELD] = copy.deepcopy(prior[profile][arm.FIELD])
        current[FIELD] = source_proof(ROOT, profile, value, worker, records, prior, raw, original,
                                     rows, captured, evidence)
        for name in (encoded_name, *scripts):
            files[prefix + name] = original_files[prefix + name][0]
        if profile == "log":
            ack_prefix, ack_manifest, *_ = arm.PROFILES["ack"]
            ack_raw = files[ack_prefix + ack_manifest]
            ack = arm.decode(ack_raw)
            current["shared_ack"].update(manifest=arm.identity(ack_raw), archive=ack["archive"],
                                         reader=ack["reader"], linker_script=ack["linker_script"])
        files[prefix + manifest] = arm.encoded(current)
        files[prefix + binding] = arm.typed(profile, current, files[prefix + manifest], files)
    validate_current(ROOT, files, captured, extra, value, worker, historical, records, prior)
    arm.need(all(arm.read(production / "publication" / name) == row for name, row in original_files.items()),
             "native product interval changed while rebinding")
    return files


def install_changed(root, files, baseline, captured, validate):
    """Replace only ten owned outputs; restore every still-owned output on failure."""
    arm.need(set(files) == set(baseline) == set(arm.OUTPUTS)
             and all(files[name] == baseline[name][0] for name in PRESERVED_FILES),
             "exact ten-file update with twenty unrelated outputs preserved")
    staged, owners, temporaries, installed = {}, {}, {}, []

    def stage(path, raw, mode, prefix):
        descriptor, temporary = tempfile.mkstemp(prefix=prefix, dir=path.parent)
        temporary = Path(temporary)
        info = os.fstat(descriptor)
        temporaries[temporary] = (info.st_dev, info.st_ino)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        arm.need(arm.read(temporary) == (raw, mode), "complete Executor ARM temporary")
        return temporary

    def owned(name):
        observed = (root / name).lstat()
        return ((observed.st_dev, observed.st_ino) == owners[name]
                and arm.read(root / name) == (files[name], 0o644))

    try:
        arm.unchanged(root, captured)
        arm.need(all(arm.read(root / name) == row for name, row in baseline.items()),
                 "ARM output changed before ten-file install")
        for name in CHANGED_FILES:
            destination = root / name
            arm.need(destination.parent.resolve(strict=True) == destination.parent,
                     "canonical Executor ARM destination")
            staged[name] = stage(destination, files[name], 0o644, ".m06-arm-")
            owners[name] = temporaries[staged[name]]
        arm.unchanged(root, captured)
        for name in CHANGED_FILES:
            arm.need(arm.read(root / name) == baseline[name], "ARM destination changed during install")
            os.replace(staged[name], root / name)
            installed.append(name)
        arm.need(all(owned(name) for name in CHANGED_FILES), "all ten installed output identities")
        arm.unchanged(root, captured, except_names=CHANGED_FILES)
        validate()
        arm.unchanged(root, captured, except_names=CHANGED_FILES)
        arm.need(all(owned(name) for name in CHANGED_FILES), "final verified output ownership interval")
    except BaseException as failure:
        conflicts = []
        for name in reversed(installed):
            try:
                arm.need(owned(name), "refusing rollback over changed Executor ARM output")
                temporary = stage(root / name, baseline[name][0], baseline[name][1], ".m06-arm-rollback-")
                arm.need(owned(name), "rollback target changed while staging")
                os.replace(temporary, root / name)
                arm.need(arm.read(root / name) == baseline[name], "Executor ARM rollback readback")
            except (OSError, ValueError) as error:
                conflicts.append({"path": name, "error": repr(error)})
        if conflicts:
            failure.add_note("Executor ARM rollback conflicts preserved: " + json.dumps(conflicts, sort_keys=True))
        raise
    finally:
        for temporary, owner in temporaries.items():
            try:
                observed = temporary.lstat()
            except FileNotFoundError:
                continue
            if (observed.st_dev, observed.st_ino) == owner:
                temporary.unlink()

def native_products(view, output, compiler, rust_bin, commands):
    """Execute original journal and Flush code, preserving the complete gates."""
    view, output = Path(view), Path(output)
    arm.need(arm.read(ROOT / HERE / "publish.py")[0] == LOADED, "loaded private ARM publisher changed")
    arm.need(view == ROOT == arm.ROOT == arm.retained.ROOT,
             "native pipeline must import from its admitted private view")
    arm.need(len(JOURNAL_FILES) == 7 and len(CHANGED_FILES) == 10,
             "three affected ARM carriers have ten exact output files")
    arm.retained.s.native()
    arm.retained.semantic.check_environment(view, commands.environment)
    output = arm.fresh(output, view)
    output.mkdir(parents=True, mode=0o700)
    initial = arm.materialized_sources(view)
    baseline_all = {name: arm.read(view / name) for name in arm.OUTPUTS}
    prefix = "hia.platform.worker_collector_aarch64_v1."
    emission, matrix = output / "journal-emission", output / "journal-matrix"
    original_view, originals = output / "original-view", output / "original-references"
    semantics, distance = output / "journal-semantic", output / "journal-distance"

    commands.module("m06-journal-emission", prefix + "emit",
                    ["--output", emission, "--compiler", compiler], cwd=view)
    emitted_raw = arm.decode(arm.read(emission / "result.json")[0])
    commands.module("m06-journal-matrix", prefix + "matrix",
                    ["--output", matrix, "--emission", emission / "result.json"], cwd=view)
    commands.module("m06-original-view", prefix + "original",
                    ["--prepare-view", original_view], cwd=view)
    commands.module("m06-original-references", prefix + "original",
                    ["--output", originals, "--rust-bin", rust_bin,
                     "--clock-fixture", emitted_raw["clock_fixture"]["path"]], cwd=original_view)
    mapping = arm.decode(arm.read(matrix / "semantic-inputs-without-reference.json")[0])
    mapping["original_result"] = str(originals / "result.json")
    arm.put(output / "semantic-inputs.json", arm.encoded(mapping))
    commands.module("m06-journal-semantics", prefix + "semantic",
                    ["--output", semantics, "--inputs", output / "semantic-inputs.json"], cwd=view)
    objects = {key: emitted_raw["objects"][key]["path"] for key in journal_distance.owner.MEMBERS}
    arm.need(len(objects) == 6, "complete original six-object linker-distance roster")
    arm.put(output / "distance-inputs.json", arm.encoded(objects))
    commands.module("m06-journal-distance", prefix + "distance",
                    ["--output", distance, "--objects", output / "distance-inputs.json",
                     "--image", emitted_raw["reader"]["path"],
                     "--archive", emitted_raw["ack_archive"]["path"]], cwd=view)

    # Execute the retained verifier functions without editing their assertions.
    retained = arm.retained
    emitted, emission_ref = retained.emission_evidence(emission / "result.json")
    unused_distance, distance_ref, distance_sources = retained.distance_evidence(
        distance / "result.json", emitted)
    semantic_value, semantic_ref = retained.semantic_evidence(semantics / "result.json", emitted)
    matrix_value, matrix_ref = retained.matrix_evidence(
        matrix / "result.json", emitted, emission_ref, semantic_value)
    reports = {
        "emission": emission / "result.json",
        "matrix": matrix / "result.json",
        "semantic": semantics / "result.json",
        "distance": distance / "result.json",
    }
    report_bytes = {name: arm.read(path)[0] for name, path in reports.items()}
    source_maps = {
        "emission": emitted["source_before"],
        "matrix": matrix_value["source_before"],
        "semantic": semantic_value["source_inputs"],
        "distance": distance_sources,
    }
    source_names = set().union(*(set(rows) for rows in source_maps.values()))
    baseline, previous, captured = retained.snapshot(source_names)
    arm.need(all(baseline[name] == baseline_all[name] for name in baseline),
             "journal predecessor changed after native execution")
    generated_inputs = retained.generated_input_phase(baseline, source_maps)
    evidence = {
        name: {
            "report": arm.identity(raw),
            "schema": arm.decode(raw)["schema"],
            "status": arm.decode(raw)["status"],
        }
        for name, raw in report_bytes.items()
    }
    files, generated = {}, {}
    for profile in JOURNAL:
        generated[profile] = retained.journal_carrier(
            profile, previous[profile], baseline, files, emitted, evidence,
            source_names, generated_inputs)
    arm.need(set(files) == set(JOURNAL_FILES), "complete Ack and Log product roster")
    dependency_transition = retained.generated_transition(output, files, generated_inputs)
    for profile in JOURNAL:
        folder, manifest, archive_hex, *_ = arm.PROFILES[profile]
        value = arm.decode(files[folder + manifest])
        arm.validate_archive(profile, value, files[folder + archive_hex],
                             baseline_all[folder + archive_hex][0])
        retained.check_sources(value["sources"], files)
    retained.unchanged(captured)
    arm.unchanged(view, initial)

    # Flush must observe the newly generated Ack source metadata and binding.
    # Reuse the tested all-30 transaction; only these seven private-view bytes
    # change.  The other 23 files remain byte-for-byte and mode-for-mode equal.
    complete_private_files = {name: raw for name, (raw, unused_mode) in baseline_all.items()}
    complete_private_files.update(files)

    def verify_private_journal_install():
        for profile in JOURNAL:
            folder, manifest, *_ = arm.PROFILES[profile]
            value = arm.decode(arm.read(view / (folder + manifest))[0])
            retained.check_sources(value["sources"])
        arm.need(all(arm.read(view / name) == baseline_all[name]
                     for name in set(arm.OUTPUTS) - set(JOURNAL_FILES)),
                 "an unrelated private ARM carrier changed")

    arm.install_files(view, complete_private_files, baseline_all, initial,
                      validate=verify_private_journal_install)
    arm.unchanged(view, initial, except_names=JOURNAL_FILES)

    flush_emission, flush_package = output / "flush-emission", output / "flush-cargo"
    commands.module(
        "m06-flush-emission",
        "hia.platform.worker_ingress_flush_update_aarch64_v1.borrowed_operations",
        ["--compiler", compiler, "--output", flush_emission], cwd=view)
    commands.module(
        "m06-flush-package",
        "hia.platform.worker_ingress_flush_update_aarch64_v1.cargo",
        ["--compiler", compiler, "--emission", flush_emission / "result.json",
         "--output", flush_package], cwd=view)
    flush_result = arm.decode(arm.read(flush_package / "result.json")[0])
    arm.need(flush_result["status"] == "PASS"
             and flush_result["source_interval_unchanged"]
             and flush_result["sources"] == flush_result["source_after"]
             and set(flush_result["generated"]) == set(flush.FILES)
             and len(flush.FILES) == 3
             and flush_result["actual_archive_byte_identical_to_published_foundation"] is True,
             "complete original Flush native package required")
    for filename, row in flush_result["generated"].items():
        body, mode = arm.read(flush_package / "generated" / filename)
        arm.need(arm.identity(body) == row["identity"]
                 and mode == row["physical_mode"] == 0o644,
                 "actual Flush product or mode changed")
        files[flush.DESTINATION + "/" + filename] = body
    folder, manifest, archive_hex, *_ = arm.PROFILES["flush"]
    arm.validate_archive("flush", arm.decode(files[folder + manifest]),
                         files[folder + archive_hex], baseline_all[folder + archive_hex][0])
    arm.need(set(files) == set(CHANGED_FILES), "complete three-carrier publication required")
    for name, raw in files.items():
        arm.put(output / "publication" / name, raw, 0o644)

    arm.need(set(arm.materialized_sources(view)) == set(initial),
             "native pipeline added or removed a private source")
    arm.unchanged(view, initial, except_names=JOURNAL_FILES)
    arm.need(all(arm.read(path)[0] == report_bytes[name] for name, path in reports.items()),
             "native journal evidence interval changed")
    arm.need(arm.decode(arm.read(flush_package / "result.json")[0]) == flush_result,
             "native Flush evidence interval changed")
    return {
        "schema": "trnm.executor-schedule-arm-three-native-products.v1",
        "status": "THREE_ORIGINAL_ARM_NATIVE_PIPELINES_EXECUTED",
        "private_source_interval_unchanged_except_explicit_journal_publication": True,
        "original_journal_publisher_cli_executed": False,
        "original_journal_verifier_and_renderer_functions_executed": True,
        "original_producers_or_assertions_modified": False,
        "journal_reports": {name: arm.reference(path) for name, path in sorted(reports.items())},
        "journal_generated_dependency_transition": dependency_transition,
        "flush_report": arm.reference(flush_package / "result.json"),
        "affected_carriers": list(AFFECTED),
        "files": {name: arm.identity(raw) for name, raw in sorted(files.items())},
        "ordinary_current_arm_worker_executed": False,
        "executor_schedule_arm_implementation_qualified": False,
        "whole_chain_native": False,
        "production_activation": False,
    }


def build(output, compiler, rust_bin, *, install=False):
    history, schedule, worker_history, value, worker = admitted(ROOT)
    environment = arm.retained.s.native()
    arm.retained.semantic.check_environment(ROOT, os.environ)
    output = arm.fresh(output, ROOT)
    captured = arm.materialized_sources(ROOT)
    historical, records, prior = predecessor(ROOT, value)
    extra = physical_inputs(ROOT, captured, schedule)
    baseline = {name: arm.read(ROOT / name) for name in arm.OUTPUTS}
    arm.need(all(row == (historical[name], 0o644) for name, row in baseline.items()),
             "this source successor starts from the exact committed V61 thirty-file predecessor")
    output.mkdir(parents=True, mode=0o700)
    compiler, rust_bin = Path(compiler).resolve(strict=True), Path(rust_bin).resolve(strict=True)
    report = {
        "schema": "trnm.executor-schedule-current-arm-publication.v1", "status": "FAIL",
        "commands": [], "installed": False, "native_host": environment,
        "ordinary_current_arm_worker_executed": False,
        "executor_schedule_arm_implementation_qualified": False,
        "whole_chain_native": False, "production_activation": False,
    }
    environment = dict(os.environ, PATH=str(rust_bin) + ":/usr/bin:/bin",
                       PYTHONDONTWRITEBYTECODE="1", LC_ALL="C", CARGO_BUILD_JOBS="2",
                       CARGO_NET_OFFLINE="true")
    commands = arm.Commands(output, environment, report)
    try:
        commands("physical-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                 cwd=ROOT, timeout=120)
        arm.put(output / "physical-source-before.json", arm.encoded(captured))
        arm.put(output / "executor-source-transition.json", arm.encoded(value))
        arm.put(output / "worker-source-transition.json", arm.encoded(worker))
        arm.put(output / "committed-predecessor.json", arm.encoded(records))
        for name, row in baseline.items():
            arm.put(output / "predecessor" / name, row[0], row[1])
        executor_view = output / "executor-parent-view"
        projection = private_view(ROOT, executor_view, captured, value, history)
        arm.put(output / "executor-parent-view.json", arm.encoded(projection))
        commands("executor-private-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                 cwd=executor_view, timeout=120)
        program = (
            "import json; from hia.platform.worker_proc_arm_source_v1 import publish as p; "
            "print(json.dumps(p.verify_existing(),sort_keys=True))"
        )
        raw = commands("committed-nine-arm-verifier", [sys.executable, "-B", "-c", program],
                       cwd=executor_view, timeout=300)
        verified_prior = arm.decode(raw)
        arm.need(verified_prior["carrier_count"] == 9 and verified_prior["file_count"] == 30
                 and verified_prior["outputs"] == {name: arm.identity(body) for name, body in historical.items()}
                 and all(mode == 0o644 for mode in verified_prior["output_modes"].values()),
                 "unchanged original verifier must accept all nine committed carriers")
        arm.put(output / "committed-nine-arm-verification.json", arm.encoded(verified_prior))
        projected = arm.materialized_sources(executor_view)
        arm.need(worker_history.contract(executor_view) == worker,
                 "unchanged retained Worker source transition in the Executor view")
        native_view = output / "worker-parent-view"
        projected_worker = arm.prepare_view(executor_view, native_view, projected, worker, worker_history)
        arm.put(output / "worker-parent-view.json", arm.encoded(projected_worker))
        commands("worker-private-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                 cwd=native_view, timeout=120)
        produced = output / "actual-native"
        commands.module("three-original-native-products", MODULE,
                        ["--native-products", "--output", produced, "--compiler", compiler,
                         "--rust-bin", rust_bin], cwd=native_view, timeout=7200)
        native = arm.decode(arm.read(produced / "result.json")[0])
        arm.need(native["status"] == "THREE_ORIGINAL_ARM_NATIVE_PIPELINES_EXECUTED"
                 and native["affected_carriers"] == list(AFFECTED)
                 and set(native["files"]) == set(CHANGED_FILES)
                 and native["private_source_interval_unchanged_except_explicit_journal_publication"]
                 and native["original_producers_or_assertions_modified"] is False
                 and native["original_journal_publisher_cli_executed"] is False
                 and native["original_journal_verifier_and_renderer_functions_executed"] is True
                 and native["ordinary_current_arm_worker_executed"] is False
                 and native["executor_schedule_arm_implementation_qualified"] is False,
                 "complete genuine original native production and refusal gates")
        evidence = arm.reference(produced / "result.json")
        reference_shape(evidence)
        arm.verify_view(native_view, projected, worker, worker_history, root=executor_view,
                        except_names=JOURNAL_FILES)
        verify_private(ROOT, executor_view, captured, value, history)
        arm.need(history.contract(ROOT) == value and worker_history.contract(ROOT) == worker,
                 "complete owner transitions changed during native production")
        files = rebind(produced, baseline, captured, extra, value, worker,
                       historical, records, prior, evidence)
        arm.need(arm.reference(produced / "result.json") == evidence,
                 "native production evidence changed during current source rebinding")
        arm.unchanged(ROOT, captured)
        for name in CHANGED_FILES:
            arm.put(output / "publication" / name, files[name], 0o644)
        arm.need(all(arm.read(output / "publication" / name) == (files[name], 0o644)
                     for name in CHANGED_FILES), "complete ten-file publication readback")
        expected_outputs = {name: arm.identity(raw) for name, raw in files.items()}
        if install:
            def validate_installed():
                verified = verify_existing(ROOT)
                arm.need(verified["outputs"] == expected_outputs, "final complete nine-carrier install verification")
            install_changed(ROOT, files, baseline, captured, validate_installed)
        arm.unchanged(ROOT, captured, except_names=CHANGED_FILES if install else ())
        arm.need(all(arm.read(ROOT / name) == baseline[name] for name in PRESERVED_FILES),
                 "preserved six ARM carriers changed")
        report.update(
            status="THREE_ARM_CARRIERS_REBUILT_WITH_EXACT_EXECUTOR_SOURCE_TRANSITION",
            installed=install, regenerated_carriers=list(AFFECTED), regenerated_file_count=10,
            preserved_carrier_count=6, preserved_file_count=20, complete_carrier_count=9,
            complete_file_count=30, files={name: expected_outputs[name] for name in CHANGED_FILES},
            all_outputs=expected_outputs, source_interval_unchanged=True,
            original_producers_or_readers_changed=False, native_archive_bytes_unchanged=True,
            actual_native_publication=evidence,
            parent_commit=value["parent_commit"], parent_tree=value["parent_tree"],
            exact_executor_transition=arm.identity(arm.encoded(value)),
            exact_worker_transition=arm.identity(arm.encoded(worker)),
            committed_predecessor=arm.reference(output / "committed-predecessor.json"),
            prior_native_verification=arm.reference(output / "committed-nine-arm-verification.json"),
        )
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        arm.put(output / "result.json", arm.encoded(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--rust-bin", type=Path, required=True)
    parser.add_argument("--native-products", action="store_true")
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    if args.native_products:
        arm.need(not args.install, "private native products cannot install a physical source publication")
        output = arm.fresh(args.output, ROOT)
        report = {"schema": "trnm.executor-schedule-arm-native-command-run.v1",
                  "status": "FAIL", "commands": []}
        environment = dict(os.environ, PATH=str(args.rust_bin.resolve(strict=True)) + ":/usr/bin:/bin",
                           PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",
                           CARGO_BUILD_JOBS="2", CARGO_NET_OFFLINE="true")
        commands = arm.Commands(output, environment, report)
        try:
            report.update(native_products(ROOT, output, args.compiler.resolve(strict=True),
                                          args.rust_bin.resolve(strict=True), commands))
        except BaseException:
            report["error"] = traceback.format_exc()
            raise
        finally:
            if output.is_dir():
                arm.put(output / "result.json", arm.encoded(report))
        print(json.dumps({"status": report["status"], "file_count": len(report["files"])}))
        return
    report = build(args.output, args.compiler, args.rust_bin, install=args.install)
    print(json.dumps({"status": report["status"], "regenerated_file_count": report["regenerated_file_count"],
                      "preserved_file_count": report["preserved_file_count"],
                      "ordinary_current_arm_worker_executed": False}))


if __name__ == "__main__":
    main()
