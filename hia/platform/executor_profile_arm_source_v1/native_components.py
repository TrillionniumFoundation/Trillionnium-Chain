"""Direct original ARM components with complete C1 and current-epoch provenance.

The original seven-carrier publisher is deliberately not invoked. Its prior
source-union refusal remains valid. Component source rosters are retained as
actual execution evidence; the entire committed C1 union is a separate input.
No historical manifest is rewritten in the original execution view.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import subprocess
import sys
import traceback

SELF = "hia/platform/executor_profile_arm_source_v1/native_components.py"
BASELINE_COMMIT = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
BASELINE_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"
SCHEMA = "trnm.executor-profile-arm-original-components.v1"
MAX_BYTES = 32 << 20
LOADED = Path(__file__).read_bytes()
FRESH = ("process", "clock", "shell_leaf", "decisions", "task")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def exact(left, right):
    return encoded(left) == encoded(right)


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate native component JSON key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("nonfinite native component JSON value: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def name(value):
    need(type(value) is str and value and "\\" not in value, "relative source name required")
    path = PurePosixPath(value)
    need(not path.is_absolute() and path.as_posix() == value
         and all(part not in ("", ".", "..") for part in path.parts), "canonical relative source name required")
    return value


def canonical(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path and path.is_dir(),
         "canonical existing directory required")
    return path


def state(info):
    return tuple(getattr(info, key) for key in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
                  "st_size", "st_mtime_ns", "st_ctime_ns"))


def read_state(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "linked native evidence path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= MAX_BYTES, "bounded ordinary single-link native evidence required")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        need(state(os.fstat(fd)) == state(before), "native evidence replaced before open")
        chunks, remaining = [], before.st_size + 1
        while remaining:
            chunk = os.read(fd, min(remaining, 1 << 20))
            if not chunk:
                break
            chunks.append(chunk); remaining -= len(chunk)
        raw = b"".join(chunks)
        need(len(raw) == before.st_size and state(os.fstat(fd)) == state(before)
             and state(path.lstat()) == state(before) and path.resolve(strict=True) == path,
             "native evidence changed during complete read")
        return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode), "state": list(state(before))}
    finally:
        os.close(fd)


def read(path):
    raw, row = read_state(path)
    return raw, row["mode"]


def pin(path):
    return read_state(path)[1]


def portable(row):
    value = {key: row[key] for key in ("bytes", "sha256", "mode")}
    need(type(value["bytes"]) is int and 0 <= value["bytes"] <= MAX_BYTES
         and type(value["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", value["sha256"])
         and type(value["mode"]) is int and 0 <= value["mode"] <= 0o777,
         "exact whole-file identity and integer physical mode required")
    return value


def source_row(row, *, nested=False):
    need(type(row) is dict, "ordinary source row required")
    if nested:
        need(set(row) == {"identity", "mode"} and type(row["identity"]) is dict
             and set(row["identity"]) == {"bytes", "sha256"}, "exact nested original source row required")
        row = dict(row["identity"], mode=row["mode"])
    need(set(row) == {"bytes", "sha256", "mode"}, "exact original source fields required")
    return portable(row)


def physical(root, names):
    root = canonical(root)
    names = tuple(sorted(name(value) for value in names))
    need(names and len(names) == len(set(names)) <= 20000, "complete unique bounded physical roster required")
    return {value: pin(root / value) for value in names}


def unchanged(root, rows):
    need(exact(physical(root, rows), rows), "complete source physical interval changed")


def put(path, raw, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    need(path.parent.resolve(strict=True) == path.parent, "linked native evidence parent")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), mode); os.fsync(stream.fileno())


def reference(path):
    raw, unused = read(path)
    return {"path": str(path), **identity(raw)}


def fixed(row):
    need(type(row) is dict and set(row) == {"path", "bytes", "sha256"}, "exact native evidence reference")
    raw, unused = read(Path(row["path"]))
    need(exact(identity(raw), {key: row[key] for key in ("bytes", "sha256")}),
         "complete native evidence reference changed")
    return raw


def git(root, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    value = subprocess.run(["git", "-C", str(root), *args], env=env,
                           capture_output=True, timeout=120, check=True)
    return value.stdout


def genuine_baseline(root, rows=None):
    root = canonical(root)
    need(git(root, "rev-parse", "HEAD").decode().strip() == BASELINE_COMMIT
         and git(root, "rev-parse", "HEAD^{tree}").decode().strip() == BASELINE_TREE
         and not git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
         "clean genuine committed C1 baseline required")
    if rows is not None:
        expected, entries = set(rows), {}
        for record in git(root, "ls-tree", "-r", "-z", BASELINE_COMMIT).split(b"\0"):
            if not record:
                continue
            meta, raw_name = record.split(b"\t", 1)
            path = raw_name.decode()
            if path not in expected:
                continue
            mode, kind, oid = meta.split()
            need(mode in (b"100644", b"100755") and kind == b"blob" and path not in entries,
                 "complete ordinary genuine C1 Git entry required")
            raw, actual = read_state(root / path)
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            need(blob == oid.decode() and bool(actual["mode"] & 0o111) == (mode == b"100755")
                 and exact(actual, rows[path]), "actual C1 input differs from its true committed blob")
            entries[path] = {"git_mode": mode.decode(), "git_blob": oid.decode()}
        need(set(entries) == expected, "incomplete genuine C1 Git source domain")
        return entries


def originals(root):
    root = canonical(root)
    need(not any(key == "hia" or key.startswith("hia.") for key in sys.modules),
         "original native modules require their own isolated interpreter")
    sys.path.insert(0, str(root))
    old = importlib.import_module("hia.platform.worker_proc_arm_source_v1.publish")
    history = importlib.import_module("hia.platform.worker_proc_source_v1.source_history")
    need(Path(old.__file__).resolve() == root / "hia/platform/worker_proc_arm_source_v1/publish.py"
         and old.ROOT == old.retained.ROOT == old.proc.ROOT == old.closure.ROOT == root
         and Path(history.__file__).resolve() == root / "hia/platform/worker_proc_source_v1/source_history.py",
         "original native producers/readers loaded outside the declared execution root")
    return old, history


def complete_prior(root, old, verification, captured):
    need(type(verification) is dict and verification.get("carrier_count") == 9
         and type(verification.get("carrier_count")) is int and verification.get("file_count") == 30
         and type(verification.get("file_count")) is int
         and set(verification["outputs"]) == set(old.OUTPUTS),
         "complete original C1 nine-carrier reader result required")
    checked = {}
    for role, modes_key in (("sources", "source_modes"), ("outputs", "output_modes")):
        rows, modes = verification[role], verification[modes_key]
        need(type(rows) is dict and type(modes) is dict and set(rows) == set(modes),
             "complete original C1 source/output mode domain")
        for path, expected in rows.items():
            name(path)
            row = source_row(dict(expected, mode=modes[path]))
            need(path in captured and exact(portable(captured[path]), row),
                 "original C1 reader source/output changed: " + path)
            checked[path] = row
    prior = {}
    for carrier in old.ORDER:
        prefix, manifest, archive, binding, *scripts = old.PROFILES[carrier]
        raw, mode = read(root / (prefix + manifest))
        value = decode(raw)
        need(mode == 0o644 and value["target"] == "aarch64-unknown-linux-gnu"
             and value["profile"] == "aarch64-direct", "complete C1 manifest target required")
        rows = {}
        for path, original in value["sources"].items():
            name(path)
            row = source_row(original, nested=carrier in ("flush", "snapshot"))
            need(path in checked and exact(row, checked[path]), "C1 carrier prior source union changed")
            rows[path] = row
        need(rows, "nonempty complete prior carrier source domain required")
        prior[carrier] = {"manifest": {"path": prefix + manifest, **identity(raw)},
                          "sources": rows, "source_map": identity(encoded(rows))}
    union = set().union(*(set(row["sources"]) for row in prior.values())) - set(old.OUTPUTS)
    need(union == set(verification["sources"]), "complete C1 prior union reduced or extended")
    return prior


def source_map(root, rows, captured, *, nested=False):
    need(type(rows) is dict and rows, "nonempty exact actual component source map required")
    result = {}
    for path, row in rows.items():
        name(path); row = source_row(row, nested=nested)
        need(path in captured and exact(portable(captured[path]), row)
             and exact(portable(pin(root / path)), row), "actual component source differs: " + path)
        result[path] = row
    return result


def native_roster(old):
    result = {prefix + leaf for prefix, manifest, archive, binding, *scripts in old.PROFILES.values()
              for leaf in (archive, *scripts)}
    need(len(result) == 12 and len(old.ORDER) == 9, "exact nine archives and three linker files")
    return result


def native_reports(old, view, output, compiler, rust_bin, platform_object, journal_image, commands, workers):
    output.mkdir(parents=True, exist_ok=False)
    prefix = "hia.platform.worker_collector_aarch64_v1."
    reports = {}

    def pair(kind):
        directory = {"process": "worker_process_aarch64_v1",
                     "clock": "worker_clock_aarch64_v1"}[kind]
        program = view / "hia/platform" / directory / "static_build.py"
        emission, completed = output / (kind + "-emission"), output / (kind + "-native")
        commands(kind + "-emit", [sys.executable, "-B", program, "emit", "--root", view,
                 "--output", emission, "--toolchain-root", compiler], cwd=view)
        emission_pin = identity(read(emission / "result.json")[0])
        commands(kind + "-finish", [sys.executable, "-B", program, "finish", "--root", view,
                 "--output", completed, "--emission", emission,
                 "--emission-sha256", emission_pin["sha256"]], cwd=view)
        return kind, completed / "result.json"

    def leaf():
        completed = output / "shell-leaf-native"
        commands.module("shell-leaf", "hia.platform.worker_shell_leaf_aarch64_v1.static_build",
                        ["--output", completed, "--toolchain-root", compiler], cwd=view)
        value = decode(read(completed / "result.json")[0])
        need(value["status"] == "NATIVE_LEAF_COMPONENT_EXECUTED" and len(value["tests"]) == 2
             and value["source_unchanged"], "both original native leaf executables required")
        return "shell_leaf", completed / "result.json"

    def task():
        completed = output / "task-native"
        commands.module("task-owner", prefix + "task", ["--output", completed, "--compiler", compiler,
                        "--platform-object", platform_object, "--journal-image", journal_image], cwd=view)
        return "task", completed / "result.json"

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(pair, "process"), pool.submit(pair, "clock"),
                   pool.submit(leaf), pool.submit(task)]
        for future in as_completed(futures):
            key, path = future.result()
            reports[key] = path

    # Decisions captures the genuinely regenerated leaf metadata.
    leaf_prefix, *leaf_files = old.retained.PROFILES["shell_leaf"]
    for filename in leaf_files:
        body, mode = read(output / "shell-leaf-native" / filename)
        destination = view / (leaf_prefix + filename)
        temporary = destination.with_name(destination.name + ".proc-arm-new")
        put(temporary, body, mode)
        os.replace(temporary, destination)

    def decisions():
        emission, completed = output / "decisions-emission", output / "decisions-native"
        program = view / "hia/platform/worker_decisions_aarch64_v2/static_build.py"
        commands("decisions-emit", [sys.executable, "-B", program, "emit", "--root", view,
                 "--output", emission, "--toolchain-root", compiler], cwd=view)
        commands("decisions-finish", [sys.executable, "-B", program, "finish", "--root", view,
                 "--output", completed, "--emission", emission,
                 "--emission-sha256", identity(read(emission / "result.json")[0])["sha256"],
                 "--toolchain-root", compiler], cwd=view)
        return {"decisions": completed / "result.json"}

    def journal():
        emission, matrix = output / "journal-emission", output / "journal-matrix"
        original_view, originals = output / "original-view", output / "original-references"
        semantics, distance = output / "journal-semantic", output / "journal-distance"
        commands.module("journal-emission", prefix + "emit",
                        ["--output", emission, "--compiler", compiler], cwd=view)
        emitted = decode(read(emission / "result.json")[0])
        commands.module("journal-matrix", prefix + "matrix",
                        ["--output", matrix, "--emission", emission / "result.json"], cwd=view)
        commands.module("original-view", prefix + "original", ["--prepare-view", original_view], cwd=view)
        commands.module("original-references", prefix + "original",
                        ["--output", originals, "--rust-bin", rust_bin,
                         "--clock-fixture", emitted["clock_fixture"]["path"]], cwd=original_view)
        mapping = decode(read(matrix / "semantic-inputs-without-reference.json")[0])
        mapping["original_result"] = str(originals / "result.json")
        put(output / "semantic-inputs.json", encoded(mapping))
        commands.module("journal-semantics", prefix + "semantic",
                        ["--output", semantics, "--inputs", output / "semantic-inputs.json"], cwd=view)
        from hia.platform.worker_collector_aarch64_v1 import distance as original_distance
        objects = {key: emitted["objects"][key]["path"] for key in original_distance.owner.MEMBERS}
        need(len(objects) == 6, "exact complete six-object linker-distance roster")
        put(output / "distance-inputs.json", encoded(objects))
        commands.module("journal-distance", prefix + "distance",
                        ["--output", distance, "--objects", output / "distance-inputs.json",
                         "--image", emitted["reader"]["path"], "--archive", emitted["ack_archive"]["path"]], cwd=view)
        return {key: folder / "result.json" for key, folder in
                (("emission", emission), ("matrix", matrix), ("semantic", semantics), ("distance", distance))}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for future in as_completed([pool.submit(decisions), pool.submit(journal)]):
            reports.update(future.result())
    need(set(reports) == old.REPORTS, "nine fresh native ARM reports required")
    put(output / "publisher-inputs.json", encoded({key: str(path) for key, path in sorted(reports.items())}))
    return reports


def task_source_map(root, rows, captured, original_rows):
    """Task v1 declares digests only; physical modes come from the held view."""
    need(type(rows) is dict and rows and type(original_rows) is dict
         and exact(rows, original_rows), "exact original Task source owner roster required")
    result = {}
    for path, row in rows.items():
        name(path)
        need(type(row) is dict and set(row) == {"bytes", "sha256"} and path in captured,
             "Task v1 requires its exact digest-only source protocol")
        actual = portable(captured[path])
        wanted = source_row(dict(row, mode=actual["mode"]))
        need(exact(wanted, actual) and exact(portable(pin(root / path)), actual),
             "actual complete Task source bytes or physical mode changed")
        result[path] = actual
    return result


def fresh_component(old, root, carrier, path, prior, captured):
    """Validate the actual original component without changing its source domain."""
    legacy = old.retained
    value, original_reference = legacy.read_report(path, legacy.FRESH_STATUS[carrier])
    directory = Path(path).absolute().parent
    evidence = {"driver": reference(path)}
    if carrier == "task":
        directory /= "native-package"
        package, unused = legacy.read_report(directory / "result.json", "PASS")
        need(exact(package, value["native_package"]) and len(package["consumers"]) == 4
             and package["source_unchanged"] is True and package["original_static_client_unchanged"] is True,
             "complete original four-consumer Task package required")
        legacy.commands_pass(package["commands"])
        evidence["original_package"] = reference(directory / "result.json")
    prefix, manifest, archive, binding, *scripts = old.PROFILES[carrier]
    products = {}
    for leaf in (manifest, archive, binding, *scripts):
        raw, mode = read(directory / leaf)
        need(mode == 0o644, "original component product requires mode 0644")
        products[prefix + leaf] = raw
    raw = products[prefix + manifest]
    fresh = decode(raw)
    previous_raw, unused = read(Path(prior["baseline_root"]) / (prefix + manifest))
    previous = decode(previous_raw)
    need(fresh["schema"] == previous["schema"] and fresh["target"] == "aarch64-unknown-linux-gnu"
         and fresh["profile"] == "aarch64-direct", "exact original component schema and target")
    machine = old.validate_archive(carrier, fresh, products[prefix + archive],
                                  read(Path(prior["baseline_root"]) / (prefix + archive))[0])
    actual_sources = (task_source_map(root, fresh["sources"], captured, legacy.task.sources())
                      if carrier == "task" else source_map(root, fresh["sources"], captured))
    need(products[prefix + binding] == legacy.typed(carrier, fresh, raw, products[prefix + archive], machine),
         "whole original component typed binding differs")
    for leaf in scripts:
        need(exact(fresh["linker_script"], {"path": prefix + leaf, **identity(products[prefix + leaf])}),
             "complete original component linker binding differs")
    if carrier == "task":
        need(exact(package["binding"], identity(raw)) and exact(package["archive"], identity(machine))
             and exact(package["sources"], fresh["sources"]), "actual Task package identity differs")
    if carrier in ("process", "clock", "decisions"):
        need(legacy.fixed(value["manifest"]) == raw and legacy.fixed(value["archive"]) == machine
             and exact(value["source_map"], fresh["sources"])
             and value["source_bytes_and_modes_unchanged"] is True and value["installed"] is False,
             "complete actual original production readback differs")
        legacy.commands_pass(value["commands"])
    if carrier == "shell_leaf":
        need(exact(value["manifest"], identity(raw)) and exact(value["archive"], identity(machine))
             and value["source_unchanged"] is True and len(value["tests"]) == 2
             and exact(value["tests"], fresh["native_tests"]), "both original Shellleaf native Rust tests required")
        legacy.commands_pass(value["commands"])
    prior_rows = prior["carriers"][carrier]["sources"]
    # A narrower execution roster is disclosed, never substituted for the prior union.
    proof = {"reports": evidence, "manifest": identity(raw), "archive": identity(machine),
             "actual_sources": actual_sources, "source_map": identity(encoded(actual_sources)),
             "original_component_sources": fresh["sources"],
             "original_component_source_protocol": "digests-only" if carrier == "task" else "integer-modes",
             "physical_modes_bound_by_complete_view": True,
             "complete_c1_prior_source_map": prior["carriers"][carrier]["source_map"],
             "prior_only_names": sorted(set(prior_rows) - set(actual_sources)),
             "component_only_names": sorted(set(actual_sources) - set(prior_rows)),
             "legacy_full_seven_publication_claimed": False}
    return products, proof


def additional_component(old, root, carrier, path, baseline_root, captured):
    value = decode(read(path)[0])
    module = {"flush": old.flush, "snapshot": old.snapshot}[carrier]
    count = 3 if carrier == "flush" else 4
    need(value["status"] == "PASS" and value["source_interval_unchanged"] is True
         and exact(value["sources"], value["source_after"])
         and set(value["generated"]) == set(module.FILES) and len(module.FILES) == count
         and value["actual_archive_byte_identical_to_published_foundation"] is True,
         "complete actual original additional package required")
    actual_sources = source_map(root, value["sources"], captured, nested=True)
    if carrier == "snapshot":
        need(value["schema"] == "trnm.worker-proc-arm-snapshot-layout-package.v1"
             and value["original_cargo_packager_executed"] is False
             and type(value["original_native_command_count"]) is int and value["original_native_command_count"] == 8
             and type(value["original_packaging_command_count"]) is int and value["original_packaging_command_count"] == 15
             and type(value["canonical_packaging_and_consumer_command_count"]) is int
             and value["canonical_packaging_and_consumer_command_count"] == 25
             and set(value["consumers"]) == {"c-O0", "c-O2", "cxx-O0", "cxx-O2"}
             and exact(value["layout"], {
                 "input": old.SNAPSHOT_PADDED_OWNER, "output": module.MEMBERS["snapshot-v3.o"],
                 "removed_zero_bytes": 904, "removed_interval": [3192, 4096],
                 "whole_object_roundtrip": True, "every_section_payload_unchanged": True,
                 "original_native_package_preserved": True}),
             "complete original Snapshot constructor/layout/consumer qualification required")
    products = {}
    for leaf, expected in value["generated"].items():
        raw, mode = read(Path(path).parent / "generated" / leaf)
        need(exact(identity(raw), expected["identity"]) and type(expected["physical_mode"]) is int
             and mode == expected["physical_mode"] == 0o644, "actual additional product changed")
        products[module.DESTINATION + "/" + leaf] = raw
    prefix, manifest, archive, binding, *scripts = old.PROFILES[carrier]
    raw = products[prefix + manifest]
    fresh = decode(raw)
    fresh_sources = source_map(root, fresh["sources"], captured, nested=True)
    need(exact(fresh_sources, actual_sources), "additional package manifest/source map differs")
    machine = old.validate_archive(carrier, fresh, products[prefix + archive],
                                  read(baseline_root / (prefix + archive))[0])
    need(products[prefix + binding] == old.typed(carrier, fresh, raw, products),
         "complete original additional typed binding differs")
    for leaf in scripts:
        need(exact(fresh["linker_script"], identity(products[prefix + leaf])),
             "complete Snapshot linker script binding differs")
    return products, {"report": reference(path), "manifest": identity(raw), "archive": identity(machine),
                      "actual_sources": actual_sources, "source_map": identity(encoded(actual_sources))}


def validate_components(view, baseline_root, mapping_path, output):
    view, baseline_root = canonical(view), canonical(baseline_root)
    old, unused_history = originals(view)
    need(platform.system() == "Linux" and platform.machine() == "aarch64", "native Linux AArch64 required")
    mapping_raw, unused = read(mapping_path)
    mapping = decode(mapping_raw)
    need(set(mapping) == {"reports", "additional_reports", "baseline_verification", "baseline_physical"},
         "exact original component evidence input domain")
    need(set(mapping["reports"]) == old.REPORTS
         and set(mapping["additional_reports"]) == {"flush", "snapshot"}, "complete eleven original reports required")
    baseline_physical = decode(fixed(mapping["baseline_physical"]))
    genuine_baseline(baseline_root, baseline_physical)
    verification = decode(fixed(mapping["baseline_verification"]))
    prior = {"baseline_root": str(baseline_root),
             "carriers": complete_prior(baseline_root, old, verification, baseline_physical)}
    captured = physical(view, baseline_physical)
    output = Path(output)
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and not output.is_relative_to(view) and not output.is_relative_to(baseline_root),
         "fresh external component validation directory required")
    output.mkdir(parents=True, mode=0o700)
    report = {"schema": SCHEMA + ".validation", "status": "FAIL",
              "native_emission_performed_by_this_validator": False,
              "legacy_full_seven_publisher_executed": False, "legacy_full_nine_publisher_executed": False}
    try:
        references = {key: reference(Path(value)) for key, value in mapping["reports"].items()}
        references.update({key: reference(Path(value)) for key, value in mapping["additional_reports"].items()})
        reports = {key: Path(value) for key, value in mapping["reports"].items()}
        legacy = old.retained
        emitted, emission_ref = legacy.emission_evidence(reports["emission"])
        distanced, distance_ref, distance_sources = legacy.distance_evidence(reports["distance"], emitted)
        semantics, semantic_ref = legacy.semantic_evidence(reports["semantic"], emitted)
        matrix, matrix_ref = legacy.matrix_evidence(reports["matrix"], emitted, emission_ref, semantics)
        native_maps = {
            "emission": source_map(view, emitted["source_before"], captured),
            "matrix": source_map(view, matrix["source_before"], captured),
            "semantic": source_map(view, semantics["source_inputs"], captured),
            "distance": source_map(view, distance_sources, captured),
        }
        baseline_files = {path: read(baseline_root / path) for path in old.OUTPUTS}
        qualified_ack = legacy.generated_input_phase(baseline_files, native_maps)
        files, carriers = {}, {}
        for carrier in FRESH:
            products, proof = fresh_component(old, view, carrier, reports[carrier], prior, captured)
            need(not set(files).intersection(products), "component output collision")
            files.update(products); carriers[carrier] = proof
        leaf_prefix, *leaf_names = old.PROFILES["shell_leaf"]
        generated_leaf = {}
        for leaf in leaf_names:
            path = leaf_prefix + leaf
            need(read(view / path) == (files[path], 0o644), "Decisions did not see actual freshly generated leaf")
            generated_leaf[path] = {
                "prior": portable(baseline_physical[path]),
                "executed": portable(captured[path]),
                "actual_product": identity(files[path]),
            }
        for carrier in ("ack", "log"):
            prefix, manifest, archive, binding, *scripts = old.PROFILES[carrier]
            raw_machine = legacy.fixed(emitted[carrier + "_archive"])
            old_manifest = decode(baseline_files[prefix + manifest][0])
            need(exact(identity(raw_machine), old_manifest["archive"]), "journal archive differs from genuine C1")
            compact = raw_machine.hex()
            archive_raw = ("\n".join(compact[index:index + 96]
                           for index in range(0, len(compact), 96)) + "\n").encode()
            old.validate_archive(carrier, old_manifest, archive_raw, baseline_files[prefix + archive][0])
            files[prefix + archive] = archive_raw
            for leaf in scripts:
                script, mode = read(view / legacy.ack.qualified_linker_layout.SCRIPT_NAME)
                need(mode == 0o644 and script == baseline_files[prefix + leaf][0],
                     "native journal source-owned linker script differs")
                files[prefix + leaf] = script
            carriers[carrier] = {
                "archive": identity(raw_machine),
                "reports": {key: references[key] for key in ("emission", "matrix", "semantic", "distance")},
                "actual_source_maps": native_maps,
                "complete_c1_prior_source_map": prior["carriers"][carrier]["source_map"],
                "qualified_shared_ack_inputs": qualified_ack,
                "native_execution_on_current_envelope_metadata": False,
                "old_journal_manifest_rewritten": False,
            }
        for carrier in ("flush", "snapshot"):
            products, proof = additional_component(old, view, carrier,
                Path(mapping["additional_reports"][carrier]), baseline_root, captured)
            need(not set(files).intersection(products), "additional output collision")
            files.update(products); carriers[carrier] = proof
        native_names = native_roster(old)
        native_files = {path: files[path] for path in native_names}
        for path, raw in sorted(native_files.items()):
            need(raw == baseline_files[path][0] and baseline_files[path][1] == 0o644,
                 "fresh complete native machine file differs from genuine C1: " + path)
            put(output / "native-files" / path, raw, 0o644)
        need(set(carriers) == set(old.ORDER), "all nine actual original components required")
        need(exact(physical(view, captured), captured) and exact(physical(baseline_root, baseline_physical), baseline_physical),
             "component validation source interval changed")
        need(all(reference(Path(row["path"])) == row for row in references.values())
             and read(mapping_path)[0] == mapping_raw, "original report input interval changed")
        genuine_baseline(baseline_root)
        put(output / "view-physical.json", encoded(captured))
        put(output / "complete-c1-prior-source-unions.json", encoded(prior))
        report.update(
            status="ALL_NINE_ORIGINAL_COMPONENT_REPORTS_AND_TWELVE_NATIVE_FILES_VALIDATED",
            carrier_count=9, native_file_count=12, native_files={path: identity(raw) for path, raw in sorted(native_files.items())},
            carriers=carriers, report_references=references,
            baseline_prior_sources=verification["sources"], baseline_prior_modes=verification["source_modes"],
            complete_c1_prior_source_unions=reference(output / "complete-c1-prior-source-unions.json"),
            current_view_physical=reference(output / "view-physical.json"), generated_leaf_dependency=generated_leaf,
            source_interval_unchanged=True, complete_prior_source_union_preserved=True,
            original_producers_or_readers_changed=False, native_archive_bytes_unchanged=True,
            ordinary_current_arm_worker_executed=False, whole_worker_qualified=False)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        put(output / "result.json", encoded(report))


def build(baseline_root, output, compiler, rust_bin, platform_object, journal_image, workers):
    baseline_root = canonical(baseline_root)
    need(platform.system() == "Linux" and platform.machine() == "aarch64"
         and type(workers) is int and workers in (1, 2), "actual native Linux AArch64 production required")
    genuine_baseline(baseline_root)
    old, history = originals(baseline_root)
    environment = old.retained.s.native()
    old.retained.semantic.check_environment(baseline_root, os.environ)
    materialized = old.materialized_sources(baseline_root)
    captured = physical(baseline_root, materialized)
    need(exact({path: portable(row) for path, row in captured.items()}, materialized),
         "original whole C1 materialization capture differs")
    entries = genuine_baseline(baseline_root, captured)
    baseline_reader = importlib.import_module("hia.platform.executor_schedule_arm_source_v1.publish")
    need(Path(baseline_reader.__file__).resolve() ==
         baseline_root / "hia/platform/executor_schedule_arm_source_v1/publish.py", "original C1 verifier location")
    verification = baseline_reader.verify_existing(baseline_root)
    prior = complete_prior(baseline_root, old, verification, captured)
    contract = history.contract(baseline_root)
    compiler, rust_bin, platform_object, journal_image = (
        Path(path).resolve(strict=True) for path in (compiler, rust_bin, platform_object, journal_image))
    fixture_before = {str(path): pin(path) for path in (platform_object, journal_image)}
    need(exact(identity(read(platform_object)[0]), old.task_owner.PLATFORM)
         and exact(identity(read(journal_image)[0]), old.task_owner.JOURNAL), "exact genuine Task fixture inputs required")
    output = Path(output)
    need(output.is_absolute() and output.resolve() == output and not os.path.lexists(output)
         and not output.is_relative_to(baseline_root), "fresh external direct-component output required")
    output.mkdir(parents=True, mode=0o700)
    report = {
        "schema": SCHEMA, "status": "FAIL", "installed": False, "commands": [], "native_host": environment,
        "legacy_full_seven_publisher_executed": False, "legacy_full_nine_publisher_executed": False,
        "legacy_full_seven_publication_claimed": False, "legacy_full_nine_publication_claimed": False,
        "ordinary_current_arm_worker_executed": False, "profile_aarch64_implementation_qualified": False,
        "whole_worker_qualified": False, "whole_chain_native": False, "production_activation": False,
    }
    env = dict(os.environ, PATH=str(rust_bin) + ":/usr/bin:/bin", PYTHONDONTWRITEBYTECODE="1",
               LC_ALL="C", CARGO_BUILD_JOBS="2", CARGO_NET_OFFLINE="true")
    for key in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)
    commands = old.Commands(output, env, report)
    try:
        commands("genuine-c1-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                 cwd=baseline_root, timeout=120)
        put(output / "baseline-physical.json", encoded(captured))
        put(output / "baseline-git-entries.json", encoded(entries))
        put(output / "baseline-verification.json", encoded(verification))
        put(output / "complete-prior-source-unions.json", encoded(prior))
        put(output / "exact-owner-transition.json", encoded(contract))
        view = output / "retained-three-owner-view"
        view_proof = old.prepare_view(baseline_root, view, materialized, contract, history)
        put(output / "retained-view.json", encoded(view_proof))
        before_view = physical(view, materialized)
        put(output / "retained-view-physical-before.json", encoded(before_view))
        commands("retained-view-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                 cwd=view, timeout=120)
        reports = native_reports(old, view, output / "native", compiler, rust_bin,
                                 platform_object, journal_image, commands, workers)
        additional, additional_reports = old.additional_products(
            view, output / "additional-native", output / "native", compiler, commands)
        # The only generated inputs installed in this owned view are the three
        # genuinely emitted Shellleaf products consumed by Decisions.
        leaf_prefix, *leaf_names = old.PROFILES["shell_leaf"]
        leaf_paths = {leaf_prefix + leaf for leaf in leaf_names}
        need(len(leaf_paths) == 3, "exact generated Shellleaf input domain")
        old.verify_view(view, materialized, contract, history, root=baseline_root, except_names=leaf_paths)
        after_view = physical(view, materialized)
        need(all(exact(after_view[path], before_view[path]) for path in materialized if path not in leaf_paths),
             "unrelated retained-view file changed during native components")
        put(output / "retained-view-physical-after.json", encoded(after_view))
        mapping = {
            "reports": {key: str(path) for key, path in sorted(reports.items())},
            "additional_reports": {key: str(path) for key, path in sorted(additional_reports.items())},
            "baseline_verification": reference(output / "baseline-verification.json"),
            "baseline_physical": reference(output / "baseline-physical.json"),
        }
        mapping_path = output / "component-validation-inputs.json"
        put(mapping_path, encoded(mapping))
        validated = output / "component-validation"
        commands("validate-original-components",
                 [sys.executable, "-I", "-B", "-S", Path(__file__).resolve(), "--validate",
                  "--baseline-root", baseline_root, "--view", view, "--inputs", mapping_path,
                  "--output", validated], cwd=view, timeout=1800)
        checked = decode(read(validated / "result.json")[0])
        need(checked["status"] == "ALL_NINE_ORIGINAL_COMPONENT_REPORTS_AND_TWELVE_NATIVE_FILES_VALIDATED"
             and type(checked["carrier_count"]) is int and checked["carrier_count"] == 9
             and type(checked["native_file_count"]) is int and checked["native_file_count"] == 12
             and checked["source_interval_unchanged"] is True
             and checked["complete_prior_source_union_preserved"] is True
             and checked["original_producers_or_readers_changed"] is False
             and checked["native_archive_bytes_unchanged"] is True
             and checked["native_emission_performed_by_this_validator"] is False
             and set(checked["native_files"]) == native_roster(old),
             "complete direct original-component validation required")
        machine_files = {}
        for path, expected in sorted(checked["native_files"].items()):
            raw, mode = read(validated / "native-files" / path)
            need(exact(identity(raw), expected) and mode == 0o644
                 and read(baseline_root / path) == (raw, mode), "actual native product readback differs")
            put(output / "native-files" / path, raw, mode)
            machine_files[path] = identity(raw)
        need(all(identity(read(Path(row["path"]))[0]) ==
                 {key: row[key] for key in ("bytes", "sha256")}
                 for row in checked["report_references"].values()), "native report changed after validation")
        old.verify_view(view, materialized, contract, history, root=baseline_root, except_names=leaf_paths)
        unchanged(view, after_view)
        unchanged(baseline_root, captured)
        need(exact(history.contract(baseline_root), contract), "original exact three-owner source relation changed")
        need(all(exact(pin(Path(path)), row) for path, row in fixture_before.items()), "actual Task fixture interval changed")
        genuine_baseline(baseline_root)
        report.update(
            status="NINE_ORIGINAL_ARM_COMPONENTS_EXECUTED_WITH_COMPLETE_C1_SOURCE_UNION",
            actual_emitted_carriers=9, native_file_count=12, native_files=machine_files,
            native_component_validation=reference(validated / "result.json"),
            complete_prior_source_unions=reference(output / "complete-prior-source-unions.json"),
            complete_c1_source_count=len(captured), complete_c1_prior_source_count=len(verification["sources"]),
            baseline_verification=reference(output / "baseline-verification.json"),
            baseline_physical=reference(output / "baseline-physical.json"),
            baseline_git_entries=reference(output / "baseline-git-entries.json"),
            baseline_commit=BASELINE_COMMIT, baseline_tree=BASELINE_TREE,
            actual_emission_source="original C1 components on the exact retained three-owner view",
            actual_emission_view=str(view), actual_emission_head=view_proof["source_head"],
            retained_view=reference(output / "retained-view.json"),
            retained_view_physical_before=reference(output / "retained-view-physical-before.json"),
            retained_view_physical_after=reference(output / "retained-view-physical-after.json"),
            exact_owner_transition=reference(output / "exact-owner-transition.json"),
            actual_generated_leaf_inputs=checked["generated_leaf_dependency"],
            original_producers_or_readers_changed=False, historical_manifest_projection_performed=False,
            native_archive_bytes_unchanged=True, source_interval_unchanged=True,
            complete_prior_source_union_preserved=True, baseline_interval_unchanged=True,
            native_execution_on_current_envelope_metadata=False)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        put(output / "result.json", encoded(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--view", type=Path)
    parser.add_argument("--inputs", type=Path)
    for option in ("compiler", "rust-bin", "platform-object", "journal-image"):
        parser.add_argument("--" + option, type=Path)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    if args.validate:
        need(args.view is not None and args.inputs is not None
             and all(getattr(args, key) is None for key in ("compiler", "rust_bin", "platform_object", "journal_image")),
             "validation accepts complete retained reports without production arguments")
        result = validate_components(args.view, args.baseline_root, args.inputs, args.output)
    else:
        need(args.view is None and args.inputs is None
             and all(getattr(args, key) is not None for key in ("compiler", "rust_bin", "platform_object", "journal_image")),
             "production requires the complete original native tool and fixture inputs")
        result = build(args.baseline_root, args.output, args.compiler, args.rust_bin,
                       args.platform_object, args.journal_image, args.workers)
    print(json.dumps({"status": result["status"], "native_file_count": result.get("native_file_count")}))


if __name__ == "__main__":
    main()
