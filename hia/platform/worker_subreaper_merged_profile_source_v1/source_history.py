"""Finite subreaper source merge over genuine independent M6 and V worktrees.

The old four-root reader executes only at its actual M6 commit. Current sources
are checked against an explicit three-way relation, with no projected files.
"""
from __future__ import annotations
import copy
import os
from pathlib import Path
import re
import subprocess
import sys
from hia.platform.executor_profile_source_v1 import publish as native
from hia.platform.worker_proc_children_merged_profile_source_v1 import source_history as retained
from hia.platform.worker_subreaper_consumer_v1 import source_contract as incoming
from hia.platform.worker_subreaper_consumer_v1 import publish as incoming_publication
from hia.tools import worker_subreaper_merged_migration_v1 as registry

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/worker_subreaper_merged_profile_source_v1/"
MODULE, CONTRACT = PREFIX + "source_history.py", PREFIX + "source-transition.json"
TEST = "hia/tests/test_worker_subreaper_merged_profile_source.py"
CONTRACT_IDENTITY = {'bytes': 72298, 'sha256': 'dc50f265f21fe3f5b15f176ec4a04f6caf14aa534edf72b7be11fd155ca36d3e'}
BASELINE_COMMIT, BASELINE_TREE = retained.BASELINE_COMMIT, retained.BASELINE_TREE
SOURCE_PARENT, SOURCE_TREE = retained.SOURCE_PARENT, retained.SOURCE_TREE
INCOMING_PARENT, INCOMING_TREE = retained.INCOMING_PARENT, retained.INCOMING_TREE
PUBLICATION_PARENT = "c25420bb252970e1b00b7637c73fe3459746e36a"
PUBLICATION_TREE = "612397b7d267e180d8980b560047fbdf7ee34fe2"
SUBREAPER_PARENT = "44e57314582ce9f48838fcda498a0435b8bb89e2"
SUBREAPER_TREE = "35055da034968d267bc13e8ae982acd47c8640e5"
COMMON_ANCESTOR = "05a892135c00d23d1a7a0daf80eeec4c3f29d3c4"
COMMON_TREE = "ddc794ab911d10c93f9858789c5a95856631dd90"
PLAN = "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
CORPUS = "config/pon/pq-cross-branch-corpus-v1.json"
SOURCE_NAMES = ('config/hia-migration-additions-v2.json', 'config/hia-migration-worker-subreaper-merged-v1.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/platform/worker_subreaper_consumer_v1/CONTRACT.md', 'hia/platform/worker_subreaper_consumer_v1/authoring.py', 'hia/platform/worker_subreaper_consumer_v1/binding.rs', 'hia/platform/worker_subreaper_consumer_v1/constructor.py', 'hia/platform/worker_subreaper_consumer_v1/controls.py', 'hia/platform/worker_subreaper_consumer_v1/emitter.hepta', 'hia/platform/worker_subreaper_consumer_v1/libc_profile.py', 'hia/platform/worker_subreaper_consumer_v1/oracle.py', 'hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/provenance.py', 'hia/platform/worker_subreaper_consumer_v1/publish.py', 'hia/platform/worker_subreaper_consumer_v1/qualify.py', 'hia/platform/worker_subreaper_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs', 'hia/platform/worker_subreaper_consumer_v1/source_contract.py', 'hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S', 'hia/platform/worker_subreaper_consumer_v1/verification.py', 'hia/tests/test_migration_external_worker_subreaper_witness_paths.py', 'hia/tests/test_worker_subreaper_consumer.py', 'hia/tests/test_worker_subreaper_merged_migration_v1.py', 'hia/tools/check_migration.py', 'hia/tools/worker_subreaper_merged_migration_v1.py', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs')
DEFERRED_PIDFD = tuple("trillionnium/crates/trnm-worker-agent/native/worker_pidfd_" + n
                       for n in ("archive.hex", "binding.rs", "manifest.json"))
OWN = tuple(PREFIX + name for name in
            ("__init__.py", "source_history.py", "source-transition.json", "publish.py",
             "arm.py", "node.py", "subreaper.py", "qualify_subreaper.py",
             "coexist.py", "qualify_ordinary.py", "README.md")) + (TEST,)
CHECK_SCHEMA = "trnm.worker-subreaper-merged-profile-source-check.v1"
VIEW_SCHEMA = "trnm.worker-subreaper-merged-profile-historical-view.v1"
SCOPE = {
    "explicit_three_way_source_merge": True,
    "six_independent_real_source_roots": True,
    "historical_readers_changed": False,
    "file_projection_performed": False,
    "incoming_native_outputs_selected_as_current": False,
    "upstream_subreaper_outputs_consumed": False,
    "native_execution_qualified": False,
    "ordinary_worker_execution_qualified": False,
    "whole_chain_native": False,
    "production_activation": False,
}
identity, encoded, exact_json = native.identity, native.encoded, native.exact_json
canonical_root, read = retained.canonical_root, native.read
LOADED = Path(__file__).read_bytes()


def need(ok, message):
    if not ok:
        raise ValueError("subreaper merged Profile source: " + message)


def git_environment():
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_", "PYTHON"))}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
    return env


def git(root, *args):
    result = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch", *args],
                            cwd=root, env=git_environment(), capture_output=True, timeout=120)
    need(result.returncode == 0 and len(result.stdout) <= 32 << 20,
         "bounded genuine Git query failed: " + repr(args))
    return result.stdout


def commit(root, expected, tree=None, *, clean=False):
    root = canonical_root(root)
    need(type(expected) is str and re.fullmatch(r"[0-9a-f]{40}", expected),
         "literal actual commit required")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
         and git(root, "rev-parse", "HEAD").decode().strip() == expected,
         "actual declared Git worktree and HEAD required")
    raw = git(root, "cat-file", "commit", expected)
    actual = raw.split(b"\n", 1)[0]
    need(registry.object_id("commit", raw) == expected
         and re.fullmatch(rb"tree [0-9a-f]{40}", actual),
         "genuine commit body differs")
    actual_tree = actual[5:].decode()
    need(tree is None or actual_tree == tree, "genuine committed tree differs")
    if clean:
        need(not git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
             "historical worktree is not completely clean")
    return actual_tree


def entry(root, head, name, expected=None):
    native.relative(name)
    raw_entry = git(root, "ls-tree", "-z", head, "--", name)
    if expected is None:
        need(not raw_entry, "historical path must be genuinely absent: " + name)
        return None
    need(raw_entry.count(b"\0") == 1 and raw_entry.endswith(b"\0"),
         "one actual source entry required: " + name)
    fields, path = raw_entry[:-1].split(b"\t", 1)
    mode, kind, oid = fields.decode().split()
    need(mode in ("100644", "100755") and kind == "blob" and path.decode() == name,
         "actual source executable class differs: " + name)
    body = git(root, "cat-file", "blob", oid)
    need(registry.object_id("blob", body) == oid
         and expected["git_mode"] == mode and expected["git_blob"] == oid
         and identity(body) == {key: expected[key] for key in ("bytes", "sha256")},
         "complete genuine source identity differs: " + name)
    return body


def pin_shape(row, *, physical=False):
    fields = {"bytes", "sha256", "mode"} if physical else {
        "bytes", "sha256", "git_blob", "git_mode", "mode"}
    need(type(row) is dict and set(row) == fields and type(row["bytes"]) is int
         and 0 <= row["bytes"] <= 32 << 20 and type(row["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
         and type(row["mode"]) is int and row["mode"] in (0o600, 0o644, 0o755),
         "bounded type-exact source identity required")
    if not physical:
        need(type(row["git_blob"]) is str and re.fullmatch(r"[0-9a-f]{40}", row["git_blob"])
             and row["git_mode"] in ("100644", "100755")
             and bool(row["mode"] & 0o111) == (row["git_mode"] == "100755"),
             "genuine source class or blob identity differs")


def validate_structure(value):
    need(type(value) is dict and set(value) == {
        "schema", "roots", "common_ancestor", "source_delta", "parent_sources",
        "incoming_sources", "plan_suffix", "scope"},
        "complete six-root relation fields required")
    roots = {
        "baseline": {"commit": BASELINE_COMMIT, "tree": BASELINE_TREE},
        "source_parent": {"commit": SOURCE_PARENT, "tree": SOURCE_TREE},
        "incoming": {"commit": INCOMING_PARENT, "tree": INCOMING_TREE},
        "publication_parent": {"commit": PUBLICATION_PARENT, "tree": PUBLICATION_TREE},
        "subreaper": {"commit": SUBREAPER_PARENT, "tree": SUBREAPER_TREE},
    }
    need(value["schema"] == "trnm.worker-subreaper-merged-profile-source-epoch.v1"
         and encoded(value["roots"]) == encoded(roots)
         and value["common_ancestor"] == {"commit": COMMON_ANCESTOR, "tree": COMMON_TREE},
         "genuine historical domain identities differ")
    need(type(value["source_delta"]) is dict
         and set(value["source_delta"]) == set(SOURCE_NAMES) and len(SOURCE_NAMES) == 31,
         "complete finite 31-source relation required")
    for name, row in value["source_delta"].items():
        native.relative(name)
        need(type(row) is dict and set(row) == {"base", "parent", "incoming", "current", "kind"},
             "complete source merge rule required")
        for role in ("base", "parent", "incoming"):
            if row[role] is not None:
                pin_shape(row[role])
        need(row["incoming"] is not None, "every imported source must exist in genuine V")
        pin_shape(row["current"], physical=True)
        need(row["current"]["mode"] == 0o644, "new nonexecutable source mode differs")
        expected = ("PLAN_APPEND_BOTH" if name == PLAN else
                    "CORPUS_TWO_SOURCE_PINS" if name == CORPUS else "EXACT_INCOMING")
        need(row["kind"] == expected, "undeclared merge mechanism: " + name)
    for role in ("parent_sources", "incoming_sources"):
        need(type(value[role]) is dict and value[role], "complete " + role + " required")
        for name, row in value[role].items():
            native.relative(name); pin_shape(row)
    need(set(value["incoming_sources"]) ==
         set(incoming.SOURCES) | set(incoming_publication.OUTPUTS),
         "complete original 80-source/two-product incoming domain required")
    need(set(DEFERRED_PIDFD) <= set(incoming.SOURCES)
         and not set(DEFERRED_PIDFD).intersection(OWN)
         and type(value["plan_suffix"]) is str and value["plan_suffix"].startswith("\n## "),
         "explicit downstream pidfd sources and finite plan suffix required")
    need(encoded(value["scope"]) == encoded(SCOPE), "type-exact source-only scope differs")
    return value


def validate_manifest(raw):
    need(type(raw) is bytes and identity(raw) == CONTRACT_IDENTITY,
         "frozen finite source relation differs")
    value = exact_json(raw)
    validate_structure(value)
    need(encoded(value) == raw, "canonical source relation encoding required")
    return value


def independent_roots(root, baseline_root, source_parent_root, incoming_root,
                      publication_parent_root, subreaper_root):
    roots = tuple(canonical_root(value) for value in
                  (root, baseline_root, source_parent_root, incoming_root,
                   publication_parent_root, subreaper_root))
    need(len(set(roots)) == 6 and all(not a.is_relative_to(b) and not b.is_relative_to(a)
         for i, a in enumerate(roots) for b in roots[i + 1:]),
         "six independent genuine source worktrees required")
    return roots


def historical_roots(baseline, parent, original_incoming, publication_parent, subreaper):
    for path, head, tree in (
        (baseline, BASELINE_COMMIT, BASELINE_TREE),
        (parent, SOURCE_PARENT, SOURCE_TREE),
        (original_incoming, INCOMING_PARENT, INCOMING_TREE),
        (publication_parent, PUBLICATION_PARENT, PUBLICATION_TREE),
        (subreaper, SUBREAPER_PARENT, SUBREAPER_TREE),
    ):
        commit(path, head, tree, clean=True)
    need(git(publication_parent, "merge-base", "--all", PUBLICATION_PARENT,
             SUBREAPER_PARENT).decode().strip() == COMMON_ANCESTOR,
         "genuine M2 common ancestor differs")


def source_names(root):
    root = canonical_root(root)
    value = validate_manifest(read(root, CONTRACT)[0])
    need(set(value["parent_sources"]) == set(retained.source_names(root)),
         "complete preceding source contract roster differs")
    names = set(value["parent_sources"]) | set(SOURCE_NAMES) | set(registry.source_names()) | set(OWN)
    names |= set(incoming.SOURCES) - set(DEFERRED_PIDFD)
    need(not names.intersection((*DEFERRED_PIDFD, *incoming_publication.OUTPUTS)),
         "downstream pidfd/subreaper products cannot be upstream source inputs")
    return tuple(sorted(names))


def parent_contract(publication_parent, baseline, parent, original_incoming):
    program = (
        "import json,pathlib,sys;sys.path.insert(0,sys.argv[1]);"
        "from hia.platform.worker_proc_children_merged_profile_source_v1 import source_history as h;"
        "assert pathlib.Path(h.__file__).resolve()==pathlib.Path(sys.argv[1])/h.MODULE;"
        "value=h.contract(pathlib.Path(sys.argv[1]),sys.argv[2],"
        "pathlib.Path(sys.argv[3]),pathlib.Path(sys.argv[4]),pathlib.Path(sys.argv[5]));"
        "print(json.dumps(value,sort_keys=True,allow_nan=False))")
    argv = [sys.executable, "-I", "-B", "-S", "-c", program, str(publication_parent),
            PUBLICATION_PARENT, str(baseline), str(parent), str(original_incoming)]
    result = subprocess.run(argv, cwd=publication_parent, env=git_environment(),
                            capture_output=True, timeout=300)
    need(result.returncode == 0 and not result.stderr and len(result.stdout) <= 8 << 20,
         "unchanged genuine M6 source reader refused: " +
         result.stderr.decode(errors="replace")[:2048])
    value = exact_json(result.stdout)
    need(value["schema"] == retained.CHECK_SCHEMA
         and value["root"] == str(publication_parent)
         and value["expected_head"] == PUBLICATION_PARENT
         and value["source_tree"] == PUBLICATION_TREE
         and value["committed_source_verified"] is True
         and value["file_projection_performed"] is False,
         "genuine M6 reader returned another source domain")
    return value, {"argv": argv, "cwd": str(publication_parent), "returncode": 0,
                   "stdout": identity(result.stdout), "stderr": identity(result.stderr),
                   "native_execution_qualified": False}


def incoming_contract(subreaper):
    program = (
        "import json,pathlib,sys;sys.path.insert(0,sys.argv[1]);"
        "from hia.platform.worker_subreaper_consumer_v1 import publish as p;"
        "assert pathlib.Path(p.__file__).resolve()==pathlib.Path(sys.argv[1])/"
        "'hia/platform/worker_subreaper_consumer_v1/publish.py';"
        "print(json.dumps(p.verify_existing(pathlib.Path(sys.argv[1]),sys.argv[2]),"
        "sort_keys=True,allow_nan=False))")
    argv = [sys.executable, "-I", "-B", "-S", "-c", program, str(subreaper), SUBREAPER_PARENT]
    result = subprocess.run(argv, cwd=subreaper, env=git_environment(),
                            capture_output=True, timeout=180)
    need(result.returncode == 0 and not result.stderr and len(result.stdout) <= 8 << 20,
         "unchanged genuine V reader refused: " + result.stderr.decode(errors="replace")[:2048])
    value = exact_json(result.stdout)
    need(value["head"] == SUBREAPER_PARENT and value["committed_source_verified"] is True
         and set(value["sources"]) == set(incoming.SOURCES)
         and set(value["outputs"]) == set(incoming_publication.OUTPUTS)
         and value["ordinary_dispatch_qualified"] is False,
         "genuine V reader returned another domain")
    return value, {"argv": argv, "cwd": str(subreaper), "returncode": 0,
                   "stdout": identity(result.stdout), "stderr": identity(result.stderr),
                   "native_execution_repeated": False}


def merged_body(name, row, base, parent, incoming_body, current, all_current, suffix):
    if row["kind"] == "EXACT_INCOMING":
        need(base == parent and current == incoming_body,
             "undeclared competing or incoming source change: " + name)
    elif name == PLAN:
        need(type(base) is bytes and parent.startswith(base) and incoming_body.startswith(base)
             and current == parent + incoming_body[len(base):] + suffix.encode(),
             "complete parent/incoming plan suffixes were not retained")
    else:
        need(name == CORPUS and type(parent) is bytes, "unknown semantic merge")
        value = exact_json(parent); expected = parent
        need(type(value.get("pinned_blobs")) is dict, "complete source pin corpus required")
        for source in ("config/hia-migration-additions-v2.json", PLAN):
            prior = value["pinned_blobs"][source]
            need(type(prior) is str and re.fullmatch(r"[0-9a-f]{40}", prior)
                 and expected.count(prior.encode()) == 1,
                 "unique actual parent source pin required")
            new = registry.object_id("blob", all_current[source])
            value["pinned_blobs"][source] = new
            expected = expected.replace(prior.encode(), new.encode())
        need(current == expected and encoded(exact_json(current)) == encoded(value),
             "corpus change exceeds its two actual source pins")
    return current


def relations(root, baseline_root, source_parent_root, incoming_root,
              publication_parent_root, subreaper_root):
    root, baseline, parent, original_incoming, publication_parent, subreaper = independent_roots(
        root, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root)
    need(root == ROOT and Path(__file__).resolve() == root / MODULE
         and Path(registry.__file__).resolve() == root / registry.MODULE,
         "new readers must execute their actual declared source files")
    observed_head = git(root, "rev-parse", "HEAD").decode().strip()
    historical_roots(baseline, parent, original_incoming, publication_parent, subreaper)
    raw = read(root, CONTRACT)[0]; value = validate_manifest(raw)
    current = native.capture(root, source_names(root))
    need(current[MODULE][0] == LOADED, "loaded source relation changed")
    prior, prior_execution = parent_contract(publication_parent, baseline, parent, original_incoming)
    incoming_check, incoming_execution = incoming_contract(subreaper)
    held_parent = native.capture(publication_parent, set(value["parent_sources"]) | {
        name for name, row in value["source_delta"].items() if row["parent"] is not None})
    held_incoming = native.capture(subreaper, set(value["incoming_sources"]) | set(SOURCE_NAMES))
    current_raw = {name: body for name, (body, _) in current.items()}
    for name, row in value["parent_sources"].items():
        body = entry(publication_parent, PUBLICATION_PARENT, name, row)
        need(held_parent[name][0] == body and held_parent[name][1]["mode"] == row["mode"],
             "genuine M6 physical source differs: " + name)
        if name not in SOURCE_NAMES:
            need(current[name][0] == body and current[name][1]["mode"] == row["mode"],
                 "undeclared old source/guard change: " + name)
    need(set(prior["current_sources"]) == set(value["parent_sources"]),
         "old M6 contract source domain differs")
    for name, row in value["source_delta"].items():
        base = entry(root, COMMON_ANCESTOR, name, row["base"])
        previous = entry(publication_parent, PUBLICATION_PARENT, name, row["parent"])
        incoming_body = entry(subreaper, SUBREAPER_PARENT, name, row["incoming"])
        if previous is None:
            need(not os.path.lexists(publication_parent / name),
                 "absent genuine M6 source exists physically")
        else:
            need(previous == held_parent[name][0], "M6 source interval differs")
        need(incoming_body == held_incoming[name][0], "V source interval differs")
        actual, state = current[name]
        need(native.portable({name: current[name]})[name] == row["current"],
             "finite merged source identity or mode differs: " + name)
        merged_body(name, row, base, previous, incoming_body, actual,
                    current_raw, value["plan_suffix"])
    for name, row in value["incoming_sources"].items():
        body = entry(subreaper, SUBREAPER_PARENT, name, row)
        need(held_incoming[name][0] == body and held_incoming[name][1]["mode"] == row["mode"],
             "complete genuine V physical input/output differs")
        if name in incoming.SOURCES and name not in DEFERRED_PIDFD:
            need(current[name][0] == body and current[name][1]["mode"] == row["mode"],
                 "incoming subreaper implementation changed: " + name)
    registry_relation = registry.validate_relation(root)
    ordinary_relation = incoming.verify(root)
    native.unchanged(root, current); native.unchanged(publication_parent, held_parent)
    native.unchanged(subreaper, held_incoming)
    for role, path in (("baseline", baseline), ("source_parent", parent), ("incoming", original_incoming)):
        need(retained.profile._capture(path, prior["interval"][role])[1] == prior["interval"][role],
             "genuine preceding historical interval changed: " + role)
    historical_roots(baseline, parent, original_incoming, publication_parent, subreaper)
    need(git(root, "rev-parse", "HEAD").decode().strip() == observed_head,
         "current source HEAD changed")
    return {
        "schema": CHECK_SCHEMA, "root": str(root), "baseline_root": str(baseline),
        "source_parent_root": str(parent), "incoming_root": str(original_incoming),
        "publication_parent_root": str(publication_parent), "subreaper_root": str(subreaper),
        "observed_head": observed_head, "transition": value,
        "transition_identity": CONTRACT_IDENTITY, "current_sources": native.portable(current),
        "baseline_sources": prior["baseline_sources"],
        "source_parent_sources": prior["source_parent_sources"],
        "incoming_sources": prior["incoming_sources"],
        "publication_parent_sources": native.portable(held_parent),
        "subreaper_sources": native.portable(held_incoming),
        "interval": {"current": {n: s for n, (_, s) in current.items()},
                     "publication_parent": {n: s for n, (_, s) in held_parent.items()},
                     "subreaper": {n: s for n, (_, s) in held_incoming.items()},
                     "baseline": prior["interval"]["baseline"],
                     "source_parent": prior["interval"]["source_parent"],
                     "incoming": prior["interval"]["incoming"]},
        "historical_parent_contract": prior, "historical_parent_reader": prior_execution,
        "historical_subreaper_reader": incoming_execution,
        "historical_subreaper_verification": incoming_check,
        "registry_relation": registry_relation, "ordinary_source_relation": ordinary_relation,
        "committed_source_verified": False, "source_parent_ancestry_verified": False,
        **copy.deepcopy(SCOPE),
    }


def verify_physical_interval(value):
    for role in ("current", "publication_parent", "subreaper"):
        key = "root" if role == "current" else role + "_root"
        root = canonical_root(value[key])
        fresh = native.capture(root, value["interval"][role])
        need(encoded({n: row for n, (_, row) in fresh.items()}) == encoded(value["interval"][role]),
             "complete physical source identity changed: " + role)
    for role in ("baseline", "source_parent", "incoming"):
        root = canonical_root(value[role + "_root"])
        need(encoded(retained.profile._capture(root, value["interval"][role])[1]) ==
             encoded(value["interval"][role]), "genuine historical interval changed: " + role)


def contract(root, head, baseline_root, source_parent_root, incoming_root,
             publication_parent_root, subreaper_root):
    roots = independent_roots(root, baseline_root, source_parent_root, incoming_root,
                              publication_parent_root, subreaper_root)
    current_tree = commit(roots[0], head)
    git(roots[0], "merge-base", "--is-ancestor", PUBLICATION_PARENT, head)
    result = relations(*roots)
    need(result["observed_head"] == head, "source HEAD changed before committed checks")
    captured = native.capture(roots[0], result["current_sources"])
    need(encoded(native.portable(captured)) == encoded(result["current_sources"]),
         "complete current source map changed")
    native.committed_files(roots[0], head, captured)
    verify_physical_interval(result)
    need(commit(roots[0], head) == current_tree, "actual committed tree changed")
    return {**result, "expected_head": head, "source_tree": current_tree,
            "committed_source_verified": True, "source_parent_ancestry_verified": True}


def prepare_view(root, head, baseline_root, source_parent_root, incoming_root,
                 publication_parent_root, subreaper_root):
    value = contract(root, head, baseline_root, source_parent_root, incoming_root,
                     publication_parent_root, subreaper_root)
    return {"schema": VIEW_SCHEMA, "historical_root": value["baseline_root"],
            "source_parent_root": value["source_parent_root"], "incoming_root": value["incoming_root"],
            "publication_parent_root": value["publication_parent_root"],
            "subreaper_root": value["subreaper_root"], "source_contract": value,
            "file_projection_performed": False}


def verify_view(root, head, baseline_root, source_parent_root, incoming_root,
                publication_parent_root, subreaper_root, view):
    need(type(view) is dict and set(view) == {"schema", "historical_root", "source_parent_root",
         "incoming_root", "publication_parent_root", "subreaper_root", "source_contract",
         "file_projection_performed"}, "exact six-root source view required")
    need(view["schema"] == VIEW_SCHEMA and view["file_projection_performed"] is False,
         "historical source view scope differs")
    fresh = prepare_view(root, head, baseline_root, source_parent_root, incoming_root,
                         publication_parent_root, subreaper_root)
    need(encoded(fresh) == encoded(view), "complete type-exact six-root source view changed")
    return fresh
