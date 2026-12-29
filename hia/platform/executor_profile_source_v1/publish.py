"""Profile-epoch source envelopes for eighteen genuine x64 native carriers.

The old producer and verifier run only in the independent committed C1 tree.
New envelopes preserve its full native manifest, bind the physical current
inputs, and make no ordinary-consumer or whole-node execution claim.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback

from hia.platform.executor_schedule_source_v1 import publish as legacy
from hia.platform.executor_schedule_native_v1 import publish as scheduler
from hia.platform.executor_profile_native_v1 import publish as profile_native
from hia.platform.worker_proc_identity_consumer_v1 import publish as proc
from . import source_history as history

ROOT = legacy.ROOT
PREFIX = "hia/platform/executor_profile_source_v1/"
SELF = PREFIX + "publish.py"
OWN = (SELF, PREFIX + "README.md", "hia/tests/test_executor_profile_source_publication.py")
EPOCH_SOURCES = (
    *OWN, PREFIX + "__init__.py", "hia/tests/test_executor_profile_source_epoch.py",
    "hia/platform/executor_profile_arm_source_v1/publish.py",
    "hia/platform/executor_profile_arm_source_v1/README.md",
    "hia/tests/test_executor_profile_arm_source_publication.py",
    "hia/platform/node_integrated_source_v5/publish.py",
    "hia/platform/node_integrated_source_v5/README.md",
    "hia/tests/test_node_integrated_publication_v5.py",
)
BASELINE_MODULES = {
    "worker": "hia.platform.executor_schedule_source_v1.publish",
    "arm": "hia.platform.executor_schedule_arm_source_v1.publish",
    "node": "hia.platform.node_integrated_source_v4.publish",
}
BASELINE_COUNTS = {"worker": (18, 56), "arm": (9, 30), "node": (6, 18)}
SCHEMA = "trnm.executor-profile-native-source-envelope.v1"
MAX_FILE_BYTES = 32 << 20  # Complete C1 initialization manifest is 20,065,393 bytes.
SCOPE = {
    "source_and_archive_binding_only": True,
    "native_receipts_describe_genuine_c1": True,
    "current_native_emission_claimed": False,
    "ordinary_worker_execution_claimed": False,
    "ordinary_node_execution_claimed": False,
    "ordinary_executor_execution_claimed": False,
    "profile_aarch64_implementation_qualified": False,
    "whole_chain_native": False,
    "production_activation": False,
}
LOADED = Path(__file__).read_bytes()
need, identity, encoded, exact_json = history.need, history.identity, history.encoded, history.exact_json


def relative(name):
    need(type(name) is str, "source name must be a string")
    name = legacy.exact_path(name)
    need(name.encode("utf-8").decode("utf-8") == name, "canonical UTF-8 source name required")
    return name


def file_state(info):
    return tuple(getattr(info, key) for key in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
                  "st_size", "st_mtime_ns", "st_ctime_ns"))


def read(root, name):
    root = history.canonical_root(root)
    path = root / relative(name)
    need(path.resolve(strict=True) == path, "linked source or publication path: " + name)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= MAX_FILE_BYTES, "bounded single-link file required: " + name)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        opened = os.fstat(descriptor)
        need(file_state(before) == file_state(opened), "file replaced before opening: " + name)
        chunks, left = [], opened.st_size + 1
        while left:
            part = os.read(descriptor, min(left, 1 << 20))
            if not part:
                break
            chunks.append(part); left -= len(part)
        raw = b"".join(chunks)
        need(len(raw) == before.st_size
             and file_state(os.fstat(descriptor)) == file_state(before)
             and file_state(path.lstat()) == file_state(before)
             and path.resolve(strict=True) == path, "file changed during read: " + name)
        return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode),
                     "state": list(file_state(before))}
    finally:
        os.close(descriptor)


def pin_shape(row):
    need(type(row) is dict and set(row) == {"bytes", "sha256", "mode"}
         and type(row["bytes"]) is int and 0 <= row["bytes"] <= MAX_FILE_BYTES
         and type(row["mode"]) is int and 0 <= row["mode"] <= 0o777
         and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
         "exact whole-file bytes, digest and physical mode required")


def portable(captured):
    result = {}
    for name, (_, row) in sorted(captured.items()):
        relative(name)
        result[name] = {key: row[key] for key in ("bytes", "sha256", "mode")}
        pin_shape(result[name])
    return result


def identities(rows):
    return {name: {key: row[key] for key in ("bytes", "sha256")}
            for name, row in sorted(rows.items())}


def capture(root, names):
    names = tuple(sorted(relative(name) for name in names))
    need(names and len(names) == len(set(names)) and len(names) <= 20000,
         "nonempty unique bounded complete source roster required")
    return {name: read(root, name) for name in names}


def unchanged(root, captured):
    need(all(read(root, name) == value for name, value in captured.items()),
         "complete source bytes, modes or physical identities changed")


def canonical_json(raw):
    value = exact_json(raw)
    need(encoded(value) == raw, "canonical complete JSON encoding required")
    return value


def same_value(left, right):
    return encoded(left) == encoded(right)


def put(root, name, raw, mode=0o600):
    path = Path(root) / relative(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    need(path.parent.resolve(strict=True) == path.parent, "linked evidence parent")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), mode); os.fsync(stream.fileno())
    return {**identity(raw), "path": str(path)}


def fresh(output, root, baseline_root):
    path = Path(output)
    need(path.is_absolute() and path.resolve() == path and not os.path.lexists(path)
         and not path.is_relative_to(root) and not path.is_relative_to(baseline_root),
         "fresh external evidence directory required")
    path.mkdir(parents=True, mode=0o700)
    return path


def command(output, label, argv, *, cwd, environment=None, timeout=7200):
    relative(label)
    need("/" not in label and type(timeout) is int and timeout > 0, "bounded command label and timeout required")
    argv = list(map(str, argv)); started = time.monotonic()
    row = {"argv": argv, "cwd": str(cwd), "timeout_seconds": timeout, "timed_out": False}
    process = None
    try:
        process = subprocess.Popen(argv, cwd=cwd, env=environment, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True, umask=0o022)
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            row["timed_out"] = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                stdout, stderr = process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                stdout, stderr = process.communicate()
        row["returncode"] = process.returncode
    except BaseException as error:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
        row.update(returncode=None, launch_error={"type": type(error).__name__, "message": str(error)})
        stdout, stderr = b"", b""
    row["elapsed_seconds"] = time.monotonic() - started
    row["stdout"] = put(output, label + ".stdout.raw", stdout)
    row["stderr"] = put(output, label + ".stderr.raw", stderr)
    put(output, label + ".command.json", encoded(row))
    need(type(row["returncode"]) is int and row["returncode"] == 0
         and row["timed_out"] is False and "launch_error" not in row,
         "actual command failed: " + label)
    return row, stdout


def baseline_snapshot(group, baseline_root):
    baseline = history.canonical_root(baseline_root)
    history.commit(baseline, history.BASELINE_COMMIT, tree=history.BASELINE_TREE)
    need(not history.git(baseline, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
         "genuine C1 baseline must be clean")
    need(group in BASELINE_MODULES, "one fixed baseline publication group required")
    module = BASELINE_MODULES[group]
    program = (
        "import importlib,json,pathlib,sys; "
        "root=pathlib.Path(sys.argv[1]); sys.path.insert(0,str(root)); "
        "name=sys.argv[2]; p=importlib.import_module(name); "
        "assert pathlib.Path(p.__file__).resolve()==root/(name.replace('.','/')+'.py'); "
        "print(json.dumps(p.verify_existing(root),sort_keys=True))"
    )
    result = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", program, str(baseline), module],
                            cwd=baseline, capture_output=True, timeout=300)
    need(result.returncode == 0 and len(result.stdout) <= 16 << 20,
         "unchanged genuine C1 verifier refused: " + result.stderr.decode(errors="replace")[:2048])
    value = exact_json(result.stdout)
    archives, outputs = BASELINE_COUNTS[group]
    need(type(value) is dict and type(value.get("sources")) is dict
         and type(value.get("outputs")) is dict and len(value["outputs"]) == outputs
         and value.get("carrier_count" if group == "arm" else "native_archive_count") == archives,
         "complete genuine C1 group verification required")
    if group == "node":
        need(type(value.get("native_member_count")) is int and value["native_member_count"] == 49,
             "complete original 49-member Node domain required")
    all_names = set(value["sources"]) | set(value["outputs"])
    captured = capture(baseline, all_names)
    for role in ("sources", "outputs"):
        need(identities(portable({name: captured[name] for name in value[role]})) == value[role],
             "genuine C1 verifier bytes changed during capture")
        modes = value["source_modes" if role == "sources" else "output_modes"]
        need(set(modes) == set(value[role]) and all(type(mode) is int and mode == captured[name][1]["mode"]
             for name, mode in modes.items()), "genuine C1 verifier mode capture differs")
    entries = {}
    raw_tree = history.git(baseline, "ls-tree", "-r", "-z", history.BASELINE_COMMIT)
    for record in raw_tree.split(b"\0"):
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        name = raw_name.decode("utf-8")
        if name not in all_names:
            continue
        mode, kind, oid = metadata.split()
        need(name not in entries and mode in (b"100644", b"100755") and kind == b"blob"
             and re.fullmatch(rb"[0-9a-f]{40}", oid), "exact ordinary C1 Git source required")
        body, row = captured[name]
        need(history.object_id("blob", body) == oid.decode()
             and bool(row["mode"] & 0o111) == (mode == b"100755"),
             "genuine C1 file differs from its actual committed blob or executable class")
        entries[name] = {"git_blob": oid.decode(), "git_mode": mode.decode()}
    need(set(entries) == all_names, "complete genuine C1 source/output Git roster required")
    unchanged(baseline, captured)
    return {"root": baseline, "group": group, "verification": value, "captured": captured,
            "entries": entries, "verifier_streams": {"stdout": identity(result.stdout),
                                                    "stderr": identity(result.stderr)}}


def baseline_unchanged(baseline):
    unchanged(baseline["root"], baseline["captured"])
    history.commit(baseline["root"], history.BASELINE_COMMIT, tree=history.BASELINE_TREE)
    need(not history.git(baseline["root"], "status", "--porcelain=v1", "-z", "--untracked-files=all"),
         "genuine C1 baseline changed")


def committed_files(root, head, captured):
    """Bind every actual current input or final product to the real current commit."""
    root = history.canonical_root(root)
    tree = history.commit(root, head)
    need(type(captured) is dict and captured, "complete actual committed file map required")
    expected = set(relative(name) for name in captured)
    entries = {}
    for record in history.git(root, "ls-tree", "-r", "-z", head).split(b"\0"):
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        name = raw_name.decode("utf-8")
        if name not in expected:
            continue
        mode, kind, oid = metadata.split()
        need(name not in entries and mode in (b"100644", b"100755") and kind == b"blob"
             and re.fullmatch(rb"[0-9a-f]{40}", oid), "ordinary committed file required: " + name)
        raw, row = captured[name]
        need(history.object_id("blob", raw) == oid.decode()
             and bool(row["mode"] & 0o111) == (mode == b"100755"),
             "current file differs from its actual HEAD blob or executable class: " + name)
        entries[name] = {"git_blob": oid.decode(), "git_mode": mode.decode()}
    need(set(entries) == expected, "complete current file roster is not committed at the actual HEAD")
    unchanged(root, captured)
    need(history.commit(root, head) == tree, "current HEAD changed during complete Git binding")
    return {"head": head, "source_tree": tree, "file_count": len(entries), "entries": entries}


def _candidate_readback(root, files, baseline, captured):
    """Private installation readback; it deliberately makes no committed-output claim."""
    observed = capture(root, files)
    need(all(raw == files[name] and row["mode"] == baseline["captured"][name][1]["mode"]
             for name, (raw, row) in observed.items()), "complete candidate output readback differs")
    unchanged(root, captured); unchanged(root, observed); baseline_unchanged(baseline)
    return {"outputs": identities(portable(observed)), "committed_outputs_verified": False,
            "candidate_readback_only": True}

def current_source_modes(module_name, result, rows):
    """Validate each unchanged upstream reader's exact mode representation."""
    protocols = {
        "hia.platform.executor_schedule_native_v1.publish": "octal4",
        "hia.platform.executor_profile_native_v1.publish": "octal4",
        "hia.platform.worker_proc_identity_consumer_v1.publish": "integer",
        "hia.platform.mempool_durable_node_v1.publish": "absent",
    }
    need(type(module_name) is str and module_name in protocols,
         "unknown current publication mode protocol")
    protocol = protocols[module_name]
    if protocol == "absent":
        need("source_modes" not in result, "unexpected current publication mode map")
        return
    modes = result.get("source_modes")
    need(type(modes) is dict and set(modes) == set(result["sources"]),
         "complete exact current publication mode map required")
    for name, value in modes.items():
        physical = rows[name]["mode"]
        need(type(physical) is int and 0 <= physical <= 0o777,
             "exact physical source mode required")
        if protocol == "octal4":
            need(type(value) is str and value == format(physical, "04o"),
                 "current publication octal source mode differs")
        else:
            need(type(value) is int and value == physical,
                 "current publication integer source mode differs")


def current_publication(module, root, output_names):
    need(Path(module.__file__).resolve().is_relative_to(root), "publication loaded outside current root")
    result = module.verify_existing(root)
    need(type(result) is dict and type(result.get("sources")) is dict and result["sources"],
         "complete current publication source map required")
    names = set(result["sources"]) | set(output_names)
    captured = capture(root, names)
    rows = portable(captured)
    need(identities({name: rows[name] for name in result["sources"]}) == result["sources"],
         "current publication source changed during capture")
    if "outputs" in result:
        need(set(result["outputs"]) == set(output_names)
             and identities({name: rows[name] for name in output_names}) == result["outputs"],
             "current publication output map differs")
    current_source_modes(module.__name__, result, rows)
    return {"sources": result["sources"], "outputs": identities({name: rows[name] for name in output_names}),
            "captured": captured}


def current_inputs(root):
    return {
        "executor": current_publication(scheduler, root, scheduler.OUTPUTS),
        "proc": current_publication(proc, root, tuple(proc.NATIVE + name for name in proc.OUTPUTS)),
        "profile": current_publication(profile_native, root, profile_native.OUTPUTS),
    }


def extra_names(root, selected):
    names = set(EPOCH_SOURCES) | set(history.source_names(root))
    for row in selected.values():
        names.update(row["sources"]); names.update(row["outputs"])
    return names


def closed_names(root, names, outputs):
    need(Path(root) == ROOT == legacy.retained.ROOT, "one physical import-closure root required")
    names = set(relative(name) for name in names)
    names, imported = legacy.retained.python_inputs(names)
    need(not set(names).intersection(outputs), "publication has a generated source cycle")
    for name, raw in imported.items():
        need(read(root, name)[0] == raw, "static Python dependency changed during closure capture")
    return tuple(sorted(names))


def admission(root, head, baseline_root, self_name, loaded):
    root = history.canonical_root(root)
    need(root == ROOT and Path(__file__).resolve() == root / SELF
         and read(root, SELF)[0] == LOADED and read(root, self_name)[0] == loaded,
         "publisher must execute its actual current source")
    view = history.prepare_view(root, head, baseline_root)
    need(view["file_projection_performed"] is False
         and view["source_contract"]["committed_source_verified"] is True,
         "committed current source and genuine C1 baseline required")
    return view


def manifest_reference(baseline, name):
    raw, row = baseline["captured"][name]
    value = canonical_json(raw)
    return {"path": name, "identity": identity(raw), "git_blob": baseline["entries"][name]["git_blob"],
            "git_mode": baseline["entries"][name]["git_mode"], "physical_mode": row["mode"],
            "content": value}


def envelope(group, carrier, reference, sources, group_sources, native_files, dependencies, publisher):
    need(type(group) is str and group in BASELINE_MODULES and type(carrier) is str and carrier,
         "one exact publication carrier required")
    for rows in (sources, group_sources, dependencies):
        need(type(rows) is dict, "complete source dictionary required")
        for name, row in rows.items():
            relative(name); pin_shape(row)
    need(sources and set(sources) <= set(group_sources) | set(dependencies),
         "carrier source domain exceeds its complete group inputs")
    need(all(same_value(row, dependencies[name] if name in dependencies else group_sources[name])
             for name, row in sources.items()), "carrier source identity differs from its actual input")
    need(type(reference) is dict and set(reference) ==
         {"path", "identity", "git_blob", "git_mode", "physical_mode", "content"},
         "complete true C1 manifest reference required")
    relative(reference["path"])
    need(reference["git_mode"] == "100644" and reference["physical_mode"] == 0o644
         and history.object_id("blob", encoded(reference["content"])) == reference["git_blob"]
         and identity(encoded(reference["content"])) == reference["identity"],
         "complete canonical C1 native manifest identity differs")
    need(type(publisher) is dict and set(publisher) == {"path", "bytes", "sha256", "mode"},
         "complete current publisher identity required")
    relative(publisher["path"]); pin_shape({key: publisher[key] for key in ("bytes", "sha256", "mode")})
    need(type(native_files) is dict and native_files, "complete native file identities required")
    for name, row in native_files.items():
        relative(name); pin_shape(row)
    need(not set(native_files).intersection(set(sources) - set(dependencies)),
         "native output cannot be its own ordinary source")
    need(all(same_value(native_files[name], dependencies[name])
             for name in set(native_files) & set(dependencies)),
         "shared native dependency must equal the preceding generated file")
    need(publisher["path"] in group_sources
         and same_value({key: publisher[key] for key in ("bytes", "sha256", "mode")},
                        group_sources[publisher["path"]]), "publisher identity differs from captured source")
    return {
        "schema": SCHEMA, "group": group, "carrier": carrier,
        "status": "CURRENT_SOURCE_BOUND_GENUINE_C1_NATIVE_ARCHIVE",
        "baseline_commit": history.BASELINE_COMMIT, "baseline_tree": history.BASELINE_TREE,
        "baseline_manifest": copy.deepcopy(reference),
        "source_transition": {"path": history.CONTRACT, **history.CONTRACT_IDENTITY},
        "publisher": copy.deepcopy(publisher),
        "sources": copy.deepcopy(dict(sorted(sources.items()))),
        "complete_group_source_map": identity(encoded(dict(sorted(group_sources.items())))),
        "generated_dependencies": copy.deepcopy(dict(sorted(dependencies.items()))),
        "native_files": copy.deepcopy(dict(sorted(native_files.items()))),
        "scope": copy.deepcopy(SCOPE),
    }


def manifest_constants(binding, before_raw, current_raw):
    """Change only exact MANIFEST identity constants in a verified typed projection."""
    need(type(binding) is bytes and type(before_raw) is bytes and type(current_raw) is bytes,
         "whole binding and manifest bytes required")
    old_digest, new_digest = identity(before_raw)["sha256"], identity(current_raw)["sha256"]
    pattern = rb'(pub const MANIFEST_SHA256:\s*&str\s*=\s*)"' + old_digest.encode() + rb'";'
    need(len(re.findall(pattern, binding)) == 1, "one exact complete manifest digest constant required")
    result = re.sub(pattern, lambda match: match[1] + b'"' + new_digest.encode() + b'";', binding)
    size_pattern = rb'(pub const MANIFEST_BYTES:\s*(?:usize|u64)\s*=\s*)' + str(len(before_raw)).encode() + rb';'
    if b"pub const MANIFEST_BYTES:" in result:
        need(len(re.findall(size_pattern, result)) == 1, "one exact manifest extent constant required")
        result = re.sub(size_pattern, lambda match: match[1] + str(len(current_raw)).encode() + b";", result)
    return result


def header(binding, publisher):
    lines = binding.splitlines(keepends=True)
    need(lines and lines[0].startswith(b"//"), "original generated binding header required")
    lines[0] = ("// Generated by " + publisher + "; native ABI constants retain genuine C1 values.\n").encode()
    return b"".join(lines)


def install_files(root, files, previous, captured, verify):
    """Keep readback and verification inside an owned, rollback-safe output transaction."""
    need(set(files) == set(previous) and files, "complete exact output transaction required")
    staged, states, descriptors, installed, owned = {}, {}, {}, [], {}
    def stage(name, raw, mode):
        parent = (root / name).parent
        need(parent.resolve(strict=True) == parent, "linked output parent")
        descriptor, temporary = tempfile.mkstemp(prefix=".profile-epoch-", dir=parent)
        temporary = Path(temporary)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), mode); os.fsync(stream.fileno())
            return temporary
        except BaseException:
            temporary.unlink(missing_ok=True); raise
    try:
        unchanged(root, captured); unchanged(root, previous)
        for name, raw in sorted(files.items()):
            staged[name] = stage(name, raw, previous[name][1]["mode"])
            descriptors[name] = os.open(staged[name], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            states[name] = read(staged[name].parent, staged[name].name)
            need(states[name][1]["state"] == list(file_state(os.fstat(descriptors[name]))),
                 "staged publication descriptor differs")
        unchanged(root, captured); unchanged(root, previous)
        for name in sorted(files):
            need(read(root, name) == previous[name], "concurrent destination change")
            need(read(staged[name].parent, staged[name].name) == states[name], "staged output changed")
            os.replace(staged[name], root / name); installed.append(name)
            info = os.fstat(descriptors[name])
            owned[name] = (files[name], {**identity(files[name]), "mode": stat.S_IMODE(info.st_mode),
                                         "state": list(file_state(info))})
            need(read(root, name) == owned[name] and owned[name][0] == files[name]
                 and owned[name][1]["mode"] == previous[name][1]["mode"]
                 and owned[name][1]["state"] == list(file_state(os.fstat(descriptors[name]))),
                 "owned installed output differs")
        unchanged(root, captured)
        result = verify()
        unchanged(root, captured); unchanged(root, owned)
        return result
    except BaseException as error:
        conflicts = []
        for name in reversed(installed):
            temporary = None
            try:
                need(read(root, name) == owned[name], "concurrent output preserved during rollback")
                temporary = stage(name, previous[name][0], previous[name][1]["mode"])
                need(read(root, name) == owned[name], "concurrent output preserved before restore")
                os.replace(temporary, root / name)
                raw, row = read(root, name)
                need(raw == previous[name][0] and row["mode"] == previous[name][1]["mode"],
                     "restored publication readback differs")
            except BaseException as conflict:
                conflicts.append({"path": name, "error": str(conflict)})
            finally:
                if temporary is not None and temporary.exists():
                    temporary.unlink()
        if conflicts:
            error.add_note("Every safe restore attempted; conflicting destinations preserved: " +
                           json.dumps(conflicts, sort_keys=True))
        raise
    finally:
        for descriptor in descriptors.values():
            os.close(descriptor)
        for name, path in staged.items():
            if path.exists() or path.is_symlink():
                try:
                    if read(path.parent, path.name) == states.get(name):
                        path.unlink()
                except (OSError, ValueError):
                    pass


def worker_layout(baseline):
    roster_raw = baseline["captured"][legacy.retained.ROSTER][0]
    contract = canonical_json(roster_raw)
    need(legacy.output_names(contract) == tuple(sorted(baseline["verification"]["outputs"])),
         "complete C1 Worker carrier layout differs")
    rows = []
    for profile, manifest, binding in legacy.manifest_rows(contract):
        if profile is None:
            matches = [(directory, stem) for directory, stem in legacy.original.original.INDEPENDENT
                       if directory + stem + "_manifest.json" == manifest]
            need(len(matches) == 1, "one exact independent carrier required")
            directory, stem = matches[0]
            archive = directory + stem + "_archive.hex"
            carrier = stem
        else:
            archive = legacy.retained.CURRENT + contract["profiles"][profile]["archive"]
            carrier = profile
        rows.append({"profile": profile, "carrier": carrier, "manifest": manifest,
                     "binding": binding, "archive": archive, "physical": False})
    for label, module_name, stem in legacy.PHYSICAL:
        rows.append({"profile": None, "carrier": label,
                     "manifest": legacy.WORKER + stem + "_manifest.json",
                     "binding": legacy.WORKER + stem + "_binding.rs",
                     "archive": legacy.WORKER + stem + "_archive.hex",
                     "physical": True, "producer": module_name})
    need(len(rows) == 18 and len({row["manifest"] for row in rows}) == 18,
         "complete eighteen distinct Worker carriers required")
    return rows


def snapshot(root, head, baseline_root):
    view = admission(root, head, baseline_root, SELF, LOADED)
    root = Path(root)
    baseline = baseline_snapshot("worker", baseline_root)
    selected = current_inputs(root)
    extra = extra_names(root, selected)
    names = closed_names(root, set(baseline["verification"]["sources"]) | extra,
                         baseline["verification"]["outputs"])
    captured = capture(root, names)
    committed_files(root, head, captured)
    for value in selected.values():
        need(all(captured[name] == row for name, row in value["captured"].items()),
             "current selected caller changed")
    return view, baseline, captured, extra


def render_files(baseline, captured, extra):
    sources = portable(captured)
    files = {name: baseline["captured"][name][0] for name in baseline["verification"]["outputs"]}
    for row in worker_layout(baseline):
        name, binding = row["manifest"], row["binding"]
        before_raw = baseline["captured"][name][0]
        before = canonical_json(before_raw)
        projected = copy.deepcopy(before)
        dependencies = {}
        if row["physical"]:
            selected_names = set(before["source_map"]) | set(extra)
            selected_sources = {path: sources[path] for path in sorted(selected_names)}
            projected["source_map"] = selected_sources
        else:
            selected_sources = sources
            projected["sources"] = identities(selected_sources)
        if row["profile"] == "log_append":
            shared = projected["shared_ack"]
            ack = legacy.retained.CURRENT + "ack_append_source.json"
            shared["manifest"] = identity(files[ack])
            shared["binding_files"] = {leaf: identity(files[legacy.retained.CURRENT + leaf])
                                       for leaf in shared["binding_files"]}
            shared["source_inputs"] = len(sources)
            dependency_names = {ack} | {legacy.retained.CURRENT + leaf for leaf in shared["binding_files"]}
            dependencies = {path: {**identity(files[path]), "mode": 0o644}
                            for path in sorted(dependency_names)}
        native_names = {row["archive"]}
        for key in ("linker_script", "shared_linker_script"):
            item = before.get(key)
            if type(item) is dict and item.get("path") in files:
                native_names.add(item["path"])
        native = {path: {**identity(files[path]), "mode": baseline["captured"][path][1]["mode"]}
                  for path in sorted(native_names)}
        value = envelope("worker", row["carrier"], manifest_reference(baseline, name),
                         selected_sources, sources, native, dependencies,
                         {"path": SELF, **sources[SELF]})
        raw, projection_raw = encoded(value), encoded(projected)
        if row["physical"]:
            typed = legacy.original.physical_binding(baseline["captured"][binding][0],
                                                     before, before_raw, projected, projection_raw)
        else:
            typed = legacy.expected_binding(row["profile"], baseline["captured"][binding][0],
                                            before, before_raw, projected, projection_raw)
        files[name] = raw
        files[binding] = header(manifest_constants(typed, projection_raw, raw), SELF)
    need(set(files) == set(baseline["verification"]["outputs"]), "complete fifty-six-file publication required")
    return files


def verify_existing(root, head, baseline_root):
    view, baseline, captured, extra = snapshot(root, head, baseline_root)
    root = Path(root)
    observed = capture(root, baseline["verification"]["outputs"])
    expected = render_files(baseline, captured, extra)
    need(all(raw == expected[name] and row["mode"] == baseline["captured"][name][1]["mode"]
             for name, (raw, row) in observed.items()), "current Worker envelope or typed binding differs")
    committed_files(root, head, observed)
    unchanged(root, captured); unchanged(root, observed); baseline_unchanged(baseline)
    history.verify_view(root, head, baseline_root, view)
    return {"sources": identities(portable(captured)),
            "source_modes": {name: row["mode"] for name, row in portable(captured).items()},
            "outputs": identities(portable(observed)),
            "output_modes": {name: row["mode"] for name, row in portable(observed).items()},
            "native_archive_count": 18, "file_count": 56, "source_epoch": history.CONTRACT_IDENTITY,
            "ordinary_worker_execution_claimed": False, "whole_chain_native": False,
            "native_execution_repeated_by_this_verifier": False,
            "committed_sources_verified": True, "committed_outputs_verified": True}


def build(root, head, baseline_root, output, compiler, toolchain, *, workers=2, install=False):
    root = history.canonical_root(root); baseline_root = history.canonical_root(baseline_root)
    need(platform.system() == "Linux" and platform.machine() == "x86_64",
         "actual native Linux x86_64 production required")
    need(type(workers) is int and 1 <= workers <= 4, "one to four genuine native workers required")
    output = fresh(output, root, baseline_root)
    report = {"schema": "trnm.executor-profile-current-worker-publication.v1", "status": "FAIL",
              "installed": False, "whole_chain_native": False, "ordinary_worker_execution_claimed": False,
              "current_native_emission_claimed": False, "production_activation": False}
    try:
        view, baseline, captured, extra = snapshot(root, head, baseline_root)
        previous = capture(root, baseline["verification"]["outputs"])
        compiler, toolchain = Path(compiler).resolve(strict=True), Path(toolchain).resolve(strict=True)
        compiler_raw, compiler_row = read(compiler.parent, compiler.name)
        need(identity(compiler_raw) == proc.COMPILER, "sealed original native compiler differs")
        put(output, "source-contract.json", encoded(view))
        put(output, "current-inputs.json", encoded({name: row for name, (_, row) in captured.items()}))
        put(output, "baseline-inputs.json", encoded({name: row for name, (_, row) in baseline["captured"].items()}))
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",
                           HIA_TOOLCHAIN_ROOT=str(toolchain), HIA_NATIVE_COMPILER=str(compiler),
                           HIA_NATIVE_COMPILER_SHA256=proc.COMPILER["sha256"])
        environment.pop("PYTHONPATH", None); environment.pop("PYTHONHOME", None)
        native = output / "genuine-c1-native"
        program = ("import pathlib,sys; sys.path.insert(0,sys.argv[1]); "
                   "from hia.platform.executor_schedule_source_v1 import publish as p; "
                   "assert pathlib.Path(p.__file__).resolve()==pathlib.Path(sys.argv[1])/"
                   "'hia/platform/executor_schedule_source_v1/publish.py'; "
                   "p.build(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),pathlib.Path(sys.argv[4]),"
                   "workers=int(sys.argv[5]),install=False)")
        row, _ = command(output, "genuine-c1-worker", [sys.executable, "-I", "-B", "-c", program,
                         baseline_root, native, compiler, toolchain, workers],
                         cwd=baseline_root, environment=environment)
        native_raw, _ = read(native, "result.json")
        result = canonical_json(native_raw)
        need(result["status"] == "EIGHTEEN_X64_CARRIERS_EMITTED_EXECUTOR_CLOSURE_BOUND"
             and result["installed"] is False and result["actual_emitted_carriers"] == 18
             and result["source_bytes_and_modes_unchanged"] is True
             and result["native_archives_byte_identical"] is True
             and set(result["files"]) == set(baseline["verification"]["outputs"]),
             "complete actual unchanged C1 eighteen-carrier production required")
        produced = capture(native / "publication", result["files"])
        need(identities(portable(produced)) == result["files"], "actual fresh native product bytes differ")
        for name in produced:
            if name.endswith((".hex", ".ld")):
                need(produced[name][0] == baseline["captured"][name][0],
                     "fresh native machine file differs from the genuine C1 archive")
        baseline_unchanged(baseline); unchanged(root, captured); unchanged(root, previous)
        history.verify_view(root, head, baseline_root, view)
        need(read(compiler.parent, compiler.name) == (compiler_raw, compiler_row),
             "native compiler changed during production")
        files = render_files(baseline, captured, extra)
        for name, raw in files.items():
            put(output / "publication", name, raw, previous[name][1]["mode"])
        if install:
            verified = install_files(root, files, previous, captured,
                                     lambda: _candidate_readback(root, files, baseline, captured))
            need(verified["outputs"] == {name: identity(raw) for name, raw in files.items()},
                 "final transactional Worker verification differs")
        unchanged(root, captured); baseline_unchanged(baseline)
        history.verify_view(root, head, baseline_root, view)
        report.update(status="EIGHTEEN_GENUINE_C1_ARCHIVES_CURRENT_PROFILE_SOURCES_BOUND",
                      installed=install, actual_emitted_carriers=18, complete_file_count=56,
                      source_count=len(captured), source_map=portable(captured),
                      files={name: identity(raw) for name, raw in sorted(files.items())},
                      source_interval_unchanged=True, baseline_interval_unchanged=True,
                      committed_sources_verified=True, committed_outputs_verified=False,
                      genuine_c1_native_production={"path": str(native / "result.json"), **identity(native_raw)},
                      command=row, actual_native_metadata_retained_external=True,
                      published_native_manifest_origin="actual committed C1",
                      source_epoch=history.CONTRACT_IDENTITY)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        put(output, "result.json", encoded(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "baseline-root", "output", "compiler", "toolchain-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 5))
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    value = build(args.root, args.head, args.baseline_root, args.output, args.compiler,
                  args.toolchain_root, workers=args.workers, install=args.install)
    print(json.dumps({"status": value["status"], "files": value["complete_file_count"],
                      "sources": value["source_count"], "installed": value["installed"]}))


if __name__ == "__main__":
    main()
