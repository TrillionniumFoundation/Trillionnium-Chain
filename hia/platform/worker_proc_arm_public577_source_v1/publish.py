"""Rebuild nine ARM carriers in the exact retained owner view and bind current sources."""
from __future__ import annotations

import argparse
import copy
import ctypes
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import struct
import tempfile
import subprocess
import sys
import threading
import time
import traceback

from hia.platform.worker_registry_current_v1 import arm_collector as retained
from hia.platform.worker_registry_current_v1 import source_history as registry
from hia.platform.worker_collector_aarch64_v1 import task as task_owner
from hia.platform.worker_proc_identity_consumer_v1 import publish as proc
from hia.platform.worker_proc_children_consumer_v1 import publish as children
from hia.platform.worker_proc_public577_source_v1 import source_history as history
from hia.platform.worker_proc_public577_source_v1 import registry_view
from hia.platform.registry_observed_outcome_epoch_v1 import source_epoch as registry_epoch
from hia.platform.worker_ingress_flush_update_aarch64_v1 import cargo as flush
from hia.platform.worker_journal_ingress_snapshot_aarch64_cargo_v1 import cargo as snapshot
from hia.platform.worker_profiles_dual_arch_v1 import rebind as closure

ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/worker_proc_arm_public577_source_v1/"
SOURCE_ADDITIONS = (
    'hia/platform/node_initialization_current_v1/install_publication.py',
    'hia/platform/node_integrated_public577_source_v1/__init__.py',
    'hia/platform/node_integrated_public577_source_v1/publish.py',
    'hia/platform/node_integrated_source_v1/publish.py',
    'hia/platform/node_integrated_source_v2/publish.py',
    'hia/platform/registry_observed_outcome_epoch_v1/CONTRACT.md',
    'hia/platform/registry_observed_outcome_epoch_v1/source-epoch.json',
    'hia/platform/registry_observed_outcome_epoch_v1/source_epoch.py',
    'hia/platform/registry_observed_outcome_epoch_v1/source_epoch_controls.py',
    'hia/platform/worker_proc_arm_public577_source_v1/__init__.py',
    'hia/platform/worker_proc_arm_public577_source_v1/publish.py',
    'hia/platform/worker_proc_public577_source_v1/__init__.py',
    'hia/platform/worker_proc_public577_source_v1/publish.py',
    'hia/platform/worker_proc_public577_source_v1/registry_view.py',
    'hia/platform/worker_proc_public577_source_v1/source-transition.json',
    'hia/platform/worker_proc_public577_source_v1/source_history.py',
    'hia/platform/worker_subreaper_current_v3/source-epoch.json',
    'hia/tests/mempool_current_source_epoch_v3.py',
    'hia/tests/mempool_typed_phases_current_scope_v2.py',
    'hia/tests/mempool_typed_phases_current_scope_v3.py',
    'hia/tests/node_integrated_public577_source_scope_v1.py',
    'hia/tests/worker_proc_arm_public577_source_scope_v1.py',
    'hia/tests/worker_proc_public577_source_scope_v1.py',
    'hia/tools/component_partition.py',
    'hia/tools/mempool_typed_phases_current_route_v2.py',
    'hia/tools/mempool_typed_phases_current_route_v3.py',
    'hia/tools/node_history_binding_current_route_v2.py',
    'hia/tools/node_history_binding_current_route_v3.py',
    'hia/tools/node_history_full_owner_current_route_v2.py',
    'hia/tools/node_history_legacy_kv_current_route_v2.py',
    'hia/tools/node_history_persistent_current_route_v2.py',
    'hia/tools/worker_node_public577_source_route_v1.py',
    'trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs',
    'trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs',
)
OWN = (HERE + "__init__.py", HERE + "publish.py",
       "hia/platform/worker_proc_arm_source_v1/publish.py",
       "hia/platform/worker_proc_arm_source_v1/CONTRACT.md",
       "hia/tests/test_worker_proc_arm_source_publication.py",
       "hia/tests/worker_proc_arm_public577_source_scope_v1.py",
       "hia/tests/worker_proc_public577_source_scope_v1.py",
       "hia/tests/node_integrated_public577_source_scope_v1.py",
       "hia/tools/worker_node_public577_source_route_v1.py",
       "hia/platform/worker_proc_public577_source_v1/publish.py",
       *registry.SOURCES, *registry_epoch.SOURCES, *SOURCE_ADDITIONS)
PROFILES = dict(retained.PROFILES,
    flush=(flush.DESTINATION + "/", flush.FILES[0], flush.FILES[2], flush.FILES[1]),
    snapshot=(snapshot.DESTINATION + "/", snapshot.FILES[0], snapshot.FILES[2],
              snapshot.FILES[1], snapshot.FILES[3]))
OUTPUTS = tuple(sorted(prefix + name for prefix, *names in PROFILES.values() for name in names))
NODE_NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
REPORTS = frozenset(("process", "clock", "shell_leaf", "decisions", "task",
                     "emission", "matrix", "semantic", "distance"))
ORDER = ("process", "clock", "shell_leaf", "decisions", "task", "ack", "log", "flush", "snapshot")
ARCHIVES = {
    "ack": {"bytes":368938,"sha256":"7717be7c478820b0e0f443a353f88ad4dd263df85998d410597ea4163e3f8f43"},
    "clock": {"bytes":10678,"sha256":"8305446654cf808c5a38397d392622610ba7d6142be28c4c2eed9717659477c1"},
    "decisions": {"bytes":1317162,"sha256":"656d0d80a0d4e3900e85d318f4d459b1f14b8652d155c36525696630125bb144"},
    "log": {"bytes":111390,"sha256":"3e6ab9aad0f8598191f8943e2ec53f6fe774d683953a63d01aa89f0e2df840f6"},
    "process": {"bytes":61066,"sha256":"376a059fa8fd95a8d98fa2b0153ffd230ebee45673c2a60aae9f97705c3fdba4"},
    "shell_leaf": {"bytes":8830,"sha256":"e1ff595caa5204412a07174d52295b370c44c64bc45bfcd0e604dfcbb0c04925"},
    "task": {"bytes":57348,"sha256":"5819322ddeb92e19cd9947e15c7201995106df948c2d72690f8430aa06266cff"},
    "flush": {"bytes":147618,"sha256":"72eea78bc81157eb7640d64d3288aff50d78bc6acb7e0369161320fd6af37426"},
    "snapshot": {"bytes":1104736,"sha256":"9f2df35191deadf88534ed50a51665fed21cea612569f341bffeaa5d5ba3d277"}
}
ENCODINGS = {
    "ack": {"bytes":745563,"sha256":"98d4f3ffae657b4aa02b7a50ed577113d81d944171700dedc4efd96433155b6d"},
    "clock": {"bytes":21579,"sha256":"bbb4a15e98d4563cc096417838838da9a18c9ae1513f882a49bfdbf2ec7da941"},
    "decisions": {"bytes":2661765,"sha256":"ab82c94d8006fc437125e87e6c8fea9632b14893e8b89bf3aa7c1da00dcf44f6"},
    "flush": {"bytes":295237,"sha256":"7d28cc0961ab6d0dda2671dd7beaf6a04b46cb81db5dbd6c40a23d793334d3db"},
    "log": {"bytes":225101,"sha256":"b41d95b2a0cb1519b5cb7d3ea6a6fa650dc0caaff4053cde316d912594011bdb"},
    "process": {"bytes":122133,"sha256":"ebccb4d3c25315b022c80bfd1dff96432bb6e2aaba1e4fc18a6e8c700c903bc3"},
    "shell_leaf": {"bytes":17844,"sha256":"f18065e773d5ef9db79639bf9657895351263cd07154d0b0493ecd1a95e330c3"},
    "snapshot": {"bytes":2209473,"sha256":"55452fef2a5fc067328273c5ecc10aadd176233bdadad8d461a5a04704b393d3"},
    "task": {"bytes":115891,"sha256":"8cea34280a831c8acae07ca804067608c4bfb5af77a8434860e092efe5b08793"}
}
SOURCE_ROSTERS = {
    "ack": {"bytes":19879,"count":338,"sha256":"c6e71b3bfab0427365178e3648040c9da857128b5c1403d9fbeb7bf49cdf823a"},
    "clock": {"bytes":12026,"count":211,"sha256":"0ba1c2e9b92b4bb4e45ed2756cb938aaae3d6bb44afb9d02d50ecfd632065217"},
    "decisions": {"bytes":88130,"count":1424,"sha256":"09c918692943060158bbb079af9b79c27a47dfd953436023f5ed9ad46c25d4cb"},
    "flush": {"bytes":39241,"count":564,"sha256":"41e48a79ccc497e282223c481c833f81f440680fc4e02d1a89d37b9edea9e084"},
    "log": {"bytes":20313,"count":342,"sha256":"20e0cd886f64866f439d0605d586c0e1a19d8422e8b5d2374a597b23d828279b"},
    "process": {"bytes":12998,"count":227,"sha256":"91748eabbc872a5e36c7d2ab32a60275cfba123c8f9320f760c735965091901c"},
    "shell_leaf": {"bytes":12021,"count":211,"sha256":"efcb7b2b748ad2fbc14240cc53aa4b08e957610bb591ccd9317526f71c751fe6"},
    "snapshot": {"bytes":13365,"count":225,"sha256":"331914681a4cff9819b272c8c7e06b8f88103738707c3f5bf85902a1b8abd012"},
    "task": {"bytes":12959,"count":224,"sha256":"c59bc531ab7069222857c2a556d1a13fecf93a1dac468f7688b3bfda808048fd"}
}
HEX_METADATA_PROFILES = ["ack","flush","log","snapshot"]
FIELD = "worker_proc_public577_registry_source_binding"
CHILDREN_FIELD = "worker_proc_children_current_source_binding"
LEGACY_FIELD = "worker_proc_current_source_binding"
need, read, identity, put, encoded = (
    retained.need, retained.s.read, retained.s.identity, retained.s.put, retained.s.jb
)


def name(value):
    need(isinstance(value, str) and value and PurePosixPath(value).as_posix() == value
         and not PurePosixPath(value).is_absolute() and ".." not in PurePosixPath(value).parts
         and not any(char in value for char in ("\\", "\0", "\r", "\n")),
         "canonical relative ARM source name required")
    return value


def decode(raw):
    def unique(rows):
        result = {}
        for key, value in rows:
            need(key not in result, "duplicate ARM publication JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def pin(path):
    raw, mode = read(Path(path))
    return {**identity(raw), "mode": mode}


def reference(path):
    return {"path": str(path), **pin(path)}


def fresh(path, root=ROOT):
    path = Path(path).absolute()
    need(path.resolve() == path and not path.exists() and not path.is_symlink()
         and not path.is_relative_to(root.resolve()), "fresh canonical external ARM output required")
    return path


def git(root, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    value = subprocess.run(["git", "-C", str(root), *args], env=env,
                           capture_output=True, check=True, timeout=60)
    return value.stdout


def materialized_sources(root):
    """Capture the real materialized Git source, including declared new source files."""
    raw = git(root, "ls-files", "--cached", "--others", "-z")
    names = [name(part.decode()) for part in raw.split(b"\0") if part]
    need(len(names) == len(set(names)), "duplicate materialized Git source")
    sparse = {part[2:].decode() for part in git(root, "ls-files", "-t", "-z").split(b"\0")
              if part.startswith(b"S ")}
    captured = {}
    for path in sorted(names):
        source = root / path
        if not source.exists() and not source.is_symlink():
            need(path in sparse, "missing non-sparse current source: " + path)
            continue
        captured[path] = pin(source)
    need(set(OWN).issubset(captured) and set(OUTPUTS).issubset(captured),
         "complete current ARM publisher and predecessor files required")
    return captured


def unchanged(root, captured, *, except_names=()):
    excluded = set(except_names)
    need(all(pin(root / path) == expected for path, expected in captured.items()
             if path not in excluded), "current ARM source byte/mode interval changed")


def physical_inputs(root, captured):
    """Bind current proc inputs without making generated Node outputs ARM inputs."""
    names = set(OWN) | set(proc.source_names(root)) | set(children.source_names(root)) | set(history.SOURCES) | {
        "hia/qualification/compiler-binding.json",
        "hia/tests/test_worker_proc_source_publication.py",
    }
    names.update(proc.NATIVE + path for path in proc.OUTPUTS)
    names.update(children.NATIVE + path for path in children.OUTPUTS)
    shared = root / "hia/platform/worker_proc_source_v1"
    names.update(path.relative_to(root).as_posix() for path in shared.iterdir()
                 if path.is_file() and path.suffix in (".py", ".json", ".md"))
    need("hia/platform/worker_proc_source_v1/source_history.py" in names,
         "shared exact current/prior source contract required")
    names, imported = closure.python_inputs(names)
    need(set(names).issubset(captured), "complete imported ARM source closure absent")
    need(all(read(root / path)[0] == raw for path, raw in imported.items()),
         "ARM publisher imports changed while captured")
    need(not set(names).intersection(OUTPUTS)
         and not any(path.startswith(NODE_NATIVE) for path in names),
         "generated ARM or Node output cannot be a new ARM input")
    return set(names)




def registry_inputs_binding(captured, execution_inputs, proof):
    """Bind exactly eight source leaves, independently of the thirty output files."""
    binding = registry_epoch.publication_binding(proof)
    names = set(registry_epoch.SOURCES)
    need(len(names) == 8 and set(execution_inputs) == names
         and set(proof["captured_paths"]) == names and proof["source_count"] == 8
         and not names.intersection(OUTPUTS),
         "exact eight source-only registry inputs required")
    for path in names:
        raw, expected = execution_inputs[path]
        need(set(expected) == {"bytes", "sha256", "mode"}
             and {**identity(raw), "mode": expected["mode"]} == expected
             and captured[path] == {**proof["current_sources"][path],
                                     "mode": proof["current_source_modes"][path]}
             and expected == {**proof["execution_view_sources"][path],
                               "mode": proof["execution_view_source_modes"][path]},
             "complete current/execution registry input differs: " + path)
    return binding


def registry_observation(root, captured, baseline):
    """Capture the actual source and a separate registry-only binding view seed."""
    names = physical_inputs(root, captured)
    for profile in ORDER:
        prefix, manifest_name, *_ = PROFILES[profile]
        value = decode(baseline[prefix + manifest_name][0])
        need(isinstance(value, dict) and isinstance(value.get("sources"), dict),
             "whole predecessor ARM source maps required")
        names.update(name(path) for path in value["sources"])
    names.difference_update(OUTPUTS)
    predecessor = {}
    need(set(baseline) == set(OUTPUTS) and len(baseline) == 30,
         "complete separate thirty-file ARM preimage required")
    for path, (raw, mode) in baseline.items():
        observed = {**identity(raw), "mode": mode}
        need(observed == captured[path] and read(root / path) == (raw, mode),
             "separate ARM product preimage changed: " + path)
        predecessor[path] = (raw, observed)
    need(names.issubset(captured)
         and not any(path.startswith(NODE_NATIVE) for path in names),
         "complete captured ARM binding view closure required")
    current = {}
    for path in sorted(names):
        raw, mode = read(root / path)
        expected = {**identity(raw), "mode": mode}
        need(expected == captured[path], "registry binding input changed: " + path)
        current[path] = (raw, expected)
    inputs = {path: current[path] for path in registry_epoch.SOURCES}
    head = registry.git(root, "rev-parse", "HEAD").decode().strip()
    execution, proof = registry_epoch.execution_view_inputs(root, inputs, head)
    binding = registry_inputs_binding(captured, execution, proof)
    return {"current": current, "baseline": predecessor, "execution": execution,
            "proof": proof, "binding": binding}


RETAINED_INPUTS = tuple(sorted(retained.OUTPUTS))
RETAINED_INPUT_SCHEMA = "trnm.worker-retained-arm-publication-inputs.v1"
RETAINED_VIEW_SCHEMA = "trnm.worker-proc-public577-registry-retained-arm-view.v1"


def retained_predecessor_inputs(root, baseline):
    """Read only the exact original publisher inputs from the real owner parent."""
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root,
         "canonical retained ARM source root required")
    need(set(baseline) == set(OUTPUTS) and len(baseline) == 30
         and all(mode == 0o644 for unused, mode in baseline.values()),
         "complete physical thirty-file ARM baseline required")
    need(all(read(root / path) == before for path, before in baseline.items()),
         "physical ARM predecessor changed before retained input recovery")
    need(len(RETAINED_INPUTS) == len(set(RETAINED_INPUTS)) == 23
         and RETAINED_INPUTS == tuple(sorted(retained.OUTPUTS))
         and set(RETAINED_INPUTS).issubset(OUTPUTS),
         "exact original twenty-three ARM input paths required")
    git(root, "merge-base", "--is-ancestor", history.PARENT, "HEAD")
    need(git(root, "rev-parse", history.PARENT + "^{tree}").decode().strip()
         == history.PARENT_TREE, "exact retained ARM parent tree required")
    entries = {}
    for row in git(root, "ls-tree", "-rz", history.PARENT, "--", *RETAINED_INPUTS).split(b"\0"):
        if not row:
            continue
        metadata, path = row.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        path = name(path.decode("utf-8"))
        need(path in RETAINED_INPUTS and path not in entries
             and mode == "100644" and kind == "blob"
             and re.fullmatch("[0-9a-f]{40}", oid) is not None,
             "exact retained ARM parent blob and mode required")
        entries[path] = oid
    need(tuple(sorted(entries)) == RETAINED_INPUTS,
         "complete retained ARM parent input roster required")
    files, rows = {}, {}
    for path in RETAINED_INPUTS:
        raw = git(root, "cat-file", "blob", entries[path])
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
        need(blob == entries[path], "complete retained ARM Git blob differs: " + path)
        files[path] = (raw, 0o644)
        rows[path] = {"git_blob": blob, "git_mode": "100644",
                      "physical_before": {**identity(baseline[path][0]), "mode": baseline[path][1]},
                      "retained_input": {**identity(raw), "mode": 0o644}}
    need(all(read(root / path) == before for path, before in baseline.items()),
         "physical ARM predecessor changed during retained input recovery")
    receipt = {
        "schema": RETAINED_INPUT_SCHEMA,
        "source_parent_commit": history.PARENT,
        "source_parent_tree": history.PARENT_TREE,
        "file_count": 23,
        "files": rows,
        "physical_baseline": {path: {**identity(raw), "mode": mode}
                              for path, (raw, mode) in sorted(baseline.items())},
        "physical_publication_modified": False,
        "historical_results_used_as_current_qualification": False,
        "original_producers_or_readers_changed": False,
    }
    return files, receipt


def verify_retained_inputs(view, receipt, baseline, *, root=ROOT):
    """Require all recovered bytes and their complete physical/historical provenance."""
    view = Path(view)
    need(view.is_absolute() and view.resolve(strict=True) == view
         and not view.is_relative_to(Path(root).resolve(strict=True)),
         "independent retained ARM execution view required")
    files, expected = retained_predecessor_inputs(root, baseline)
    need(receipt == expected, "exact retained ARM input recovery receipt required")
    need(all(read(view / path) == value for path, value in files.items()),
         "complete exact retained ARM input recovery required")
    return receipt


def restore_retained_inputs(root, view, baseline):
    """Pair the three inverse owner files with their original 23 publication inputs."""
    view = Path(view)
    need(view.is_absolute() and view.resolve(strict=True) == view
         and not view.is_relative_to(Path(root).resolve(strict=True)),
         "independent retained ARM execution view required")
    files, receipt = retained_predecessor_inputs(root, baseline)
    need(all(read(view / path) == baseline[path] for path in RETAINED_INPUTS),
         "copied current ARM input differs before retained recovery")
    staged = []
    try:
        for path, (raw, mode) in files.items():
            destination = view / path
            fd, temporary = tempfile.mkstemp(prefix=".proc-arm-retained-", dir=destination.parent)
            temporary = Path(temporary)
            info = os.fstat(fd)
            staged.append((path, temporary, (info.st_dev, info.st_ino)))
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), mode); os.fsync(stream.fileno())
            need(read(temporary) == (raw, mode), "complete retained ARM input staging required")
        for path, temporary, owner in staged:
            observed = temporary.lstat()
            need((observed.st_dev, observed.st_ino) == owner
                 and read(temporary) == files[path], "owned retained ARM input staging changed")
            need(read(view / path) == baseline[path],
                 "copied current ARM input changed during retained recovery")
            os.replace(temporary, view / path)
        return verify_retained_inputs(view, receipt, baseline, root=root)
    finally:
        for unused, temporary, owner in staged:
            try:
                observed = temporary.lstat()
            except FileNotFoundError:
                continue
            if (observed.st_dev, observed.st_ino) == owner:
                temporary.unlink()


def prepare_view(root, destination, captured, contract, history, registry_inputs, registry_proof):
    """Restore the exact registry epoch and the three independent caller inverses."""
    registry_binding = registry_inputs_binding(captured, registry_inputs, registry_proof)
    need(registry_epoch.REGISTRY not in history.PATHS, "disjoint registry and caller inverses required")
    destination = fresh(destination, root)
    destination.mkdir(parents=True, mode=0o700)
    changes = {}
    for path, expected in captured.items():
        raw, mode = read(root / path)
        need({**identity(raw), "mode": mode} == expected, "source changed before private copy")
        current = history.inverse(path, raw, contract) if path in history.PATHS else raw
        if path == registry_epoch.REGISTRY:
            current, registry_pin = registry_inputs[path]
            need(registry_pin["mode"] == mode, "registry execution mode changed")
        put(destination / path, current, mode)
        if current != raw:
            changes[path] = {"physical": identity(raw), "retained": identity(current), "mode": mode}
    need(set(changes) == set(history.PATHS) | {registry_epoch.REGISTRY} and len(changes) == 4,
         "exact registry plus three admitted owner files must differ in the private view")
    git(destination, "init", "-q", "-b", "feature/chain-hia-native")
    origin = git(root, "remote", "get-url", "origin").decode().strip()
    git(destination, "remote", "add", "origin", origin)
    objects = Path(git(root, "rev-parse", "--git-path", "objects").decode().strip())
    if not objects.is_absolute():
        objects = root / objects
    objects = objects.resolve(strict=True)
    put(destination / ".git/objects/info/alternates", (str(objects) + "\n").encode())
    head = git(root, "rev-parse", "HEAD").decode().strip()
    need(re.fullmatch("[0-9a-f]{40}", head) is not None, "actual Git owner head required")
    git(destination, "update-ref", "refs/heads/feature/chain-hia-native", head)
    unchanged(root, captured)
    verify_view(destination, captured, contract, history, registry_inputs=registry_inputs, root=root)
    return {"source_head": head, "source_objects": str(objects), "overrides": changes,
            "source_files": len(captured), "ordinary_arm_worker_executed": False,
            "new_git_commit_created": False, "historical_reader_code_changed": False,
            "registry_observed_outcome_source_binding": registry_binding,
            "current_registry_native_qualification": False}


def verify_view(view, captured, contract, history, *, registry_inputs, root=ROOT, except_names=()):
    excluded = set(except_names)
    for path, expected in captured.items():
        if path in excluded:
            continue
        raw, mode = read(root / path)
        need({**identity(raw), "mode": mode} == expected, "physical view input changed")
        wanted = history.inverse(path, raw, contract) if path in history.PATHS else raw
        if path == registry_epoch.REGISTRY:
            wanted, registry_pin = registry_inputs[path]
            need(identity(wanted) == {key: registry_pin[key] for key in ("bytes", "sha256")}
                 and registry_pin["mode"] == mode, "exact registry view input changed")
        need(read(view / path) == (wanted, mode), "private retained source view changed: " + path)


def check_source_roster(profile, sources):
    """Require all three exact addition layers and the unchanged complete old roster."""
    names = sorted(name(path) for path in sources)
    need(len(names) == len(set(names)), "duplicate current ARM registry source")
    current_names = list(names)
    added = set(SOURCE_ADDITIONS)
    need(tuple(sorted(added)) == SOURCE_ADDITIONS and len(added) == 34
         and added.issubset(names),
         "complete explicit public577 registry ARM additions required: " + profile)
    registry_added = registry.arm_additions(profile, ROOT)
    need(added.isdisjoint(registry_added) and registry_added.issubset(names),
         "complete current registry ARM additions required: " + profile)
    names = sorted(set(names) - added - registry_added)
    additions = history.arm_additions(ROOT, SOURCE_ROSTERS)
    need(profile in additions and added.isdisjoint(additions[profile])
         and set(additions[profile]).issubset(names),
         "complete independent ARM children source additions differ: " + profile)
    retained_names = sorted(set(names) - set(additions[profile]))
    need(profile in SOURCE_ROSTERS and len(names) == len(set(names))
         and {**identity(encoded(retained_names)), "count": len(retained_names)} == SOURCE_ROSTERS[profile]
         and set(current_names) == (set(retained_names) | registry_added | set(additions[profile]) | added),
         "complete independent ARM source-name roster differs: " + profile)
    return {"schema": "trnm.worker-proc-public577-registry-arm-source-roster.v1",
            "profile": profile, "original_roster": SOURCE_ROSTERS[profile],
            "registry_additions": sorted(registry_added), "children_additions": additions[profile],
            "current_additions": list(SOURCE_ADDITIONS),
            "current_source_names": {**identity(encoded(current_names)), "count": len(current_names)}}

def enable_subreaper():
    """Adopt and reap timed-out descendants of this task-owned Linux process."""
    need(sys.platform == "linux", "Linux owned-process cleanup required")
    library = ctypes.CDLL(None, use_errno=True)
    control = library.prctl
    control.argtypes = [ctypes.c_int, *([ctypes.c_ulong] * 4)]
    control.restype = ctypes.c_int
    before = ctypes.c_int()
    need(control(37, ctypes.addressof(before), 0, 0, 0) == 0,
         "read Linux process subreaper state")
    need(control(36, 1, 0, 0, 0) == 0, "enable owned Linux descendant reaping")
    after = ctypes.c_int()
    need(control(37, ctypes.addressof(after), 0, 0, 0) == 0 and after.value == 1,
         "verify owned Linux descendant reaping")
    return {"before": before.value, "selected": after.value}


class Commands:
    """Run owned process groups; retain complete streams for successes and failures."""

    def __init__(self, output, environment, report):
        self.output, self.environment, self.report = output, environment, report
        self.lock = threading.Lock()
        self.report["process_subreaper"] = enable_subreaper()

    def __call__(self, label, argv, *, cwd, timeout=1800):
        need(re.fullmatch("[A-Za-z0-9_.-]+", label) is not None, "command label")
        folder = self.output / "commands" / label
        folder.mkdir(parents=True, exist_ok=False)
        argv = list(map(str, argv))
        row = {"name": label, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
               "returncode": None, "timed_out": False, "launch_error": None,
               "cleanup_error": None, "group_cleanup_complete": False, "reaped_descendants": [],
               "started_monotonic_ns": time.monotonic_ns()}
        process = None
        with (folder / "stdout.raw").open("xb") as stdout, (folder / "stderr.raw").open("xb") as stderr:
            try:
                process = subprocess.Popen(argv, cwd=cwd, env=self.environment, stdout=stdout,
                                           stderr=stderr, start_new_session=True)
                try:
                    row["returncode"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                    try:
                        os.killpg(process.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass
                    # The leader may exit before descendants that ignore SIGTERM.
                    # Always kill the owned group, then reap every adopted member.
                    self.reap_group(process, row)
                if row["returncode"] not in (None, 0) and not row["group_cleanup_complete"]:
                    self.reap_group(process, row)
            except OSError as error:
                row["launch_error" if process is None else "cleanup_error"] = repr(error)
        row.update(finished_monotonic_ns=time.monotonic_ns(),
                   stdout=reference(folder / "stdout.raw"), stderr=reference(folder / "stderr.raw"))
        put(folder / "command.json", encoded(row))
        with self.lock:
            self.report["commands"].append(row)
        print(json.dumps({"stage": label, "returncode": row["returncode"]}), flush=True)
        need(row["returncode"] == 0 and not row["timed_out"] and row["launch_error"] is None
             and row["cleanup_error"] is None,
             "actual ARM command failed; retained streams: " + label)
        return read(folder / "stdout.raw")[0]

    @staticmethod
    def reap_group(process, row):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        row["returncode"] = process.wait(timeout=30)
        deadline = time.monotonic() + 5
        while True:
            try:
                child, status = os.waitpid(-process.pid, os.WNOHANG)
            except ChildProcessError:
                break
            if child:
                row["reaped_descendants"].append({"pid": child, "status": status})
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError("owned process group did not finish descendant reaping")
            time.sleep(0.01)
        row["group_cleanup_complete"] = True

    def module(self, label, module, arguments, *, cwd, timeout=1800):
        return self(label, [sys.executable, "-B", "-m", module, *arguments], cwd=cwd, timeout=timeout)


def native_reports(view, output, compiler, rust_bin, platform_object, journal_image, commands, workers):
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
        commands.module("task-owner", "hia.platform.worker_registry_current_v1.task", ["--output", completed, "--compiler", compiler,
                        "--platform-object", platform_object, "--journal-image", journal_image], cwd=view)
        return "task", completed / "result.json"

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(pair, "process"), pool.submit(pair, "clock"),
                   pool.submit(leaf), pool.submit(task)]
        for future in as_completed(futures):
            key, path = future.result()
            reports[key] = path

    # Decisions captures the genuinely regenerated leaf metadata.
    leaf_prefix, *leaf_files = retained.PROFILES["shell_leaf"]
    for filename in leaf_files:
        body, mode = read(output / "shell-leaf-native" / filename)
        destination = view / (leaf_prefix + filename)
        temporary = destination.with_name(destination.name + ".proc-arm-new")
        put(temporary, body, mode)
        os.replace(temporary, destination)

    def decisions():
        emission, completed = output / "decisions-emission", output / "decisions-native"
        program = view / "hia/platform/worker_registry_current_v1/arm_decisions.py"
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
    need(set(reports) == REPORTS, "nine fresh native ARM reports required")
    put(output / "publisher-inputs.json", encoded({key: str(path) for key, path in sorted(reports.items())}))
    publication = output / "retained-publication"
    commands.module("retained-publication", "hia.platform.worker_registry_current_v1.arm_collector",
                    ["--output", publication, "--inputs", output / "publisher-inputs.json", "--install"],
                    cwd=view)
    value = decode(read(publication / "result.json")[0])
    need(value["status"] == "SEVEN_CURRENT_ARM_CARRIERS_PUBLISHED" and value["installed"]
         and value["source_interval_unchanged"] and value["file_count"] == 23,
         "complete original ARM publisher must verify and install all fresh results")
    need(set(value["files"]) == set(retained.OUTPUTS)
         and all(identity(read(publication / "publication" / path)[0]) == expected
                 for path, expected in value["files"].items()),
         "complete actual native publication file identities differ")
    return publication, reports, value


def validate_archive(profile, manifest, encoded_archive, baseline_archive):
    archive = bytes.fromhex(encoded_archive.decode("ascii"))
    old_archive = bytes.fromhex(baseline_archive.decode("ascii"))
    need(profile in ARCHIVES and identity(archive) == manifest["archive"] == ARCHIVES[profile]
         and archive == old_archive and identity(encoded_archive) == ENCODINGS[profile]
         and identity(baseline_archive) == ENCODINGS[profile]
         and (profile not in HEX_METADATA_PROFILES or manifest.get("archive_hex") == ENCODINGS[profile])
         and ("archive_hex" not in manifest or manifest["archive_hex"] == ENCODINGS[profile]),
         "qualified unchanged ARM archive identity differs: " + profile)
    return archive


def typed(profile, manifest, raw, files):
    prefix, unused, encoded_name, binding_name, *scripts = PROFILES[profile]
    archive = bytes.fromhex(files[prefix + encoded_name].decode("ascii"))
    if profile == "flush":
        return flush.binding_bytes(manifest, raw, files[prefix + encoded_name])
    if profile == "snapshot":
        return snapshot.binding_bytes(manifest, raw, files[prefix + encoded_name],
                                      files[prefix + scripts[0]])
    return retained.typed(profile, manifest, raw, files[prefix + encoded_name], archive)


def source_pin(profile, row):
    if profile in ("flush", "snapshot"):
        need(isinstance(row, dict) and set(row) == {"identity", "mode"}, "exact nested ARM source row")
        return dict(row["identity"], mode=row["mode"])
    return row


def source_row(profile, raw, mode):
    return ({"identity": identity(raw), "mode": mode} if profile in ("flush", "snapshot")
            else {**identity(raw), "mode": mode})


def rebind(production, baseline, captured, extra, proof, qualified_files, root=ROOT):
    need(set(qualified_files) == set(OUTPUTS), "complete qualified ARM file roster required")
    observed = {path: read(production / "publication" / path) for path in OUTPUTS}
    need(all(identity(raw) == qualified_files[path] and mode == baseline[path][1] == 0o644
             for path, (raw, mode) in observed.items()),
         "actual qualified ARM product changed before rebinding")
    files = {path: raw for path, (raw, unused) in observed.items()}
    manifests = {}
    for profile in ORDER:
        prefix, manifest_name, encoded_name, binding_name, *scripts = PROFILES[profile]
        old_raw = files[prefix + manifest_name]
        original = decode(old_raw)
        prior = decode(baseline[prefix + manifest_name][0])
        need(FIELD not in original, "original ARM emission unexpectedly claims public577")
        previous_successor = original.get(CHILDREN_FIELD)
        if previous_successor is not None:
            need(isinstance(previous_successor, dict) and previous_successor == prior.get(CHILDREN_FIELD)
                 and previous_successor.get("schema") == "trnm.worker-proc-children-current-arm-source.v1",
                 "unqualified prior ARM successor metadata")
        identity_successor = original.get(LEGACY_FIELD)
        if identity_successor is not None:
            need(isinstance(identity_successor, dict) and identity_successor == prior.get(LEGACY_FIELD)
                 and identity_successor.get("schema") == "trnm.worker-proc-current-arm-source.v1",
                 "unqualified original identity ARM metadata")
        validate_archive(profile, original, files[prefix + encoded_name], baseline[prefix + encoded_name][0])
        sources = set(original["sources"]) | set(extra) | set(prior["sources"])
        source_roster = check_source_roster(profile, sources)
        need(not any(path.startswith(NODE_NATIVE) for path in sources), "generated Node output in ARM sources")
        current = copy.deepcopy(original)
        rows = {}
        for path in sorted(sources):
            name(path)
            if path in OUTPUTS:
                need(any(path in [PROFILES[done][0] + item for item in PROFILES[done][1:]]
                         for done in manifests), "generated ARM dependency was not already rebound: " + path)
                body, mode = files[path], baseline[path][1]
            else:
                need(path in captured, "ARM source was absent from the captured physical view: " + path)
                body, mode = read(root / path)
                need({**identity(body), "mode": mode} == captured[path], "physical ARM binding source changed")
            rows[path] = source_row(profile, body, mode)
        current["sources"] = rows
        current[FIELD] = dict(proof, independent_source_roster=source_roster, publisher={"path": HERE + "publish.py", **captured[HERE + "publish.py"]},
            actual_retained_manifest=identity(old_raw),
            actual_retained_source_map=identity(encoded(original["sources"])),
            predecessor_proc_source_binding=(identity(encoded(identity_successor))
                                             if identity_successor is not None else None),
            predecessor_children_source_binding=(identity(encoded(previous_successor))
                                                 if previous_successor is not None else None),
            physical_current_source_map=identity(encoded(rows)))
        if profile == "log":
            ack_prefix, ack_manifest, *_ = PROFILES["ack"]
            shared_raw = files[ack_prefix + ack_manifest]
            shared = decode(shared_raw)
            current["shared_ack"].update(manifest=identity(shared_raw), archive=shared["archive"],
                                         reader=shared["reader"], linker_script=shared["linker_script"])
        raw = encoded(current)
        files[prefix + binding_name] = typed(profile, current, raw, files)
        files[prefix + manifest_name] = raw
        manifests[profile] = current
    need(set(files) == set(OUTPUTS) and len(files) == 30, "exact nine-carrier publication roster")
    for profile in ORDER:
        prefix, manifest_name, encoded_name, binding_name, *scripts = PROFILES[profile]
        value = manifests[profile]
        validate_archive(profile, value, files[prefix + encoded_name], baseline[prefix + encoded_name][0])
        need(files[prefix + binding_name] == typed(profile, value, files[prefix + manifest_name], files),
             "unchanged original typed ARM binding generator differs")
        for path, expected in value["sources"].items():
            actual = {**identity(files[path]), "mode": baseline[path][1]} if path in files else pin(root / path)
            need(actual == source_pin(profile, expected), "final exact current ARM source row differs: " + path)
    need(all(read(production / "publication" / path) == observed[path] for path in OUTPUTS),
         "actual qualified ARM product changed during rebinding")
    return files, manifests


def install_files(root, files, baseline, captured, *, validate=None):
    """Restore every still-owned output after failure; preserve and report conflicts."""
    need(set(files) == set(baseline) == set(OUTPUTS), "exact nine-carrier installation roster")
    staged, ownership, owned_temporaries, installed = {}, {}, {}, []

    def stage(destination, raw, mode, prefix):
        fd, temporary = tempfile.mkstemp(prefix=prefix, dir=destination.parent)
        temporary = Path(temporary)
        info = os.fstat(fd)
        owned_temporaries[temporary] = (info.st_dev, info.st_ino)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), mode); os.fsync(stream.fileno())
        need(read(temporary) == (raw, mode), "complete ARM installation staging")
        return temporary

    def still_owned(path):
        observed = (root / path).lstat()
        return ((observed.st_dev, observed.st_ino) == ownership[path]
                and read(root / path) == (files[path], 0o644))

    try:
        unchanged(root, captured)
        need(all(read(root / path) == value for path, value in baseline.items()), "ARM destinations changed")
        for path, raw in files.items():
            destination = root / path
            need(destination.parent.resolve(strict=True) == destination.parent, "canonical ARM destination")
            staged[path] = stage(destination, raw, 0o644, ".proc-arm-")
            ownership[path] = owned_temporaries[staged[path]]
        unchanged(root, captured)
        for path in files:
            need(read(root / path) == baseline[path], "ARM destination changed during installation")
            os.replace(staged[path], root / path); installed.append(path)
        need(all(still_owned(path) for path in files), "installed ARM readback")
        unchanged(root, captured, except_names=OUTPUTS)
        if validate is not None:
            validate()
        unchanged(root, captured, except_names=OUTPUTS)
        need(all(still_owned(path) for path in files), "final verified ARM output interval changed")
    except BaseException as failure:
        conflicts = []
        for path in reversed(installed):
            try:
                need(still_owned(path), "refusing rollback over changed ARM output")
                temporary = stage(root / path, baseline[path][0], baseline[path][1], ".proc-arm-rollback-")
                need(still_owned(path), "ARM rollback target changed while staging")
                os.replace(temporary, root / path)
                need(read(root / path) == baseline[path], "ARM rollback readback differs")
            except (OSError, ValueError) as error:
                conflicts.append({"path": path, "error": repr(error)})
        if conflicts:
            failure.add_note("ARM rollback conflicts preserved: " + json.dumps(conflicts, sort_keys=True))
        raise
    finally:
        for temporary, owner in owned_temporaries.items():
            try:
                observed = temporary.lstat()
            except FileNotFoundError:
                continue
            if (observed.st_dev, observed.st_ino) == owner:
                temporary.unlink()


def verify_existing(root=ROOT):
    """Validate installed bytes and their actual source union; do not reassert execution."""
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root
         and root == ROOT == retained.ROOT == closure.ROOT, "canonical current ARM publication root")
    contract = history.contract(root)
    proc.verify_existing(root)
    children.verify_existing(root)
    before = {path: read(root / path) for path in OUTPUTS}
    need(all(mode == 0o644 for unused, mode in before.values()), "canonical ARM publication modes")
    files = {path: raw for path, (raw, unused) in before.items()}
    sources, manifests = {}, {}
    captured_names = set(OUTPUTS)
    for profile in ORDER:
        prefix, manifest_name, *_ = PROFILES[profile]
        value = decode(files[prefix + manifest_name])
        need(isinstance(value, dict) and isinstance(value.get("sources"), dict),
             "whole current ARM source maps required")
        captured_names.update(name(path) for path in value["sources"])
    captured = {path: pin(root / path) for path in sorted(captured_names)}
    epoch = registry_observation(root, captured, before)
    registry_binding = None
    with registry_view.owned_registry_view(epoch["current"], epoch["execution"], epoch["proof"],
                                           root=root, baseline=epoch["baseline"]) as registry_owner:
        for profile in ORDER:
            prefix, manifest_name, encoded_name, binding_name, *scripts = PROFILES[profile]
            raw = files[prefix + manifest_name]
            value = decode(raw)
            need(encoded(value) == raw and value["target"] == "aarch64-unknown-linux-gnu"
                 and value["profile"] == "aarch64-direct", "canonical complete current ARM manifest")
            validate_archive(profile, value, files[prefix + encoded_name], files[prefix + encoded_name])
            source_roster = check_source_roster(profile, value["sources"])
            current_map = {path: source_pin(profile, row) for path, row in value["sources"].items()}
            current_binding = registry_owner.binding(current_map)
            need(registry_binding is None or registry_binding == current_binding,
                 "per-profile original registry bindings disagree")
            registry_binding = current_binding
            proof = value[FIELD]
            need(proof["schema"] == "trnm.worker-proc-public577-registry-arm-source.v1"
                 and proof["registry_execution_view_binding"] == current_binding
                 and proof["registry_observed_outcome_source_binding"] == epoch["binding"]
                 and proof["current_registry_native_qualification"] is False
                 and proof["independent_source_roster"] == source_roster
                 and proof["exact_owner_transition"] == identity(encoded(contract))
                 and proof["source_history"] == history.proof(contract)
                 and proof["source_execution_view"] == "exact-registry-epoch-and-three-stage-three-owner-files"
                 and proof["ordinary_current_arm_worker_executed"] is False
                 and proof["proc_identity_arm_implementation_qualified"] is False
                 and proof["proc_children_arm_implementation_qualified"] is False
                 and proof["historical_results_used_as_current_qualification"] is False
                 and proof["original_producers_or_readers_changed"] is False
                 and proof["native_archive_bytes_unchanged"] is True
                 and set(proof["native_reports"]) == REPORTS
                 and set(proof["additional_native_reports"]) == {"flush", "snapshot"}
                 and proof["publisher"] == {"path": HERE + "publish.py", **pin(root / (HERE + "publish.py"))}
                 and proof["physical_current_source_map"] == identity(encoded(value["sources"])),
                 "complete exact current ARM source proof")
            need(files[prefix + binding_name] == typed(profile, value, raw, files),
                 "complete current ARM typed binding differs")
            for path, expected in value["sources"].items():
                name(path)
                need(not path.startswith(NODE_NATIVE), "generated Node output cannot be an ARM source")
                actual = pin(root / path)
                need(actual == source_pin(profile, expected), "current ARM source identity differs: " + path)
                if path in OUTPUTS:
                    need(any(path in [PROFILES[done][0] + item for item in PROFILES[done][1:]]
                             for done in manifests), "nonpreceding generated ARM dependency")
                else:
                    need(path not in sources or sources[path] == actual, "ARM source union disagrees")
                    sources[path] = actual
            if scripts:
                script = files[prefix + scripts[0]]
                expected = identity(script) if profile == "snapshot" else {"path": prefix + scripts[0], **identity(script)}
                need(value["linker_script"] == expected, "whole current ARM linker script differs")
            if profile == "log":
                ack_prefix, ack_manifest, *_ = PROFILES["ack"]
                ack_raw = files[ack_prefix + ack_manifest]; shared = decode(ack_raw)
                need(all(value["shared_ack"][key] == expected for key, expected in
                         (("manifest", identity(ack_raw)), ("archive", shared["archive"]),
                          ("reader", shared["reader"]), ("linker_script", shared["linker_script"]))),
                     "whole current Log-to-Ack dependency differs")
            manifests[profile] = value
    need(registry_owner.interval is not None, "complete owned registry binding interval required")
    need(physical_inputs(root, sources | {path: pin(root / path) for path in OUTPUTS}).issubset(sources),
         "complete physical ARM wrapper and proc input closure")
    need(all(pin(root / path) == expected for path, expected in sources.items())
         and all(read(root / path) == value for path, value in before.items())
         and history.contract(root) == contract, "current ARM verification source interval changed")
    return {"sources": {path: {key: row[key] for key in ("bytes", "sha256")}
                        for path, row in sorted(sources.items())},
            "source_modes": {path: row["mode"] for path, row in sorted(sources.items())},
            "outputs": {path: identity(raw) for path, raw in sorted(files.items())},
            "output_modes": {path: 0o644 for path in OUTPUTS},
            "carrier_count": 9, "file_count": 30,
            "ordinary_current_arm_worker_executed": False,
            "proc_identity_arm_implementation_qualified": False,
            "execution_repeated_by_this_verification": False,
            "registry_observed_outcome_source_binding": epoch["binding"],
            "registry_execution_view_binding": registry_binding,
            "current_registry_native_qualification": False}


def snapshot_constructors(output, compiler, validator_path):
    from hia.platform.worker_collector_aarch64_v1 import emit
    contract = snapshot.c
    retained.s.native()
    output = fresh(output); output.mkdir(parents=True, mode=0o700)
    sources = contract.sources()
    validator = read(validator_path)[0]
    need(identity(validator) == contract.VALIDATOR, "complete newly emitted Snapshot validator")
    command = retained.s.Commands(output)
    result = {"schema": "trnm.worker-proc-arm-snapshot-constructors.v1", "status": "FAIL",
              "commands": command.rows, "source_before": sources, "whole_worker_qualified": False}
    try:
        api, compiler_state = retained.s.direct_api(compiler)
        reader, reader_proof = emit.constructor(api,
            ROOT / "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/reader_emitter.hepta",
            output / "snapshot-reader-constructor", compiler, command,
            b"WJRIM003" + validator, contract.READER["bytes"])
        contract.inspect_reader(read(reader)[0])
        owner, owner_proof = emit.constructor(api,
            ROOT / "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/emitter.hepta",
            output / "snapshot-owner-constructor", compiler, command,
            b"WJISIMG3" + read(reader)[0], contract.OWNER["bytes"])
        contract.inspect_owner(read(owner)[0], read(reader)[0])
        need(contract.sources() == sources and read(validator_path)[0] == validator,
             "actual Snapshot constructor source/input interval")
        result.update(status="TWO_ACTUAL_SNAPSHOT_CONSTRUCTORS_EXECUTED",
            owner=reference(owner), reader=reference(reader), validator=reference(validator_path),
            constructors={"reader": reader_proof, "owner": owner_proof},
            source_after=contract.sources(), source_unchanged=True, compiler=compiler_state)
        return result
    except BaseException:
        result["error"] = traceback.format_exc(); raise
    finally:
        put(output / "result.json", encoded(result))


# Actual GNU objcopy layout observed independently with binutils 2.40 and 2.42.
# The retained packed layout differs only by one 904-byte zero interval and
# corresponding file offsets. Both complete identities are independently fixed.
SNAPSHOT_PADDED_OWNER = {"bytes": 69864, "sha256": "54c29f0cae59fff24218a398715a9fcb880dcaed7ff23710de39f79f4098e211"}
SNAPSHOT_PADDED_ARCHIVE = {"bytes": 1105640, "sha256": "b8052fc0b7cd896d18143648972e3d9c94f6cef6416cdeb5316953f212bc65df"}


def snapshot_layout(raw, *, packed):
    """Convert only the two fixed layouts, preserving every section payload."""
    source = SNAPSHOT_PADDED_OWNER if packed else snapshot.MEMBERS["snapshot-v3.o"]
    target = snapshot.MEMBERS["snapshot-v3.o"] if packed else SNAPSHOT_PADDED_OWNER
    need(type(packed) is bool and identity(raw) == source,
         "exact fixed Snapshot layout input required")
    header, sections, unused_symbols, unused_relocations = snapshot.native.elf(raw)
    need(header[1] == 1 and header[2] == 183 and header[5] == 0
         and header[10] == 0 and header[11] == 64, "fixed relocatable Snapshot geometry")
    delta, cut = (-904, 4096) if packed else (904, 3192)
    if packed:
        need(raw[3192:4096] == b"\0" * 904, "only zero Snapshot padding may be removed")
        changed = bytearray(raw[:3192] + raw[4096:])
    else:
        changed = bytearray(raw[:3192] + b"\0" * 904 + raw[3192:])
    table = header[6] + delta
    struct.pack_into("<Q", changed, 40, table)
    for index in range(header[12]):
        old = struct.unpack_from("<Q", raw, header[6] + index * 64 + 24)[0]
        struct.pack_into("<Q", changed, table + index * 64 + 24,
                         old + delta if old >= cut else old)
    changed = bytes(changed)
    need(identity(changed) == target, "exact fixed Snapshot layout output required")
    snapshot.native.compare_renamed_object(raw, changed)
    unused_header, after, unused_symbols, unused_relocations = snapshot.native.elf(changed)
    need(set(sections) == set(after), "complete Snapshot section roster")
    for name, section in sections.items():
        other = after[name]
        need({k: v for k, v in section.items() if k != "offset"}
             == {k: v for k, v in other.items() if k != "offset"}
             and raw[section["offset"]:section["offset"] + section["size"]]
             == changed[other["offset"]:other["offset"] + other["size"]],
             "every complete Snapshot section and relocation payload unchanged")
    return changed


def snapshot_platform_libraries(raw):
    """Read only the separately built, archive-free C/C++ platform reference."""
    header, sections, unused_symbols, unused_relocations = snapshot.native.elf(raw)
    need(header[1] == 3 and header[2] == 183, "actual AArch64 platform PIE reference")
    dynamic, strings = sections[".dynamic"], sections[".dynstr"]
    table = raw[strings["offset"]:strings["offset"] + strings["size"]]
    entries = list(struct.iter_unpack("<QQ", raw[dynamic["offset"]:dynamic["offset"] + dynamic["size"]]))
    need(not any(tag in (15, 22, 29) for tag, unused in entries),
         "platform reference has no search paths or text relocations")
    names = []
    for tag, offset in entries:
        if tag != 1:
            continue
        end = table.find(b"\0", offset)
        need(0 <= offset < len(table) and end >= 0, "complete platform dependency name")
        names.append(table[offset:end].decode("ascii"))
    need("libc.so.6" in names and len(names) == len(set(names))
         and set(names) <= {"libc.so.6", "ld-linux-aarch64.so.1", "libstdc++.so.6",
                            "libgcc_s.so.1", "libm.so.6"}, "only observed standard platform libraries")
    return tuple(names)


def snapshot_package(output, *, owner_image, reader_image, operation_manifest):
    """Run the unchanged native builders, then an explicit reversible layout step."""
    retained.s.native()
    output = fresh(output); output.mkdir(parents=True, mode=0o700)
    before = snapshot.sources()
    own = {name: pin(ROOT / name) for name in OWN}
    inputs = {str(path): read(path) for path in (owner_image, reader_image, operation_manifest)}
    tool_names = ("/usr/bin/ar", "/usr/bin/cc", "/usr/bin/c++", "/usr/bin/ld",
                  "/usr/bin/as", "/usr/bin/objcopy", "/usr/bin/readelf", "/usr/bin/objdump")
    tools = {str(Path(path).resolve(strict=True)): pin(Path(path).resolve(strict=True))
             for path in tool_names}
    result = {"schema": "trnm.worker-proc-arm-snapshot-layout-package.v1", "status": "FAIL",
              "commands": [], "sources": before, "layout_sources": own, "tools": tools,
              "cargo_executed": False, "whole_worker_qualified": False,
              "original_cargo_packager_executed": False,
              "actual_hia_constructor_execution_by_this_package": False}
    commands = Commands(output, dict(os.environ, PATH="/usr/bin:/bin", LC_ALL="C"), result)
    try:
        archive_path, built = snapshot.native.build(output / "native", owner_image=owner_image,
            reader_image=reader_image, operation_manifest=operation_manifest)
        native_raw = read(output / "native/build.json")[0]
        expected = dict(snapshot.MEMBERS, **{"snapshot-v3.o": SNAPSHOT_PADDED_OWNER})
        need(decode(native_raw) == built and built["status"] == "PASS"
             and len(built["commands"]) == 15
             and all(row["returncode"] == 0 and row["timed_out"] is False
                     and row["timeout_seconds"] == 60 for row in built["commands"])
             and built["source_unchanged"] and built["final_guard_errors"] == []
             and built["sources"] == built["source_after"] == snapshot.native.sources()
             and built["exact_native_object_count"] == 6
             and built["archive"] == identity(read(archive_path)[0]) == SNAPSHOT_PADDED_ARCHIVE
             and built["members"] == expected
             and built["member_order"] == [name for name, unused in snapshot.native.MEMBERS],
             "complete original native Snapshot package and fixed padded layout")
        dependency = decode(snapshot.fixed(built["original_native_build"]))
        need(dependency["status"] == "EXACT_HIA_OWNER_AND_FIVE_ORIGINAL_OPERATIONS_LINKED"
             and dependency["actual_command_count"] == 8 and dependency["final_guard_errors"] == []
             and len(dependency["complete_text_bindings"]) == 6
             and all(row["returncode"] == 0 and not row["timed_out"] for row in dependency["commands"]),
             "all eight original Snapshot link operations and complete text bindings")
        canonical = output / "canonical"
        objects, originals = {}, {}
        for name, unused in snapshot.native.MEMBERS:
            raw, mode = read(output / "native/objects" / name)
            need(identity(raw) == expected[name] and mode == 0o644,
                 "actual complete Snapshot member and mode")
            originals[name] = (raw, mode)
            body = snapshot_layout(raw, packed=True) if name == "snapshot-v3.o" else raw
            if name == "snapshot-v3.o":
                need(snapshot_layout(body, packed=False) == raw, "complete inverse Snapshot layout roundtrip")
            need(identity(body) == snapshot.MEMBERS[name], "retained complete Snapshot member identity")
            path = canonical / "objects" / name
            put(path, body, mode); objects[name] = path
        profile = snapshot.native.object_contract(objects)
        need(profile["defined_globals"] == list(snapshot.native.GLOBALS)
             and profile["runtime_imports"] == list(snapshot.native.IMPORTS),
             "all seventeen unique Snapshot globals and only original platform imports")
        archive, repeated = canonical / "owner.a", canonical / "owner-repeated.a"
        for label, path in (("canonical-archive", archive), ("canonical-archive-repeat", repeated)):
            commands(label, ["/usr/bin/ar", "rcD", path, *objects.values()], cwd=ROOT, timeout=60)
        raw = read(archive)[0]
        need(identity(raw) == snapshot.ARCHIVE and read(repeated)[0] == raw,
             "actual deterministic canonical archive equals original fixed foundation")
        roster = commands("canonical-archive-roster", ["/usr/bin/ar", "t", archive], cwd=ROOT, timeout=60)
        need(roster == ("\n".join(objects) + "\n").encode(), "ordered six canonical Snapshot members")
        for name, path in objects.items():
            extracted = commands("canonical-extract-" + name,
                                 ["/usr/bin/ar", "p", archive, name], cwd=ROOT, timeout=60)
            need(extracted == read(path)[0] and identity(extracted) == snapshot.MEMBERS[name],
                 "actual canonical archive extraction matches every complete member")
        script = read(output / "native/owner_sections.ld")[0]
        need(script == read(ROOT / snapshot.ORIGINAL_SCRIPT)[0] and identity(script) == snapshot.SCRIPT,
             "unchanged complete Snapshot linker script")
        script_path = canonical / "owner_sections.ld"; put(script_path, script, 0o644)
        consumers = {}
        caller = ROOT / "hia/platform/worker_journal_ingress_snapshot_v3/caller.c"
        platform_source = canonical / "platform-reference.c"
        put(platform_source, b'#include <stdio.h>\nint main(int argc, char **argv) { char value[32]; '
            b'(void)argv; if (snprintf(value, sizeof(value), "%d", argc) < 0) return 1; '
            b'return puts(value) < 0; }\n', 0o644)
        security = ["-Wl,-z,relro,-z,now,-z,noexecstack,-z,max-page-size=4096,-z,separate-code,--build-id=none"]
        for language, compiler, standard in (("c", "/usr/bin/cc", "c11"), ("cxx", "/usr/bin/c++", "c++17")):
            for optimization in ("O0", "O2"):
                label = language + "-" + optimization
                executable, platform_executable = canonical / label, canonical / (label + "-platform")
                flags = ["-x", "c++" if language == "cxx" else "c", "-std=" + standard,
                         "-" + optimization, "-Wall", "-Wextra", "-Werror", "-pedantic", "-fPIE", "-pie"]
                commands(label + "-platform-compile",
                         [compiler, *flags, platform_source, *security, "-o", platform_executable],
                         cwd=ROOT, timeout=60)
                need(commands(label + "-platform-execute", [platform_executable], cwd=ROOT, timeout=60) == b"1\n",
                     "actual archive-free C/C++ platform reference")
                platform_raw = read(platform_executable)[0]
                needed = snapshot_platform_libraries(platform_raw)
                commands(label + "-compile", [compiler, *flags, caller, "-x", "none", archive,
                    "-Wl,-T," + str(script_path), *security, "-o", executable], cwd=ROOT, timeout=60)
                actual_input = canonical / (label + ".jsonl")
                put(actual_input, b"{}\n\xe2\x82\n", 0o600)
                put(canonical / (label + ".input.raw"), b"{}\n\xe2\x82\n", 0o600)
                stdout = commands(label + "-execute", [executable, actual_input], cwd=ROOT, timeout=60)
                need(stdout == b"snapshot-v3 same-read UTF-8 consumer PASS\n" and not actual_input.exists(),
                     "actual canonical Snapshot C/C++ ownership and UTF-8 semantics")
                consumers[label] = {
                    "inspection": snapshot.native.inspect_consumer(executable, output / "native", expected_needed=needed),
                    "platform_reference": {"executable": reference(platform_executable),
                                           "source": reference(platform_source), "needed": list(needed)}}
                need(read(platform_executable)[0] == platform_raw, "complete platform reference interval")
        need(len(consumers) == 4 and len(result["commands"]) == 25
             and all(read(Path(row["stderr"]["path"]))[0] == b"" for row in result["commands"]),
             "four actual canonical Snapshot consumers and twenty-five clean commands")
        encoded_archive = (raw.hex() + "\n").encode()
        manifest = snapshot.manifest_for(before, encoded_archive, script)
        manifest_raw = encoded(manifest)
        generated = {}
        bodies = (manifest_raw, snapshot.binding_bytes(manifest, manifest_raw, encoded_archive, script),
                  encoded_archive, script)
        for name, body in zip(snapshot.FILES, bodies):
            path = output / "generated" / name; put(path, body, 0o644)
            generated[name] = {"path": str(path), "identity": identity(body), "physical_mode": 0o644}
        need(snapshot.validate_outputs(output / "generated") == manifest,
             "unchanged original complete Snapshot Cargo output validator")
        need(all(read(output / "native/objects" / name) == value for name, value in originals.items())
             and read(output / "native/build.json")[0] == native_raw
             and snapshot.native.sources() == built["sources"],
             "untouched actual original padded package interval")
        result.update(status="PASS", generated=generated, consumers=consumers,
            native_package={"path": str(output / "native/build.json"), "identity": identity(native_raw)},
            original_native_build=built["original_native_build"],
            archive={"path": str(archive), "identity": snapshot.ARCHIVE},
            members={name: {"path": str(path), "identity": snapshot.MEMBERS[name]} for name, path in objects.items()},
            layout={"input": SNAPSHOT_PADDED_OWNER, "output": snapshot.MEMBERS["snapshot-v3.o"],
                    "removed_zero_bytes": 904, "removed_interval": [3192, 4096],
                    "whole_object_roundtrip": True, "every_section_payload_unchanged": True,
                    "original_native_package_preserved": True},
            original_native_command_count=8, original_packaging_command_count=15,
            canonical_packaging_and_consumer_command_count=25,
            actual_archive_byte_identical_to_published_foundation=True)
    except BaseException:
        result["error"] = traceback.format_exc(); raise
    finally:
        after = snapshot.sources()
        stable = (after == before and all(pin(ROOT / name) == value for name, value in own.items())
                  and all(read(Path(path)) == value for path, value in inputs.items())
                  and all(pin(Path(path)) == value for path, value in tools.items()))
        result.update(source_after=after, source_interval_unchanged=stable)
        if not stable:
            result["status"] = "FAIL"
        put(output / "result.json", encoded(result))
    need(result["status"] == "PASS", "explicit canonical Snapshot package failed")
    return result


def additional_products(view, output, legacy, compiler, commands):
    """Run original Flush and explicit Snapshot layout packages after fresh emission."""
    output.mkdir(parents=True, mode=0o700)
    reports, files = {}, {}
    flush_emission, flush_package = output / "flush-emission", output / "flush-cargo"
    commands.module("flush-emission", "hia.platform.worker_ingress_flush_update_aarch64_v1.borrowed_operations",
                    ["--compiler", compiler, "--output", flush_emission], cwd=view)
    commands.module("flush-package", "hia.platform.worker_ingress_flush_update_aarch64_v1.cargo",
                    ["--compiler", compiler, "--emission", flush_emission / "result.json",
                     "--output", flush_package], cwd=view)
    snapshot_emission, constructors = output / "snapshot-operations", output / "snapshot-constructors"
    snapshot_package = output / "snapshot-cargo"
    commands.module("snapshot-operations", "hia.platform.worker_journal_ingress_snapshot_aarch64_v1.borrowed_operations",
                    ["--compiler", compiler, "--output", snapshot_emission], cwd=view)
    commands.module("snapshot-constructors", "hia.platform.worker_proc_arm_public577_source_v1.publish",
                    ["--snapshot-constructors", "--compiler", compiler, "--output", constructors,
                     "--snapshot-validator", legacy / "journal-emission/reader-validator/linked-text.bin"], cwd=view)
    made = decode(read(constructors / "result.json")[0])
    need(made["status"] == "TWO_ACTUAL_SNAPSHOT_CONSTRUCTORS_EXECUTED"
         and made["source_unchanged"] and len(made["constructors"]) == 2,
         "two newly executed Snapshot HIA constructors required")
    commands.module("snapshot-package", "hia.platform.worker_proc_arm_public577_source_v1.publish",
                    ["--snapshot-package", "--compiler", compiler,
                     "--owner-image", made["owner"]["path"], "--reader-image", made["reader"]["path"],
                     "--operation-manifest", snapshot_emission / "result.json",
                     "--output", snapshot_package], cwd=view)
    for profile, module, directory, count in (("flush", flush, flush_package, 3),
                                              ("snapshot", snapshot, snapshot_package, 4)):
        path = directory / "result.json"
        value = decode(read(path)[0])
        need(value["status"] == "PASS" and value["source_interval_unchanged"]
             and value["sources"] == value["source_after"]
             and set(value["generated"]) == set(module.FILES) and len(module.FILES) == count
             and value["actual_archive_byte_identical_to_published_foundation"] is True,
             "complete original-native additional ARM package required")
        if profile == "snapshot":
            need(value["schema"] == "trnm.worker-proc-arm-snapshot-layout-package.v1"
                 and value["original_cargo_packager_executed"] is False
                 and value["original_native_command_count"] == 8
                 and value["original_packaging_command_count"] == 15
                 and value["canonical_packaging_and_consumer_command_count"] == 25
                 and set(value["consumers"]) == {"c-O0", "c-O2", "cxx-O0", "cxx-O2"}
                 and value["layout"] == {
                     "input": SNAPSHOT_PADDED_OWNER, "output": snapshot.MEMBERS["snapshot-v3.o"],
                     "removed_zero_bytes": 904, "removed_interval": [3192, 4096],
                     "whole_object_roundtrip": True, "every_section_payload_unchanged": True,
                     "original_native_package_preserved": True},
                 "explicit complete Snapshot layout qualification required")
        for filename, row in value["generated"].items():
            body, mode = read(directory / "generated" / filename)
            need(identity(body) == row["identity"] and mode == row["physical_mode"] == 0o644,
                 "additional actual ARM product identity changed")
            files[module.DESTINATION + "/" + filename] = body
        reports[profile] = path
    need(len(files) == 7, "complete two additional ARM carriers")
    return files, reports


def build(output, compiler, rust_bin, platform_object, journal_image, *, workers=2, install=False):
    need(workers in (1, 2), "one or two native ARM producers required")
    environment = retained.s.native()
    retained.semantic.check_environment(ROOT, os.environ)
    need(ROOT == retained.ROOT == closure.ROOT == proc.ROOT == children.ROOT == history.ROOT,
         "different physical source roots")
    output = fresh(output)
    contract = history.contract(ROOT)
    captured = materialized_sources(ROOT)
    extra = physical_inputs(ROOT, captured)
    proc.verify_existing(ROOT)
    children.verify_existing(ROOT)
    compiler, rust_bin = Path(compiler).resolve(strict=True), Path(rust_bin).resolve(strict=True)
    platform_object, journal_image = Path(platform_object).resolve(strict=True), Path(journal_image).resolve(strict=True)
    need(identity(read(platform_object)[0]) == task_owner.PLATFORM
         and identity(read(journal_image)[0]) == task_owner.JOURNAL, "exact retained Task fixture bytes required")
    baseline = {path: read(ROOT / path) for path in OUTPUTS}
    epoch = registry_observation(ROOT, captured, baseline)
    output.mkdir(parents=True, mode=0o700)
    report = {"schema": "trnm.worker-proc-public577-registry-arm-publication.v1", "status": "FAIL",
              "ordinary_arm_worker_executed": False, "whole_worker_qualified": False,
              "proc_identity_arm_implementation_qualified": False, "production_activation": False,
              "proc_children_arm_implementation_qualified": False,
              "installed": False, "commands": [], "native_host": environment}
    env = dict(os.environ, PATH=str(rust_bin) + ":/usr/bin:/bin", PYTHONDONTWRITEBYTECODE="1",
               LC_ALL="C", CARGO_BUILD_JOBS="2", CARGO_NET_OFFLINE="true")
    commands = Commands(output, env, report)
    try:
        commands("physical-preflight", ["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT, timeout=120)
        put(output / "physical-source-before.json", encoded(captured))
        put(output / "exact-owner-transition.json", encoded(contract))
        put(output / "registry-source-epoch-observation.json", encoded(epoch["proof"]))
        with registry_view.owned_registry_view(epoch["current"], epoch["execution"], epoch["proof"],
                                               root=ROOT, baseline=epoch["baseline"]) as registry_owner:
            registry_binding = registry_owner.binding()
        need(registry_owner.interval is not None, "complete owned registry binding interval required")
        registry_gate = {"schema": "trnm.public577-arm-registry-binding-only-observation.v1",
                         "binding": registry_binding, "receipts": registry_owner.receipts,
                         "interval": registry_owner.interval,
                         "source_map": registry_owner.source_map, "source_modes": registry_owner.source_modes,
                         "source_only": True, "original_arm_280_executed_by_this_binding": False,
                         "current_registry_native_qualification": False}
        put(output / "registry-binding-view-observation.json", encoded(registry_gate))
        for path, (raw, mode) in baseline.items():
            put(output / "predecessor" / path, raw, mode)
        view = output / "retained-view"
        owner_view = prepare_view(ROOT, view, captured, contract, history, epoch["execution"], epoch["proof"])
        retained_inputs = restore_retained_inputs(ROOT, view, baseline)
        verify_view(view, captured, contract, history, registry_inputs=epoch["execution"], except_names=retained.OUTPUTS)
        view_proof = {"schema": RETAINED_VIEW_SCHEMA, "owner_view": owner_view,
                      "retained_publication_inputs": retained_inputs}
        put(output / "retained-view.json", encoded(view_proof))
        commands("private-preflight", ["bash", "scripts/project-preflight.sh", "--audit"], cwd=view, timeout=120)
        verify_retained_inputs(view, retained_inputs, baseline)
        production, reports, retained_result = native_reports(view, output / "native", compiler, rust_bin,
                                                             platform_object, journal_image, commands, workers)
        need(decode(read(production / "result.json")[0]) == retained_result,
             "actual retained ARM result changed before source rebinding")
        additional, additional_reports = additional_products(
            view, output / "additional-native", output / "native", compiler, commands)
        verify_view(view, captured, contract, history, registry_inputs=epoch["execution"], except_names=retained.OUTPUTS)
        need(history.contract(ROOT) == contract, "exact owner source transition changed")
        combined = output / "actual-nine-publication"
        original_files = {path: read(production / "publication" / path)[0] for path in retained.OUTPUTS}
        original_files.update(additional)
        need(set(original_files) == set(OUTPUTS), "complete actual nine-carrier file set")
        for path, raw in original_files.items():
            put(combined / "publication" / path, raw, 0o644)
        qualified_files = {path: identity(raw) for path, raw in original_files.items()}
        need(decode(read(output / "retained-view.json")[0]) == view_proof,
             "complete retained ARM input recovery proof changed")
        proof = {"schema": "trnm.worker-proc-public577-registry-arm-source.v1",
                 "registry_execution_view_binding": registry_binding,
                 "registry_observed_outcome_source_binding": epoch["binding"],
                 "current_registry_native_qualification": False,
                 "exact_owner_transition": identity(encoded(contract)),
                 "source_history": history.proof(contract),
                 "retained_view": identity(read(output / "retained-view.json")[0]),
                 "actual_native_publication": identity(read(production / "result.json")[0]),
                 "native_reports": {key: reference(path) for key, path in sorted(reports.items())},
                 "additional_native_reports": {key: reference(path) for key, path in sorted(additional_reports.items())},
                 "source_execution_view": "exact-registry-epoch-and-three-stage-three-owner-files",
                 "ordinary_current_arm_worker_executed": False,
                 "proc_identity_arm_implementation_qualified": False,
                 "proc_children_arm_implementation_qualified": False,
                 "historical_results_used_as_current_qualification": False,
                 "original_producers_or_readers_changed": False,
                 "native_archive_bytes_unchanged": True}
        files, manifests = rebind(combined, baseline, captured, extra, proof, qualified_files)
        need(all(reference(Path(row["path"])) == row for row in
                 (*proof["native_reports"].values(), *proof["additional_native_reports"].values()))
             and identity(read(production / "result.json")[0]) == proof["actual_native_publication"],
             "actual native qualification report interval changed")
        unchanged(ROOT, captured)
        for path, raw in sorted(files.items()):
            put(output / "publication" / path, raw, baseline[path][1])
        need(all(read(output / "publication" / path) == (raw, baseline[path][1])
                 for path, raw in files.items()), "complete staged ARM publication readback differs")
        if install:
            def validate_installed():
                verified = verify_existing(ROOT)
                need(verified["outputs"] == {path: identity(raw) for path, raw in files.items()},
                     "whole installed nine-carrier verification differs")
            install_files(ROOT, files, baseline, captured, validate=validate_installed)
        unchanged(ROOT, captured, except_names=OUTPUTS if install else ())
        report.update(status="NINE_ARM_CARRIERS_PRODUCED_WITH_EXACT_PROC_SOURCE_TRANSITION",
                      installed=install, carrier_count=9, file_count=30,
                      files={path: identity(raw) for path, raw in files.items()},
                      nine_fresh_native_reports=True, source_interval_unchanged=True,
                      original_producers_or_readers_changed=False, native_archive_bytes_unchanged=True,
                      exact_owner_transition=identity(encoded(contract)), source_files=len(captured),
                      retained_publication=reference(production / "result.json"),
                      native_reports={key: reference(path) for key, path in sorted(reports.items())},
                      additional_native_reports={key: reference(path) for key, path in sorted(additional_reports.items())},
                      current_source_counts={key: len(value["sources"]) for key, value in manifests.items()},
                      registry_observed_outcome_source_binding=epoch["binding"],
                      registry_execution_view_binding=registry_binding,
                      registry_source_observation=identity(encoded(epoch["proof"])),
                      registry_binding_view_observation=identity(encoded(registry_gate)),
                      current_registry_native_qualification=False)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        put(output / "result.json", encoded(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--rust-bin", type=Path)
    parser.add_argument("--platform-object", type=Path)
    parser.add_argument("--journal-image", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--snapshot-constructors", action="store_true")
    mode.add_argument("--snapshot-package", action="store_true")
    parser.add_argument("--owner-image", type=Path)
    parser.add_argument("--reader-image", type=Path)
    parser.add_argument("--operation-manifest", type=Path)
    parser.add_argument("--snapshot-validator", type=Path)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    package_inputs = (args.owner_image, args.reader_image, args.operation_manifest)
    if args.snapshot_package:
        need(all(value is not None for value in package_inputs) and not args.install
             and args.snapshot_validator is args.rust_bin is args.platform_object is args.journal_image is None,
             "separate explicit Snapshot layout package invocation")
        result = snapshot_package(args.output, owner_image=args.owner_image,
            reader_image=args.reader_image, operation_manifest=args.operation_manifest)
        print(json.dumps({"status": result["status"]})); return
    need(all(value is None for value in package_inputs), "Snapshot package inputs require explicit package mode")
    if args.snapshot_constructors:
        need(args.snapshot_validator is not None and not args.install
             and args.rust_bin is args.platform_object is args.journal_image is None,
             "separate complete Snapshot constructor invocation")
        result = snapshot_constructors(args.output, args.compiler, args.snapshot_validator)
        print(json.dumps({"status": result["status"]})); return
    need(args.snapshot_validator is None
         and all(value is not None for value in (args.rust_bin, args.platform_object, args.journal_image)),
         "complete nine-carrier production invocation")
    result = build(args.output, args.compiler, args.rust_bin, args.platform_object, args.journal_image,
                   workers=args.workers, install=args.install)
    print(json.dumps({"status": result["status"], "file_count": result["file_count"],
                      "ordinary_arm_worker_executed": False}))


if __name__ == "__main__":
    main()
