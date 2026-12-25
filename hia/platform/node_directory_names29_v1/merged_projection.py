"""Names29 source binding with an actual published DirectoryJoint27 parent.

Prepared DirectoryJoint27 and every earlier reader remain historical capsules.
Complete published capture/post/Git identities independently admit the parent.
Only the names stage is new; all three old directory stages retain actual27 bytes.
Neither a prepared source view nor an ancestor PASS is a current qualification.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import stat

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_initialization_current_v1/"
DIRECTORY_NAMES29 = "hia/platform/node_directory_names29_v1/"
CONTRACT = DIRECTORY_NAMES29 + "projection_contract.json"
CURRENT_PROJECTION = DIRECTORY_NAMES29 + "merged_projection.py"
CONTRACT_PIN = {'bytes': 53055, 'sha256': '07eeb7e9f6b187dd29a04363be04e3c4a71fa96ad693350cb5a2e0bf25e9293b'}
BASE_COMMIT = None  # Only the actually published DirectoryJoint27 commit may be admitted.
HISTORICAL_INCOMING_COMMIT = "8089632b9307882fdade69e20d951bcdcf6d3d15"
PREPARED_READER = PREFIX + "merged_projection_before_marker_create_v1.py"
PREPARED_READER_PIN = {"bytes": 17213, "sha256": "0173fb29f0f3106370cc0f3bfbe6bc50de218c36be8c5b0dcf5191e59fd2903e"}
PREPARED_CONTRACT = PREFIX + "projection_contract_before_marker_create_v1.json"
PREPARED_CONTRACT_PIN = {"bytes": 1136146, "sha256": "8925f485ce76e78f23d7f7a7427c91c5ed6d28fc4fae37981dfd47e2bbfd90d9"}
PREPARED_WORKER = PREFIX + "worker_parent_contract_before_marker_create_v1.json"
PREPARED_WORKER_PIN = {"bytes": 6009, "sha256": "c8d75267b28d7ef9da0c6e39d7ed5021e8c46437f67b5d4e24af7e939172d22e"}
PREPARED_CENSUS = PREFIX + "source_census_before_marker_create_v1.py"
PREPARED_CENSUS_PIN = {"bytes": 7196, "sha256": "dbea409beaf58a95f8e99a1a61b7281b46601e8db02675722f590c14999e82d8"}
CENSUS = PREFIX + "source_census.py"
CENSUS_PIN = {'bytes': 7759, 'sha256': '43b80db2d80d3b72e51d6150d0032730357cac9abfed1441f05c1b3dbed39b75'}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
BUILD = "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs"
REGISTRIES = ("hia/components.json", "config/hia-migration-additions-v2.json")
WORKER_CONTRACT = "hia/platform/worker_shell_program_v1/parent_contract.json"
WORKER_NATIVE = "trillionnium/crates/trnm-worker-task-state-boundary/native/"
WORKER_CURRENT = WORKER_NATIVE + "current_profiles_v1/"
WORKER_PROFILES = ("task_lock", "ack_append", "log_append", "ingress_flush_update")
WORKER_METADATA = tuple(WORKER_CURRENT + p + suffix for p in WORKER_PROFILES
                        for suffix in ("_source.json", "_binding.rs")) + tuple(
    WORKER_NATIVE + p + suffix for p in ("worker_decisions", "worker_clock")
    for suffix in ("_source.json", "_binding.rs"))
WORKER_NATIVE_FILES = tuple(WORKER_CURRENT + p + "_selfhost.hex" for p in WORKER_PROFILES) + (
    WORKER_CURRENT + "task_lock_sections.ld", WORKER_CURRENT + "ack_append_sections.ld",
    WORKER_NATIVE + "worker_decisions_selfhost.hex", WORKER_NATIVE + "worker_clock_selfhost.hex")
SHARED_METADATA = ("config/hia-migration-additions-v2.json",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "config/pon/pq-cross-branch-corpus-v1.json")
MODES = ("default", "feature-unselected", "task-lock", "ack", "log-and-ack",
         "ingress", "four-combined", "decisions", "all-current")
SUITES = ("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio")
REPORT_ROLES = ("capture", "node_qualification", "worker_qualification",
                "worker_source_before", "worker_source_after", "path_exists21_capture", "marker19_capture", "joint17_capture",
                "journal_capture", "journal_transition")
JOINT17_CAPSULES = {PREPARED_READER: PREPARED_READER_PIN, PREPARED_CONTRACT: PREPARED_CONTRACT_PIN,
                    PREPARED_WORKER: PREPARED_WORKER_PIN, PREPARED_CENSUS: PREPARED_CENSUS_PIN}
MARKER19_READER = PREFIX + "merged_projection_before_path_exists_v1.py"
MARKER19_CONTRACT = PREFIX + "projection_contract_before_path_exists_v1.json"
MARKER19_CENSUS = PREFIX + "source_census_before_path_exists_v1.py"
MARKER19_CAPSULES = {
    MARKER19_READER: {"bytes": 39124, "sha256": "9abaa5fddc8c88fae125ef2d2a438b43a71385330c7494cde4120eb2e2b27cac"},
    MARKER19_CONTRACT: {"bytes": 37508, "sha256": "01185c2d9b23de565b7e60e28ee4bd0ab01e68cca87d27283362bfb0b89bacc4"},
    MARKER19_CENSUS: {"bytes": 7238, "sha256": "2bbe4e5762c1c2aad98605b4025d4f3b3338b106653da922528e93b7316be391"},
}
PATHEXISTS21_READER = 'hia/platform/node_initialization_current_v1/merged_projection_before_directory_joint27_v1.py'
PATHEXISTS21_CONTRACT = 'hia/platform/node_initialization_current_v1/projection_contract_before_directory_joint27_v1.json'
PATHEXISTS21_CENSUS = 'hia/platform/node_initialization_current_v1/source_census_before_directory_joint27_v1.py'
PATHEXISTS21_CAPSULES = {'hia/platform/node_initialization_current_v1/merged_projection_before_directory_joint27_v1.py': {'bytes': 46653, 'sha256': '6a0af63c26619ebb44f943d633ff1784a08c59e4669440de0a024f926063c188'}, 'hia/platform/node_initialization_current_v1/projection_contract_before_directory_joint27_v1.json': {'bytes': 41930, 'sha256': '69f6826fa598948f679156b585f6b95f88beb93b7b5c4189b9d3646275edb03f'}, 'hia/platform/node_initialization_current_v1/source_census_before_directory_joint27_v1.py': {'bytes': 7274, 'sha256': 'c1304896797c18ab2b675135254ddb1f36f63adf450f61e44579d5dc9a463620'}}
DIRECTORYJOINT27_READER = 'hia/platform/node_initialization_current_v1/merged_projection_before_directory_names29_v1.py'
DIRECTORYJOINT27_CONTRACT = 'hia/platform/node_initialization_current_v1/projection_contract_before_directory_names29_v1.json'
DIRECTORYJOINT27_CENSUS = 'hia/platform/node_initialization_current_v1/source_census_before_directory_names29_v1.py'
DIRECTORYJOINT27_CAPSULES = {'hia/platform/node_initialization_current_v1/merged_projection_before_directory_names29_v1.py': {'bytes': 53595, 'sha256': 'dbe54e7d2679eb392ca30a0f55d7ec259cd0926ba7e45a7e8fb1bfd1085f3304'}, 'hia/platform/node_initialization_current_v1/projection_contract_before_directory_names29_v1.json': {'bytes': 65309, 'sha256': 'e51a9129d3878f5fe56d602f14da95d8fa47fd2aadf0f2331ce225d5386e1899'}, 'hia/platform/node_initialization_current_v1/source_census_before_directory_names29_v1.py': {'bytes': 7464, 'sha256': '4ff95c2e997a4b8dd6af4ff30a66235723fef7ca0c61b15e8ced5ca92b87eedb'}}
PREPARED_CAPSULES = {**JOINT17_CAPSULES, **MARKER19_CAPSULES, **PATHEXISTS21_CAPSULES, **DIRECTORYJOINT27_CAPSULES}
JOURNAL_TESTS = ('worker_journal::task_identity_optimistic_commit_tests::blocked_data_sync_allows_a_later_commit_and_recomputes_the_stale_identity', 'worker_journal::task_identity_optimistic_commit_tests::failed_data_sync_leaves_absent_or_existing_state_unchanged', 'worker_journal::task_identity_optimistic_commit_tests::directory_sync_error_retains_the_published_target_and_releases_ownership', 'worker_journal::task_identity_optimistic_commit_tests::replaced_snapshot_lock_inode_is_refused_before_publication', 'worker_journal::task_identity_optimistic_commit_tests::state_recheck_requires_exact_bytes_and_the_original_inode', 'worker_journal::task_identity_optimistic_commit_tests::prepublication_cleanup_does_not_unlink_a_replacement_temporary', 'worker_journal::task_identity_optimistic_commit_tests::one_wait_budget_spans_acquisitions_rechecks_and_every_conflict_retry')


def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def _frame(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)

def _read(root, name, expected=None):
    require(isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts,
            "merged source path is not canonical")
    path = root / name
    require(root.is_absolute() and root.resolve() == root and path.resolve() == path,
            "merged source path contains a link")
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1,
            "merged source is not one regular file")
    raw = path.read_bytes()
    require(_frame(st) == _frame(path.lstat()), "merged source changed while reading")
    if expected is not None:
        require(identity(raw) == expected, "fixed merged source differs: " + name)
    return raw, _frame(st)

def _module(root, name, raw):
    spec = importlib.util.spec_from_file_location("_current_node_" + Path(name).stem, root / name)
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(root / name), "exec"), module.__dict__)
    return module

def _project(raw, description):
    require(identity(raw) == description["source"], "projection source identity differs")
    edits = description["edits"]
    unchanged = description["unchanged"]
    require(isinstance(edits, list) and isinstance(unchanged, list),
            "projection regions differ")
    pieces, cursor, observed = [], 0, []
    for edit in edits:
        require(set(edit) == {"offset", "remove_hex", "insert_hex"}
                and type(edit["offset"]) is int, "projection edit shape differs")
        at = edit["offset"]
        removed = bytes.fromhex(edit["remove_hex"])
        inserted = bytes.fromhex(edit["insert_hex"])
        require(cursor <= at <= len(raw) and at + len(removed) <= len(raw)
                and raw[at:at + len(removed)] == removed, "projection changed region differs")
        retained = raw[cursor:at]
        observed.append({"offset": cursor, **identity(retained)})
        pieces.extend((retained, inserted))
        cursor = at + len(removed)
    retained = raw[cursor:]
    observed.append({"offset": cursor, **identity(retained)})
    require(observed == unchanged, "projection unchanged regions differ")
    pieces.append(retained)
    recovered = b"".join(pieces)
    require(identity(recovered) == description["target"], "complete projected bytes differ")
    return recovered

def _project_chain(raw, description):
    require(isinstance(description, dict) and set(description) == {"source", "target", "stages"}
            and identity(raw) == description["source"], "versioned projection source differs")
    stages = description["stages"]
    require(isinstance(stages, list) and 1 <= len(stages) <= 2,
            "versioned projection must retain one or two exact byte stages")
    recovered = raw
    for stage in stages:
        recovered = _project(recovered, stage)
    require(identity(recovered) == description["target"], "complete versioned projected bytes differ")
    return recovered

def _valid_identity(value):
    require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] >= 0
            and isinstance(value["sha256"], str)
            and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
            "source identity shape differs")
    return value

def _contract(root):
    require(CONTRACT_PIN is not None, "directory names29 projection contract is not bound")
    raw, frame = _read(root, CONTRACT, CONTRACT_PIN)
    data = json.loads(raw)
    require(data.get("schema") == "trnm.node-initialization-current.exact-projection.v6"
            and data.get("historical_incoming_commit") == HISTORICAL_INCOMING_COMMIT
            and data.get("prepared_joint17_capsules") == JOINT17_CAPSULES
            and data.get("prepared_marker19_capsules") == MARKER19_CAPSULES
            and data.get("prepared_path_exists21_capsules") == PATHEXISTS21_CAPSULES
            and data.get("prepared_directory_joint27_capsules") == DIRECTORYJOINT27_CAPSULES
            and set(data.get("files", {})) == {STORE, LIBRARY, BUILD, *REGISTRIES}
            and data.get("historical_bytes_are_compilation_sources") is False,
            "directory names29 projection contract differs")
    require(data.get("parent_scope") == {
        "initialization_archive_members": 27, "directory_archive_members": 2,
        "worker_decision_archive_members": 31, "worker_clock_archive_members": 2,
        "node_commands": 44, "node_actual_cargo_artifacts": 6, "node_cli_invocations": 8,
        "node_original_tests_per_profile": 5, "worker_profiles": 9,
        "worker_complete_suites": 27, "worker_actual_images": 36,
        "inherited_journal_repair_cases": 7},
        "published DirectoryJoint27 scope differs")
    parent = data.get("actual_parent")
    if parent is None:
        require(BASE_COMMIT is None and all(row.get("published_parent_projection") is None
                    for row in data["files"].values())
                and data.get("shared_metadata_parent_projections") is None,
                "pending projection makes an actual parent claim")
    else:
        require(isinstance(BASE_COMMIT, str) and re.fullmatch("[0-9a-f]{40}", BASE_COMMIT) is not None
                and BASE_COMMIT != HISTORICAL_INCOMING_COMMIT
                and isinstance(parent, dict) and parent.get("commit") == BASE_COMMIT
                and parent.get("kind") == "ACTUAL_PUBLISHED_DIRECTORYJOINT27"
                and isinstance(parent.get("tree"), str)
                and re.fullmatch("[0-9a-f]{40}", parent["tree"]) is not None
                and isinstance(parent.get("previous_commit"), str)
                and re.fullmatch("[0-9a-f]{40}", parent["previous_commit"]) is not None
                and parent["previous_commit"] not in (BASE_COMMIT, HISTORICAL_INCOMING_COMMIT)
                and set(parent.get("source_git_blobs", {})) == set(data["files"])
                and set(parent.get("reports", {})) == set(REPORT_ROLES)
                and set(parent.get("ancestor_report_roles", {})) == {"marker19_capture", "joint17_capture", "journal_capture", "journal_transition"}
                and all(isinstance(value, str) and value for value in parent["ancestor_report_roles"].values()),
                "actual published DirectoryJoint27 parent contract differs")
        require(all(isinstance(row.get("published_parent_projection"), dict)
                    for row in data["files"].values())
                and isinstance(data.get("shared_metadata_parent_projections"), dict)
                and set(data["shared_metadata_parent_projections"]) == set(SHARED_METADATA),
                "actual DirectoryJoint27 whole-byte inverses are not bound")
    return data, (raw, frame)

def _blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def _committed_reference(root, reference, observed):
    require(isinstance(reference, dict)
            and set(reference) == {"relative_path", "identity", "blob", "mode"},
            "complete committed parent reference required")
    name = reference["relative_path"]
    value = _read(root, name, _valid_identity(reference["identity"]))
    require(reference["mode"] in ("100644", "100755")
            and reference["mode"] == ("100755" if value[1][2] & 0o111 else "100644")
            and isinstance(reference["blob"], str)
            and re.fullmatch("[0-9a-f]{40}", reference["blob"]) is not None
            and _blob(value[0]) == reference["blob"],
            "committed parent report bytes or executable mode differs")
    require(name not in observed or observed[name] == value, "parent report interval differs")
    observed[name] = value
    return value[0]

def _external_reference(reference, observed):
    require(isinstance(reference, dict) and set(reference) == {"path", "identity"},
            "external parent source-commit reference differs")
    path = Path(reference["path"])
    require(path.is_absolute() and path.resolve() == path, "parent source-commit path is linked")
    value = _read(path.parent, path.name, _valid_identity(reference["identity"]))
    key = str(path)
    require(key not in observed or observed[key] == value, "parent source-commit interval differs")
    observed[key] = value
    return value[0]


def _database_source(root, observed):
    name = PREFIX + "db_metadata_source.py"
    value = _read(root, name)
    helper = _module(root, name, value[0])
    proof = helper.consumer_binding(root)
    for relative, wanted in proof["sources"].items():
        actual = _read(root, relative, wanted)
        require(stat.S_IMODE(actual[1][2]) == proof["source_modes"][relative]
                and (relative not in observed or observed[relative] == actual),
                "database/namespace actual source interval differs")
        observed[relative] = actual
    require(proof["complete_source_inverses_verified"] is True
            and proof["store_layer_order"] == ["names29", "db_metadata", "namespace"]
            and proof["source_view_is_git_parent"] is False
            and proof["old_qualification_used_as_current"] is False,
            "database/namespace derivation is incomplete or claims a parent")
    return helper, proof



def _history(root, info, observed):
    capsules = {name: _read(root, name, pin) for name, pin in PREPARED_CAPSULES.items()}
    database, database_proof = _database_source(root, observed)
    actual_current = {name: _read(root, name) for name in info["files"]}
    current = {}
    for name, row in info["files"].items():
        value = actual_current[name]
        recovered = database.recover_file(name, value[0], root=root)
        require(identity(recovered) == row["current"],
                "complete database/namespace inverse does not recover the retained Names29 source")
        current[name] = (recovered, value[1])
    observed.update(capsules)
    for name, value in actual_current.items():
        require(name not in observed or observed[name] == value,
                "Names29 actual input interval changed")
        observed[name] = value
    prepared = {}
    for name, row in info["files"].items():
        require(row["git_mode"] == "100644" and current[name][1][2] & 0o111 == 0,
                "ordinary current source executable mode differs")
        prepared[name] = _project_chain(current[name][0], row["prepared_directory_joint27_projection"])
    old = _module(root, DIRECTORYJOINT27_READER, capsules[DIRECTORYJOINT27_READER][0])
    saved_read = old._read
    aliases = {
        old.CONTRACT: capsules[DIRECTORYJOINT27_CONTRACT],
        old.CENSUS: capsules[DIRECTORYJOINT27_CENSUS],
        **{name: (raw, current[name][1]) for name, raw in prepared.items()},
    }

    def historical_read(view_root, name, expected=None):
        require(Path(view_root) == root, "historical reader escaped its explicit root")
        if name in aliases:
            value = aliases[name]
            if expected is not None:
                require(identity(value[0]) == expected, "historical projected source differs: " + name)
            return value
        value = _read(root, name, expected)
        require(name not in observed or observed[name] == value, "historical input interval differs")
        observed[name] = value
        return value

    try:
        old._read = historical_read
        old_result = old.historical_projection(root)
        views, old_proof = old_result["historical_views"], old_result["proof"]
    finally:
        old._read = saved_read
    require(old.BASE_COMMIT is None
            and old_proof["schema"] == "trnm.node-initialization-current.historical-projection.v5"
            and old_proof["prepared_path_exists21_is_actual_parent"] is False
            and old_proof["historical_bytes_are_compilation_sources"] is False
            and old_proof["source_interval_unchanged"] is True,
            "retained prepared projection was relabelled as a published parent")
    return prepared, views, {
        "schema": "trnm.node-initialization-current.historical-projection.v6",
        "prepared_directory_joint27": {name: identity(raw) for name, raw in prepared.items()},
        "prepared_directory_joint27_is_actual_parent": False,
        "retained_projection": old_proof,
        "original_tests": old_proof["original_tests"],
        "store_chain": {"current": identity(actual_current[STORE][0]),
                        "recovered_names29": identity(current[STORE][0]), "prepared_directory_joint27": identity(prepared[STORE]),
                        "retained": old_proof["store_chain"]},
        "library_chain": {"current": identity(actual_current[LIBRARY][0]),
                          "recovered_names29": identity(current[LIBRARY][0]), "prepared_directory_joint27": identity(prepared[LIBRARY]),
                          "retained": old_proof["library_chain"]},
        "db_metadata_source_transition": database_proof,
        "historical_bytes_are_compilation_sources": False,
        "source_interval_unchanged": True,
    }

def _interval(root, observed):
    for name, value in observed.items():
        path = Path(name)
        now = _read(path.parent, path.name) if path.is_absolute() else _read(root, name)
        require(now == value, "source or parent evidence interval changed: " + name)

def historical_projection(root=ROOT):
    """Expose only explicit historical bytes; this does not admit any parent."""
    root = Path(root)
    info, authority = _contract(root)
    observed = {CONTRACT: authority}
    prepared, views, proof = _history(root, info, observed)
    _interval(root, observed)
    return {"prepared_marker19": prepared, "historical_views": views, "proof": proof}

def _report_role(capture, role, reference, raw):
    row = capture["original_reports"][role]
    require(row["original_bytes_preserved"] is True
            and row["original"]["identity"] == row["captured"]["identity"] == identity(raw)
            and row["filename"] == Path(reference["relative_path"]).name,
            "published original report reference differs: " + role)
    return row

def _source_rows(value):
    require(isinstance(value, dict) and value, "parent source map is empty")
    for name, row in value.items():
        require(isinstance(name, str) and name and not Path(name).is_absolute()
                and Path(name).as_posix() == name and ".." not in Path(name).parts,
                "parent source path is not canonical")
        _valid_identity({"bytes": row["bytes"], "sha256": row["sha256"]})
        require(row["mode"] in ("100644", "100755") and type(row["posix_mode"]) is int
                and 0 <= row["posix_mode"] <= 0o7777
                and row["mode"] == ("100755" if row["posix_mode"] & 0o111 else "100644")
                and isinstance(row["blob"], str) and re.fullmatch("[0-9a-f]{40}", row["blob"]) is not None,
                "parent source Git or physical mode differs")
    return value

def _node_parent(report, parent):
    require(report.get("schema") == "trnm.node-initialization-current.initialization-qualification.v8"
            and report.get("status") == "PASS" and report.get("actual_parent", {}).get("commit") == parent["previous_commit"]
            and report.get("whole_node_qualified") is False and report.get("production_activation") is False
            and report.get("research_targets_executed") == 0
            and report.get("actual_cargo_artifacts") == 6 and report.get("actual_cli_invocations") == 8
            and report.get("original_tests_per_profile") == 5
            and report.get("initialization_archive_members_verified") == 27
            and report.get("directory_archive_members_verified") == 2
            and report.get("full_archive_members_verified") == 29,
            "actual DirectoryJoint27 Node qualification scope differs")
    require(len(report["commands"]) == 44 and all(
        row["returncode"] == 0 and row["timed_out"] is False and row["launch_error"] is None
        for row in report["commands"]), "actual DirectoryJoint27 Node command completion differs")
    require(report["source_before"] == report["source_after"]
            and report["source_modes_before"] == report["source_modes_after"]
            and set(report["source_before"]) == set(report["source_modes_before"]),
            "actual DirectoryJoint27 Node source interval differs")
    for flag in ("node_cleanup_qualified", "node_marker_validation_qualified", "node_path_validation_qualified",
                 "node_guard_validation_qualified", "node_schema_validation_qualified",
                 "node_directory_sync_qualified", "node_marker_metadata_statx_qualified",
                 "node_marker_open_qualified", "node_path_metadata_statx_qualified", "node_owner_lock_qualified",
                 "node_marker_create_qualified", "node_path_exists_qualified",
                 "node_directory_permissions_qualified", "node_directory_create_all_qualified",
                 "node_directory_metadata_statx_qualified"):
        require(report.get(flag) is True, "actual DirectoryJoint27 Node qualification flag differs: " + flag)
    require(set(report["modes"]) == {"default", "selected"}, "actual DirectoryJoint27 Node profiles differ")
    for name, count in (("elf_controls", 85), ("directory_elf_controls", 7)):
        controls = report[name]
        require(controls["status"] == "PASS" and len(controls["cases"]) == count
                and controls["mutants_executed"] == 0, "actual DirectoryJoint27 Node memory controls differ")
    regressions = report["binding_regressions"]
    require(all(regressions[k] == 48 for k in ("tests_started", "tests_finished", "tests_passed"))
            and len(regressions["tests"]) == len(set(regressions["tests"])) == 48,
            "actual DirectoryJoint27 binding regressions differ")

def _worker_parent(report, parent, before, after):
    require(report.get("schema") == "trnm.worker-current-inherited-shell-program-consumer.v3"
            and report.get("status") == "PASS" and report.get("parent") == parent["previous_commit"]
            and set(report.get("profiles", {})) == set(MODES)
            and report.get("complete_suite_executions") == 27,
            "actual DirectoryJoint27 Worker qualification scope differs")
    require(all(report.get(key) is False for key in (
        "whole_worker_native", "whole_node_native", "whole_chain_native", "production_activation",
        "package_retirement_accepted", "private_profiles_advertised"))
        and report.get("node_or_research_targets_executed") == 0,
        "actual DirectoryJoint27 Worker qualification exceeds its ordinary scope")
    for flag in ("all_nine_profiles_and_twenty_seven_complete_suites_executed",
                 "all_actual_worker_and_test_images_unchanged", "source_unchanged",
                 "native_inputs_unchanged", "original_deadlines_and_parallel_tests_unchanged"):
        require(report.get(flag) is True, "actual DirectoryJoint27 Worker completion differs: " + flag)
    require(before == after and isinstance(before, dict) and before,
            "actual DirectoryJoint27 Worker source interval differs")
    total, images = 0, {}
    for mode in MODES:
        profile = report["profiles"][mode]
        require(profile["status"] == "PASS" and profile["mode"] == mode
                and set(profile["suites"]) == set(SUITES)
                and profile["strict_clippy"] == {"status": "PASS", "exit_code": 0}
                and len(profile["actual_image_identities"]) == 4,
                "actual DirectoryJoint27 Worker profile differs")
        for path, wanted in profile["actual_image_identities"].items():
            require(path not in images, "actual parent Worker image paths collide")
            images[path] = _valid_identity(wanted)
        for suite in SUITES:
            item = profile["suites"][suite]
            roster, execution = item["roster"], item["execution"]
            require(isinstance(roster, list) and roster and len(roster) == len(set(roster))
                    and item["filtered"] is False and execution["status"] == "PASS"
                    and execution["complete_roster_executed"] is True and execution["exit_code"] == 0
                    and execution["timed_out"] is False and execution["failed"] == 0
                    and execution["passed"] == len(roster),
                    "actual DirectoryJoint27 complete Worker suite differs")
            total += len(roster)
    require(len(images) == 36 and report["actual_rust_tests"] == total,
            "actual DirectoryJoint27 Worker images or executed test count differs")
    for name in ("branch_comparisons", "configuration_controls", "elf_controls", "workspace_rustfmt"):
        require(report[name]["status"] == "PASS", "actual DirectoryJoint27 Worker controls differ")
    binding = report["original_source_binding"]
    require(binding["schema"] == "trnm.worker-inherited-shell.parent-source-preservation.v3"
            and binding["status"] == "PASS" and binding["parent"] == parent["previous_commit"]
            and binding["decisions_member_count"] == 31
            and binding["ordinary_required_symbols"] == 30 and binding["unit_required_symbols"] == 31
            and binding["prior_thirty_one_complete_members_unchanged"] is True
            and binding["separate_clock_members"] == 2
            and binding["actual_parent_already_contains_shell_bridge"] is True
            and binding["existing_worker_rust_hia_and_test_sources_unchanged"] is True
            and binding["all_original_test_bytes_unchanged"] is True
            and binding["parent_shell_change_retained"] is True
            and binding["parent_journal_functional_change_retained"] is True
            and binding["journal_modified_in_this_cohort"] is False
            and binding["shell_modified_in_this_cohort"] is False
            and binding["journal_repair_tests_inherited_from_parent"] == list(JOURNAL_TESTS)
            and binding["inherited_cases_added_again"] is False
            and binding["ordinary_consumer_code_modified"] is False
            and binding["functional_equivalence_claim"] is False
            and binding["old_thirty_to_thirty_one_admission_executed"] is False
            and binding["native_entries_executed_by_this_check"] is False
            and binding["full_worker_qualified_by_this_check"] is False
            and binding["actual_path_exists21_inherited_v1_v2_support_unchanged"] is True
            and len(binding["retained_parent_support"]) == 10,
            "actual DirectoryJoint27 inherited shell and journal binding differs")
    require(set(JOURNAL_TESTS) <= set(report["profiles"]["default"]["suites"]["trnm-worker-agent"]["roster"]),
            "actual DirectoryJoint27 omitted inherited journal tests")
    return {"profiles": 9, "complete_suites": 27, "actual_images": 36,
            "actual_rust_tests": total, "decision_archive_members": 31,
            "ordinary_required_symbols": 30, "unit_required_symbols": 31,
            "original_source_binding": binding, "used_as_current_qualification": False}

def _nested_report_link(capture, role, raw):
    """Verify an ancestor's own unchanged report row, not a later mirror name."""
    row = capture["original_reports"][role]
    require(row["original_bytes_preserved"] is True
            and row["original"]["identity"] == row["captured"]["identity"] == identity(raw)
            and isinstance(row["filename"], str)
            and Path(row["filename"]).name == row["filename"] and row["filename"] not in ("", ".", ".."),
            "nested original report identity differs: " + role)
    return row

def _parent_proof(root, info, observed):
    parent = info["actual_parent"]
    require(BASE_COMMIT is not None and isinstance(parent, dict),
            "directory names29 awaits an actually published DirectoryJoint27 parent")
    refs = parent["reports"]
    raw = {name: _committed_reference(root, ref, observed) for name, ref in refs.items()}
    reports = {name: json.loads(value) for name, value in raw.items()}
    post_raw = _external_reference(parent["source_commit_binding"], observed)
    post = json.loads(post_raw)
    cap = reports["capture"]
    require(post.get("schema") == "trnm.directory-joint27.source-commit.v1" and post.get("status") == "PASS"
            and post.get("commit") == parent["commit"] and post.get("tree") == parent["tree"]
            and post.get("parent") == parent["previous_commit"]
            and post["qualified_capture"]["identity"] == identity(raw["capture"]),
            "actual DirectoryJoint27 source-commit evidence differs")
    for key in ("all_qualified_sources_match_committed_blobs", "all_source_physical_modes_match_capture",
                "original_hooks_enabled"):
        require(post.get(key) is True, "actual DirectoryJoint27 commit proof differs: " + key)
    for key in ("execution_source_index_modified", "historical_reports_relabelled", "tests_reexecuted"):
        require(post.get(key) is False, "actual DirectoryJoint27 commit rewrote an execution or history")
    require(cap.get("schema") == "trnm.directory-joint27.qualification-capture.v1" and cap.get("status") == "PASS"
            and cap.get("base") == parent["previous_commit"]
            and cap.get("source_bytes_and_modes_captured") is True
            and all(cap.get(k) is False for k in ("source_index_modified", "tests_reexecuted", "historical_reports_relabelled"))
            and post["sources"] == cap["sources"]
            and post["qualified_source_count"] == len(cap["sources"]),
            "actual DirectoryJoint27 capture/source-commit connection differs")
    sources = _source_rows(cap["sources"])
    facts = cap["facts"]
    require(facts["captured_source_count"] == len(sources)
            and facts["node_commands"] == 44 and facts["node_actual_cargo_executables"] == 6
            and facts["node_cli_invocations"] == 8 and facts["node_original_tests_per_profile"] == 5
            and facts["node_archive_members"] == {"initialization": 27, "directory_sync": 2}
            and facts["worker_profiles"] == 9 and facts["worker_complete_suites"] == 27
            and facts["worker_actual_final_images"] == 36, "actual DirectoryJoint27 capture counts differ")
    cap_directory = Path(refs["capture"]["relative_path"]).parent
    require(post["publication_identities"][refs["capture"]["relative_path"]] == identity(raw["capture"]),
            "committed DirectoryJoint27 capture publication identity differs")
    for role in ("node_qualification", "worker_qualification", "worker_source_before", "worker_source_after"):
        row = _report_role(cap, role, refs[role], raw[role])
        require(refs[role]["relative_path"] == (cap_directory / row["filename"]).as_posix()
                and post["publication_identities"][refs[role]["relative_path"]] == identity(raw[role]),
                "actual DirectoryJoint27 committed original report differs")
    _node_parent(reports["node_qualification"], parent)
    node = reports["node_qualification"]
    require(facts["node_source_count"] == len(node["source_after"]),
            "actual DirectoryJoint27 Node source count differs from its capture")
    for name, wanted in node["source_after"].items():
        _valid_identity(wanted)
        require(name in sources and {k: sources[name][k] for k in ("bytes", "sha256")} == wanted
                and sources[name]["posix_mode"] == node["source_modes_after"][name],
                "actual DirectoryJoint27 Node source is not its committed captured source")
    worker = _worker_parent(reports["worker_qualification"], parent,
                            reports["worker_source_before"], reports["worker_source_after"])
    require(facts["worker_actual_rust_tests"] == worker["actual_rust_tests"],
            "capture and actual Worker count disagree")
    before = reports["worker_source_before"]
    for name, wanted in before.items():
        _valid_identity(wanted)
        require(name in sources and {k: sources[name][k] for k in ("bytes", "sha256")} == wanted,
                "published Worker source is outside the full committed capture")
    require(cap["worker_source_binding"]["source_count"] == facts["worker_source_count"] == len(before)
            and cap["worker_source_binding"]["parent"] == parent["previous_commit"]
            and cap["worker_source_binding"]["all_sources_bound_to_final_union"] is True
            and cap["worker_source_binding"]["before"]["identity"] == identity(raw["worker_source_before"])
            and cap["worker_source_binding"]["after"]["identity"] == identity(raw["worker_source_after"]),
            "DirectoryJoint27 captured Worker source evidence differs")
    retained = cap["retained_published_parent"]
    exists21 = reports["path_exists21_capture"]
    marker19 = reports["marker19_capture"]
    joint17 = reports["joint17_capture"]
    journal = reports["journal_capture"]
    transition = reports["journal_transition"]
    require(retained["schema"] == "trnm.directory-joint27.retained-published-parent.v1"
            and retained["parent"] == parent["previous_commit"]
            and isinstance(retained["predecessor"], str)
            and re.fullmatch("[0-9a-f]{40}", retained["predecessor"]) is not None
            and retained["predecessor"] not in
                (parent["commit"], parent["previous_commit"], HISTORICAL_INCOMING_COMMIT)
            and retained["qualified_capture"]["identity"] == identity(raw["path_exists21_capture"])
            and retained["original_history_bytes_preserved"] is True
            and retained["prior_qualification_used_as_current"] is False,
            "DirectoryJoint27 does not retain its actual published PathExists21 parent")
    row = _report_role(cap, "published_parent_qualified_capture", refs["path_exists21_capture"],
                       raw["path_exists21_capture"])
    require(refs["path_exists21_capture"]["relative_path"] == (cap_directory / row["filename"]).as_posix()
            and post["publication_identities"][refs["path_exists21_capture"]["relative_path"]]
                == identity(raw["path_exists21_capture"]),
            "DirectoryJoint27 committed PathExists21 capture differs")
    for role in ("marker19_capture", "joint17_capture", "journal_capture", "journal_transition"):
        actual_role = parent["ancestor_report_roles"][role]
        row = _report_role(cap, actual_role, refs[role], raw[role])
        require(refs[role]["relative_path"] == (cap_directory / row["filename"]).as_posix()
                and post["publication_identities"][refs[role]["relative_path"]] == identity(raw[role]),
                "DirectoryJoint27 committed ancestor report mirror differs")
    require(exists21.get("schema") == "trnm.path-exists21.qualification-capture.v1"
            and exists21.get("status") == "PASS" and exists21.get("base") == retained["predecessor"]
            and exists21.get("source_bytes_and_modes_captured") is True
            and all(exists21.get(k) is False for k in
                    ("source_index_modified", "tests_reexecuted", "historical_reports_relabelled")),
            "actual PathExists21 ancestor capture was relabelled or changed")
    exists_retained = exists21["retained_published_parent"]
    require(exists_retained["schema"] == "trnm.path-exists21.retained-published-parent.v1"
            and exists_retained["parent"] == retained["predecessor"]
            and isinstance(exists_retained["predecessor"], str)
            and re.fullmatch("[0-9a-f]{40}", exists_retained["predecessor"]) is not None
            and exists_retained["predecessor"] not in
                (parent["commit"], parent["previous_commit"], retained["predecessor"],
                 HISTORICAL_INCOMING_COMMIT)
            and exists_retained["qualified_capture"]["identity"] == identity(raw["marker19_capture"])
            and exists_retained["original_history_bytes_preserved"] is True
            and exists_retained["prior_qualification_used_as_current"] is False
            and retained["retained_path_exists21_ancestor"] == exists_retained
            and retained["retained_worker_failure_history"] == exists_retained["retained_worker_failure_history"],
            "DirectoryJoint27 did not retain the complete actual PathExists21 ancestor and failure history")
    _nested_report_link(exists21, "published_parent_qualified_capture", raw["marker19_capture"])
    require(marker19.get("schema") == "trnm.marker19.qualification-capture.v1"
            and marker19.get("status") == "PASS" and marker19.get("base") == exists_retained["predecessor"]
            and marker19.get("source_bytes_and_modes_captured") is True
            and all(marker19.get(k) is False for k in
                    ("source_index_modified", "tests_reexecuted", "historical_reports_relabelled")),
            "actual Marker19 ancestor capture was relabelled or changed")
    marker_retained = marker19["retained_published_parent"]
    require(marker_retained["schema"] == "trnm.marker19.retained-published-parent.v1"
            and marker_retained["parent"] == exists_retained["predecessor"]
            and isinstance(marker_retained["predecessor"], str)
            and re.fullmatch("[0-9a-f]{40}", marker_retained["predecessor"]) is not None
            and marker_retained["predecessor"] not in
                (parent["commit"], parent["previous_commit"], exists_retained["predecessor"], HISTORICAL_INCOMING_COMMIT)
            and marker_retained["qualified_capture"]["identity"] == identity(raw["joint17_capture"])
            and marker_retained["original_history_bytes_preserved"] is True
            and marker_retained["prior_qualification_used_as_current"] is False
            and exists_retained["retained_marker19_ancestor"] == marker_retained
            and exists_retained["retained_worker_failure_history"] == marker_retained["retained_worker_failure_history"],
            "PathExists21 did not retain the complete actual Marker19 ancestor and failure history")
    _nested_report_link(marker19, "published_parent_qualified_capture", raw["joint17_capture"])
    require(joint17.get("schema") == "trnm.joint17.qualification-capture.v1"
            and joint17.get("status") == "PASS" and joint17.get("base") == marker_retained["predecessor"]
            and joint17.get("source_bytes_and_modes_captured") is True
            and all(joint17.get(k) is False for k in
                    ("source_index_modified", "tests_reexecuted", "historical_reports_relabelled")),
            "actual joint17 ancestor capture was relabelled or changed")
    original_retained = joint17["retained_published_parent"]
    require(original_retained["schema"] == "trnm.joint17.retained-published-parent.v1"
            and original_retained["parent"] == marker_retained["predecessor"]
            and original_retained["predecessor"] == HISTORICAL_INCOMING_COMMIT
            and original_retained["qualified_capture"]["identity"] == identity(raw["journal_capture"])
            and original_retained["original_history_bytes_preserved"] is True
            and original_retained["prior_qualification_used_as_current"] is False
            and exists_retained["retained_joint17_ancestor"] == marker_retained["retained_joint17_ancestor"] == original_retained
            and exists_retained["retained_worker_failure_history"] == original_retained["retained_worker_failure_history"],
            "PathExists21 did not preserve the complete actual joint17 ancestor and failure history")
    _nested_report_link(joint17, "published_parent_qualified_capture", raw["journal_capture"])
    require(journal.get("schema") == "trnm.remote808.qualification-capture.v1"
            and journal.get("status") == "PASS" and journal.get("base") == HISTORICAL_INCOMING_COMMIT
            and journal.get("source_bytes_and_modes_captured") is True
            and all(journal.get(k) is False for k in
                    ("source_index_modified", "tests_reexecuted", "historical_reports_relabelled"))
            and transition.get("schema") == "trnm.worker-journal.repair-source-transition.v1"
            and transition.get("status") == "SOURCE_TRANSITION_APPLIED_NOT_QUALIFIED"
            and transition.get("base") == HISTORICAL_INCOMING_COMMIT
            and transition.get("ordinary_consumer_code_modified") is True
            and transition.get("functional_equivalence_claim") is False,
            "actual journal ancestor was relabelled or changed")
    _nested_report_link(journal, "journal_source_transition", raw["journal_transition"])
    journal_binding = transition["journal_source_transition"]
    require(journal_binding["schema"] == "trnm.worker-journal-original-v3.v1"
            and journal_binding["ordinary_consumer_code_modified"] is True
            and journal_binding["functional_equivalence_claim"] is False
            and journal_binding["added_test_roster"] == list(JOURNAL_TESTS)
            and journal_binding["complete_new_to_previous_to_original_source_inverses"] is True
            and journal_binding["source_interval_unchanged"] is True
            and exists_retained["retained_journal_source_binding"] == marker_retained["retained_journal_source_binding"] == journal_binding
            and worker["original_source_binding"]["retained_journal_source_binding"] == journal_binding,
            "PathExists21 did not retain the exact journal source transition separately from this Node-only stage")
    journal_name = "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
    exact_journal = {"bytes": 42158, "sha256": "d21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15"}
    require(journal_name in sources and journal_name in before and before[journal_name] == exact_journal
            and all({k: ancestor["sources"][journal_name][k] for k in ("bytes", "sha256")} == exact_journal
                    for ancestor in (exists21, marker19, joint17, journal))
            and {k: journal_binding["input"][k] for k in ("bytes", "sha256")} == exact_journal,
            "PathExists21 did not inherit the exact repaired journal")
    require(retained["retained_marker19_ancestor"] == marker_retained
            and retained["retained_joint17_ancestor"] == original_retained
            and retained["retained_worker_failure_history"] == original_retained["retained_worker_failure_history"]
            and retained["retained_journal_source_binding"] == journal_binding,
            "DirectoryJoint27 did not preserve its complete ancestor and journal history")
    require(len({parent["commit"], parent["previous_commit"], retained["predecessor"],
                 exists_retained["predecessor"], marker_retained["predecessor"],
                 HISTORICAL_INCOMING_COMMIT}) == 6,
            "Actual DirectoryJoint27 ancestry commit positions collide")
    git_entries = {name: {"git_mode": row["mode"], "blob": row["blob"]} for name, row in sources.items()}
    for name, ref in refs.items():
        entry = {"git_mode": ref["mode"], "blob": ref["blob"]}
        require(ref["relative_path"] not in git_entries or git_entries[ref["relative_path"]] == entry,
                "committed parent reference collides with a source")
        git_entries[ref["relative_path"]] = entry
    database, _ = _database_source(root, observed)
    for name, row in info["files"].items():
        current = _read(root, name)
        require(name not in observed or observed[name] == current,
                "actual database parent-inverse input interval changed")
        observed[name] = current
        names29 = database.recover_file(name, current[0], root=root)
        require(identity(names29) == row["current"],
                "database source does not recover the retained Names29 projection input")
        recovered = _project_chain(names29, row["published_parent_projection"])
        entry = parent["source_git_blobs"][name]
        require(set(entry) == {"identity", "blob", "git_mode"}
                and entry["identity"] == identity(recovered)
                and entry["blob"] == _blob(recovered) and entry["git_mode"] == "100644"
                and {k: sources[name][k] for k in ("bytes", "sha256")} == identity(recovered)
                and sources[name]["blob"] == entry["blob"] and sources[name]["mode"] == entry["git_mode"],
                "complete current-to-published-DirectoryJoint27 inverse differs")
    constructor = _namespace_constructor_parent(root, database, sources, observed)
    return sources, before, {
        "schema": "trnm.node-directory-names29.actual-directory-joint27-parent-proof.v1",
        "namespace_constructor_parent_inverse": constructor,
        "commit": parent["commit"], "tree": parent["tree"], "previous_commit": parent["previous_commit"],
        "source_commit_binding": parent["source_commit_binding"], "committed_reports": refs,
        "source_count": len(sources), "git_entries": git_entries, "worker_scope": worker,
        "node_scope": info["parent_scope"], "retained_path_exists21_parent": retained,
        "retained_marker19_parent": exists_retained,
        "retained_joint17_parent": marker_retained,
        "journal_ancestor": original_retained, "retained_journal_source_binding": journal_binding,
        "historical_reports_relabelled": False, "used_as_current_qualification": False,
        "actual_parent_git_check_required": True,
    }

def _namespace_constructor_parent(root, database, sources, observed):
    name = database.NAMESPACE_CONSTRUCTOR
    current = _read(root, name)
    require(name not in observed or observed[name] == current,
            "namespace archive constructor changed during parent admission")
    observed[name] = current
    recovered = database.recover_file(name, current[0], root=root)
    require(database.apply_file(name, recovered, root=root) == current[0]
            and name in sources
            and {key: sources[name][key] for key in ("bytes", "sha256")} == identity(recovered)
            and sources[name]["blob"] == _blob(recovered)
            and sources[name]["mode"] == "100644"
            and sources[name]["posix_mode"] == stat.S_IMODE(current[1][2]) == 0o644,
            "namespace archive constructor does not recover its complete actual Joint27 source")
    return {"path": name, "actual": identity(current[0]), "parent": identity(recovered),
            "parent_blob": _blob(recovered), "physical_mode": 0o644,
            "complete_inverse_verified": True, "ordinary_namespace_io": False}


def _worker_inheritance(root, info, parent_sources, worker_before, observed):
    require(set(WORKER_METADATA) | set(WORKER_NATIVE_FILES) <= set(parent_sources),
            "actual DirectoryJoint27 capture omits a Worker publication")
    database, _ = _database_source(root, observed)
    allowed = set(WORKER_METADATA) | set(SHARED_METADATA) | set(info["files"]) | {database.NAMESPACE_CONSTRUCTOR}
    refresh, node_support = {}, {}
    for name, wanted in worker_before.items():
        value = _read(root, name)
        require(name not in observed or observed[name] == value, "Worker inherited source interval differs")
        observed[name] = value
        parent_row = parent_sources[name]
        require(stat.S_IMODE(value[1][2]) == parent_row["posix_mode"],
                "inherited Worker source physical mode differs: " + name)
        if identity(value[0]) != wanted:
            require(name in allowed, "Names29 changed an inherited Worker input: " + name)
            change = {"before": wanted, "after": identity(value[0])}
            if name == database.NAMESPACE_CONSTRUCTOR:
                recovered = database.recover_file(name, value[0], root=root)
                require(identity(recovered) == wanted and _blob(recovered) == parent_row["blob"],
                        "namespace archive support does not recover its exact published parent")
                node_support[name] = change
            elif name in info["files"] and name not in SHARED_METADATA:
                names29 = database.recover_file(name, value[0], root=root)
                recovered = _project_chain(names29, info["files"][name]["published_parent_projection"])
                require(identity(recovered) == wanted and _blob(recovered) == parent_row["blob"],
                        "Node caller support does not recover its exact published DirectoryJoint27 bytes")
                node_support[name] = change
            else:
                refresh[name] = change
    for name in WORKER_NATIVE_FILES:
        value = _read(root, name)
        require(identity(value[0]) == {k: parent_sources[name][k] for k in ("bytes", "sha256")}
                and _blob(value[0]) == parent_sources[name]["blob"]
                and stat.S_IMODE(value[1][2]) == parent_sources[name]["posix_mode"],
                "actual DirectoryJoint27 Worker native or linker bytes changed")
        observed[name] = value
    for name in WORKER_METADATA:
        value = _read(root, name)
        require(stat.S_IMODE(value[1][2]) == parent_sources[name]["posix_mode"],
                "Worker source-bound publication mode changed")
        observed[name] = value
        before = {k: parent_sources[name][k] for k in ("bytes", "sha256")}
        if identity(value[0]) != before:
            refresh[name] = {"before": before, "after": identity(value[0])}
    for name in SHARED_METADATA:
        value = _read(root, name)
        recovered = _project_chain(value[0], info["shared_metadata_parent_projections"][name])
        wanted = parent_sources[name]
        require(identity(recovered) == {k: wanted[k] for k in ("bytes", "sha256")}
                and _blob(recovered) == wanted["blob"]
                and stat.S_IMODE(value[1][2]) == wanted["posix_mode"],
                "shared metadata does not recover its exact published DirectoryJoint27 source")
        observed[name] = value
    return {"schema": "trnm.node-directory-names29.inherited-worker-source.v1",
            "published_parent": info["actual_parent"]["commit"], "source_count": len(worker_before),
            "worker_executable_sources_unchanged": True, "native_and_linker_paths": list(WORKER_NATIVE_FILES),
            "eight_native_and_linker_bytes_unchanged": True, "source_bound_metadata_changes": refresh,
            "node_caller_support_changes": node_support,
            "node_caller_support_complete_parent_inverses": True,
            "shared_metadata_whole_byte_inverses": list(SHARED_METADATA),
            "worker_decision_archive_members": 31, "worker_clock_archive_members": 2,
            "product_suite_scope": 27, "new_worker_qualification_claimed": False,
            "inherited_journal_cases_counted_again": False}

def _directory_source_binding(root, info, parent_sources, observed):
    helper_name = PREFIX + "directory_names29_source.py"
    helper_value = _read(root, helper_name)
    observed[helper_name] = helper_value
    helper = _module(root, helper_name, helper_value[0])
    binding = helper.source_binding(root)
    parent = info["actual_parent"]
    require(binding["schema"] == "trnm.node-directory-names29.source-binding.v1"
            and len(binding["sources"]) == 71
            and set(binding["sources"]) == set(binding["source_modes"])
            and binding["actual_published_parent"]["commit"] == parent["commit"]
            and binding["actual_published_parent"]["tree"] == parent["tree"]
            and binding["parent_qualification_evidence"] == {
                "source_commit_binding": parent["source_commit_binding"], "reports": parent["reports"]},
            "Names source derivation does not bind the admitted DirectoryJoint27 parent")
    for key in ("one_actual_git_parent_only", "complete_source_gaps_and_roundtrip_verified",
                "current_inputs_are_actual_source_bytes", "bound_source_bytes_and_modes_unchanged",
                "independent_published_parent_admission_required"):
        require(binding[key] is True, "Names source binding omitted an exact source condition: " + key)
    for key in ("git_capture_post_parent_admission_performed_here",
                "complete_parent_tree_binding_performed_here", "product_qualification_claim"):
        require(binding[key] is False, "Names source helper exceeded its source-only scope")
    require([row["name"] for row in binding["derived_source_stages"]] == ["names"]
            and [row["name"] for row in binding["inverse_source_stages"]] == ["names"]
            and all(row["is_git_parent"] is False and row["full_source_inverse_verified"] is True
                    for row in binding["derived_source_stages"] + binding["inverse_source_stages"])
            and binding["inherited_directory_stages"] == ["permissions", "mkdir", "metadata"],
            "Names or retained directory stages became parents or lost their complete inverses")
    require(binding["migration_scope"] == {
        "retirement_scope_items": 26, "retirement_claims_added": 0,
        "open_global_gates": 9, "whole_chain_native": False, "production_activation": False},
        "Names source binding promoted the global migration scope")
    values = {}
    for name, wanted in binding["sources"].items():
        value = _read(root, name, wanted)
        require(stat.S_IMODE(value[1][2]) == binding["source_modes"][name] == 0o644
                and (name not in observed or observed[name] == value),
                "Names source mode or read interval differs")
        observed[name] = value
        values[name] = value[0]
    recovered = helper.recover_actual_parent({name: values[name] for name in (STORE, LIBRARY)}, root=root)
    require(set(recovered) == {STORE, LIBRARY}, "Names source inverse consumer roster differs")
    for name, raw in recovered.items():
        row = parent_sources[name]
        require(identity(raw) == {key: row[key] for key in ("bytes", "sha256")}
                and _blob(raw) == row["blob"] and row["mode"] == "100644"
                and row["posix_mode"] == 0o644
                and binding["recovered_parent_consumers"][name] == {
                    **identity(raw), "mode": row["posix_mode"]},
                "Names source inverse differs from the captured and committed DirectoryJoint27 consumer")
    retained = binding["retained_parent_sources"]
    require(len(retained) == 38 and set(retained) == set(helper.RETAINED_PARENT_PATHS),
            "Complete actual27 directory source inheritance roster differs")
    for name, pin in retained.items():
        row = parent_sources[name]
        require(pin == {**{key: row[key] for key in ("bytes", "sha256")}, "mode": row["posix_mode"]}
                and identity(values[name]) == {key: pin[key] for key in ("bytes", "sha256")}
                and _blob(values[name]) == row["blob"] and row["mode"] == "100644"
                and pin["mode"] == 0o644,
                "A retained directory source is not the exact captured actual27 source")
    old_name = PREFIX + "directory_joint27_source.py"
    old = _module(root, old_name, values[old_name])
    old_contract = old.bound_contract(root)
    require(old_contract["actual_published_parent"]["commit"] == parent["previous_commit"],
            "Retained directory stages do not lead to the actual27 historical PathExists21 parent")
    earlier, backward = old._stages(recovered, old_contract, "inverse")
    repeated, forward = old._stages(earlier, old_contract, "forward")
    require(repeated == recovered
            and [row["name"] for row in backward] == ["metadata", "mkdir", "permissions"]
            and [row["name"] for row in forward] == ["permissions", "mkdir", "metadata"]
            and all(row["is_git_parent"] is False and row["full_source_inverse_verified"] is True
                    for row in backward + forward),
            "Retained actual27 complete directory source inverses differ")
    # The old source_binding cannot read current29 consumers. Only its retained
    # contract and pure stages receive the recovered complete actual27 consumers.
    require(helper.source_binding(root) == binding, "Names source binding changed during admission")
    return binding

def current_binding(root=ROOT):
    root = Path(root)
    executed = Path(__file__).absolute()
    require(_read(executed.parent, executed.name) == _read(root, CURRENT_PROJECTION),
            "executing Names29 projection differs from its actual source")
    info, authority = _contract(root)
    require(BASE_COMMIT is not None and isinstance(info["actual_parent"], dict),
            "Names29 publication awaits the actual published DirectoryJoint27 parent")
    observed = {CONTRACT: authority}
    parent_sources, worker_before, parent_proof = _parent_proof(root, info, observed)
    _, _, history = _history(root, info, observed)
    inherited = _worker_inheritance(root, info, parent_sources, worker_before, observed)
    directory_binding = _directory_source_binding(root, info, parent_sources, observed)
    census_value = _read(root, CENSUS, CENSUS_PIN)
    observed[CENSUS] = census_value
    census = _module(root, CENSUS, census_value[0])
    database_generated = {
        "trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx" + suffix
        for suffix in ("_selfhost.hex", "_selfhost.manifest.json", "_binding.rs")}
    require(set(census.GENERATED) == set(info["generated_publications"]) | database_generated,
            "dual Node publication exclusion roster differs")
    report_paths = [row["relative_path"] for row in info["actual_parent"]["reports"].values()]
    bound_inputs = sorted(set(info["bound_inputs"]) | set(worker_before) | set(WORKER_METADATA)
                          | set(WORKER_NATIVE_FILES) | set(report_paths))
    names = census.caller_sources(root, info["required_callers"], bound_inputs=bound_inputs)
    require(not set(names).intersection(census.GENERATED), "generated Node publication source cycle")
    before = {name: _read(root, name) for name in names}
    required = set(info["files"]) | set(PREPARED_CAPSULES) | {
        CONTRACT, CURRENT_PROJECTION, CENSUS, *report_paths}
    require(required <= set(before) and all(
        name in before and before[name] == value
        for name, value in observed.items() if not Path(name).is_absolute()),
        "actual census omits a projection, parent or inherited source")
    require({name: _read(root, name) for name in names} == before,
            "complete actual source interval changed")
    require(census.caller_sources(root, info["required_callers"], bound_inputs=bound_inputs) == names,
            "complete actual source inventory changed")
    _interval(root, observed)
    history["store_chain"]["actual_published_parent"] = info["actual_parent"]["source_git_blobs"][STORE]["identity"]
    history["library_chain"]["actual_published_parent"] = info["actual_parent"]["source_git_blobs"][LIBRARY]["identity"]
    return {
        "schema": "trnm.node-initialization-current.merged-source-binding.v3",
        "sources": {name: identity(value[0]) for name, value in before.items()},
        "source_modes": {name: stat.S_IMODE(value[1][2]) for name, value in before.items()},
        "store_chain": history["store_chain"], "library_chain": history["library_chain"],
        "original_tests": history["original_tests"], "actual_parent": info["actual_parent"],
        "historical_projection": history, "actual_parent_proof": parent_proof,
        "inherited_worker_source": inherited, "directory_names29_source_binding": directory_binding,
        "db_metadata_source_transition": directory_binding["db_metadata_source_transition"],
        "source_interval_unchanged": True,
        "whole_node_qualified": False, "production_activation": False,
    }

def pre_census_parent_binding(root=ROOT):
    """Admit the same actual Joint27 parent before the new Rust include exists."""
    root = Path(root)
    executed = Path(__file__).absolute()
    require(_read(executed.parent, executed.name) == _read(root, CURRENT_PROJECTION),
            "executing Names29 projection differs from its actual source")
    info, authority = _contract(root)
    require(BASE_COMMIT is not None and isinstance(info["actual_parent"], dict),
            "Names29 publication awaits the actual published DirectoryJoint27 parent")
    observed = {CONTRACT: authority}
    parent_sources, worker_before, parent_proof = _parent_proof(root, info, observed)
    _history(root, info, observed)
    _worker_inheritance(root, info, parent_sources, worker_before, observed)
    directory_binding = _directory_source_binding(root, info, parent_sources, observed)
    _interval(root, observed)
    return {
        "schema": "trnm.node-directory-names29.pre-census-parent-binding.v1",
        "actual_parent": info["actual_parent"], "actual_parent_proof": parent_proof,
        "db_metadata_source_transition": directory_binding["db_metadata_source_transition"],
        "full_source_census_performed": False, "source_interval_unchanged": True,
        "whole_node_qualified": False, "production_activation": False,
    }


def parent_git_entries_before_census(binding):
    require(binding.get("schema") == "trnm.node-directory-names29.pre-census-parent-binding.v1"
            and binding.get("source_interval_unchanged") is True
            and binding.get("full_source_census_performed") is False,
            "explicit pre-census parent binding required")
    proof = binding["actual_parent_proof"]
    require(proof["schema"] == "trnm.node-directory-names29.actual-directory-joint27-parent-proof.v1"
            and proof["commit"] == binding["actual_parent"]["commit"] == BASE_COMMIT
            and proof["actual_parent_git_check_required"] is True,
            "actual DirectoryJoint27 pre-census Git proof differs")
    return proof["git_entries"]



def parent_git_entries(binding):
    require(binding.get("schema") == "trnm.node-initialization-current.merged-source-binding.v3"
            and binding.get("source_interval_unchanged") is True,
            "actual current binding is required for the Git parent check")
    proof = binding["actual_parent_proof"]
    require(proof["schema"] == "trnm.node-directory-names29.actual-directory-joint27-parent-proof.v1"
            and proof["commit"] == binding["actual_parent"]["commit"] == BASE_COMMIT
            and proof["actual_parent_git_check_required"] is True,
            "actual DirectoryJoint27 Git proof differs")
    return proof["git_entries"]
