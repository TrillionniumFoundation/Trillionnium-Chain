#!/usr/bin/env python3
"""Committed source and complete metadata admission for the Oracle successor.

V63 and V64 are replayed unchanged. The reviewed relation adds exactly fifteen
changed leaves and sixteen new leaves after the genuine two-leaf V64 successor.
The implementation is separately bound to the triggering commit; 704 production
inputs alone never stand in for the executing reader's complete source closure.
"""
from __future__ import annotations

import ast
import hashlib
import importlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

import hia_oracle_observed_relation_v1 as relation

SELF = relation.GRAPH
SCHEMA = "trnm.generation-current-producer-graph.v48-oracle-observed-v1"
METADATA_SCHEMA = "trnm.generation-current-metadata.v48-oracle-observed-v1"
BEFORE = "d89dcb57cab7e54e8be30756db7b99fc4eee6925"
BEFORE_TREE = "553e7b04f8f30e6754697bf283e95231ea1550e7"
GIT_OVERRIDES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR", "GIT_NAMESPACE")
need = relation.need
identity = relation.identity
canonical = relation.canonical


def physical(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns, value.st_uid, value.st_gid]


def read(path, limit=32 << 20):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path
         and stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size <= limit, "nonordinary or oversized source: " + str(path))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(physical(os.fstat(stream.fileno())) == physical(before), "source FD admission changed")
        raw = stream.read(limit + 1)
        need(len(raw) <= limit and physical(os.fstat(stream.fileno())) == physical(before),
             "source FD changed during read")
    need(physical(path.lstat()) == physical(before) and path.resolve(strict=True) == path,
         "source pathname changed during read")
    return raw, {**identity(raw), "physical": physical(before)}


def source_identity(raw):
    return {**identity(raw), "git_blob": hashlib.sha1(
        b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()}


def git(root, *args):
    need(not any(os.environ.get(key) for key in GIT_OVERRIDES),
         "ambient Git object, worktree or index override")
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(
        ["git", "-C", str(root), "--no-replace-objects", *args],
        env=env, stderr=subprocess.PIPE, timeout=60)


def git_snapshot(root, expected_head):
    need(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}", expected_head),
         "explicit immutable triggering commit required")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root),
         "source is not the actual Git root")
    commands = {
        "head": ("rev-parse", "HEAD"), "tree": ("rev-parse", "HEAD^{tree}"),
        "stage": ("ls-files", "--stage", "-z"), "flags": ("ls-files", "-v", "-z"),
        "refs": ("for-each-ref", "--format=%(refname) %(objectname)"),
        "symbolic_head": ("rev-parse", "--symbolic-full-name", "HEAD"),
    }
    raw = {name: git(root, *argv) for name, argv in commands.items()}
    need(raw["head"].decode().strip() == expected_head, "triggering Git head differs")
    index = Path(os.fsdecode(git(root, "rev-parse", "--git-path", "index")).strip())
    if not index.is_absolute():
        index = root / index
    index = index.resolve(strict=True)
    index_bytes, index_state = read(index)
    return {"head": expected_head, "tree": raw["tree"].decode().strip(),
            "streams": {name: identity(value) for name, value in raw.items()},
            "index": {"path": str(index), **index_state},
            "index_bytes": identity(index_bytes)}


def tree_rows(root, revision, names):
    need(type(revision) is str and re.fullmatch(r"[0-9a-f]{40}", revision),
         "immutable source revision required")
    names = sorted(names)
    need(all(type(name) is str and name and not name.startswith("/")
             and ".." not in Path(name).parts and "\0" not in name for name in names)
         and len(names) == len(set(names)), "source path roster is not ordinary or unique")
    result = {}
    for start in range(0, len(names), 128):
        part = names[start:start + 128]
        raw = git(root, "ls-tree", "-rz", revision, "--", *part)
        for row in raw.split(b"\0"):
            if row:
                header, name = row.split(b"\t", 1)
                name = name.decode("utf-8")
                need(name in part and name not in result, "unexpected or duplicate Git source path")
                result[name] = tuple(header.decode("ascii").split())
    return result


def capture_sources(root, names):
    need(type(names) in (set, frozenset) and all(type(name) is str for name in names),
         "explicit source name set required")
    result = {}
    for name in sorted(names):
        need(name and not name.startswith("/") and ".." not in Path(name).parts,
             "source path escapes its checkout")
        raw, state = read(root / name)
        result[name] = {"identity": source_identity(raw), **state}
    return result


def bind_sources(root, head, sources):
    entries = tree_rows(root, head, set(sources))
    need(set(entries) == set(sources), "current committed source roster is incomplete")
    for name, row in sources.items():
        mode = stat.S_IMODE(row["physical"][2])
        need(mode in (0o644, 0o755)
             and entries[name] == ("100" + format(mode, "03o"), "blob", row["identity"]["git_blob"]),
             "current source bytes or full mode differ from triggering Git: " + name)
    return entries


def backends(root):
    legacy = importlib.import_module("hia_current_cargo_graph_v48_v64")
    need(Path(__file__).resolve(strict=True) == root / SELF
         and Path(relation.__file__).resolve(strict=True) == root / relation.SELF
         and Path(legacy.__file__).resolve(strict=True)
             == root / "scripts/ci/hia_current_cargo_graph_v48_v64.py"
         and Path(legacy.observed.__file__).resolve(strict=True) == root / legacy.observed.RUNNERS[0]
         and Path(legacy.source_successor.__file__).resolve(strict=True)
             == root / legacy.source_successor.SELF
         and Path(legacy.history.__file__).resolve(strict=True)
             == root / "scripts/ci/hia_current_v61_history_v1.py"
         and Path(legacy.retained.__file__).resolve(strict=True)
             == root / "scripts/ci/hia_exact_ci_graph_v42.py",
         "executing graph reader or retained authority belongs to another checkout")
    return legacy


def declared_closure(root, legacy, production_names):
    observed = legacy.observed
    names = (set(production_names) | set(relation.IMPLEMENTATION_PATHS)
             | set(observed.HISTORICAL_AUTHORITIES) | set(observed.RUNNERS)
             | {observed.AUTHORITY, observed.GRAPHS, observed.predecessor.GRAPHS,
                "scripts/ci/hia_current_cargo_graph_v48_v64.py"}
             | set(legacy.CURRENT_READERS) | set(legacy.FROZEN_V62_CURRENT_READERS)
             | set(legacy.SUCCESSOR_READERS)
             | {legacy.history.ALIASES.get(name, name) for name in legacy.history.SOURCES})
    # Close every literal local import, including imports inside original
    # functions. Dynamic historical aliases stay in the explicit original set.
    scanned = set()
    while True:
        todo = sorted(name for name in names - scanned
                      if name.startswith("scripts/ci/") and name.endswith(".py"))
        if not todo:
            break
        for name in todo:
            raw, _ = read(root / name)
            for node in ast.walk(ast.parse(raw, filename=name)):
                modules = ([row.name for row in node.names] if isinstance(node, ast.Import)
                           else [node.module] if isinstance(node, ast.ImportFrom)
                           and node.level == 0 and node.module else [])
                for module in modules:
                    if module.startswith("hia_") and "." not in module:
                        names.add("scripts/ci/" + module + ".py")
            scanned.add(name)
    need(set(relation.IMPLEMENTATION_PATHS) <= names and len(relation.IMPLEMENTATION_PATHS) == 6,
         "complete implementation source roster differs")
    return names


def retained_source_preimages(root, doc, head):
    need(git(root, "cat-file", "-t", BEFORE) == b"commit\n"
         and git(root, "rev-parse", BEFORE + "^{tree}").decode().strip() == BEFORE_TREE,
         "genuine Oracle source predecessor commit/tree differs")
    git(root, "merge-base", "--is-ancestor", BEFORE, head)
    changes, additions = doc["oracle_existing_changes"], doc["oracle_additions"]
    entries = tree_rows(root, BEFORE, set(changes) | set(additions))
    need(set(entries) == set(changes), "new Oracle sources already existed in predecessor")
    rows = {}
    for name, delta in changes.items():
        expected = delta["before"]
        need(entries[name] == ("100644", "blob", expected["git_blob"]),
             "genuine Oracle predecessor blob/mode differs: " + name)
        raw = git(root, "cat-file", "blob", expected["git_blob"])
        need(source_identity(raw) == expected, "complete Oracle predecessor bytes differ: " + name)
        rows[name] = expected
    old_generation = doc["retained_public_generation"]["head"]
    need(git(root, "cat-file", "-t", old_generation) == b"commit\n",
         "original public sixteen source commit is unavailable")
    git(root, "merge-base", "--is-ancestor", old_generation, head)
    return {"commit": BEFORE, "tree": BEFORE_TREE, "entries": entries,
            "complete_preimages": rows, "original_public_sixteen_commit": old_generation}


def loaded_sources(root, legacy, captured):
    # Preserve the original loaded-module and independently pinned compiler gate.
    actual = legacy.observed._runner_sources(root, require_runners=True)
    need(set(actual) <= set(captured), "a loaded graph module escaped the finite source closure")
    for name, row in actual.items():
        need(row == captured[name]["identity"], "loaded module source differs: " + name)
    legacy.observed._bind_records(root, git(root, "rev-parse", "HEAD").decode().strip(), actual)
    return actual


def admit(root, expected_head):
    root = Path(root).resolve(strict=True)
    git_before = git_snapshot(root, expected_head)
    legacy = backends(root)
    doc_raw, _ = read(root / relation.RELATION)
    doc = relation.load_relation(doc_raw)
    archive_raw, _ = read(root / relation.ARCHIVE)
    old = relation.read_retained_graphs(archive_raw, doc)
    current = relation.expected_graphs(old, doc)
    explicit = relation.expected_explicit_graphs(current, doc)
    production = relation.merge_fields(doc["source_fields"])
    names = declared_closure(root, legacy, set(production))
    before = capture_sources(root, names)
    tree_before = bind_sources(root, expected_head, before)
    need(before[relation.RELATION]["identity"] == source_identity(doc_raw)
         and before[relation.ARCHIVE]["identity"] == source_identity(archive_raw),
         "relation or complete old graph archive changed before source capture")
    for name, expected in production.items():
        need(before[name]["identity"] == expected, "reviewed production source differs: " + name)
    exact_mode = (set(relation.IMPLEMENTATION_PATHS) | set(doc["oracle_existing_changes"])
                  | set(doc["oracle_additions"]) | set(doc["public_m14_changes"]))
    need(all(stat.S_IMODE(before[name]["physical"][2]) == 0o644 for name in exact_mode),
         "reviewed source or implementation full mode differs")
    anchors = retained_source_preimages(root, doc, expected_head)
    legacy.verify_retained_current_readers(root)
    # A matching relation never substitutes for the original cold policy replay.
    historical, original_graphs = legacy.observed.authority(root)
    need(identity(read(root / legacy.observed.AUTHORITY)[0]) == relation.V63
         and identity(read(root / legacy.source_successor.RELATION)[0]) == relation.V64,
         "frozen V63 or V64 bytes differ")
    for key in relation.FOUR:
        need(canonical(old[key]) == canonical(original_graphs["current_" + key]),
             "complete retained four-graph predecessor differs: " + key)
    v64_maps, m14 = legacy.source_successor.admit(root, expected_head, historical)
    maps = relation.source_maps(v64_maps, doc)
    need(relation.merge_fields(maps) == production, "actual finite production source map differs")
    loaded_sources(root, legacy, before)
    after = capture_sources(root, names)
    need(after == before and bind_sources(root, expected_head, after) == tree_before
         and retained_source_preimages(root, doc, expected_head) == anchors
         and git_snapshot(root, expected_head) == git_before,
         "complete source, historical object or current Git interval changed")
    summaries = {key: legacy.observed.summary(graph) for key, graph in current.items()}
    return {
        "schema": SCHEMA, "producer_head": expected_head, "producer_tree": git_before["tree"],
        "source_maps": maps, "production_source_count": len(production),
        "implementation_source_paths": list(relation.IMPLEMENTATION_PATHS),
        "complete_source_count": len(before), "complete_source_capture": before,
        "complete_current_git": git_before, "complete_current_git_entries": tree_before,
        "historical_source_binding": anchors, "m14_source_successor": m14,
        "relation": {"path": relation.RELATION, **identity(doc_raw)},
        "retained_graph_archive": doc["retained_twenty_archive"],
        "retained_graph_identities": doc["retained_graph_identities"],
        "current_graph_identities": {key: identity(canonical(value)) for key, value in current.items()},
        "explicit_oracle_graph_identities": {key: identity(canonical(value)) for key, value in explicit.items()},
        "current_graph_summaries": summaries,
        "actual_current_metadata_required": True, "metadata_execution_qualified": False,
        "historical_native_qualifies_current": False, "native_execution_qualified": False,
        "production_activation": False,
    }


def validate_metadata_set(root, graph, metadata, cargo_home, *, explicit_metadata=None):
    """Accept twenty actual complete graphs, optionally all sixteen new selections."""
    root = Path(root).resolve(strict=True)
    cargo_home = Path(cargo_home)
    need(cargo_home.is_absolute() and cargo_home.resolve(strict=True) == cargo_home,
         "actual Cargo home is not canonical")
    need(type(graph) is dict and graph.get("schema") == SCHEMA
         and set(metadata) == relation.TWENTY,
         "actual complete twenty-graph metadata roster differs")
    legacy = backends(root)
    doc = relation.load_relation(read(root / relation.RELATION)[0])
    old = relation.read_retained_graphs(read(root / relation.ARCHIVE)[0], doc)
    expected = relation.expected_graphs(old, doc)
    expected_explicit = relation.expected_explicit_graphs(expected, doc)
    actual = {}
    for key in sorted(relation.TWENTY):
        raw = metadata[key]
        legacy.require_unique_metadata_entries(raw)
        workspace = root / ("tests/fuzz" if key.startswith("fuzz_") else "trillionnium")
        normalized = (legacy.observed.core.previous.normalize_fuzz(raw, root, cargo_home)
                      if key.startswith("fuzz_") else
                      legacy.observed.core.v49.normalize(raw, workspace, cargo_home))
        actual[key] = relation.compare_normalized(normalized, expected, key)
    explicit = {}
    if explicit_metadata is not None:
        need(set(explicit_metadata) == relation.PAIRS, "complete explicit sixteen roster differs")
        for label in sorted(relation.PAIRS):
            raw = explicit_metadata[label]
            legacy.require_unique_metadata_entries(raw)
            normalized = legacy.observed.core.v49.normalize(raw, root / "trillionnium", cargo_home)
            explicit[label] = relation.compare_normalized(normalized, expected_explicit, label)
    # Both full source captures invoke the real original cold authority. The
    # metadata comparison itself never returns an admitted receipt on its own.
    need(graph == admit(root, graph.get("producer_head")),
         "actual metadata belongs to another complete committed source capture")
    need(graph == admit(root, graph.get("producer_head")),
         "complete current source and historical policy replay interval changed")
    return {"schema": METADATA_SCHEMA, "producer_head": graph["producer_head"],
            "complete_graphs": actual, "complete_explicit_graphs": explicit,
            "original_metadata_command_count": 20, "explicit_metadata_command_count": len(explicit),
            "complete_current_source_bound": True, "complete_metadata_comparison_pass": True,
            "actual_command_evidence_required": True, "metadata_execution_qualified": False,
            "historical_native_qualifies_current": False, "native_execution_qualified": False,
            "production_activation": False}


def validate_metadata(root, graph, metadata, cargo_home):
    """Single-default adapter; does not imply the complete twenty-command gate."""
    root = Path(root).resolve(strict=True)
    cargo_home = Path(cargo_home)
    need(cargo_home.is_absolute() and cargo_home.resolve(strict=True) == cargo_home,
         "actual Cargo home is not canonical")
    legacy = backends(root)
    legacy.require_unique_metadata_entries(metadata)
    doc = relation.load_relation(read(root / relation.RELATION)[0])
    old = relation.read_retained_graphs(read(root / relation.ARCHIVE)[0], doc)
    expected = relation.expected_graphs(old, doc)
    normalized = legacy.observed.core.v49.normalize(metadata, root / "trillionnium", Path(cargo_home))
    pin = relation.compare_normalized(normalized, expected, "workspace_default")
    need(graph == admit(root, graph.get("producer_head")), "default metadata source capture differs")
    need(graph == admit(root, graph.get("producer_head")), "default metadata source interval differs")
    return {"schema": METADATA_SCHEMA, "producer_head": graph["producer_head"],
            "normalized_graph": pin, "complete_twenty_qualified": False,
            "native_execution_qualified": False, "production_activation": False}
