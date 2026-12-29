"""Finite child-list/Profile relation over actual committed source parents.

The preceding Profile relation remains unchanged. This module adds only the
complete ordinary child-list caller, its finite registry append and the
corresponding current source inputs. It never creates a projected worktree.
"""
from __future__ import annotations
import copy
from pathlib import Path
import re

from hia.platform.executor_profile_source_v1 import source_history as profile
from hia.tools import worker_children_migration_v1 as registry

PREFIX = "hia/platform/worker_proc_children_profile_source_v1/"
MODULE = PREFIX + "source_history.py"
CONTRACT = PREFIX + "source-transition.json"
CONTRACT_IDENTITY = {'bytes': 3776, 'sha256': 'f014542c65ba2c927f9c43b5e6be202be296c74a044597487eccb34bcfbf1f08'}
BASELINE_COMMIT, BASELINE_TREE = profile.BASELINE_COMMIT, profile.BASELINE_TREE
PROFILE_PARENT = "077571a9a85f6ef8901c62e782a8f1ff44a630c3"
PROFILE_TREE = "c564b879f938ad7e91767b55751c879b9909f89a"
WORKER_PARENT = "92bb1ffc7bae2567ec53fc2da89fb618e920a473"
WORKER_TREE = "e80f77025317dffda2c9063089aa94f8569b5d76"
REGISTRY = "config/hia-migration-additions-v2.json"
REGISTRY_RELATION = "config/hia-migration-worker-children-v1.json"
REGISTRY_HELPER = "hia/tools/worker_children_migration_v1.py"
REGISTRY_INPUTS = (REGISTRY, REGISTRY_RELATION, REGISTRY_HELPER,
                   "hia/tools/check_migration.py",
                   "hia/tests/test_worker_children_migration_v1.py")
OWNER = "worker-agent/proc-children"
CALLERS = (
    "hia/platform/worker_proc_children_consumer_v1/binding.rs",
    "hia/platform/worker_proc_children_consumer_v1/coexist.py",
    "hia/platform/worker_proc_children_consumer_v1/publish.py",
    "hia/platform/worker_proc_children_consumer_v1/qualify.py",
    "hia/platform/worker_proc_children_consumer_v1/CONTRACT.md",
    "hia/tests/test_worker_proc_children_consumer.py",
    "hia/tests/test_worker_proc_children_coexist.py",
    "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/build.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
    "trillionnium/crates/trnm-worker-agent/src/main.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs",
)
FROZEN_PROFILE = (
    profile.MODULE, profile.CONTRACT,
    "hia/platform/executor_profile_source_v1/publish.py",
    "hia/platform/executor_profile_arm_source_v1/publish.py",
    "hia/platform/executor_profile_arm_source_v1/native_components.py",
    "hia/platform/node_integrated_source_v5/publish.py",
    "hia/tests/test_executor_profile_source_epoch.py",
    "hia/tests/test_executor_profile_source_publication.py",
    "hia/tests/test_executor_profile_arm_source_publication.py",
    "hia/tests/test_node_integrated_publication_v5.py",
)
CHECK_SCHEMA = "trnm.worker-proc-children-profile-source-epoch-check.v1"
VIEW_SCHEMA = "trnm.worker-proc-children-profile-historical-view.v1"
SCOPE = {
    "finite_shared_source_relation": True,
    "complete_ordinary_child_caller_bound": True,
    "file_projection_performed": False,
    "native_execution_qualified": False,
    "ordinary_worker_execution_qualified": False,
    "whole_chain_native": False,
}
identity, encoded, exact_json = profile.identity, profile.encoded, profile.exact_json
canonical_root, git, blob, read = profile.canonical_root, profile.git, profile.blob, profile.read
LOADED = Path(__file__).read_bytes()
REGISTRY_LOADED = Path(registry.__file__).read_bytes()


def need(ok, message):
    if not ok:
        raise ValueError("child-list/Profile source epoch: " + message)


def pin_shape(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 < value["bytes"] <= 16 << 20
         and type(value["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
         "exact bounded source identity required")


def validate_manifest(raw):
    need(type(raw) is bytes and identity(raw) == CONTRACT_IDENTITY,
         "frozen combined source relation differs")
    value = exact_json(raw)
    need(type(value) is dict and set(value) == {
        "schema", "baseline_commit", "baseline_tree", "profile_parent", "worker_parent",
        "profile_contract", "registry_relation", "registry_inputs",
        "preserved_profile_sources", "scope"}, "exact combined relation fields required")
    need(value["schema"] == "trnm.worker-proc-children-profile-source-epoch.v1"
         and value["baseline_commit"] == BASELINE_COMMIT
         and value["baseline_tree"] == BASELINE_TREE,
         "genuine C1 source domain differs")
    need(value["profile_parent"] == {"commit": PROFILE_PARENT, "tree": PROFILE_TREE}
         and value["worker_parent"] == {"commit": WORKER_PARENT, "tree": WORKER_TREE},
         "actual source parent domains differ")
    need(value["profile_contract"] ==
         {"path": profile.CONTRACT, **profile.CONTRACT_IDENTITY},
         "unchanged preceding Profile contract required")
    need(type(value["registry_relation"]) is dict
         and set(value["registry_relation"]) == {"path", "bytes", "sha256"}
         and value["registry_relation"]["path"] == REGISTRY_RELATION,
         "finite caller-registry relation required")
    pin_shape({key: value["registry_relation"][key] for key in ("bytes", "sha256")})
    for field, names in (("registry_inputs", REGISTRY_INPUTS),
                         ("preserved_profile_sources", FROZEN_PROFILE)):
        rows = value[field]
        need(type(rows) is dict and set(rows) == set(names),
             "complete finite source roster required: " + field)
        for row in rows.values():
            pin_shape(row)
    need(value["registry_inputs"][REGISTRY_RELATION] ==
         {key: value["registry_relation"][key] for key in ("bytes", "sha256")},
         "registry relation identity differs between fields")
    need(type(value["scope"]) is dict and value["scope"] == SCOPE
         and all(type(flag) is bool for flag in value["scope"].values()),
         "combined source-only scope differs")
    need(encoded(value) == raw, "canonical combined relation required")
    return value


def authorized(value):
    return validate_manifest(encoded(value))


def object_commit(root, head, tree):
    need(type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head)
         and type(tree) is str and re.fullmatch(r"[0-9a-f]{40}", tree),
         "canonical actual source commit and tree required")
    raw = git(root, "cat-file", "commit", head)
    need(profile.object_id("commit", raw) == head
         and raw.split(b"\n", 1)[0] == ("tree " + tree).encode(),
         "actual source parent commit or tree differs")
    return {"commit": head, "tree": tree}


def registry_append_relation(before_raw, current_raw):
    before, current = exact_json(before_raw), exact_json(current_raw)
    need(type(before) is dict and type(current) is dict
         and type(before.get("caller_extensions")) is dict
         and type(current.get("caller_extensions")) is dict,
         "complete caller registries required")
    retained = before["caller_extensions"].get(OWNER)
    actual = current["caller_extensions"].get(OWNER)
    need(type(retained) is list and len(retained) == 7
         and all(type(name) is str for name in retained)
         and len(set(retained)) == len(retained)
         and not set(retained).intersection(CALLERS),
         "seven distinct retained callers required")
    need(type(actual) is list and actual == retained + list(CALLERS),
         "exact ordered fourteen-caller append required")
    restored = copy.deepcopy(current)
    restored["caller_extensions"][OWNER] = retained
    need(encoded(restored) == encoded(before),
         "registry change exceeds the complete finite caller append")
    return {"component": OWNER, "retained_callers": retained,
            "caller_extensions": list(CALLERS),
            "prior_registry_identity": identity(before_raw),
            "current_registry_identity": identity(current_raw)}


def source_names(root):
    root = canonical_root(root)
    validate_manifest(read(root, CONTRACT)[0])
    return tuple(sorted(set(profile.source_names(root)) | set(CALLERS)
                        | set(REGISTRY_INPUTS) | set(FROZEN_PROFILE)
                        | {MODULE, CONTRACT}))


def _same_prior_interval(relation, current, baseline):
    need(all(current[name] == row for name, row in
             relation["interval"]["current"].items()),
         "preceding Profile current source interval differs")
    need(baseline == relation["interval"]["baseline"],
         "preceding Profile genuine C1 interval differs")


def relations(root, baseline_root):
    """Verify two real worktrees and two actual parent commits without a commit claim."""
    root, baseline = canonical_root(root), canonical_root(baseline_root)
    need(root != baseline and not root.is_relative_to(baseline)
         and not baseline.is_relative_to(root), "independent source worktrees required")
    need(Path(__file__).resolve(strict=True) == root / MODULE
         and Path(profile.__file__).resolve(strict=True) == root / profile.MODULE
         and Path(registry.__file__).resolve(strict=True) == root / REGISTRY_HELPER,
         "relation readers must execute their actual declared current files")
    observed_head = git(root, "rev-parse", "HEAD").decode().strip()
    prior = profile.relations(root, baseline)
    raw, manifest_before = read(root, CONTRACT)
    value = validate_manifest(raw)
    current, current_before = profile._capture(root, source_names(root))
    _, baseline_before = profile._capture(baseline, prior["baseline_sources"])
    _same_prior_interval(prior, current_before, baseline_before)
    need(current_before[CONTRACT] == manifest_before
         and current[MODULE] == LOADED and current[REGISTRY_HELPER] == REGISTRY_LOADED,
         "combined relation or loaded finite registry helper changed")
    parents = {
        "profile": object_commit(root, PROFILE_PARENT, PROFILE_TREE),
        "worker": object_commit(root, WORKER_PARENT, WORKER_TREE),
    }
    for name, pin in value["preserved_profile_sources"].items():
        need(identity(current[name]) == pin and current_before[name]["mode"] == "0644"
             and current[name] == blob(root, PROFILE_PARENT, name),
             "preceding Profile source differs from its actual committed parent: " + name)
    for name, pin in value["registry_inputs"].items():
        need(identity(current[name]) == pin and current_before[name]["mode"] == "0644",
             "finite registry input differs: " + name)
    need(current[profile.COMPONENTS] == blob(root, PROFILE_PARENT, profile.COMPONENTS),
         "HIA component registry changed outside the preceding Profile relation")
    registry_relation = registry_append_relation(blob(root, PROFILE_PARENT, REGISTRY),
                                                  current[REGISTRY])
    declared_registry = exact_json(current[REGISTRY_RELATION])
    checked_registry = registry.validate_relation(root, extra=exact_json(current[REGISTRY]))
    need(encoded(checked_registry) == encoded(declared_registry),
         "original finite registry helper returned another relation")
    need(declared_registry["component"] == OWNER
         and declared_registry["retained_callers"] == registry_relation["retained_callers"]
         and declared_registry["caller_extensions"] == list(CALLERS),
         "declared complete ordinary caller roster differs")
    reference = declared_registry["source_reference"]
    need(type(reference) is dict and set(reference) == {"commit", "tree", "paths"}
         and reference["commit"] == WORKER_PARENT and reference["tree"] == WORKER_TREE
         and type(reference["paths"]) is dict and set(reference["paths"]) == set(CALLERS),
         "actual fourteen-file Worker source parent required")
    rust_callers = tuple(name for name in CALLERS
                         if name.startswith("trillionnium/crates/trnm-worker-agent/"))
    need(len(rust_callers) == 7
         and registry.external_witnesses() == {OWNER: rust_callers},
         "complete ordinary Rust witness registration differs")
    added, changed, retained = [], [], []
    for name in CALLERS:
        before_worker = blob(root, WORKER_PARENT, name)
        source_pin = reference["paths"][name]
        need(type(source_pin) is dict
             and set(source_pin) == {"bytes", "sha256", "git_blob", "git_mode"}
             and source_pin["git_mode"] == "100644"
             and {key: source_pin[key] for key in ("bytes", "sha256")} == identity(before_worker)
             and source_pin["git_blob"] == profile.object_id("blob", before_worker)
             and current[name] == before_worker and current_before[name]["mode"] == "0644",
             "actual ordinary Worker caller differs from its declared committed blob: " + name)
        parent_entry = git(root, "ls-tree", "-z", PROFILE_PARENT, "--", name)
        if not parent_entry:
            added.append(name)
        elif blob(root, PROFILE_PARENT, name) == current[name]:
            retained.append(name)
        else:
            changed.append(name)
    need(len(added) == 10 and len(changed) == 3
         and retained == ["trillionnium/crates/trnm-worker-agent/src/main.rs"],
         "complete Worker delta relative to the actual Profile parent differs")
    _, current_after = profile._capture(root, current_before)
    _, baseline_after = profile._capture(baseline, baseline_before)
    need(current_before == current_after and baseline_before == baseline_after,
         "source interval changed during the combined relation")
    need(git(root, "rev-parse", "HEAD").decode().strip() == observed_head,
         "current HEAD changed during the combined relation")
    profile.commit(baseline, BASELINE_COMMIT, tree=BASELINE_TREE)
    need(not git(baseline, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
         "genuine C1 worktree changed during the combined relation")
    return {"schema": CHECK_SCHEMA, "root": str(root), "baseline_root": str(baseline),
            "observed_head": observed_head, "transition": value,
            "transition_identity": identity(raw), "source_parents": parents,
            "current_sources": profile._portable(current_after),
            "baseline_sources": profile._portable(baseline_after),
            "interval": {"current": current_after, "baseline": baseline_after},
            "prior_profile_relation": prior, "registry_relation": registry_relation,
            "actual_worker_source_delta": {"added": added, "changed": changed, "retained": retained},
            "committed_source_verified": False, "source_parent_ancestry_verified": False,
            "file_projection_performed": False, "native_execution_qualified": False,
            "ordinary_worker_execution_qualified": False, "whole_chain_native": False}


def verify_current_modes(value):
    """Preserve genuine C1 inherited modes; new relation inputs remain 0644."""
    need(type(value) is dict and type(value.get("current_sources")) is dict
         and bool(value["current_sources"]) and type(value.get("baseline_sources")) is dict
         and bool(value["baseline_sources"])
         and type(value.get("prior_profile_relation")) is dict,
         "complete actual current and genuine C1 mode domains required")
    current, baseline = value["current_sources"], value["baseline_sources"]
    need(baseline == value["prior_profile_relation"].get("baseline_sources")
         and set(baseline) <= set(current),
         "complete unchanged genuine C1 inherited mode roster required")
    for name, row in baseline.items():
        need(type(row) is dict and type(row.get("mode")) is str
             and row["mode"] in ("0600", "0644"),
             "exact non-executable genuine C1 source mode required: " + name)
    expected = {}
    for name, row in current.items():
        mode = baseline[name]["mode"] if name in baseline else "0644"
        need(type(row) is dict and type(row.get("mode")) is str and row["mode"] == mode,
             "actual inherited or new current source mode differs: " + name)
        expected[name] = mode
    return expected


def contract(root, head, baseline_root):
    """Bind the complete finite relation to actual HEAD and both source ancestries."""
    root, baseline = canonical_root(root), canonical_root(baseline_root)
    current_tree = profile.commit(root, head)
    for parent in (BASELINE_COMMIT, PROFILE_PARENT, WORKER_PARENT):
        git(root, "merge-base", "--is-ancestor", parent, head)
    original = profile.contract(root, head, baseline)
    result = relations(root, baseline)
    need(result["observed_head"] == head, "source HEAD changed before committed checks")
    _same_prior_interval(original, result["interval"]["current"], result["interval"]["baseline"])
    verify_current_modes(result)
    for name, pin in result["current_sources"].items():
        actual = blob(root, head, name)
        need(identity(actual) == {key: pin[key] for key in ("bytes", "sha256")},
             "current input is not the exact committed source: " + name)
    _, current_after = profile._capture(root, result["current_sources"])
    _, baseline_after = profile._capture(baseline, result["baseline_sources"])
    need(current_after == result["interval"]["current"]
         and baseline_after == result["interval"]["baseline"],
         "source interval changed during committed checks")
    need(profile.commit(root, head) == current_tree,
         "current source tree changed during committed checks")
    profile.commit(baseline, BASELINE_COMMIT, tree=BASELINE_TREE)
    need(not git(baseline, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
         "genuine C1 worktree changed during committed checks")
    return {**result, "expected_head": head, "source_tree": current_tree,
            "prior_profile_relation": original, "committed_source_verified": True,
            "source_parent_ancestry_verified": True}


def prepare_view(root, head, baseline_root):
    value = contract(root, head, baseline_root)
    return {"schema": VIEW_SCHEMA, "historical_root": value["baseline_root"],
            "source_contract": value, "file_projection_performed": False}


def verify_view(root, head, baseline_root, view):
    need(type(view) is dict and set(view) ==
         {"schema", "historical_root", "source_contract", "file_projection_performed"},
         "exact combined source view fields required")
    need(view["schema"] == VIEW_SCHEMA and view["file_projection_performed"] is False
         and view["historical_root"] == str(canonical_root(baseline_root)),
         "combined source view root or scope differs")
    fresh = prepare_view(root, head, baseline_root)
    need(encoded(fresh) == encoded(view),
         "combined source view or its actual current inputs changed")
    return fresh
