"""Committed merged Worker sources over genuine independent source parents."""
from __future__ import annotations
from pathlib import Path
import re
import subprocess
import sys
from hia.platform.worker_proc_children_profile_source_v1 import source_history as retained
from hia.tools import worker_children_merged_migration_v1 as registry

profile = retained.profile
PREFIX = "hia/platform/worker_proc_children_merged_profile_source_v1/"
MODULE = PREFIX + "source_history.py"
CONTRACT = PREFIX + "source-transition.json"
TEST = "hia/tests/test_worker_proc_children_merged_profile_source.py"
CONTRACT_IDENTITY = {'bytes': 19634, 'sha256': '20e9e9c557bb6745e1bc19ed046d0a75755f84472e30af533d356307b258305b'}
BASELINE_COMMIT, BASELINE_TREE = retained.BASELINE_COMMIT, retained.BASELINE_TREE
SOURCE_PARENT = "b2db49104fc746e3af1fffae045edd2bee45eb9d"
SOURCE_TREE = "64163625ddc886cb2c3fd95b36838887ec7174d2"
INCOMING_PARENT = "ef8b3d4c758e222b0cc156601f94078e5a90ef65"
INCOMING_TREE = "bf32eda9cc5a185c8bc6ba7a595b228594a102cf"
REGISTRY_HELPER = "hia/tools/worker_children_merged_migration_v1.py"
REGISTRY_INPUTS = (
    registry.REGISTRY, registry.SIDECAR, REGISTRY_HELPER,
    "hia/tools/check_migration.py",
    "hia/tests/test_worker_children_merged_migration_v1.py",
    *registry.PRESERVED,
)
OWN = (MODULE, CONTRACT, PREFIX + "__init__.py", PREFIX + "publish.py",
       PREFIX + "arm.py", PREFIX + "node.py", PREFIX + "README.md", TEST)
FROZEN = tuple(sorted(set(retained.FROZEN_PROFILE) | {
    retained.MODULE, retained.CONTRACT,
    retained.PREFIX + "__init__.py", retained.PREFIX + "README.md",
    retained.PREFIX + "publish.py", retained.PREFIX + "arm.py", retained.PREFIX + "node.py",
    "hia/tests/test_worker_proc_children_profile_source.py",
}))
CHANGED_CALLERS = ('hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/tests/test_worker_proc_children_consumer.py', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs')
CHECK_SCHEMA = "trnm.worker-proc-children-merged-profile-source-check.v1"
VIEW_SCHEMA = "trnm.worker-proc-children-merged-profile-historical-view.v1"
SCOPE = {
    "finite_parallel_caller_relation": True,
    "independent_historical_checkouts_required": True,
    "file_projection_performed": False,
    "historical_readers_changed": False,
    "native_execution_qualified": False,
    "ordinary_worker_execution_qualified": False,
    "whole_chain_native": False,
    "production_activation": False,
}
identity, encoded, exact_json = profile.identity, profile.encoded, profile.exact_json
canonical_root, read = profile.canonical_root, profile.read
LOADED = Path(__file__).read_bytes()
REGISTRY_LOADED = Path(registry.__file__).read_bytes()


def need(ok, message):
    if not ok:
        raise ValueError("merged Worker/Profile source: " + message)


def git(root, *args):
    raw = registry.git(root, *args)
    need(len(raw) <= 16 << 20, "unbounded Git source response")
    return raw


def commit(root, expected, *, tree=None):
    need(type(expected) is str and re.fullmatch(r"[0-9a-f]{40}", expected),
         "canonical actual commit required")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
         and git(root, "rev-parse", "HEAD").decode().strip() == expected,
         "actual declared worktree and HEAD required")
    raw = git(root, "cat-file", "commit", expected)
    first = raw.split(b"\n", 1)[0]
    need(profile.object_id("commit", raw) == expected
         and re.fullmatch(rb"tree [0-9a-f]{40}", first), "actual commit object differs")
    observed = first[5:].decode()
    need(tree is None or observed == tree, "actual committed tree differs")
    return observed


def blob(root, head, name):
    registry.relative(name)
    listing = git(root, "ls-tree", "-z", head, "--", name).split(b"\0")
    need(len(listing) == 2 and listing[-1] == b"", "one actual committed source required")
    fields, actual = listing[0].split(b"\t", 1)
    mode, kind, oid = fields.decode().split()
    need(mode == "100644" and kind == "blob" and actual.decode() == name,
         "committed regular source geometry differs")
    raw = git(root, "cat-file", "blob", oid)
    need(profile.object_id("blob", raw) == oid, "actual Git source bytes differ")
    return raw


def pin_shape(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 < value["bytes"] <= 16 << 20
         and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
         "exact bounded source identity required")


def validate_manifest(raw):
    need(type(raw) is bytes and identity(raw) == CONTRACT_IDENTITY,
         "frozen merged source relation differs")
    value = exact_json(raw)
    need(type(value) is dict and set(value) == {
        "schema", "baseline", "source_parent", "incoming_parent", "metadata_relation",
        "metadata_inputs", "preserved_source_readers", "source_parent_callers",
        "current_callers", "incoming_callers", "changed_callers", "scope"},
        "complete merged source relation required")
    need(value["schema"] == "trnm.worker-proc-children-merged-profile-source-epoch.v1"
         and value["baseline"] == {"commit": BASELINE_COMMIT, "tree": BASELINE_TREE}
         and value["source_parent"] == {"commit": SOURCE_PARENT, "tree": SOURCE_TREE}
         and value["incoming_parent"] == {"commit": INCOMING_PARENT, "tree": INCOMING_TREE},
         "genuine historical source domains differ")
    need(value["metadata_relation"] == {"path": registry.SIDECAR, **registry.SIDECAR_IDENTITY},
         "finite merged registry relation differs")
    for key, names in (("metadata_inputs", REGISTRY_INPUTS), ("preserved_source_readers", FROZEN),
                       ("source_parent_callers", retained.CALLERS), ("current_callers", registry.CALLERS)):
        rows = value[key]
        need(type(rows) is dict and set(rows) == set(names), "complete source roster required: " + key)
        for row in rows.values():
            pin_shape(row)
    need(type(value["incoming_callers"]) is dict
         and set(value["incoming_callers"]) == set(registry.CALLERS),
         "complete incoming source roster required")
    for row in value["incoming_callers"].values():
        if row is not None:
            registry.pin(row, git_source=True)
    need(type(value["changed_callers"]) is list and tuple(value["changed_callers"]) == CHANGED_CALLERS
         and len(CHANGED_CALLERS) == 7, "exact seven reviewed caller changes required")
    need(encoded(value["scope"]) == encoded(SCOPE) and encoded(value) == raw,
         "canonical source-only scope required")
    return value


def independent_roots(root, baseline_root, source_parent_root, incoming_root):
    roots = tuple(canonical_root(value) for value in
                  (root, baseline_root, source_parent_root, incoming_root))
    need(len(set(roots)) == 4 and all(
        not first.is_relative_to(second) and not second.is_relative_to(first)
        for i, first in enumerate(roots) for second in roots[i + 1:]),
        "four genuine independent source worktrees required")
    return roots


def source_names(root):
    root = canonical_root(root)
    validate_manifest(read(root, CONTRACT)[0])
    return tuple(sorted(set(retained.source_names(root)) | set(registry.CALLERS)
                        | set(REGISTRY_INPUTS) | set(FROZEN) | set(OWN)))


def source_parent_contract(parent, baseline):
    program = (
        "import json,pathlib,sys;sys.path.insert(0,sys.argv[1]);"
        "from hia.platform.worker_proc_children_profile_source_v1 import source_history as h;"
        "assert pathlib.Path(h.__file__).resolve()==pathlib.Path(sys.argv[1])/h.MODULE;"
        "value=h.contract(pathlib.Path(sys.argv[1]),sys.argv[2],pathlib.Path(sys.argv[3]));"
        "print(json.dumps(value,sort_keys=True,allow_nan=False))")
    argv = [sys.executable, "-I", "-B", "-c", program, str(parent), SOURCE_PARENT, str(baseline)]
    result = subprocess.run(argv, cwd=parent, env=registry.git_environment(),
                            capture_output=True, timeout=240)
    need(result.returncode == 0 and len(result.stdout) <= 4 << 20,
         "original source-parent reader refused: " + result.stderr.decode(errors="replace")[:2048])
    value = exact_json(result.stdout)
    need(value["schema"] == retained.CHECK_SCHEMA and value["root"] == str(parent)
         and value["baseline_root"] == str(baseline) and value["expected_head"] == SOURCE_PARENT
         and value["source_tree"] == SOURCE_TREE and value["committed_source_verified"] is True
         and value["source_parent_ancestry_verified"] is True
         and value["file_projection_performed"] is False and value["whole_chain_native"] is False,
         "original source-parent reader returned another domain")
    return value, {"argv": argv, "cwd": str(parent), "returncode": result.returncode,
                   "timeout_seconds": 240, "stdout": identity(result.stdout),
                   "stderr": identity(result.stderr), "native_execution_qualified": False}


def historical_roots(baseline, parent, incoming):
    for root, head, tree in (
        (baseline, BASELINE_COMMIT, BASELINE_TREE),
        (parent, SOURCE_PARENT, SOURCE_TREE),
        (incoming, INCOMING_PARENT, INCOMING_TREE),
    ):
        commit(root, head, tree=tree)
        need(not git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
             "historical source checkout is not clean")
    git(parent, "merge-base", "--is-ancestor", registry.REFERENCE_COMMITS["profile"], SOURCE_PARENT)
    git(incoming, "merge-base", "--is-ancestor", registry.REFERENCE_COMMITS["incoming"], INCOMING_PARENT)


def relations(root, baseline_root, source_parent_root, incoming_root):
    root, baseline, parent, incoming = independent_roots(
        root, baseline_root, source_parent_root, incoming_root)
    need(Path(__file__).resolve(strict=True) == root / MODULE
         and Path(retained.__file__).resolve(strict=True) == root / retained.MODULE
         and Path(profile.__file__).resolve(strict=True) == root / profile.MODULE
         and Path(registry.__file__).resolve(strict=True) == root / REGISTRY_HELPER,
         "readers must execute their actual declared source files")
    observed_head = git(root, "rev-parse", "HEAD").decode().strip()
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root),
         "actual current Git worktree required")
    historical_roots(baseline, parent, incoming)
    raw, manifest_state = read(root, CONTRACT)
    value = validate_manifest(raw)
    prior = profile.relations(root, baseline)
    historical, execution = source_parent_contract(parent, baseline)
    current, current_before = profile._capture(root, source_names(root))
    _, baseline_before = profile._capture(baseline, prior["baseline_sources"])
    parent_names = set(historical["current_sources"]) | set(FROZEN)
    parent_raw, parent_before = profile._capture(parent, parent_names)
    incoming_names = {name for name, row in value["incoming_callers"].items() if row is not None}
    incoming_raw, incoming_before = profile._capture(incoming, incoming_names)
    need(current_before[CONTRACT] == manifest_state and current[MODULE] == LOADED
         and current[retained.MODULE] == retained.LOADED
         and current[REGISTRY_HELPER] == REGISTRY_LOADED
         and current[retained.REGISTRY_HELPER] == retained.REGISTRY_LOADED,
         "loaded source readers or relation changed")
    need(all(current_before[name] == row for name, row in prior["interval"]["current"].items())
         and baseline_before == prior["interval"]["baseline"]
         and baseline_before == historical["interval"]["baseline"]
         and all(parent_before[name] == row
                 for name, row in historical["interval"]["current"].items()),
         "historical or preceding Profile source interval differs")

    for name, pin in value["preserved_source_readers"].items():
        need(identity(current[name]) == pin and current[name] == parent_raw[name]
             and current[name] == blob(parent, SOURCE_PARENT, name)
             and current_before[name]["mode"] == parent_before[name]["mode"] == "0644",
             "historical source reader differs: " + name)
    for name, pin in value["metadata_inputs"].items():
        need(identity(current[name]) == pin and current_before[name]["mode"] == "0644",
             "merged finite metadata input differs: " + name)
    relation = registry.validate_relation(root, extra=exact_json(current[registry.REGISTRY]))
    need(encoded(relation) == encoded(exact_json(current[registry.SIDECAR])),
         "merged registry reader returned another relation")
    changed, unchanged = [], []
    for name, pin in value["source_parent_callers"].items():
        need(identity(parent_raw[name]) == pin
             and parent_raw[name] == blob(parent, SOURCE_PARENT, name)
             and parent_before[name]["mode"] == "0644",
             "actual historical Worker caller differs: " + name)
        (unchanged if current[name] == parent_raw[name] else changed).append(name)
    need(tuple(sorted(changed)) == CHANGED_CALLERS,
         "current caller changes exceed the reviewed seven-file relation")
    for name, pin in value["current_callers"].items():
        need(identity(current[name]) == pin and current_before[name]["mode"] == "0644"
             and relation["current_sources"][name] == {**pin, "mode": 0o644},
             "merged caller or finite registry relation differs: " + name)
    for name, pin in value["incoming_callers"].items():
        incoming_body = registry.source_entry(incoming, INCOMING_PARENT, name, pin)
        if pin is None:
            need(not (incoming / name).exists() and not (incoming / name).is_symlink(),
                 "absent historical caller exists physically: " + name)
        else:
            need(incoming_body == incoming_raw[name] and incoming_before[name]["mode"] == "0644",
                 "actual incoming source differs: " + name)

    intervals = {"current": current_before, "baseline": baseline_before,
                 "source_parent": parent_before, "incoming": incoming_before}
    for label, path in (("current", root), ("baseline", baseline),
                        ("source_parent", parent), ("incoming", incoming)):
        need(profile._capture(path, intervals[label])[1] == intervals[label],
             "complete source interval changed: " + label)
    need(git(root, "rev-parse", "HEAD").decode().strip() == observed_head,
         "current source HEAD changed")
    historical_roots(baseline, parent, incoming)
    return {
        "schema": CHECK_SCHEMA, "root": str(root), "baseline_root": str(baseline),
        "source_parent_root": str(parent), "incoming_root": str(incoming),
        "observed_head": observed_head, "transition": value,
        "transition_identity": identity(raw),
        "current_sources": profile._portable(current_before),
        "baseline_sources": profile._portable(baseline_before),
        "source_parent_sources": profile._portable(parent_before),
        "incoming_sources": profile._portable(incoming_before),
        "interval": intervals, "prior_profile_relation": prior,
        "historical_parent_contract": historical, "historical_parent_reader": execution,
        "registry_relation": relation,
        "caller_delta": {"changed": sorted(changed), "retained": sorted(unchanged)},
        "committed_source_verified": False, "source_parent_ancestry_verified": False,
        "file_projection_performed": False, "native_execution_qualified": False,
        "ordinary_worker_execution_qualified": False, "whole_chain_native": False,
    }


def verify_current_modes(value):
    return retained.verify_current_modes(value)

def contract(root, head, baseline_root, source_parent_root, incoming_root):
    root, baseline, parent, incoming = independent_roots(
        root, baseline_root, source_parent_root, incoming_root)
    current_tree = commit(root, head)
    for ancestor in (BASELINE_COMMIT, SOURCE_PARENT, INCOMING_PARENT):
        git(root, "merge-base", "--is-ancestor", ancestor, head)
    original = profile.contract(root, head, baseline)
    result = relations(root, baseline, parent, incoming)
    need(result["observed_head"] == head, "source HEAD changed before committed checks")
    need(all(result["interval"]["current"][name] == row
             for name, row in original["interval"]["current"].items())
         and result["interval"]["baseline"] == original["interval"]["baseline"],
         "unchanged preceding Profile contract returned another interval")
    verify_current_modes(result)
    for name, row in result["current_sources"].items():
        need(identity(blob(root, head, name)) ==
             {key: row[key] for key in ("bytes", "sha256")},
             "merged input is not its exact actual committed source: " + name)
    for label, path in (("current", root), ("baseline", baseline),
                        ("source_parent", parent), ("incoming", incoming)):
        need(profile._capture(path, result["interval"][label])[1] == result["interval"][label],
             "source interval changed during committed checks: " + label)
    need(commit(root, head) == current_tree, "current committed tree changed")
    historical_roots(baseline, parent, incoming)
    return {**result, "expected_head": head, "source_tree": current_tree,
            "prior_profile_relation": original, "committed_source_verified": True,
            "source_parent_ancestry_verified": True}


def prepare_view(root, head, baseline_root, source_parent_root, incoming_root):
    value = contract(root, head, baseline_root, source_parent_root, incoming_root)
    return {"schema": VIEW_SCHEMA, "historical_root": value["baseline_root"],
            "source_parent_root": value["source_parent_root"],
            "incoming_root": value["incoming_root"], "source_contract": value,
            "file_projection_performed": False}


def verify_view(root, head, baseline_root, source_parent_root, incoming_root, view):
    need(type(view) is dict and set(view) == {
        "schema", "historical_root", "source_parent_root", "incoming_root",
        "source_contract", "file_projection_performed"}, "exact four-root source view required")
    need(view["schema"] == VIEW_SCHEMA and view["file_projection_performed"] is False
         and view["historical_root"] == str(canonical_root(baseline_root))
         and view["source_parent_root"] == str(canonical_root(source_parent_root))
         and view["incoming_root"] == str(canonical_root(incoming_root)),
         "actual historical source roots or scope differ")
    fresh = prepare_view(root, head, baseline_root, source_parent_root, incoming_root)
    need(encoded(fresh) == encoded(view), "complete merged source view changed")
    return fresh
