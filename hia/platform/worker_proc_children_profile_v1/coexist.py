"""Read current Profile/child-list publications without changing historical guards."""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import subprocess
import sys

from hia.platform.worker_proc_children_consumer_v1 import coexist as retained
from hia.platform.worker_proc_children_consumer_v1 import publish as children
from hia.platform.worker_proc_children_profile_source_v1 import publish as upstream

ROOT = children.ROOT
PREFIX = "hia/platform/worker_proc_children_profile_v1/"
SELF = PREFIX + "coexist.py"
OWN = (
    PREFIX + "__init__.py",
    SELF,
    PREFIX + "qualify.py",
    PREFIX + "CONTRACT.md",
    "hia/tests/test_worker_proc_children_profile.py",
    ".github/workflows/hia-worker-proc-children-profile-v1.yml",
)
WORKER_HEAD = "92bb1ffc7bae2567ec53fc2da89fb618e920a473"
WORKER_TREE = "e80f77025317dffda2c9063089aa94f8569b5d76"
SCOPE = {
    "current_profile_children_sources_verified": True,
    "retained_worker_machine_archives_verified": True,
    "historical_worker_verifier_executed_in_genuine_worktree": True,
    "native_emission_repeated_by_this_reader": False,
    "ordinary_worker_execution_qualified": False,
    "physical_arm64_qualified": False,
    "whole_chain_native": False,
    "production_activation": False,
}
need = upstream.need
identity = upstream.identity
encoded = upstream.encoded
LOADED = Path(__file__).read_bytes()


def git_environment():
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
                       GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return environment


def git(root, *args):
    result = subprocess.run(
        ["git", "--no-replace-objects", "--no-lazy-fetch", *args],
        cwd=root, capture_output=True, timeout=120,
        env=git_environment(),
    )
    need(result.returncode == 0, "committed Worker consumer source unavailable: " + repr(args))
    return result.stdout


def canonical(root):
    root = Path(root).absolute()
    need(root.resolve(strict=True) == root and root.is_dir(), "canonical real worktree required")
    return root


def exact_map(value, modes):
    need(type(value) is dict and value and type(modes) is dict and set(value) == set(modes),
         "complete source/output identity and mode maps required")
    for name, row in value.items():
        upstream.relative(name)
        need(type(row) is dict and set(row) == {"bytes", "sha256"}
             and type(row["bytes"]) is int and row["bytes"] >= 0
             and type(row["sha256"]) is str and len(row["sha256"]) == 64
             and all(char in "0123456789abcdef" for char in row["sha256"])
             and type(modes[name]) is int and 0 <= modes[name] <= 0o777,
             "typed source/output identity required")
    return {name: {**row, "mode": modes[name]} for name, row in value.items()}


def clean_git_identity(root, head, tree=None):
    root = canonical(root)
    top = git(root, "rev-parse", "--show-toplevel").decode().strip()
    actual_head = git(root, "rev-parse", "HEAD").decode().strip()
    actual_tree = git(root, "rev-parse", "HEAD^{tree}").decode().strip()
    need(top == str(root) and actual_head == head and (tree is None or actual_tree == tree),
         "real top-level, exact head and tree required")
    status = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    need(not status, "complete tracked and untracked worktree status must be clean")
    return {"top_level": top, "head": actual_head, "tree": actual_tree,
            "porcelain_status": identity(status)}


def historical_snapshot(worker_root):
    worker_root = canonical(worker_root)
    need(worker_root != ROOT, "genuine qualified W commit and tree required")
    git_identity = clean_git_identity(worker_root, WORKER_HEAD, WORKER_TREE)
    program = (
        "import pathlib,sys,json; root=pathlib.Path(sys.argv[1]); "
        "sys.path.insert(0,str(root)); "
        "from hia.platform.worker_proc_children_consumer_v1 import coexist as c; "
        "assert pathlib.Path(c.__file__).resolve()==root/"
        "'hia/platform/worker_proc_children_consumer_v1/coexist.py'; "
        "assert c.ROOT.resolve()==root; "
        "print(json.dumps(c.verify_existing(root),sort_keys=True))"
    )
    argv = [sys.executable, "-I", "-B", "-c", program, str(worker_root)]
    result = subprocess.run(argv, cwd=worker_root, capture_output=True, timeout=120,
                            env={key: value for key, value in git_environment().items()
                                 if key not in {"PYTHONPATH", "PYTHONHOME"}})
    need(result.returncode == 0 and not result.stderr,
         "original W reader failed in its genuine worktree: " +
         result.stderr.decode(errors="replace"))
    value = json.loads(result.stdout)
    need(type(value) is dict and set(value) == {"sources", "groups", "outputs", "child_list"}
         and set(value["groups"]) == {group[0] for group in retained.GROUPS}
         and set(value["outputs"]) == set(retained.OUTPUTS),
         "complete genuine W coexist result required")
    names = set(value["sources"]) | set(value["outputs"])
    names |= set(value["child_list"]["sources"]) | set(value["child_list"]["outputs"])
    captured = upstream.capture(worker_root, names)
    upstream.committed_files(worker_root, WORKER_HEAD, captured)
    upstream.unchanged(worker_root, captured)
    return {
        "root": str(worker_root), "head": WORKER_HEAD, "tree": WORKER_TREE,
        "git_identity": git_identity,
        "verification": value, "captured": captured,
        "original_reader_command": {"argv": argv, "cwd": str(worker_root),
                                    "returncode": result.returncode,
                                    "stdout": identity(result.stdout),
                                    "stderr": identity(result.stderr)},
    }


def verify_historical_interval(snapshot):
    root = Path(snapshot["root"])
    upstream.unchanged(root, snapshot["captured"])
    need(clean_git_identity(root, WORKER_HEAD, WORKER_TREE) == snapshot["git_identity"],
         "genuine complete W worktree interval changed")


def group_machine(group, manifest_raw, encoded_archive, baseline_archive):
    need(type(manifest_raw) is bytes and type(encoded_archive) is bytes
         and type(baseline_archive) is bytes, "complete raw carrier bytes required")
    need(encoded_archive == baseline_archive
         and len(encoded_archive) == group[6] * 2 + 1
         and encoded_archive[-1:] == b"\n"
         and all(char in b"0123456789abcdef" for char in encoded_archive[:-1]),
         "current machine archive differs from genuine W")
    archive = bytes.fromhex(encoded_archive[:-1].decode("ascii"))
    need(identity(archive) == {"bytes": group[6], "sha256": group[7]},
         "complete qualified Worker machine identity differs")
    members = retained.archive_members(archive)
    need(tuple(members) == group[8], "complete Worker archive member roster differs")
    envelope = upstream.canonical_json(manifest_raw)
    need(type(envelope) is dict and envelope.get("schema") == upstream.SCHEMA,
         "current explicit Profile/child-list envelope required")
    need(encoded(envelope.get("scope")) == encoded(upstream.SCOPE),
         "current source envelope scope differs")
    need(encoded(envelope.get("source_transition")) == encoded(
             {"path": upstream.history.CONTRACT, **upstream.history.CONTRACT_IDENTITY}),
         "current child-list/Profile source epoch differs")
    return {
        "archive": identity(archive), "encoded_archive": identity(encoded_archive),
        "members": {name: identity(raw) for name, raw in members.items()},
        "public_symbols": list(group[9]),
        "whole_archive_matches_genuine_w": True,
    }

def merge_rows(destination, extra):
    for name, row in extra.items():
        need(name not in destination or encoded(destination[name]) == encoded(row),
             "overlapping complete source identity differs: " + name)
        destination[name] = copy.deepcopy(row)


def verify_existing(root, head, baseline_root, worker_root):
    root = canonical(root)
    need(root == ROOT and Path(__file__).resolve() == root / SELF
         and upstream.read(root, SELF)[0] == LOADED,
         "actual committed downstream reader must execute its current source")
    own = upstream.capture(root, OWN)
    upstream.committed_files(root, head, own)
    baseline = historical_snapshot(worker_root)
    old_names = retained.source_names(root)
    retained_current = retained.capture(root, old_names)
    need(encoded(retained_current) == encoded(baseline["verification"]["sources"]),
         "retained complete Worker caller/source domain differs from genuine W")
    child = children.verify_existing(root)
    worker = upstream.verify_existing(root, head, baseline_root)
    need(worker["native_archive_count"] == 18 and worker["file_count"] == 56
         and len(worker["outputs"]) == 56
         and worker["committed_sources_verified"] is True
         and worker["committed_outputs_verified"] is True,
         "complete committed current Worker publication required")
    child_outputs = tuple(children.NATIVE + name for name in children.OUTPUTS)
    need(set(child["outputs"]) == set(child_outputs)
         and not set(worker["outputs"]).intersection(child_outputs),
         "complete distinct child-list publication required")
    sources = exact_map(worker["sources"], worker["source_modes"])
    merge_rows(sources, exact_map(child["sources"], child["source_modes"]))
    merge_rows(sources, upstream.portable(own))
    captured = upstream.capture(root, sources)
    need(encoded(upstream.portable(captured)) == encoded(sources),
         "actual complete current source union differs")
    upstream.committed_files(root, head, captured)
    outputs = exact_map(worker["outputs"], worker["output_modes"])
    merge_rows(outputs, {name: {**row, "mode": 0o644}
                         for name, row in child["outputs"].items()})
    observed = upstream.capture(root, outputs)
    need(encoded(upstream.portable(observed)) == encoded(outputs) and len(observed) == 58,
         "actual fifty-eight current publication files differ")
    upstream.committed_files(root, head, observed)
    groups = {}
    for group in retained.GROUPS:
        manifest, archive, binding = retained.output_names(group)
        need({manifest, archive, binding} <= set(worker["outputs"]),
             "coexisting carrier is outside the complete Worker publication")
        row = group_machine(group, observed[manifest][0], observed[archive][0],
                            baseline["captured"][archive][0])
        # upstream.verify_existing regenerated and compared the complete typed
        # binding from its current source map; no schema fallback is admitted.
        row["manifest"] = {"path": manifest, **outputs[manifest]}
        row["binding"] = {"path": binding, **outputs[binding]}
        row["typed_binding_verified_by_current_publication"] = True
        groups[group[0]] = row
    need(children.verify_existing(root) == child,
         "ordinary child-list publication interval changed")
    upstream.unchanged(root, captured)
    upstream.unchanged(root, observed)
    upstream.unchanged(root, own)
    verify_historical_interval(baseline)
    need(encoded(retained.capture(root, old_names)) == encoded(retained_current),
         "retained ordinary caller source interval changed")
    return {
        "schema": "trnm.worker-proc-children-profile.coexist-source.v1",
        "status": "PASS_CURRENT_PROFILE_CHILDREN_FIVE_CARRIERS",
        "head": head,
        "sources": upstream.identities(sources),
        "source_modes": {name: row["mode"] for name, row in sources.items()},
        "outputs": upstream.identities(outputs),
        "output_modes": {name: row["mode"] for name, row in outputs.items()},
        "native_archive_count": 19,
        "file_count": 58,
        "coexisting_native_archive_count": 5,
        "coexisting_files_are_subset_of_worker_fifty_six": True,
        "groups": groups,
        "source_epoch": worker["source_epoch"],
        "historical_worker": {
            "root": baseline["root"], "head": WORKER_HEAD, "tree": WORKER_TREE,
            "git_identity": baseline["git_identity"],
            "original_reader_command": baseline["original_reader_command"],
            "verification": baseline["verification"],
        },
        "scope": copy.deepcopy(SCOPE),
    }


def physical_rows(root, names):
    names = tuple(sorted(names))
    need(names and len(names) == len(set(names)) and len(names) <= 20000,
         "complete bounded physical source/output roster required")
    return {name: copy.deepcopy(upstream.read(root, name)[1]) for name in names}


def begin_qualification_interval(root, head, worker_root, verified):
    root, worker_root = canonical(root), canonical(worker_root)
    need(root == ROOT and verified["head"] == head
         and verified["status"] == "PASS_CURRENT_PROFILE_CHILDREN_FIVE_CARRIERS",
         "actual current committed coexist verification required")
    expected = exact_map(verified["sources"], verified["source_modes"])
    merge_rows(expected, exact_map(verified["outputs"], verified["output_modes"]))
    need(set(OWN) <= set(expected), "all downstream execution sources must be retained")
    current_git = clean_git_identity(root, head)
    current = physical_rows(root, expected)
    need(encoded({name: {key: row[key] for key in ("bytes", "sha256", "mode")}
                  for name, row in current.items()}) == encoded(expected),
         "current verification changed before the full qualification interval")
    historical = historical_snapshot(worker_root)
    historical_rows = {name: copy.deepcopy(row)
                       for name, (_, row) in historical["captured"].items()}
    verify_historical_interval(historical)
    need(clean_git_identity(root, head) == current_git,
         "current source identity changed during interval admission")
    return {"current_root": str(root), "current_git": current_git,
            "current_sources_outputs_and_own": current,
            "historical_worker_root": str(worker_root),
            "historical_worker_git": historical["git_identity"],
            "historical_worker_complete_reader_sources_outputs": historical_rows,
            "atime_excluded": True}


def end_qualification_interval(before):
    root = canonical(before["current_root"])
    worker_root = canonical(before["historical_worker_root"])
    after = {
        "current_root": str(root),
        "current_git": clean_git_identity(root, before["current_git"]["head"],
                                          before["current_git"]["tree"]),
        "current_sources_outputs_and_own": physical_rows(
            root, before["current_sources_outputs_and_own"]),
        "historical_worker_root": str(worker_root),
        "historical_worker_git": clean_git_identity(worker_root, WORKER_HEAD, WORKER_TREE),
        "historical_worker_complete_reader_sources_outputs": physical_rows(
            worker_root, before["historical_worker_complete_reader_sources_outputs"]),
        "atime_excluded": True,
    }
    need(after == before, "complete physical source/output identity changed across qualification")
    return after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--baseline-root", required=True, type=Path)
    parser.add_argument("--worker-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root, baseline_root, worker_root = map(canonical, (args.root, args.baseline_root, args.worker_root))
    output = args.output.absolute()
    need(output.resolve() == output and not output.exists()
         and all(not output.is_relative_to(source) for source in (root, baseline_root, worker_root)),
         "fresh canonical external reader report required")
    value = verify_existing(root, args.head, baseline_root, worker_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(encoded(value))
    print(json.dumps({"status": value["status"], "sources": len(value["sources"]),
                      "files": value["file_count"], "coexisting_carriers": len(value["groups"])}))


if __name__ == "__main__":
    main()
