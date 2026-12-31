#!/usr/bin/env python3
"""Exact migration-registry epoch after the complete retained V64 admission.

The V63 graph observation and the two-leaf V64 successor remain unchanged.
This additional source relation admits one genuine published registry change;
it never changes metadata, runtime commands, or native qualification.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import hia_current_source_successor_v64 as previous

SELF = "scripts/ci/hia_current_registry_successor_v64.py"
RELATION = "config/pon/hia-current-registry-successor-v64.json"
SCHEMA = "trnm.current-registry-source-successor.v64"
BINDING_SCHEMA = "trnm.current-registry-source-successor-binding.v64"
BEFORE = "010f1261d7afa6de31965a71b9ad878f9a0c4060"
AFTER = "bd3a1291f3d4d6e5f1f3aee744b8be69fe25b798"
PATH = "config/hia-migration-additions-v2.json"
COUNTS = {"documents": 34, "targets": 484, "readmes": 24, "extra": 146}
RELATION_IDENTITY = {'bytes': 6627, 'sha256': '203e7ddfe0b7682c15703ccd74827737329114eae129f2fe96c1d56548774c84'}
RELATION_CANONICAL_SHA256 = "cd80b1fd32cbf82c812bffa8199b0bd612d08ff94af2f6ffccae841f7a4f5881"
PRESERVED = {
    "scripts/ci/hia_current_source_successor_v64.py":
        {"bytes": 17071, "sha256": "dbc9b9bdb658ba51b8b83c10c2b0aac51eb5dfe591f8da703b30e965070049b0"},
    "config/pon/hia-current-source-successor-v64.json":
        {"bytes": 4980, "sha256": "b3f74b2db6119bc3eee9a819aa2927bf9e6e91cfc0b256a1727c19fe775af1bd"},
}


def require(condition, message):
    if not condition:
        raise ValueError("Current V64 registry epoch: " + message)


def validate_relation(value):
    require(type(value) is dict and
            hashlib.sha256(previous.canonical(value)).hexdigest() == RELATION_CANONICAL_SHA256,
            "unreviewed complete registry relation")
    require(value["schema"] == SCHEMA and value["before_commit"] == BEFORE
            and value["after_commit"] == AFTER and value["anchor_relation"] == "ancestor"
            and value["source_counts"] == COUNTS and value["source_entry_count"] == 688
            and value["retained_source_entries"] == 687 and value["changed_source_entries"] == 1
            and set(value["changes"]) == {PATH}
            and value["preserved_source_authorities"] == PRESERVED
            and value["source_only_successor"] is True
            and value["graph_observation_changed"] is False
            and value["runtime_commands_changed"] is False
            and value["historical_native_qualifies_current"] is False,
            "registry epoch exceeds its reviewed scope")
    row = value["changes"][PATH]
    require(row["field"] == "extra" and row["git_mode"] == "100644"
            and row["physical_mode"] == "0644", "registry path or full mode differs")
    return value


def verify_previous(root):
    root = Path(root).resolve(strict=True)
    require(Path(previous.__file__).resolve(strict=True) == root / previous.SELF,
            "retained V64 source authority belongs to another checkout")
    for name, expected in PRESERVED.items():
        raw, mode = previous.regular(root, name)
        require(previous.identity(raw) == expected and mode == 0o644,
                "retained V64 source authority changed: " + name)
    previous.verify_retained_readers(root, previous.load_relation(root))


def load_relation(root):
    raw, mode = previous.regular(root, RELATION)
    require(previous.identity(raw) == RELATION_IDENTITY and mode == 0o644,
            "registry relation bytes or full mode changed")
    return validate_relation(json.loads(raw, object_pairs_hook=previous.unique))


def validate_transition(before, after, relation):
    validate_relation(relation)
    require(type(before) is dict and type(after) is dict
            and set(before) == set(after) == {PATH}, "registry byte roster differs")
    row = relation["changes"][PATH]
    require(previous.source_identity(before[PATH]) == row["before"]
            and previous.source_identity(after[PATH]) == row["after"],
            "complete genuine registry bytes differ")
    require(previous.apply_edits(before[PATH], row["edits"]) == after[PATH],
            "complete registry forward relation differs")
    text = after[PATH].decode("utf-8")
    for change in reversed(row["edits"]):
        require(change["new"] and text.count(change["new"]) == change["occurrences"],
                "ambiguous registry inverse")
        text = text.replace(change["new"], change["old"])
    require(text.encode("utf-8") == before[PATH], "complete registry inverse differs")


def source_maps(prior_maps, relation, before, after):
    validate_transition(before, after, relation)
    require(type(prior_maps) is dict and set(prior_maps) == set(COUNTS)
            and {key: len(value) for key, value in prior_maps.items()} == COUNTS
            and previous.identity(previous.canonical(prior_maps)) == relation["prior_source_map"],
            "complete admitted V64 source map differs")
    row = relation["changes"][PATH]
    require(prior_maps["extra"][PATH] == row["before"], "registry preimage source identity differs")
    current = copy.deepcopy(prior_maps)
    current["extra"][PATH] = copy.deepcopy(row["after"])
    changed = {(field, name) for field in prior_maps for name in prior_maps[field]
               if previous.canonical(prior_maps[field][name]) != previous.canonical(current[field][name])}
    require(changed == {("extra", PATH)}
            and all(set(prior_maps[field]) == set(current[field]) for field in COUNTS)
            and previous.identity(previous.canonical(current)) == relation["current_source_map"],
            "registry source map changed another entry")
    return current


def anchor_bytes(root, relation):
    validate_relation(relation)
    for label, revision in (("before", BEFORE), ("after", AFTER)):
        require(previous.git(root, "cat-file", "-t", revision) == b"commit\n"
                and previous.git(root, "rev-parse", revision + "^{tree}").decode("ascii").strip()
                    == relation[label + "_tree"],
                "genuine registry source commit or tree differs: " + label)
    require(previous.git(root, "rev-list", "--parents", "-n", "1", AFTER).decode("ascii").split()
            == [AFTER, *relation["after_parents"]],
            "published registry anchor parents differ")
    previous.git(root, "merge-base", "--is-ancestor", BEFORE, AFTER)
    row = relation["changes"][PATH]
    before = {PATH: previous.git_blob(root, BEFORE, PATH, row["before"], row["git_mode"])}
    after = {PATH: previous.git_blob(root, AFTER, PATH, row["after"], row["git_mode"])}
    validate_transition(before, after, relation)
    return before, after


def admit(root, expected_head, document):
    root = Path(root).resolve(strict=True)
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head)
            and previous.git(root, "rev-parse", "HEAD").decode("ascii").strip() == expected_head
            and Path(__file__).resolve(strict=True) == root / SELF,
            "exact registry authority and triggering head required")
    # The complete original V64 admission executes first, including both M14
    # source transforms, the frozen graph bytes, and their genuine Git sources.
    prior_maps, prior_binding = previous.admit(root, expected_head, document)
    verify_previous(root)
    relation = load_relation(root)
    before, after = anchor_bytes(root, relation)
    previous.git(root, "merge-base", "--is-ancestor", AFTER, expected_head)
    maps = source_maps(prior_maps, relation, before, after)
    raw, mode = previous.regular(root, PATH)
    row = relation["changes"][PATH]
    require(raw == after[PATH] and mode == int(row["physical_mode"], 8)
            and previous.git_blob(root, expected_head, PATH, row["after"], row["git_mode"]) == raw,
            "current registry bytes, full mode or committed source differ")
    require(previous.regular(root, PATH) == (raw, mode),
            "current registry changed during admission")
    require(load_relation(root) == relation, "registry relation changed during admission")
    verify_previous(root)
    require(previous.git(root, "rev-parse", "HEAD").decode("ascii").strip() == expected_head,
            "triggering head changed during registry admission")
    return maps, {
        "schema": BINDING_SCHEMA, "path": RELATION, **RELATION_IDENTITY,
        "before_commit": BEFORE, "after_commit": AFTER,
        "after_is_triggering_head_ancestor": True,
        "source_entry_count": 688, "retained_source_entries": 687,
        "changed_source_entries": 1,
        "source_map_before": previous.identity(previous.canonical(prior_maps)),
        "source_map_after": previous.identity(previous.canonical(maps)),
        "changes": copy.deepcopy(relation["changes"]),
        "retained_source_successor": prior_binding,
        "source_only_successor": True, "graph_observation_changed": False,
        "actual_current_metadata_required": True, "runtime_commands_changed": False,
        "historical_native_qualifies_current": False,
        "native_execution_qualified": False, "production_activation": False,
    }


def historical_git_records(root):
    relation = load_relation(root)
    records = previous.historical_git_records(root)
    for period, revision in (("before", BEFORE), ("after", AFTER)):
        row = relation["changes"][PATH][period]
        records.append({"revision": revision, "tree": relation[period + "_tree"],
                        "path": PATH, "bytes": row["bytes"], "sha256": row["sha256"]})
    return records


def materialize_source_git(root, expected_head, *, commands=None, objects=None):
    """Hydrate the complete original four records, then the two registry records."""
    root = Path(root).resolve(strict=True)
    commands = [] if commands is None else commands
    objects = [] if objects is None else objects
    previous.materialize_source_git(root, expected_head, commands=commands, objects=objects)
    verify_previous(root)
    relation = load_relation(root)
    for revision in (BEFORE, AFTER):
        try:
            kind = previous.git(root, "cat-file", "-t", revision)
        except subprocess.CalledProcessError:
            argv = ("fetch", "--no-tags", "--filter=blob:none", "origin", revision)
            record = {"argv": ["/usr/bin/git", "--no-replace-objects", *argv],
                      "cwd": str(root), "timeout_seconds": 60, "returncode": None}
            commands.append(record)
            try:
                raw = previous.git(root, *argv)
                record.update(returncode=0, stdout=previous.identity(raw))
            except subprocess.CalledProcessError as error:
                record.update(returncode=error.returncode, stdout=previous.identity(error.output),
                              stderr=previous.identity(error.stderr),
                              stderr_text=error.stderr.decode("utf-8", errors="backslashreplace"))
                raise
            kind = previous.git(root, "cat-file", "-t", revision)
        require(kind == b"commit\n", "registry source revision is not a genuine commit")
    import hia_current_inputs_workflow_v48_v63 as hydrator
    require(Path(hydrator.__file__).resolve(strict=True)
            == root / "scripts/ci/hia_current_inputs_workflow_v48_v63.py",
            "original Git hydrator belongs to another checkout")
    result = hydrator._materialize_git_records(
        root, historical_git_records(root), expected_head=expected_head,
        commands=commands, objects=objects)
    anchor_bytes(root, relation)
    require(previous.git(root, "rev-parse", "HEAD").decode("ascii").strip() == expected_head,
            "triggering head changed during registry source preparation")
    return result


def main():
    import argparse
    import traceback
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hydrate-source-git", required=True, action="store_true")
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = args.output.absolute()
    require(output.parent.resolve(strict=True) == output.parent and not output.exists()
            and not output.is_symlink() and not output.is_relative_to(root),
            "fresh canonical external registry Git evidence required")
    report = {"schema": "trnm.current-registry-source-git-materialization.v64",
              "status": "FAIL", "native_execution_performed": False,
              "historical_native_qualifies_current": False,
              "production_activation": False, "commands": [], "objects": []}
    try:
        report.update(materialize_source_git(
            root, args.expected_head, commands=report["commands"], objects=report["objects"]))
        report["status"] = "PASS"
    except BaseException as error:
        report["failure"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        with output.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print(json.dumps({"status": report["status"], "objects": len(report["objects"])}, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
