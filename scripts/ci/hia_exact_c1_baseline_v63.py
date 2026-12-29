"""Read fixed V62 evidence at genuine C1 for the explicit V63 successor.

This adapter observes committed source and retained graph records. It executes no
Cargo command, replays no 56eb metadata, and makes no native qualification claim.
V63 must separately execute four baseline commands at C1, four current workspace/
fuzz commands, and four selected-consumer commands at its current source root.
"""
from __future__ import annotations
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess

C1 = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
C1_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"
HISTORY = "56eb81595334cead1980e5efc7a1370cd2175728"
HISTORY_TREE = "1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6"
AUTHORITY = "config/pon/hia-current-cargo-graph-v62.json"
GRAPHS = "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz"
READER = "scripts/ci/hia_exact_ci_graph_v62.py"
HISTORICAL_ONLY = "scripts/ci/hia_current_execution_scope_v48.py"
DISPATCH_COPY = "hia/qualification/current-cargo-graph-v62/historical-v61-dispatcher.yml"
DISPATCH_ORIGINAL = ".github/workflows/hia-current-cargo-graph-v56.yml"
FAMILIES = ("workspace_default", "workspace_all", "fuzz_default", "fuzz_all")
LEGACY_KEYS = frozenset(period + "_" + family for period in ("old", "current") for family in FAMILIES)
BASELINE_KEYS = frozenset("old_" + family for family in FAMILIES)
PINNED_V62 = {
    AUTHORITY: (540210, "2e07e0f1a2dc3d903864706d768afe8d11b84bc3009f1a2d8919776fac97e046"),
    GRAPHS: (522754, "43094c624f023b1cefc2fefa3b6e55946aea1c02b00e8d3d38dd6c72877a58da"),
    READER: (35127, "6f9cc9cefb93d66a488ab0b85ec9864e5b7e46c925270c71b176542c5ef47ba4"),
    "scripts/ci/test_hia_exact_ci_graph_v62.py": (41081, "085645c20d24c98f778c205087455c13ddf5fb187cf0b05e298fa83c418429bc"),
    ".github/workflows/hia-current-cargo-graph-v62.yml": (8256, "83f8884e682eda73a99e04495a1cf68394351675a3c2500eb8cd0bf2a3adb084"),
    DISPATCH_ORIGINAL: (6808, "ec989c4ffb6e083bae6d6bf21f5be36be5d4da07c8024da684adce58bea470b1"),
    DISPATCH_COPY: (5700, "6f5fc794a19d5c34474f477736df8f48150fbe23a379b5c2134274f510cbb6c5"),
    "hia/qualification/current-cargo-graph-v62/README.md": (4157, "e15c505841fcd9f1ba9e87f5a232bf4076746d315b7a64c0f3d59007a9edeefc"),
}
C1_ADDITIONS = {
    "scripts/ci/checkout_source_permissions_v1.py": (26857, "a493ce16fe4f2539a08886f46d2832032bfa9296adbfcc46cc2f0573e4662f8c"),
    "config/hia/checkout-source-modes-v1.json": (21305, "7bf64772079ec262b970d70a35ff536929cb9f6f6abf1a4525ad23e6f3719286"),
    "scripts/ci/tests/test_checkout_source_permissions_v1.py": (24883, "dbc16ef53ce074f199cf3715c50f6e17fc7eaf387779f2828f04b7242f4db7e0"),
    "scripts/ci/verify_checked_checkout_publications_v1.py": (18200, "754991f6df27c2eaf7c7e8870c2cdd6cf6ffb477bee680b1ea5c4b80d819045c"),
    ".github/workflows/hia-checked-checkout-modes-v1.yml": (8973, "b36552a27fdaa5212efce8a09d6ea3a8f53c235f86ff33bac58cc1067bab883f"),
}
PAYLOAD = (6000588, "4e369e5fa966fc2b7a209bc2f5282fc8ecf476d79300d13ca610b530a3a8bb4f")
MAP_COUNTS = {"documents": 34, "targets": 483, "readmes": 24, "extra": 89}
PHYSICAL = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
            "st_size", "st_mtime_ns", "st_ctime_ns")


def need(value, message):
    if not value:
        raise ValueError("V63 C1 baseline: " + message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode()


def same(actual, expected, message):
    need(canonical(actual) == canonical(expected), message)


def strict_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def constant(value):
        raise ValueError("V63 C1 baseline: nonfinite JSON value " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def source_identity(raw):
    return identity(raw) | {"git_blob": hashlib.sha1(
        b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()}


def relative(name):
    need(type(name) is str and name and "\x00" not in name
         and not name.startswith("/") and str(PurePosixPath(name)) == name
         and all(part not in ("", ".", "..") for part in PurePosixPath(name).parts),
         "noncanonical source path")
    return name


def record(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256", "git_blob"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= 16 << 20
         and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"])
         and type(value["git_blob"]) is str and re.fullmatch(r"[0-9a-f]{40}", value["git_blob"]),
         "malformed source identity")
    return value


def read(root, name):
    path = root / relative(name)
    need(path.resolve(strict=True) == path, "linked source path: " + name)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size <= 16 << 20, "one bounded regular source required: " + name)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    stamp = lambda value: tuple(getattr(value, field) for field in PHYSICAL)
    try:
        held = os.fstat(fd)
        need(stamp(held) == stamp(before), "source changed while opening")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read((16 << 20) + 1)
        need(len(raw) == held.st_size and stamp(os.fstat(fd)) == stamp(held)
             == stamp(path.lstat()), "source changed while reading")
    finally:
        os.close(fd)
    mode = stat.S_IMODE(held.st_mode)
    need(mode in (0o600, 0o644, 0o700, 0o755), "unsafe actual source permissions")
    return raw, "100755" if mode & 0o111 else "100644"


def git(root, *args):
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_NO_REPLACE_OBJECTS": "1",
           "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
    result = subprocess.run(["/usr/bin/git", "--no-replace-objects", *args], cwd=root, env=env,
                            capture_output=True, timeout=120)
    need(result.returncode == 0, "actual Git read failed: " + repr(args) + ": "
         + result.stderr.decode(errors="replace"))
    return result.stdout


def baseline_identity(head, tree):
    need(type(head) is str and head == C1 and type(tree) is str and tree == C1_TREE,
         "genuine C1 commit/tree required")


def admit(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root, "canonical baseline root required")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root),
         "baseline is not the actual Git root")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    tree = git(root, "rev-parse", "HEAD^{tree}").decode().strip()
    baseline_identity(head, tree)
    need(not git(root, "status", "--porcelain=v1", "--untracked-files=all"),
         "pristine C1 checkout required")
    need(not git(root, "for-each-ref", "--format=%(refname)", "refs/replace/"),
         "replacement history is not admitted")
    graft = Path(git(root, "rev-parse", "--git-path", "info/grafts").decode().strip())
    need(not (graft if graft.is_absolute() else root / graft).exists(), "grafted history is not admitted")
    need(git(root, "rev-parse", HISTORY + "^{tree}").decode().strip() == HISTORY_TREE,
         "genuine 56eb historical tree required")
    return root


def tree_rows(root, commit, names):
    names = sorted(relative(name) for name in names)
    rows = {}
    for line in git(root, "ls-tree", "-rz", commit, "--", *names).split(b"\0"):
        if not line:
            continue
        header, name = line.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        name = name.decode()
        need(name not in rows and name in names and mode in ("100644", "100755") and kind == "blob",
             "Git source roster is not a unique regular file set")
        rows[name] = (mode, oid)
    need(set(rows) == set(names), "missing actual Git source")
    return rows


def verify_files(root, expected):
    entries = tree_rows(root, C1, expected)
    observed = {}
    for name, wanted in sorted(expected.items()):
        record(wanted)
        raw, mode = read(root, name)
        actual = source_identity(raw)
        same(actual, wanted, "C1 actual source differs from fixed V62/current record: " + name)
        need(entries[name] == (mode, actual["git_blob"]), "C1 actual Git bytes/execution class differs")
        observed[name] = actual
    return observed


HISTORICAL_RECORD = {
    "bytes": 19874,
    "git_blob": "1775a391a5ece6f9935feeeea7d4263a8c95fb49",
    "sha256": "3622b0996c5bb256e2b5c8864ba3d1ec413ee8411d06701fd3d93aaf914e3396",
}


def historical_blob(raw, commit, tree, wanted):
    need(type(commit) is str and commit == HISTORY and type(tree) is str and tree == HISTORY_TREE,
         "historical-only source requires genuine 56eb commit/tree")
    same(record(wanted), HISTORICAL_RECORD, "fixed historical-only source identity differs")
    same(source_identity(raw), HISTORICAL_RECORD, "actual 56eb historical-only blob differs")
    return source_identity(raw)


def validate_retained_source_maps(actual, expected):
    """Compare all 630 V62-current entries; callers bind extra V63 inputs separately."""
    need(type(actual) is dict and type(expected) is dict
         and set(actual) == set(expected) == set(MAP_COUNTS), "retained source-map fields differ")
    for field, count in MAP_COUNTS.items():
        need(type(actual[field]) is dict and type(expected[field]) is dict
             and len(expected[field]) == count and set(actual[field]) == set(expected[field]),
             "complete retained source-map roster differs: " + field)
        for name in actual[field]:
            relative(name)
            record(actual[field][name])
            record(expected[field][name])
        same(actual[field], expected[field], "retained source-map identity differs: " + field)


def validate_baseline_graphs(actual, retained):
    """Compare four caller-observed C1 graphs; this helper executes no Cargo command."""
    need(type(actual) is dict and set(actual) == BASELINE_KEYS
         and type(retained) is dict and set(retained) == LEGACY_KEYS,
         "exact four C1 / eight retained graph denominators required")
    proof = {}
    for family in FAMILIES:
        observed, wanted = actual["old_" + family], retained["current_" + family]
        same(observed, wanted, "complete C1 metadata differs from retained V62 current: " + family)
        proof["old_" + family] = identity(canonical(observed))
    return proof


def load_c1_baseline(root):
    """Return fixed V62 documents/graphs plus explicit C1 and 56eb source evidence."""
    root = admit(root)
    pinned_raw = {}
    pinned_sources = {}
    for name, (length, digest) in (PINNED_V62 | C1_ADDITIONS).items():
        raw, _ = read(root, name)
        need(len(raw) == length and hashlib.sha256(raw).hexdigest() == digest,
             "fixed C1/V62 product differs: " + name)
        pinned_raw[name] = raw
        pinned_sources[name] = source_identity(raw)
    doc = strict_json(pinned_raw[AUTHORITY])
    need(type(doc) is dict and doc["schema"] == "trnm.current-cargo-graph-authority.v62"
         and doc["historical_commit"] == HISTORY and doc["historical_tree"] == HISTORY_TREE
         and doc["historical_v61_qualifies_current"] is False
         and doc["v59_authority_used"] is False and doc["native_execution_qualified"] is False,
         "retained V62 authority scope differs")
    same(doc["normalized_graph_archive"], identity(pinned_raw[GRAPHS]), "retained archive identity differs")
    with gzip.GzipFile(fileobj=io.BytesIO(pinned_raw[GRAPHS]), mode="rb") as stream:
        payload = stream.read((32 << 20) + 1)
    need(len(payload) == PAYLOAD[0] and hashlib.sha256(payload).hexdigest() == PAYLOAD[1],
         "retained graph payload differs")
    same(doc["normalized_graph_payload"], identity(payload), "retained payload record differs")
    graphs = strict_json(payload)
    need(type(graphs) is dict and set(graphs) == LEGACY_KEYS
         and canonical(graphs) == payload, "complete canonical retained eight-graph archive required")
    for key, graph in graphs.items():
        row = doc["graph_summaries"][key]
        need(type(row["packages"]) is type(row["nodes"]) is type(row["workspace_members"]) is int
             and len(graph["packages"]) == row["packages"]
             and len(graph["resolve"]["nodes"]) == row["nodes"]
             and len(graph["workspace_members"]) == row["workspace_members"]
             and identity(canonical(graph))["sha256"] == row["sha256"],
             "retained complete graph/summary identity differs")
    retained = doc["source_maps"]["current"]
    validate_retained_source_maps(retained, retained)
    expected = dict(pinned_sources)
    def include(name, wanted):
        relative(name)
        record(wanted)
        if name in expected:
            same(expected[name], wanted, "conflicting baseline source identity")
        expected[name] = wanted
    for group in retained.values():
        for name, wanted in group.items():
            include(name, wanted)
    history = doc["historical_evidence"]
    need(type(history) is dict and len(history) == 73, "complete retained historical evidence required")
    historical_only = {}
    historical_paths = {}
    for name, entry in history.items():
        need(type(entry) is dict
             and set(entry) == {"bytes", "sha256", "git_blob", "source_domain"},
             "historical source record shape differs")
        wanted = record({key: entry[key] for key in ("bytes", "sha256", "git_blob")})
        old_name = DISPATCH_ORIGINAL if name == DISPATCH_COPY else name
        relative(old_name)
        need(old_name not in historical_paths.values(), "historical Git source alias collision")
        historical_paths[name] = old_name
        if entry["source_domain"] == "genuine-v61-baseline":
            need(name == HISTORICAL_ONLY, "unreviewed historical-only source")
            same(wanted, HISTORICAL_RECORD, "historical-only source pin differs")
            historical_only[name] = wanted
        else:
            need(entry["source_domain"] == "current-and-history", "unknown historical source domain")
            include(name, wanted)
    need(set(historical_only) == {HISTORICAL_ONLY}, "historical-only source roster differs")
    entries = tree_rows(root, HISTORY, historical_paths.values())
    for name, old_name in historical_paths.items():
        need(entries[old_name][1] == history[name]["git_blob"],
             "historical record is not the genuine 56eb Git blob: " + name)
    raw = git(root, "cat-file", "blob", entries[HISTORICAL_ONLY][1])
    old_source = historical_blob(raw, HISTORY, HISTORY_TREE, historical_only[HISTORICAL_ONLY])
    observed = verify_files(root, expected)
    projected = {field: {name: observed[name] for name in retained[field]} for field in MAP_COUNTS}
    validate_retained_source_maps(projected, retained)
    need(admit(root) == root, "C1 baseline changed during observation")
    # The second complete read binds source intervals while remaining portable:
    # no inode or local checkout path is written into the authority data.
    same(verify_files(root, expected), observed, "C1 baseline source interval changed")
    same(historical_blob(git(root, "cat-file", "blob", entries[HISTORICAL_ONLY][1]),
                         HISTORY, HISTORY_TREE, historical_only[HISTORICAL_ONLY]),
         old_source, "historical-only Git blob interval changed")
    proof = {
        "schema": "trnm.v63.c1-retained-v62-source-baseline.v1",
        "commit": C1, "tree": C1_TREE,
        "retained_v62_products": {name: pinned_sources[name] for name in PINNED_V62},
        "c1_added_products": {name: pinned_sources[name] for name in C1_ADDITIONS},
        "retained_current_source_counts": dict(MAP_COUNTS),
        "retained_current_source_maps": identity(canonical(projected)),
        "all_related_c1_sources": observed,
        "historical_evidence_commit": HISTORY, "historical_evidence_tree": HISTORY_TREE,
        "historical_evidence": history, "historical_git_paths": historical_paths,
        "historical_only_git_blobs": {HISTORICAL_ONLY: old_source},
        "retained_graph_archive": identity(pinned_raw[GRAPHS]),
        "retained_graph_payload": identity(payload),
        "retained_graph_keys": sorted(LEGACY_KEYS),
        "metadata_executed_by_this_adapter": False,
        "historical_56eb_metadata_reexecuted": False,
        "native_execution_qualified": False,
    }
    return doc, graphs, proof
