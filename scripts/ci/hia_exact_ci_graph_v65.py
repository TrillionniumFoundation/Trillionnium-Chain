#!/usr/bin/env python3
"""Observed V65 Cargo metadata successor for the M05 and Worker candidates.

V63 and V64 remain frozen authorities for their own source epochs. This reader
replays both, admits the finite eight-leaf successor and the complete current
native input closures, and observes eight real locked/offline Cargo graphs.
Metadata admission never transfers a historical native execution result.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import io
from pathlib import Path
import re
import subprocess
import sys
import tomllib

import hia_exact_ci_graph_v63 as retained
import hia_current_source_successor_v64 as source64
import hia_current_cargo_graph_v48_v64 as reader64

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.tests import mempool_typed_phases_current_scope_v2 as mempool
from hia.platform.worker_subreaper_current_v2 import source_contract as worker
from hia.platform.worker_subreaper_current_v2 import publish as worker_publication

core = retained.core
canonical, identity, source_identity = retained.canonical, retained.ident, retained.source_identity
strict_json, git, summary = retained.strict_json, retained.git, retained.summary
SELF = "scripts/ci/hia_exact_ci_graph_v65.py"
AUTHORITY = "config/pon/hia-current-cargo-graph-v65.json"
GRAPHS = "hia/qualification/current-cargo-graph-v65/normalized-graphs.json.gz"
AUTHORITY_SHA = '07ab10d1afe45851b172d26d1523c65e953fc045946125bbace50cae7813ab86'  # Final actual V65 generation.
RUNNERS = (
    SELF,
    "scripts/ci/hia_current_cargo_graph_v48_v65.py",
    "scripts/ci/test_hia_exact_ci_graph_v65.py",
    "scripts/ci/run_current_cargo_metadata_v65.py",
    "scripts/ci/test_hia_current_cargo_metadata_v65.py",
    ".github/workflows/hia-current-cargo-graph-v65.yml",
    "scripts/ci/prepare_current_cargo_metadata_v65.py",
)
SCHEMA = "trnm.current-cargo-graph-qualification.v65"
OLD = "2565b636c352783d9f23e90856375e1dc4bb6e56"
OLD_TREE = "4f88f122302772f7401f05f9ded3e34c984dfe53"
FIELDS = ("documents", "targets", "readmes", "extra")
BASE_COUNTS = {"documents": 34, "targets": 484, "readmes": 24, "extra": 146}
SOURCE_COUNTS = {"documents": 34, "targets": 484, "readmes": 24, "extra": 299}
GRAPH_KEYS = set(core.GRAPH_KEYS)
WORKSPACE, LOCK = retained.WORKSPACE, retained.LOCK
FUZZ_MANIFEST, FUZZ_LOCK = retained.FUZZ_MANIFEST, retained.FUZZ_LOCK
FEATURES = {
    "trnm-mempool": ("hia-mempool-typed-metadata-native", ["dep:sha2"]),
    "trnm-worker-agent": ("worker-subreaper-candidate", []),
}
FROZEN_READERS = {
    "scripts/ci/hia_exact_ci_graph_v63.py":
        "4b6a1a7e8835a3e2a6fb83cef7b83d392b6db08ca0c48299b71923de1306447a",
    "scripts/ci/hia_current_source_successor_v64.py":
        "dbc9b9bdb658ba51b8b83c10c2b0aac51eb5dfe591f8da703b30e965070049b0",
    "scripts/ci/hia_current_cargo_graph_v48_v64.py":
        "7cafe3444f3afdbba67285a6bec41cb5ca45dd0101c4ca9c2412ea8c148cd283",
}
RETAINED_LEAF_SHA256 = {
    "config/hia-migration-additions-v2.json": (
        "c9dc6775f7e858074eddeda9469ad68c9d574857e24e6a826ff43260656d30f6",
        "18c16fd6a07e431ebd730c8d2a35e5f9485b0343c9c094ffdc36d1317265b624"),
    "trillionnium/crates/trnm-mempool/Cargo.toml": (
        "256c9292fb3d833e6ff33ef67f1e79a25b66324e519179ac7f9df457f08d8c49",
        "ac69e15745578d5e579dce994b1b7b348a67dedb02b751c32d3a31044ad80126"),
    "trillionnium/crates/trnm-mempool/build.rs": (
        "850fd5555eb1cde05f55ec0f03f690dd65d689f87f7efa990ea159f688accc01",
        "7f457b0ffd67867ab72eb95830b34af1233fc87f667ddc6e126a71e6429839a2"),
    "trillionnium/crates/trnm-mempool/durable_build.rs": (
        "e5cda293b704cce111a9d7130030c03e98b6deae939c92af98b3e0d107a06b64",
        "c3da241fd7bced110690bd9277652182758d83325d5f719ddc2ae15a1193a69c"),
    "trillionnium/crates/trnm-mempool/src/lib.rs": (
        "638c69c110d9c20a352f0e115d284ecf6a1a5f56917327f8232ddc36f6a19099",
        "fbedebcceda67c951c052bf30cd144d6ce1cb21e58f8fa29e380941a17682d38"),
    "trillionnium/crates/trnm-worker-agent/Cargo.toml": (
        "d1466905f40e1dee2d9a8b82314703789791947f2a27e4cc02d1facb3c5ff028",
        "f32d4554ff9603b3ec4d529cdd7835022665b2cc57d405f0cce89a45bc3d017c"),
    "trillionnium/crates/trnm-worker-agent/build.rs": (
        "d2de58a3bd14688b22bedc3afa82febd2e6c111a90a1cf5308a3747a0ab5c436",
        "9c9fa1177ca047e52ae27fc51b23f0b2637ed78566a4dd82dccb64abfde72a48"),
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs": (
        "3213d2fea4214951de125d025283e53d378d0303009c0526384ed660dc32454a",
        "88b819185718b5193553a70439ecb9ac0c92848aad43a2fc89ac63a2078f17f1"),
}
FALSE_CLAIMS = {
    "historical_native_qualifies_current": False,
    "native_execution_qualified": False,
    "fuzz_execution_qualified": False,
    "whole_chain_native": False,
    "physical_arm64_qualified": False,
    "production_activation": False,
}


def require(condition, message):
    if not condition:
        raise ValueError("V65 Cargo metadata: " + message)


def flatten(maps):
    require(set(maps) == set(FIELDS), "source map fields differ")
    result = {}
    for field in FIELDS:
        require(type(maps[field]) is dict, "source field is not an object")
        for name, row in maps[field].items():
            require(name not in result, "source appears in multiple fields: " + name)
            result[name] = row
    return result


def _origins(root):
    expected = {
        sys.modules[__name__]: SELF,
        retained: retained.RUNNERS[0], source64: source64.SELF,
        reader64: reader64.SELF,
        mempool: "hia/tests/mempool_typed_phases_current_scope_v2.py",
        worker: "hia/platform/worker_subreaper_current_v2/source_contract.py",
        worker_publication: "hia/platform/worker_subreaper_current_v2/publish.py",
    }
    for module, name in expected.items():
        require(Path(module.__file__).resolve(strict=True) == root / name,
                "loaded reader belongs to another root: " + name)


def _read(root, name):
    raw, mode = source64.regular(root, name)
    require(mode in (0o644, 0o755), "unexpected full physical source mode: " + name)
    return raw, mode


def _snapshot(root, records, modes=None):
    result = {}
    for name, expected in sorted(records.items()):
        path = root / name
        if expected is None:
            require(not path.exists() and not path.is_symlink()
                    and path.resolve(strict=False) == path,
                    "historically absent source exists or aliases: " + name)
            if modes is not None:
                require(modes[name] is None, "absent source has a physical mode")
            result[name] = None
            continue
        before = source64.physical(path.lstat())
        raw, mode = _read(root, name)
        require(source64.physical(path.lstat()) == before,
                "source physical interval changed: " + name)
        require(source_identity(raw) == expected, "source identity differs: " + name)
        if modes is not None:
            require(mode == modes[name], "source full physical mode differs: " + name)
        result[name] = {"identity": expected, "mode": mode, "physical": before}
    return result


def _tree(root, commit, names):
    result = {}
    for row in git(root, "ls-tree", "-rz", commit, "--", *sorted(names), raw=True).split(b"\0"):
        if row:
            header, name = row.split(b"\t", 1)
            name = name.decode("utf-8")
            require(name not in result, "duplicate Git source path")
            result[name] = tuple(header.decode("ascii").split())
    require(set(result) <= set(names), "unexpected Git source path")
    return result


def _git_records(root, commit, names):
    entries = _tree(root, commit, names)
    for name, row in entries.items():
        require(len(row) == 3 and row[0] in ("100644", "100755") and row[1] == "blob"
                and re.fullmatch(r"[0-9a-f]{40}", row[2]) is not None,
                "nonregular historical Git source: " + name)
    oids = sorted({row[2] for row in entries.values()})
    environment = {
        "PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
        "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
    }
    process = subprocess.run(
        ["/usr/bin/git", "--no-replace-objects", "cat-file", "--batch"], cwd=root,
        env=environment, input=("\n".join(oids) + "\n").encode("ascii"),
        capture_output=True, timeout=120, check=True)
    require(len(process.stdout) <= 64 << 20, "historical Git source payload is oversized")
    objects, offset = {}, 0
    for oid in oids:
        end = process.stdout.find(b"\n", offset)
        require(end >= offset, "historical Git blob header missing")
        header = process.stdout[offset:end].decode("ascii").split()
        require(len(header) == 3 and header[:2] == [oid, "blob"]
                and header[2].isdigit(), "historical Git blob header differs")
        count = int(header[2])
        require(count <= 8 << 20, "historical Git blob is oversized")
        offset = end + 1
        raw = process.stdout[offset:offset + count]
        require(len(raw) == count and process.stdout[offset + count:offset + count + 1] == b"\n",
                "historical Git blob is truncated")
        offset += count + 1
        objects[oid] = source_identity(raw)
        require(objects[oid]["git_blob"] == oid, "historical Git blob identity differs")
    require(offset == len(process.stdout), "unexpected historical Git object output")
    records = {name: (objects[entries[name][2]] if name in entries else None) for name in sorted(names)}
    modes = {name: (int(entries[name][0][3:], 8) if name in entries else None) for name in sorted(names)}
    return records, modes


def _bind(root, head, records, modes):
    entries = _tree(root, head, records)
    for name, record in records.items():
        if record is None:
            require(name not in entries, "historical absence differs from Git: " + name)
        else:
            require(modes[name] in (0o644, 0o755)
                    and entries.get(name) == ("100" + format(modes[name], "o"), "blob", record["git_blob"]),
                    "committed source bytes or mode differ: " + name)


def frozen(root):
    """Run the unchanged complete authorities; a matching digest is not a replay."""
    _origins(root)
    for name, digest in FROZEN_READERS.items():
        raw, mode = _read(root, name)
        require(mode == 0o644 and identity(raw)["sha256"] == digest,
                "frozen reader changed: " + name)
    reader64.verify_retained_current_readers(root)
    document, graphs = retained.authority(root)
    relation = source64.load_relation(root)
    source64.verify_retained_readers(root, relation)
    before, after = source64.anchor_bytes(root, relation)
    maps = source64.source_maps(document, relation, before, after)
    require(source64.AFTER == OLD and relation["after_tree"] == OLD_TREE
            and {field: len(rows) for field, rows in maps.items()} == BASE_COUNTS,
            "complete V64 baseline differs")
    binding = {
        "v63_authority": source_identity(_read(root, retained.AUTHORITY)[0]),
        "v63_graph_archive": source_identity(_read(root, retained.GRAPHS)[0]),
        "v64_relation": source_identity(_read(root, source64.RELATION)[0]),
        "v64_source_map": identity(canonical(maps)),
        "historical_git": retained.retained_replay_git_snapshot(root),
        "complete_historical_replay_performed": True,
        "historical_physical_source_count": len(retained.retained_replay_source_snapshot(root)),
        "historical_native_qualifies_current": False,
    }
    return maps, graphs, strict_json(canonical(binding))


def native_roster(root, head=None):
    _origins(root)
    mempool.verify(root)
    mempool_rows = mempool.publication(root)
    worker.verify(root)
    worker_rows = worker.capture(root)
    worker_publication.verify_candidate(root)
    require(len(mempool_rows) == 96 and len(worker_rows) == len(worker.SOURCES) == 102
            and len(worker_publication.OUTPUTS) == 2,
            "complete native source/publication roster differs")
    if head is not None:
        worker_publication.verify_existing(root, head)
    names = set(mempool_rows) | set(worker_rows) | set(worker_publication.OUTPUTS)
    binding = {
        "mempool_typed_current_v2": sorted(mempool_rows),
        "worker_subreaper_current_v2": sorted(worker_rows),
        "worker_subreaper_publications": sorted(worker_publication.OUTPUTS),
    }
    return names, binding


def _expanded_baseline(root, baseline, native_names):
    names = set(flatten(baseline)) | set(native_names)
    require(len(names) == sum(SOURCE_COUNTS.values()), "expanded source roster differs")
    originals, modes = _git_records(root, OLD, names)
    maps = copy.deepcopy(baseline)
    for name, row in flatten(baseline).items():
        require(originals[name] == row, "genuine V64 source blob differs: " + name)
    maps["extra"].update({name: originals[name] for name in sorted(names - set(flatten(baseline)))})
    require({field: len(rows) for field, rows in maps.items()} == SOURCE_COUNTS,
            "expanded source field counts differ")
    return maps, modes


def source_delta(maps, baseline):
    require(set(maps) == {"old", "current"}, "source periods differ")
    for period in maps:
        require({field: len(rows) for field, rows in maps[period].items()} == SOURCE_COUNTS,
                "complete expanded source counts differ")
    old, current, base = (flatten(value) for value in (maps["old"], maps["current"], baseline))
    require(set(old) == set(current) and all(row is not None for row in current.values()),
            "source was added, removed or omitted from one period")
    require(all(old[name] == row for name, row in base.items()), "frozen 688-source projection differs")
    changed = {name for name in base if old[name] != current[name]}
    require(changed == set(RETAINED_LEAF_SHA256), "unadmitted retained source delta")
    for name, pair in RETAINED_LEAF_SHA256.items():
        require((old[name]["sha256"], current[name]["sha256"]) == pair,
                "finite retained source identity differs: " + name)
    added_binding = sorted(set(current) - set(base))
    require(len(added_binding) == 153
            and all(set(maps["old"][field]) == set(baseline[field])
                    for field in ("documents", "targets", "readmes")),
            "additional native source closure exceeds extra inputs")
    return {
        "retained_source_entries": 688, "retained_unchanged_entries": 688 - len(RETAINED_LEAF_SHA256),
        "retained_changed_entries": {name: {"before": old[name], "after": current[name]}
                                     for name in sorted(changed)},
        "newly_bound_entries": {name: {"before": old[name], "after": current[name]}
                                for name in added_binding},
        "newly_bound_preexisting_count": sum(old[name] is not None for name in added_binding),
        "newly_bound_historically_absent_count": sum(old[name] is None for name in added_binding),
        "current_source_entry_count": len(current),
        "historical_absence_checked_against_git": True,
    }


def manifest_transition(old, current):
    require(set(old) == set(current) and len(old) == 34, "manifest/lock roster differs")
    expected = {name: tomllib.loads(raw.decode("utf-8")) for name, raw in old.items()}
    parsed = {name: tomllib.loads(raw.decode("utf-8")) for name, raw in current.items()}
    changed = {}
    for package, (feature, definition) in FEATURES.items():
        name = "trillionnium/crates/" + package + "/Cargo.toml"
        require(feature not in expected[name]["features"], "candidate feature already exists in V64")
        expected[name]["features"][feature] = definition
        changed[name] = {"feature": feature, "definition": definition}
    require(parsed == expected, "manifest transition exceeds the two explicit candidate features")
    require(old[LOCK] == current[LOCK] and old[FUZZ_LOCK] == current[FUZZ_LOCK],
            "registry lock changed")
    return {"feature_declarations": changed, "workspace_members": 30,
            "locks_unchanged": True, "default_feature_definitions_unchanged": True,
            "package_and_target_declarations_unchanged": True}


def graph_transition(graphs):
    require(set(graphs) == GRAPH_KEYS, "eight normalized graph keys differ")
    result = {}
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            old, current = graphs["old_" + key], graphs["current_" + key]
            expected = copy.deepcopy(old)
            selected = FEATURES if family == "workspace" else {"trnm-mempool": FEATURES["trnm-mempool"]}
            ids = {}
            for package, (feature, definition) in selected.items():
                matches = [row for row in expected["packages"] if row["name"] == package and row["source"] is None]
                require(len(matches) == 1 and feature not in matches[0]["features"],
                        "baseline package/feature identity differs: " + key + "/" + package)
                matches[0]["features"][feature] = definition
                ids[package] = matches[0]["id"]
            if family == "workspace" and mode == "all":
                for package, (feature, _) in selected.items():
                    matches = [row for row in expected["resolve"]["nodes"] if row["id"] == ids[package]]
                    require(len(matches) == 1 and feature not in matches[0]["features"],
                            "baseline resolved feature differs")
                    matches[0]["features"] = sorted([*matches[0]["features"], feature])
            require(current == expected, "complete graph differs from finite candidate feature transition: " + key)
            result[key] = core._row_changes(old, current)
    for period in ("old", "current"):
        default = summary(graphs[period + "_workspace_default"])
        all_features = summary(graphs[period + "_workspace_all"])
        require(tuple(default[name] for name in ("workspace_members", "packages", "nodes", "active_registry_packages", "local_targets"))
                == (30, 187, 187, 157, 481)
                and tuple(all_features[name] for name in ("workspace_members", "packages", "nodes", "active_registry_packages", "local_targets"))
                == (30, 192, 192, 162, 481), "workspace denominators differ")
        for mode in ("default", "all"):
            fuzz = summary(graphs[period + "_fuzz_" + mode])
            require(tuple(fuzz[name] for name in ("workspace_members", "packages", "nodes", "active_registry_packages", "local_targets"))
                    == (1, 155, 155, 142, 417), "fuzz denominators differ")
    return result


def baseline_graphs(graphs, retained_graphs):
    for family in ("workspace", "fuzz"):
        for mode in ("default", "all"):
            key = family + "_" + mode
            require(graphs["old_" + key] == retained_graphs["current_" + key],
                    "actual V64 metadata differs from the frozen complete V63 graph: " + key)
    return {family + "_" + mode: identity(canonical(graphs["old_" + family + "_" + mode]))
            for family in ("workspace", "fuzz") for mode in ("default", "all")}


def target_paths(graphs):
    def names(period):
        return sorted({target["src_path"].replace("@workspace/", "trillionnium/", 1).removeprefix("@repository/")
                       for key, graph in graphs.items() if key.startswith(period + "_")
                       for package in graph["packages"] if package["source"] is None
                       for target in package["targets"]})
    old, current = names("old"), names("current")
    require(old == current and len(current) == 484
            and all(name.startswith(("trillionnium/crates/", "tests/fuzz/"))
                    and ".." not in Path(name).parts for name in current),
            "complete original target source roster differs")
    return current


def _source_admission(root, old_root, baseline, native_names, committed_head=None):
    old_maps, old_modes = _expanded_baseline(root, baseline, native_names)
    current_maps, current_modes = {}, {}
    for field, rows in old_maps.items():
        current_maps[field] = {}
        for name in rows:
            raw, mode = _read(root, name)
            current_maps[field][name] = source_identity(raw)
            current_modes[name] = mode
    maps = {"old": old_maps, "current": current_maps}
    modes = {"old": old_modes, "current": current_modes}
    delta = source_delta(maps, baseline)
    for name in RETAINED_LEAF_SHA256:
        require(old_modes[name] == current_modes[name] == 0o644,
                "retained changed source mode differs: " + name)
    snapshots = {"old": _snapshot(old_root, flatten(old_maps), old_modes),
                 "current": _snapshot(root, flatten(current_maps), current_modes)}
    if committed_head is not None:
        _bind(root, committed_head, flatten(current_maps), current_modes)
    return maps, modes, delta, snapshots


def _runner_sources(root, include_authority=False):
    records = retained._runner_sources(root, require_runners=True)
    names = set(records) | set(RUNNERS) | set(FROZEN_READERS)
    names |= {source64.RELATION, retained.AUTHORITY, retained.GRAPHS}
    if include_authority:
        names |= {AUTHORITY, GRAPHS}
    result = {name: source_identity(_read(root, name)[0]) for name in sorted(names)}
    modes = {name: _read(root, name)[1] for name in sorted(names)}
    return result, modes, _snapshot(root, result, modes)


def _roots(root, old_root, expected_head=None, committed=False):
    require(root != old_root and root not in old_root.parents and old_root not in root.parents,
            "independent actual source roots required")
    for base in (root, old_root):
        require(git(base, "rev-parse", "--show-toplevel") == str(base), "source root differs from Git root")
    require(git(old_root, "rev-parse", "HEAD") == OLD
            and git(old_root, "rev-parse", "HEAD^{tree}") == OLD_TREE
            and not git(old_root, "status", "--porcelain=v1", "--untracked-files=no"),
            "genuine pristine V64 source root required")
    head = git(root, "rev-parse", "HEAD")
    require(re.fullmatch(r"[0-9a-f]{40}", head) is not None
            and (expected_head is None or head == expected_head), "exact current Git head differs")
    if committed:
        require(not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "tracked current source drift")
        git(root, "merge-base", "--is-ancestor", OLD, head)
    return head


def _read_graphs(root, doc):
    compressed, mode = _read(root, GRAPHS)
    require(mode == 0o644 and identity(compressed) == doc["normalized_graph_archive"], "V65 graph archive differs")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
        payload = stream.read((32 << 20) + 1)
    require(len(payload) <= 32 << 20 and identity(payload) == doc["normalized_graph_payload"], "V65 graph payload differs")
    graphs = strict_json(payload)
    require(set(graphs) == GRAPH_KEYS, "V65 graph roster differs")
    return graphs


def authority(root):
    require(type(AUTHORITY_SHA) is str and re.fullmatch(r"[0-9a-f]{64}", AUTHORITY_SHA) is not None,
            "reviewed V65 authority is not configured; final real generation is required")
    raw, mode = _read(root, AUTHORITY)
    require(mode == 0o644 and identity(raw)["sha256"] == AUTHORITY_SHA, "unreviewed V65 authority bytes")
    doc = strict_json(raw)
    require(doc["schema"] == "trnm.current-cargo-graph-authority.v65"
            and doc["historical_commit"] == OLD and doc["historical_tree"] == OLD_TREE
            and doc["source_counts"] == SOURCE_COUNTS
            and all(doc.get(name) is value for name, value in FALSE_CLAIMS.items()),
            "authority qualification scope differs")
    current_records = flatten(doc["source_maps"]["current"])
    require(set(doc["source_modes"]["current"]) == set(current_records),
            "complete current source mode roster differs")
    current_before = _snapshot(root, current_records, doc["source_modes"]["current"])
    baseline, retained_graphs, binding = frozen(root)
    native_names, native_binding = native_roster(root)
    historical, historical_modes = _expanded_baseline(root, baseline, native_names)
    require(doc["source_maps"]["old"] == historical
            and doc["source_modes"]["old"] == historical_modes,
            "expanded historical source authority differs from genuine Git")
    require(doc["frozen_authority_binding"] == binding and doc["native_input_roster"] == native_binding,
            "historical/native input authority differs")
    require(doc["source_transition"] == source_delta(doc["source_maps"], baseline), "finite source transition differs")
    graphs = _read_graphs(root, doc)
    require(doc["baseline_graph_binding"] == baseline_graphs(graphs, retained_graphs)
            and doc["graph_transition"] == graph_transition(graphs)
            and doc["graph_summaries"] == {key: summary(value) for key, value in graphs.items()},
            "complete graph authority differs")
    require(set(doc["source_maps"]["current"]["targets"]) == set(target_paths(graphs)),
            "original target source map differs")
    for period in ("old", "current"):
        require(set(doc["source_modes"][period]) == set(flatten(doc["source_maps"][period])),
                "complete source mode roster differs")
    old_documents = {name: git(root, "cat-file", "blob", row["git_blob"], raw=True)
                     for name, row in doc["source_maps"]["old"]["documents"].items()}
    current_documents = {name: _read(root, name)[0] for name in old_documents}
    require({name: source_identity(raw) for name, raw in old_documents.items()}
            == doc["source_maps"]["old"]["documents"]
            and {name: source_identity(raw) for name, raw in current_documents.items()}
            == doc["source_maps"]["current"]["documents"]
            and manifest_transition(old_documents, current_documents) == doc["manifest_transition"],
            "actual manifest/lock authority differs")
    require(_snapshot(root, current_records, doc["source_modes"]["current"]) == current_before,
            "current source interval changed during authority replay")
    return doc, graphs


def admit(root, expected_head):
    """Bind a complete current metadata authority to a literal committed head."""
    root = Path(root).resolve(strict=True)
    require(re.fullmatch(r"[0-9a-f]{40}", expected_head or "") is not None
            and git(root, "rev-parse", "HEAD") == expected_head, "literal current head required")
    git(root, "merge-base", "--is-ancestor", OLD, expected_head)
    doc, graphs = authority(root)
    records = flatten(doc["source_maps"]["current"])
    modes = doc["source_modes"]["current"]
    before = _snapshot(root, records, modes)
    _bind(root, expected_head, records, modes)
    runners, runner_modes, runner_before = _runner_sources(root, include_authority=True)
    _bind(root, expected_head, runners, runner_modes)
    native_roster(root, expected_head)
    require(_snapshot(root, records, modes) == before
            and _runner_sources(root, include_authority=True) == (runners, runner_modes, runner_before)
            and git(root, "rev-parse", "HEAD") == expected_head,
            "committed source admission interval changed")
    return doc, graphs, {
        "head": expected_head, "tree": git(root, "rev-parse", "HEAD^{tree}"),
        "historical_commit": OLD, "historical_tree": OLD_TREE,
        "source_maps": doc["source_maps"], "source_modes": doc["source_modes"],
        "source_counts": dict(SOURCE_COUNTS), "authority_sources": runners,
        "native_input_roster": doc["native_input_roster"], **FALSE_CLAIMS,
    }


def _hosted_binding(root, head, mode):
    from run_current_cargo_metadata_v65 import hosted_binding
    return hosted_binding(root, head, mode)


def _new_capture(output, root, old_root, home, mode):
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw").mkdir()
    receipt = {
        "schema": "trnm.current-cargo-graph-capture.v65", "status": "RUNNING", "mode": mode,
        "root": str(root), "historical_root": str(old_root), "cargo_home": str(home),
        "commands": [], "exact_committed_current_qualified": False, **FALSE_CLAIMS,
    }
    core._write_json(output / "capture.json", receipt)
    return receipt


def _observe(root, old_root, home, output, mode, expected_head=None):
    require(mode in ("generate", "replay", "local", "hosted"), "unreviewed observation mode")
    committed = mode in ("local", "hosted")
    require((expected_head is not None) == committed, "committed mode requires a literal head")
    core._fresh_output(output, root, old_root)
    receipt = _new_capture(output, root, old_root, home, mode)
    try:
        head = _roots(root, old_root, expected_head, committed)
        receipt["input_base_head"] = head
        if committed:
            receipt["metadata_host_architecture"], receipt["hosted_interval"] = _hosted_binding(root, head, mode)
        reviewed, reviewed_graphs = authority(root) if mode != "generate" else (None, None)
        baseline, retained_graphs, frozen_binding = frozen(root)
        native_names, native_binding = native_roster(root, head if committed else None)
        maps, modes, delta, physical = _source_admission(root, old_root, baseline, native_names, head if committed else None)
        receipt["source_before"] = {"maps": maps, "modes": modes, "physical": physical}
        runners = _runner_sources(root, include_authority=mode != "generate")
        receipt["runner_sources_before"] = runners
        if committed:
            _bind(root, head, runners[0], runners[1])
        frozen_physical = retained.retained_replay_source_snapshot(root)
        frozen_git = retained.retained_replay_git_snapshot(root)
        receipt["frozen_sources_before"] = frozen_physical
        receipt["frozen_git_before"] = frozen_git
        receipt["tools_before"] = core._tool_paths()
        receipt["versions"] = core._versions(output, receipt, root, home)
        old, old_members = retained.docs(old_root)
        current, current_members = retained.docs(root)
        require(old_members == current_members and len(old_members) == 30, "actual workspace roster differs")
        manifests = manifest_transition(old, current)
        archives = retained.archive_union(old, current, home)
        receipt["registry_archives_before"] = archives
        graphs = core._actual_graphs(output, receipt, root, old_root, home)
        baseline_binding = baseline_graphs(graphs, retained_graphs)
        transition = graph_transition(graphs)
        require(set(maps["current"]["targets"]) == set(target_paths(graphs)), "actual target roster differs from bound source")
        if reviewed is not None:
            require(graphs == reviewed_graphs and maps == reviewed["source_maps"]
                    and modes == reviewed["source_modes"] and archives == reviewed["registry_archives"]
                    and manifests == reviewed["manifest_transition"],
                    "fresh eight-graph/source capture differs from reviewed V65 authority")
        target_counts = {}
        if committed:
            for period, base, commit in (("old", old_root, OLD), ("current", root, head)):
                for family in ("workspace", "fuzz"):
                    for graph_mode in ("default", "all"):
                        key = period + "_" + family + "_" + graph_mode
                        count = (core.v49.verify_target_bytes(base, base, commit, graphs[key])
                                 if family == "workspace" else core.verify_fuzz_targets(base, base, commit, graphs[key]))
                        require(count == (481 if family == "workspace" else 417), "actual target source count differs")
                        target_counts[key] = count
        require(_source_admission(root, old_root, baseline, native_names, head if committed else None)
                == (maps, modes, delta, physical), "source interval changed during metadata")
        require(native_roster(root, head if committed else None) == (native_names, native_binding),
                "native source/publication interval changed")
        require(frozen(root) == (baseline, retained_graphs, frozen_binding)
                and retained.retained_replay_source_snapshot(root) == frozen_physical
                and retained.retained_replay_git_snapshot(root) == frozen_git,
                "complete frozen authority replay interval changed")
        require(retained.docs(old_root) == (old, old_members)
                and retained.docs(root) == (current, current_members)
                and retained.archive_union(old, current, home) == archives,
                "actual manifest/registry interval changed")
        require(_runner_sources(root, include_authority=mode != "generate") == runners
                and core._tool_paths() == receipt["tools_before"], "runner/tool interval changed")
        require(_roots(root, old_root, head, committed) == head, "Git source interval changed")
        if committed:
            require(_hosted_binding(root, head, mode)
                    == (receipt["metadata_host_architecture"], receipt["hosted_interval"]), "hosted interval changed")
        core._readback_commands(output, receipt)
        receipt.update(source_after=receipt["source_before"], runner_sources_after=runners,
                       tools_after=receipt["tools_before"], registry_archives_after=archives,
                       frozen_sources_after=frozen_physical, frozen_git_after=frozen_git,
                       metadata_command_count=8, target_files_bound=target_counts)
        if mode == "generate":
            payload = canonical(graphs)
            buffer = io.BytesIO()
            with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
                stream.write(payload)
            compressed = buffer.getvalue()
            (output / "normalized-graphs.json.gz").write_bytes(compressed)
            doc = {
                "schema": "trnm.current-cargo-graph-authority.v65", "historical_commit": OLD,
                "historical_tree": OLD_TREE, "source_maps": maps, "source_modes": modes,
                "source_counts": dict(SOURCE_COUNTS), "source_transition": delta,
                "frozen_authority_binding": frozen_binding, "native_input_roster": native_binding,
                "manifest_transition": manifests, "registry_archives": archives,
                "baseline_graph_binding": baseline_binding, "graph_transition": transition,
                "graph_summaries": {key: summary(value) for key, value in sorted(graphs.items())},
                "normalized_graph_archive": identity(compressed), "normalized_graph_payload": identity(payload),
                **FALSE_CLAIMS,
            }
            authority_identity = core._write_json(output / "authority.json", doc, exclusive=True)
            require(identity(source64.regular(output, "authority.json")[0]) == authority_identity
                    and source64.regular(output, "normalized-graphs.json.gz")[0] == compressed,
                    "generated authority readback differs")
            receipt.update(status="GENERATED_V65_EIGHT_ACTUAL_METADATA_GRAPHS_NOT_COMMITTED_QUALIFICATION",
                           authority={"path": "authority.json", **authority_identity},
                           normalized_graph_archive={"path": "normalized-graphs.json.gz", **identity(compressed)})
        else:
            require(authority(root) == (reviewed, reviewed_graphs), "reviewed authority interval changed")
            receipt.update(status=("PASS_EXACT_COMMITTED_V65_EIGHT_METADATA_GRAPHS" if committed else
                                   "PASS_V65_EIGHT_ACTUAL_METADATA_REPLAY_NOT_COMMITTED_QUALIFICATION"),
                           exact_committed_current_qualified=committed,
                           graph_summaries=reviewed["graph_summaries"])
        core._write_json(output / "capture.json", receipt)
        return receipt
    except Exception as error:
        receipt.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        core._write_json(output / "capture.json", receipt)
        raise


def generate(root, old_root, home, output):
    return _observe(root, old_root, home, output, "generate")


def replay(root, old_root, home, output):
    return _observe(root, old_root, home, output, "replay")


def verify(root, old_root, home, head, output, mode="local"):
    require(mode in ("local", "hosted"), "committed verification mode required")
    return _observe(root, old_root, home, output, mode, head)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--mode", choices=("generate", "replay", "local", "hosted"), default="local")
    parser.add_argument("--head")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, old_root, home = (value.resolve(strict=True) for value in (args.root, args.historical_root, args.cargo_home))
    report = _observe(root, old_root, home, args.output.absolute(), args.mode, args.head)
    print(report["status"])


if __name__ == "__main__":
    main()
