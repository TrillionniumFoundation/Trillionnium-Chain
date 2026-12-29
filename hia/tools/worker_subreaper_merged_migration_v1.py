"""Exact source-registration successor for the independent subreaper merge.

This reader verifies genuine W, U and M2 objects and the finite caller union.
It preserves the previous merged helper and its complete historical data
checks. Native publication and ordinary execution require separate evidence.
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import types

ROOT = Path(__file__).resolve().parents[2]
MODULE = "hia/tools/worker_subreaper_merged_migration_v1.py"
SIDECAR = "config/hia-migration-worker-subreaper-merged-v1.json"
TEST = "hia/tests/test_worker_subreaper_merged_migration_v1.py"
REGISTRY = "config/hia-migration-additions-v2.json"
CHECKER = "hia/tools/check_migration.py"
RETAINED_HELPER = "hia/tools/worker_children_merged_migration_v1.py"
RETAINED_SIDECAR = "config/hia-migration-worker-children-merged-v1.json"
OWNER = "platform/worker-subreaper-consumer-v1"
REFERENCES = {'base': {'head': '92bb1ffc7bae2567ec53fc2da89fb618e920a473', 'tree': 'e80f77025317dffda2c9063089aa94f8569b5d76'}, 'current_parent': {'head': '05a892135c00d23d1a7a0daf80eeec4c3f29d3c4', 'tree': 'ddc794ab911d10c93f9858789c5a95856631dd90'}, 'incoming': {'head': '5edda0e49222d84b6ed558e7a3d4f9e541784a96', 'tree': '6a89be2bfd18e607e65d290ea89fedd5c1eed848'}}
RELATION_IDENTITY = {'bytes': 38254, 'sha256': '3c8717584fb10b6b376014d01d69bb2a2020f24a495f2340347ea9e10e99eb1b'}
IMPORTED = ('hia/platform/worker_subreaper_consumer_v1/CONTRACT.md', 'hia/platform/worker_subreaper_consumer_v1/authoring.py', 'hia/platform/worker_subreaper_consumer_v1/binding.rs', 'hia/platform/worker_subreaper_consumer_v1/constructor.py', 'hia/platform/worker_subreaper_consumer_v1/controls.py', 'hia/platform/worker_subreaper_consumer_v1/emitter.hepta', 'hia/platform/worker_subreaper_consumer_v1/libc_profile.py', 'hia/platform/worker_subreaper_consumer_v1/oracle.py', 'hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/provenance.py', 'hia/platform/worker_subreaper_consumer_v1/publish.py', 'hia/platform/worker_subreaper_consumer_v1/qualify.py', 'hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs', 'hia/platform/worker_subreaper_consumer_v1/source_contract.py', 'hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/verification.py', 'hia/tests/test_migration_external_worker_subreaper_witness_paths.py', 'hia/tests/test_worker_subreaper_consumer.py', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs')
RULE_NAMES = ('config/hia-migration-worker-children-merged-v1.json', 'config/hia-migration-worker-children-v1.json', 'hia/platform/node_current_snapshot_v1/README.md', 'hia/platform/node_current_snapshot_v1/qualification_controller.py', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_proc_children_source_v1/CONTRACT.md', 'hia/platform/worker_proc_children_source_v1/arm-source-additions.json', 'hia/platform/worker_proc_children_source_v1/source-transition.json', 'hia/platform/worker_proc_children_source_v1/source_history.py', 'hia/platform/worker_subreaper_consumer_v1/CONTRACT.md', 'hia/platform/worker_subreaper_consumer_v1/authoring.py', 'hia/platform/worker_subreaper_consumer_v1/binding.rs', 'hia/platform/worker_subreaper_consumer_v1/constructor.py', 'hia/platform/worker_subreaper_consumer_v1/controls.py', 'hia/platform/worker_subreaper_consumer_v1/emitter.hepta', 'hia/platform/worker_subreaper_consumer_v1/libc_profile.py', 'hia/platform/worker_subreaper_consumer_v1/oracle.py', 'hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/provenance.py', 'hia/platform/worker_subreaper_consumer_v1/publish.py', 'hia/platform/worker_subreaper_consumer_v1/qualify.py', 'hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs', 'hia/platform/worker_subreaper_consumer_v1/source_contract.py', 'hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/verification.py', 'hia/tests/node_init_current_test_fixtures.py', 'hia/tests/test_bench_emitter_capacity.py', 'hia/tests/test_migration_external_worker_children_witness_paths.py', 'hia/tests/test_migration_external_worker_subreaper_witness_paths.py', 'hia/tests/test_node_current_snapshot_qualification.py', 'hia/tests/test_node_init_current_test_fixtures.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_proc_children_source_history.py', 'hia/tests/test_worker_subreaper_consumer.py', 'hia/tools/worker_children_merged_migration_v1.py', 'hia/tools/worker_children_migration_v1.py', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
PRESERVED = ('config/hia-migration-worker-children-merged-v1.json', 'config/hia-migration-worker-children-v1.json', 'hia/tools/worker_children_merged_migration_v1.py', 'hia/tools/worker_children_migration_v1.py')
SCOPE = {
    "finite_source_registration_only": True,
    "previous_helper_modified": False,
    "historical_physical_reader_execution_claimed": False,
    "native_execution_qualified": False,
    "ordinary_worker_execution_qualified": False,
    "generated_outputs_accepted": False,
    "whole_chain_native": False,
    "production_activation": False,
    "retirement_accepted": False,
}
STATE_FIELDS = (
    "st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
    "st_size", "st_mtime_ns", "st_ctime_ns",
)
LOADED = Path(__file__).read_bytes()


def need(ok, message):
    if not ok:
        raise ValueError("merged subreaper registration: " + message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def registry_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def object_id(kind, raw):
    return hashlib.sha1(kind.encode() + b" " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def unique(pairs):
    value = dict(pairs)
    need(len(value) == len(pairs), "duplicate JSON field")
    return value


def parse(raw):
    def constant(value):
        raise ValueError("merged subreaper registration: nonfinite JSON")
    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("merged subreaper registration: invalid JSON") from error


def relative(name):
    need(type(name) is str and re.fullmatch(r"[A-Za-z0-9_./-]+", name),
         "canonical relative source name required")
    path = PurePosixPath(name)
    need(bool(path.parts) and not path.is_absolute() and ".." not in path.parts
         and path.as_posix() == name and path.parts[0] != ".git",
         "escaping source name")
    return name


def state(value):
    return tuple(getattr(value, field) for field in STATE_FIELDS)


def canonical(root):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(),
         "actual canonical root required")
    return root


def read(root, name):
    root = canonical(root)
    path = root / relative(name)
    need(path.resolve(strict=True) == path, "aliased source path: " + name)
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= 4 << 20,
             "source type, link count or extent: " + name)
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read((4 << 20) + 1)
        need(len(raw) == before.st_size
             and state(os.fstat(fd)) == state(before)
             and state(path.lstat()) == state(before)
             and path.resolve(strict=True) == path, "source changed while reading: " + name)
        return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode),
                     "state": state(before)}
    finally:
        os.close(fd)


def verify_snapshot(root, observed):
    for name, before in observed.items():
        need(read(root, name)[1] == before, "complete physical source interval changed: " + name)


def git(root, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "--no-replace-objects", "--no-lazy-fetch", *args],
        cwd=root, env=env, capture_output=True, timeout=120)
    need(result.returncode == 0, "genuine Git input unavailable: " + repr(args))
    return result.stdout


def git_pin(value):
    need(type(value) is dict
         and set(value) == {"bytes", "sha256", "git_blob", "git_mode"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= 4 << 20
         and type(value["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", value["sha256"])
         and type(value["git_blob"]) is str
         and re.fullmatch(r"[0-9a-f]{40}", value["git_blob"])
         and value["git_mode"] == "100644", "complete nonexecutable Git pin required")


def physical_pin(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256", "mode"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= 4 << 20
         and type(value["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", value["sha256"])
         and type(value["mode"]) is int and value["mode"] == 0o644,
         "exact nonexecutable physical pin required")


def manifest_value(value):
    need(type(value) is dict and set(value) == {
        "schema", "references", "parent_registries", "source_rules",
        "parent_checkers", "scope"}, "complete relation fields required")
    need(value["schema"] == "trnm.hia.migration.worker-subreaper-merged.v1",
         "relation schema differs")
    need(encoded(value["references"]) == encoded(REFERENCES), "genuine reference set differs")
    for key in ("parent_registries", "parent_checkers"):
        rows = value[key]
        need(type(rows) is dict and set(rows) == set(REFERENCES), "complete " + key + " required")
        for row in rows.values():
            git_pin(row)
    rows = value["source_rules"]
    need(type(rows) is dict and set(rows) == set(RULE_NAMES), "exact source-rule roster required")
    for name, row in rows.items():
        relative(name)
        need(type(row) is dict and set(row) == {"origin", "parents", "current"},
             "complete source rule required")
        origin = "incoming" if name in IMPORTED else "current_parent"
        need(row["origin"] == origin, "source origin differs: " + name)
        parents = row["parents"]
        need(type(parents) is dict and set(parents) == set(REFERENCES),
             "complete parent source map required")
        for pin in parents.values():
            if pin is not None:
                git_pin(pin)
        physical_pin(row["current"])
        chosen = parents[origin]
        need(chosen is not None
             and row["current"] == {field: chosen[field] for field in ("bytes", "sha256")}
             | {"mode": 0o644}, "selected source pin differs: " + name)
        if origin == "incoming":
            need(encoded(parents["base"]) == encoded(parents["current_parent"]),
                 "incoming source has a competing current-parent change: " + name)
        else:
            need(encoded(parents["base"]) == encoded(parents["incoming"]),
                 "unmerged incoming source change: " + name)
    need(encoded(value["scope"]) == encoded(SCOPE), "source-only scope differs")
    return value


def validate_manifest(raw):
    need(type(raw) is bytes and identity(raw) == RELATION_IDENTITY,
         "frozen source relation differs")
    value = parse(raw)
    need(encoded(value) == raw, "canonical source relation required")
    return manifest_value(value)


def blob(root, head, name, expected):
    relative(name)
    entry = git(root, "ls-tree", "-z", head, "--", name)
    if expected is None:
        need(entry == b"", "historical path should be absent: " + name)
        return None
    git_pin(expected)
    want = (expected["git_mode"] + " blob " + expected["git_blob"] + "\t" + name).encode() + b"\0"
    need(entry == want, "genuine tree entry differs: " + name)
    raw = git(root, "cat-file", "blob", expected["git_blob"])
    need(object_id("blob", raw) == expected["git_blob"]
         and identity(raw) == {key: expected[key] for key in ("bytes", "sha256")},
         "genuine blob bytes differ: " + name)
    return raw


def history(root, value):
    need(Path(git(root, "rev-parse", "--show-toplevel").decode().strip()) == root,
         "actual Git root differs")
    for label, ref in REFERENCES.items():
        raw = git(root, "cat-file", "commit", ref["head"])
        need(object_id("commit", raw) == ref["head"]
             and raw.split(b"\n", 1)[0] == ("tree " + ref["tree"]).encode(),
             "true parent commit/tree differs: " + label)
    need(git(root, "merge-base", "--all", REFERENCES["incoming"]["head"],
             REFERENCES["current_parent"]["head"]).decode().strip()
         == REFERENCES["base"]["head"], "true W common ancestor differs")
    git(root, "merge-base", "--is-ancestor", REFERENCES["current_parent"]["head"], "HEAD")
    registries = {}
    checkers = {}
    for label, ref in REFERENCES.items():
        registries[label] = blob(root, ref["head"], REGISTRY, value["parent_registries"][label])
        checkers[label] = blob(root, ref["head"], CHECKER, value["parent_checkers"][label])
    for name, rule in value["source_rules"].items():
        for label, ref in REFERENCES.items():
            blob(root, ref["head"], name, rule["parents"][label])
    return registries, checkers


def registry_union(base_raw, incoming_raw, current_parent_raw):
    raws = {"base": base_raw, "incoming": incoming_raw, "current_parent": current_parent_raw}
    values = {key: parse(raw) for key, raw in raws.items()}
    fields = {"schema", "base", "caller_extensions", "native_foundations",
              "whole_chain_native", "production_activation"}
    for key, value in values.items():
        need(type(value) is dict and set(value) == fields
             and registry_bytes(value) == raws[key]
             and value["whole_chain_native"] is False
             and value["production_activation"] is False, "exact parent registry required")
    base, incoming, current = (values[name] for name in ("base", "incoming", "current_parent"))
    for key in fields - {"native_foundations"}:
        need(encoded(base[key]) == encoded(incoming[key]), "unexpected incoming registry change")
    def by_id(rows):
        need(type(rows) is list and all(type(row) is dict and type(row.get("id")) is str
                                       for row in rows), "foundation list required")
        result = {row["id"]: row for row in rows}
        need(len(result) == len(rows), "duplicate foundation")
        need(all(row.get("retirement_accepted") is False
                 and row.get("node_integration_complete") is False for row in rows),
             "premature foundation acceptance")
        return result
    old, new, ours = (by_id(v["native_foundations"]) for v in (base, incoming, current))
    need(set(new) == set(old) | {OWNER} and OWNER not in old and OWNER not in ours,
         "exactly the one incoming foundation is required")
    need(all(encoded(new[name]) == encoded(row) for name, row in old.items()),
         "incoming changed an old foundation")
    result = copy.deepcopy(current)
    result["native_foundations"].append(copy.deepcopy(new[OWNER]))
    return registry_bytes(result)


def checker_bytes(parent_raw, incoming_raw, helper_identity):
    """Reconstruct only the reviewed two finite checker changes and loader."""
    parent = parent_raw.decode()
    incoming = incoming_raw.decode()
    tree = ast.parse(incoming)
    node = next(n for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "_WORKER_SUBREAPER_TEST_WITNESSES"
                        for t in n.targets))
    authority = ast.get_source_segment(incoming, node)
    marker = "def external_test_witnesses(records):"
    need(parent.count(marker) == 1 and "_WORKER_SUBREAPER_TEST_WITNESSES" not in parent,
         "checker authority preimage differs")
    parent = parent.replace(marker, "# Exact incoming subreaper caller authority.\n"
                            + authority + "\n\n\n" + marker)
    before = "                   **_worker_children_relation(ROOT).external_witnesses()}"
    after = "                   **_worker_children_relation(ROOT).external_witnesses(),\n" \
            "                   **_WORKER_SUBREAPER_TEST_WITNESSES}"
    need(parent.count(before) == 1, "retained caller authority preimage differs")
    parent = parent.replace(before, after)
    call = "    _worker_children_relation(root).validate_relation(root, extra)"
    need(parent.count(call) == 1, "retained registration invocation differs")
    parent = parent.replace(call, "    _worker_subreaper_relation(root).validate_relation(root, extra)")
    marker = "def migration_inventory(root=ROOT):"
    loader = (
        "_WORKER_SUBREAPER_HELPER_ID = " + repr(helper_identity) + "\n\n\n"
        "def _worker_subreaper_relation(root):\n"
        "    path = Path(root) / '" + MODULE + "'\n"
        "    before = path.lstat()\n"
        "    state = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,\n"
        "                           value.st_size, value.st_uid, value.st_gid,\n"
        "                           value.st_mtime_ns, value.st_ctime_ns)\n"
        "    raw = path.read_bytes()\n"
        "    if (path.resolve(strict=True) != path or not path.is_file()\n"
        "            or before.st_nlink != 1 or state(path.lstat()) != state(before)\n"
        "            or {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}\n"
        "            != _WORKER_SUBREAPER_HELPER_ID):\n"
        "        raise ValueError('Worker subreaper migration helper identity differs')\n"
        "    module = types.ModuleType('_trnm_worker_subreaper_merged_migration_v1')\n"
        "    module.__file__ = str(path)\n"
        "    exec(compile(raw, str(path), 'exec'), module.__dict__)\n"
        "    return module\n\n\n")
    need(parent.count(marker) == 1, "migration function preimage differs")
    return parent.replace(marker, loader + marker).encode()


def retained_relation(root, value, snapshots, parent_registry):
    raw, snapshots[RETAINED_HELPER] = read(root, RETAINED_HELPER)
    side, snapshots[RETAINED_SIDECAR] = read(root, RETAINED_SIDECAR)
    path = root / RETAINED_HELPER
    module = types.ModuleType("_trnm_preserved_worker_children_merged_relation")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    need(Path(module.__file__) == path and module.LOADED == raw,
         "preserved helper actual loaded source differs")
    prior = module.validate_manifest(side)
    head = REFERENCES["current_parent"]["head"]
    # Original pure data checks run on genuine historical objects. Its physical
    # validate_relation is deliberately not called on the new source domain.
    registries = {}
    for label, ref in prior["references"].items():
        commit_raw = git(root, "cat-file", "commit", ref["commit"])
        need(object_id("commit", commit_raw) == ref["commit"]
             and commit_raw.split(b"\n", 1)[0] == ("tree " + ref["tree"]).encode(),
             "retained actual history differs")
        registries[label] = module.source_entry(root, ref["commit"], REGISTRY,
                                               prior["parent_registries"][label])
    for label in ("profile", "incoming"):
        git(root, "merge-base", "--is-ancestor",
            prior["references"]["base"]["commit"], prior["references"][label]["commit"])
        for name, pin in prior["parent_sources"][label].items():
            module.source_entry(root, prior["references"][label]["commit"], name, pin)
    need(module.registry_union(registries["base"], registries["profile"], registries["incoming"])
         == parent_registry, "complete retained registry union differs")
    for key in ("current_sources", "preserved_readers"):
        for name, pin in prior[key].items():
            rule = value["source_rules"][name]
            old = blob(root, head, name, rule["parents"]["current_parent"])
            need(identity(old) | {"mode": 0o644} == pin, "retained M2 caller relation differs: " + name)
    need(prior["current_registry"] == identity(parent_registry) | {"mode": 0o644},
         "retained complete M2 registry differs")
    return {"original_data_functions_used": ["validate_manifest", "source_entry", "registry_union"],
            "historical_physical_reader_executed": False, "original_helper_unchanged": True,
            "retained_callers": len(prior["current_sources"]),
            "retained_parent_source_domains": sorted(prior["parent_sources"])}


def source_names():
    return tuple(sorted(set(RULE_NAMES) | {MODULE, SIDECAR, TEST, REGISTRY, CHECKER}))


def validate_relation(root=ROOT, extra=None):
    root = canonical(root)
    need(Path(__file__).resolve(strict=True) == root / MODULE,
         "reader must execute at its actual declared path")
    snapshots = {}
    raw, snapshots[SIDECAR] = read(root, SIDECAR)
    value = validate_manifest(raw)
    loaded, snapshots[MODULE] = read(root, MODULE)
    need(loaded == LOADED, "loaded successor source changed")
    registries, checkers = history(root, value)
    for name, rule in value["source_rules"].items():
        _, snapshots[name] = read(root, name)
        need({key: snapshots[name][key] for key in ("bytes", "sha256", "mode")} == rule["current"],
             "undeclared current source delta: " + name)
    prior = retained_relation(root, value, snapshots, registries["current_parent"])
    current, snapshots[REGISTRY] = read(root, REGISTRY)
    expected = registry_union(registries["base"], registries["incoming"], registries["current_parent"])
    need(current == expected, "complete current registry differs beyond the exact union")
    if extra is not None:
        need(encoded(extra) == encoded(parse(current)), "caller supplied registry differs")
    checker, snapshots[CHECKER] = read(root, CHECKER)
    need(checker == checker_bytes(checkers["current_parent"], checkers["incoming"], identity(loaded)),
         "complete checker differs beyond the declared successor")
    _, snapshots[TEST] = read(root, TEST)
    verify_snapshot(root, snapshots)
    return {"schema": "trnm.hia.migration.worker-subreaper-merged-check.v1",
            "relation": RELATION_IDENTITY, "references": REFERENCES,
            "sources": snapshots, "retained_relation": prior,
            "committed_source_verified": False, "scope": SCOPE}


def committed_entry(root, head, name, observed):
    entry = git(root, "ls-tree", "-z", head, "--", name)
    need(entry.endswith(b"\0") and entry.count(b"\0") == 1,
         "current input is not committed: " + name)
    mode, kind, rest = entry[:-1].split(b" ", 2)
    oid, path = rest.split(b"\t", 1)
    need(mode == b"100644" and kind == b"blob" and path.decode() == name,
         "current committed source class differs: " + name)
    raw = git(root, "cat-file", "blob", oid.decode())
    need(object_id("blob", raw) == oid.decode()
         and identity(raw) == {key: observed[key] for key in ("bytes", "sha256")}
         and type(observed["mode"]) is int and observed["mode"] == 0o644,
         "current input differs from the literal committed source: " + name)


def verify_existing(root, head):
    root = canonical(root)
    need(type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head),
         "literal current commit required")
    need(git(root, "rev-parse", "HEAD").decode().strip() == head, "actual current HEAD differs")
    result = validate_relation(root)
    need(set(result["sources"]) == set(source_names()), "complete source relation capture required")
    for name, row in result["sources"].items():
        committed_entry(root, head, name, row)
    verify_snapshot(root, result["sources"])
    need(git(root, "rev-parse", "HEAD").decode().strip() == head, "current HEAD interval changed")
    return {**result, "committed_source_verified": True, "head": head}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    print(json.dumps(verify_existing(args.root, args.head), sort_keys=True))


if __name__ == "__main__":
    main()
