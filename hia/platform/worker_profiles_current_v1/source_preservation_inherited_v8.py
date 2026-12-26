"""Preserve an already published 31-member Worker during a Node-only extension.

This module admits exact current parent bytes. The original 30-to-31 shell
admission remains unchanged and is not invoked for this path.
"""
from __future__ import annotations
import json
from pathlib import Path
import stat
from . import common
from hia.platform.worker_shell_program_v1 import source_preservation as historical
from hia.platform.node_initialization_current_v1 import existingio49_projection as projection

ROOT = common.ROOT
PREFIX = "hia/platform/worker_profiles_current_v1/"
NODE_PREFIX = "hia/platform/node_initialization_current_v1/"
PROJECTION_PIN = {'bytes': 55065, 'sha256': 'eaa16b85b6e6c0c621514d60991f997012c7859bd38eb39cc4095bdc24aaedb0'}
RETAINED_PINS = {
    "hia/platform/worker_profiles_current_v1/install_current_parent_v2.py": {
        "bytes": 15177, "sha256": "a80b2ac028a6c8a488e33ed9609392513e9456140bfda9e6253edbba2a4206cf"},
    "hia/platform/worker_profiles_current_v1/parent_remote_v16.py": {
        "bytes": 13556, "sha256": "25191e8d40c581e9f054f9e57e6c49b50f1e638343f2b9a346042bb5e9341d50"},
    "hia/platform/worker_shell_program_v1/source_preservation.py": {
        "bytes": 17697, "sha256": "d951009d35509b15de7a12428f3da8778d1f25b35086d647c400a789fae00fd2"},
    "hia/platform/worker_shell_program_v1/parent_current.py": {
        "bytes": 15889, "sha256": "8d2d583528c64d3769d174046d9bc6e7b05815de9e63c4825c8ba9c5c4ede0a2"},
    "hia/platform/worker_profiles_current_v1/qualification_common.py": {
        "bytes": 24836, "sha256": "fbcd236f88952627852dd247e2fcfc60790ff5793b2a3814e4b026e9dbbe8a06"},
    "hia/platform/worker_profiles_current_v1/qualify_current_parent_v2.py": {
        "bytes": 12843, "sha256": "9e50592275d75ec6a4ab6094e91a8a68d3b64f4448226a261712913cf5cc10c0"},
}
OWNED = tuple(PREFIX + name for name in (
    "qualification_common_inherited_v8.py", "qualify_inherited_v8.py",
    "parent_inherited_v8.py", "source_preservation_inherited_v8.py"))
INSTALLER = PREFIX + "install_inherited_parent_v8.py"
PARENT_SUPPORT = tuple(PREFIX + name for name in (
    "qualification_common_inherited_v1.py", "qualify_inherited_v1.py",
    "parent_inherited_v1.py", "source_preservation_inherited_v1.py", "install_inherited_parent_v1.py")) + tuple(
    PREFIX + name for name in ("qualification_common_inherited_v2.py", "qualify_inherited_v2.py",
    "parent_inherited_v2.py", "source_preservation_inherited_v2.py", "install_inherited_parent_v2.py")) + tuple(
    PREFIX + name for name in ("qualification_common_inherited_v3.py", "qualify_inherited_v3.py",
    "parent_inherited_v3.py", "source_preservation_inherited_v3.py", "install_inherited_parent_v3.py"))
PARENT_SUPPORT += tuple(PREFIX + name for name in (
    "qualification_common_inherited_v4.py", "qualify_inherited_v4.py",
    "parent_inherited_v4.py", "source_preservation_inherited_v4.py", "install_inherited_parent_v4.py"))

PARENT_SUPPORT += tuple(PREFIX + name for name in (
    "qualification_common_inherited_v5.py", "qualify_inherited_v5.py",
    "parent_inherited_v5.py", "source_preservation_inherited_v5.py", "install_inherited_parent_v5.py"))

PARENT_SUPPORT += tuple(PREFIX + name for name in (
    "qualification_common_inherited_v6.py", "qualify_inherited_v6.py",
    "parent_inherited_v6.py", "source_preservation_inherited_v6.py", "install_inherited_parent_v6.py"))

PARENT_SUPPORT += tuple(PREFIX + name for name in (
    "qualification_common_inherited_v7.py", "qualify_inherited_v7.py",
    "parent_inherited_v7.py", "source_preservation_inherited_v7.py", "install_inherited_parent_v7.py"))

CRATES = tuple("trillionnium/crates/" + name for name in (
    "trnm-worker-agent", "trnm-worker-task-state-boundary", "trnm-types"))
require = historical.require
identity = historical.identity
read = historical.read
relative = historical.relative
blob = historical.blob

def _bound(root):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root
            and Path(projection.__file__).resolve() == root / NODE_PREFIX / "existingio49_projection.py"
            and Path(historical.__file__).resolve() == root / "hia/platform/worker_shell_program_v1/source_preservation.py",
            "inherited Worker reader belongs to another checkout")
    require(PROJECTION_PIN is not None and identity(read(root, NODE_PREFIX + "existingio49_projection.py")[0]) == PROJECTION_PIN,
            "current Node parent projection source differs")
    for name, wanted in RETAINED_PINS.items():
        require(identity(read(root, name)[0]) == wanted, "retained historical Worker helper differs: " + name)
    policy, authority = projection._contract(root)
    require(projection.BASE_COMMIT is not None and isinstance(policy["actual_parent"], dict)
            and policy["actual_parent"]["kind"] == "ACTUAL_PUBLISHED_EXISTING49"
            and policy["actual_parent"]["commit"] == projection.BASE_COMMIT,
            "inherited31 admission awaits the actual published Existing49 parent")
    return policy, authority

def required_sources():
    policy, _ = _bound(ROOT)
    names = set(historical.required_sources()) | set(OWNED) | {INSTALLER} | set(RETAINED_PINS) | set(PARENT_SUPPORT)
    names.update((projection.CURRENT_PROJECTION, projection.CONTRACT))
    _, observed, view = projection._consumer_view(ROOT)
    retained = view.reader.names_consumer_binding(ROOT)
    names.update(retained["sources"])
    names.update(view.io_proof["sources"])
    names.update(view.observed)
    view.check()
    projection._interval(ROOT, observed)
    names.update(projection.SHARED_METADATA)
    names.update(ref["relative_path"] for ref in policy["actual_parent"]["reports"].values())
    original = policy["actual_parent"]["reports"]["worker_source_before"]
    old_raw = projection._committed_reference(ROOT, original, {})
    old_names = json.loads(old_raw)
    require(isinstance(old_names, dict) and old_names, "actual Existing49 Worker source roster is empty")
    for name, wanted in old_names.items():
        relative(name)
        projection._valid_identity(wanted)
    names.update(old_names)
    return tuple(sorted(names))


def evidence(root):
    root = Path(root)
    policy, authority = _bound(root)
    observed = {projection.CONTRACT: authority}
    sources, before, proof = projection._parent_proof(root, policy, observed)
    require(not (set(OWNED) | {INSTALLER}).intersection(before),
            "inherited31 support paths unexpectedly exist in the parent qualification")
    require(set(PARENT_SUPPORT) <= set(before),
            "actual Existing49 omitted its thirty-five inherited-v1/v2/v3/v4/v5/v6/v7 admission sources")
    for name in PARENT_SUPPORT:
        raw, mode = read(root, name)
        parent_row = sources[name]
        require(identity(raw) == before[name] == {key: parent_row[key] for key in ("bytes", "sha256")}
                and blob(raw) == parent_row["blob"] and mode == parent_row["posix_mode"],
                "actual Existing49 inherited-v1/v2/v3/v4/v5/v6/v7 support was rewritten")
    projection._interval(root, observed)
    return policy, sources, before, proof, observed


def crate_inventory(root):
    root = Path(root)
    result = {}
    for crate in CRATES:
        directory = root / crate
        require(directory.is_dir() and directory.resolve() == directory, "Worker crate root is linked")
        for path in directory.rglob("*"):
            if "__pycache__" in path.parts:
                continue
            require(not path.is_symlink(), "Worker crate contains a linked path")
            if path.is_file():
                name = path.relative_to(root).as_posix()
                raw, mode = read(root, name)
                result[name] = {"identity": identity(raw), "mode": mode}
            else:
                require(path.is_dir(), "Worker crate contains a special file")
    return result

def parent_files(sources, prefix):
    return {name: row for name, row in sources.items() if name.startswith(prefix + "/")}

def source_preservation(commands, base, current):
    root = Path(current.ROOT)
    policy, sources, worker_before, parent_proof, observed = evidence(root)
    require(base == policy["actual_parent"]["commit"], "inherited Worker source parent differs")
    before = crate_inventory(root)
    parent_crates = {name: row for crate in CRATES for name, row in parent_files(sources, crate).items()}
    require(set(before) == set(parent_crates), "actual parent Worker crate file roster changed")
    refreshed = {}
    for name, now in before.items():
        parent = parent_crates[name]
        expected = {k: parent[k] for k in ("bytes", "sha256")}
        require(now["mode"] == parent["posix_mode"], "Worker crate physical mode differs: " + name)
        if now["identity"] != expected:
            require(name in projection.WORKER_METADATA, "Node-only extension changed a Worker crate source: " + name)
            refreshed[name] = {"before": expected, "after": now["identity"]}
        else:
            require(blob(read(root, name)[0]) == parent["blob"], "parent Worker complete Git bytes differ")
    for name in (historical.MAIN, historical.LIB, historical.BRIDGE, *historical.JOURNAL_SOURCES):
        raw, mode = read(root, name)
        require(name in sources and identity(raw) == {k: sources[name][k] for k in ("bytes", "sha256")}
                and blob(raw) == sources[name]["blob"] and mode == sources[name]["posix_mode"],
                "actual inherited shell or journal source changed")
    journal_binding = historical.retained_journal_binding(root)
    require(journal_binding == parent_proof["worker_scope"]["original_source_binding"]["retained_journal_source_binding"],
            "retained journal provenance differs from the actual published shell parent")
    inherited = projection._worker_inheritance(root, policy, sources, worker_before, observed)
    for profile in common.PROFILES:
        common.verify_generated(profile, root / common.CURRENT_REL)
    report_ref = policy["actual_parent"]["reports"]["worker_qualification"]
    report = json.loads(projection._committed_reference(root, report_ref, observed))
    publications = {}
    for kind, stem, count, field, archive_name in (
        ("decisions", "worker_decisions", 31, "decisions_inputs", "libtrnm_worker_decisions_hia.a"),
        ("clock", "worker_clock", 2, "clock_inputs", "libtrnm_worker_clock_hia.a")):
        names = {suffix: historical.NATIVE + stem + "_" + suffix
                 for suffix in ("source.json", "binding.rs", "selfhost.hex")}
        parent_raw = {}
        for suffix in ("source.json", "selfhost.hex"):
            name = names[suffix]
            value = commands.run("inherited31-parent-" + kind + "-" + suffix.replace(".", "-"),
                ["git", "--no-optional-locks", "-c", "gc.auto=0", "cat-file", "blob", sources[name]["blob"]],
                env=dict(current.os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0"), timeout=30).stdout
            require(identity(value) == {k: sources[name][k] for k in ("bytes", "sha256")}
                    and blob(value) == sources[name]["blob"], "actual parent native publication Git bytes differ")
            parent_raw[suffix] = value
        old_manifest = json.loads(parent_raw["source.json"])
        new_manifest = json.loads(read(root, names["source.json"])[0])
        old_archive = historical.decode_hex(parent_raw["selfhost.hex"])
        new_archive = historical.decode_hex(read(root, names["selfhost.hex"])[0])
        require(old_archive == new_archive and identity(old_archive) == old_manifest["archive"]
                == new_manifest["archive"] == report[field][archive_name],
                "inherited Worker complete native archive bytes differ")
        members = current.archive_members(old_archive)
        require(len(members) == count and list(members) == [row["object_name"] for row in old_manifest["objects"]]
                and new_manifest["objects"] == old_manifest["objects"], "inherited native member metadata differs")
        for row in old_manifest["objects"]:
            require(identity(members[row["object_name"]]) == row["object"] == report[field][row["object_name"]],
                    "complete parent Worker object differs from its actual report")
        for name, wanted in old_manifest["sources"].items():
            require(name in sources and wanted == {k: sources[name][k] for k in ("bytes", "sha256")},
                    "parent native input is outside its qualified capture")
        for suffix, name in names.items():
            require(report[field][stem + "_" + suffix] == {k: sources[name][k] for k in ("bytes", "sha256")},
                    "actual parent native publication reference differs")
        producer = current.decisions.native if kind == "decisions" else current.decisions.clock_native
        require(new_manifest["sources"] == producer.source_map(), "current native source-bound metadata differs")
        if kind == "decisions":
            require([[row[k] for k in ("role", "source", "symbol")] for row in new_manifest["objects"]]
                    == [list(row) for row in producer.ENTRIES]
                    and producer.TEST_ONLY_POLICY == historical.TEST_ONLY_POLICY
                    and len(producer.required_symbols("ordinary")) == 30
                    and len(producer.required_symbols("unit-test")) == 31
                    and list(members)[-1] == "shell_program.o"
                    and identity(members["shell_program.o"]) == historical.OBJECT_PIN
                    and new_manifest["objects"][-1]["code"] == historical.TEXT_PIN,
                    "inherited 31-member shell role or full-object boundary differs")
        publications[kind] = {"archive": identity(old_archive), "members": count,
                              "all_parent_objects_preserved": True, "current_source_map_exact": True}

    require(crate_inventory(root) == before, "Worker crate source interval changed during admission")
    require(historical.retained_journal_binding(root) == journal_binding,
            "inherited journal provenance changed during admission")
    projection._interval(root, observed)
    final_policy, final_authority = _bound(root)
    require(final_policy == policy and final_authority == observed[projection.CONTRACT],
            "inherited parent authority changed")
    result = {
        "schema": "trnm.worker-inherited-shell.parent-source-preservation.v8",
        "status": "PASS", "parent": base,
        "actual_parent_already_contains_shell_bridge": True,
        "all_three_worker_crate_files_bound": len(before),
        "existing_worker_rust_hia_and_test_sources_unchanged": True,
        "all_original_test_bytes_unchanged": True,
        "ordinary_consumer_code_modified": False,
        "functional_equivalence_claim": False,
        "parent_shell_change_retained": True, "parent_journal_functional_change_retained": True,
        "journal_modified_in_this_cohort": False, "shell_modified_in_this_cohort": False,
        "retained_journal_source_binding": journal_binding,
        "journal_repair_tests_inherited_from_parent": list(historical.journal.ADDED_TESTS),
        "inherited_cases_added_again": False,
        "decisions_member_count": 31, "ordinary_required_symbols": 30, "unit_required_symbols": 31,
        "prior_thirty_one_complete_members_unchanged": True, "separate_clock_members": 2,
        "publications": publications, "source_bound_metadata_changes": refreshed,
        "inherited_source_binding": inherited,
        "new_qualification_support": {name: identity(read(root, name)[0]) for name in OWNED},
        "new_installation_support": {INSTALLER: identity(read(root, INSTALLER)[0])},
        "actual_existing49_inherited_v1_v2_v3_v4_v5_v6_v7_support_unchanged": True,
        "all_original_qualification_input_paths_retained": True,
        "retained_parent_support": {name: identity(read(root, name)[0]) for name in PARENT_SUPPORT},
        "old_thirty_to_thirty_one_admission_executed": False,
        "native_entries_executed_by_this_check": False, "full_worker_qualified_by_this_check": False,
    }
    current.save(commands.output / "original-source-binding.json", result)
    return result
