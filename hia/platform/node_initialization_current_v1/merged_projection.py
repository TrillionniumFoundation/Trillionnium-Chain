"""Marker-create source binding with an actual published joint17 parent.

The prepared joint17 projection remains explicit historical data. Its exact
reader is used only against a bounded in-memory historical byte view. Current
source bytes and published-parent Git identities remain separate authorities.
Historical views never supply compilation files or a new Worker qualification.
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
CONTRACT = PREFIX + "projection_contract.json"
CONTRACT_PIN = {'bytes': 37508, 'sha256': '01185c2d9b23de565b7e60e28ee4bd0ab01e68cca87d27283362bfb0b89bacc4'}
BASE_COMMIT = None  # Only the actually published joint17 commit may be admitted.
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
CENSUS_PIN = {"bytes": 7238, "sha256": "2bbe4e5762c1c2aad98605b4025d4f3b3338b106653da922528e93b7316be391"}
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
                "worker_source_before", "worker_source_after", "journal_capture", "journal_transition")
PREPARED_CAPSULES = {PREPARED_READER: PREPARED_READER_PIN, PREPARED_CONTRACT: PREPARED_CONTRACT_PIN,
                     PREPARED_WORKER: PREPARED_WORKER_PIN, PREPARED_CENSUS: PREPARED_CENSUS_PIN}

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
    require(CONTRACT_PIN is not None, "marker-create projection contract is not bound")
    raw, frame = _read(root, CONTRACT, CONTRACT_PIN)
    data = json.loads(raw)
    require(data.get("schema") == "trnm.node-initialization-current.exact-projection.v3"
            and data.get("historical_incoming_commit") == HISTORICAL_INCOMING_COMMIT
            and data.get("prepared_joint17_capsules") == PREPARED_CAPSULES
            and set(data.get("files", {})) == {STORE, LIBRARY, BUILD, *REGISTRIES}
            and data.get("historical_bytes_are_compilation_sources") is False,
            "marker-create projection contract differs")
    require(data.get("parent_scope") == {
        "initialization_archive_members": 17, "directory_archive_members": 2,
        "worker_decision_archive_members": 31, "worker_clock_archive_members": 2,
        "node_commands": 44, "node_actual_cargo_artifacts": 6, "node_cli_invocations": 8,
        "node_original_tests_per_profile": 5, "worker_profiles": 9,
        "worker_complete_suites": 27, "worker_actual_images": 36,
        "inherited_journal_repair_cases": 7},
        "published joint17 scope differs")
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
                and parent.get("kind") == "ACTUAL_PUBLISHED_JOINT17"
                and isinstance(parent.get("tree"), str)
                and re.fullmatch("[0-9a-f]{40}", parent["tree"]) is not None
                and isinstance(parent.get("previous_commit"), str)
                and re.fullmatch("[0-9a-f]{40}", parent["previous_commit"]) is not None
                and parent["previous_commit"] not in (BASE_COMMIT, HISTORICAL_INCOMING_COMMIT)
                and set(parent.get("source_git_blobs", {})) == set(data["files"])
                and set(parent.get("reports", {})) == set(REPORT_ROLES),
                "actual published joint17 parent contract differs")
        require(all(isinstance(row.get("published_parent_projection"), dict)
                    for row in data["files"].values())
                and isinstance(data.get("shared_metadata_parent_projections"), dict)
                and set(data["shared_metadata_parent_projections"]) == set(SHARED_METADATA),
                "actual joint17 whole-byte inverses are not bound")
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


def _history(root, info, observed):
    capsules = {name: _read(root, name, pin) for name, pin in PREPARED_CAPSULES.items()}
    current = {name: _read(root, name, row["current"]) for name, row in info["files"].items()}
    observed.update(capsules)
    observed.update(current)
    prepared = {}
    for name, row in info["files"].items():
        require(row["git_mode"] == "100644" and current[name][1][2] & 0o111 == 0,
                "ordinary current source executable mode differs")
        prepared[name] = _project_chain(current[name][0], row["prepared_joint17_projection"])
    old = _module(root, PREPARED_READER, capsules[PREPARED_READER][0])
    saved_read = old._read
    aliases = {
        old.CONTRACT: capsules[PREPARED_CONTRACT],
        old.CENSUS: capsules[PREPARED_CENSUS],
        WORKER_CONTRACT: capsules[PREPARED_WORKER],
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
        _, views, old_proof = old._historical(root)
    finally:
        old._read = saved_read
    require(old_proof["actual_parent"] is None
            and old_proof["historical_bytes_are_compilation_sources"] is False
            and old_proof["source_interval_unchanged"] is True,
            "retained prepared projection was relabelled as a published parent")
    return prepared, views, {
        "schema": "trnm.node-initialization-current.historical-projection.v3",
        "prepared_joint17": {name: identity(raw) for name, raw in prepared.items()},
        "prepared_joint17_is_actual_parent": False,
        "retained_projection": old_proof,
        "original_tests": old_proof["original_tests"],
        "store_chain": {"current": identity(current[STORE][0]), "prepared_joint17": identity(prepared[STORE]),
                        "retained": old_proof["store_chain"]},
        "library_chain": {"current": identity(current[LIBRARY][0]), "prepared_joint17": identity(prepared[LIBRARY]),
                          "retained": old_proof["library_chain"]},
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
    return {"prepared_joint17": prepared, "historical_views": views, "proof": proof}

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
    require(report.get("schema") == "trnm.node-initialization-current.initialization-qualification.v5"
            and report.get("status") == "PASS" and report.get("actual_parent", {}).get("commit") == parent["previous_commit"]
            and report.get("whole_node_qualified") is False and report.get("production_activation") is False
            and report.get("research_targets_executed") == 0
            and report.get("actual_cargo_artifacts") == 6 and report.get("actual_cli_invocations") == 8
            and report.get("original_tests_per_profile") == 5
            and report.get("initialization_archive_members_verified") == 17
            and report.get("directory_archive_members_verified") == 2
            and report.get("full_archive_members_verified") == 19,
            "actual joint17 Node qualification scope differs")
    require(len(report["commands"]) == 44 and all(
        row["returncode"] == 0 and row["timed_out"] is False and row["launch_error"] is None
        for row in report["commands"]), "actual joint17 Node command completion differs")
    require(report["source_before"] == report["source_after"]
            and report["source_modes_before"] == report["source_modes_after"]
            and set(report["source_before"]) == set(report["source_modes_before"]),
            "actual joint17 Node source interval differs")
    for flag in ("node_cleanup_qualified", "node_marker_validation_qualified", "node_path_validation_qualified",
                 "node_guard_validation_qualified", "node_schema_validation_qualified",
                 "node_directory_sync_qualified", "node_marker_metadata_statx_qualified",
                 "node_marker_open_qualified", "node_path_metadata_statx_qualified", "node_owner_lock_qualified"):
        require(report.get(flag) is True, "actual joint17 Node qualification flag differs: " + flag)
    require(set(report["modes"]) == {"default", "selected"}, "actual joint17 Node profiles differ")
    for name, count in (("elf_controls", 50), ("directory_elf_controls", 7)):
        controls = report[name]
        require(controls["status"] == "PASS" and len(controls["cases"]) == count
                and controls["mutants_executed"] == 0, "actual joint17 Node memory controls differ")
    regressions = report["binding_regressions"]
    require(all(regressions[k] == 28 for k in ("tests_started", "tests_finished", "tests_passed"))
            and len(regressions["tests"]) == len(set(regressions["tests"])) == 28,
            "actual joint17 binding regressions differ")

def _worker_parent(report, parent, before, after):
    require(report.get("schema") == "trnm.worker-current-four-profiles-shell-program-consumer.v1"
            and report.get("status") == "PASS" and report.get("parent") == parent["previous_commit"]
            and set(report.get("profiles", {})) == set(MODES)
            and report.get("complete_suite_executions") == 27,
            "actual joint17 Worker qualification scope differs")
    require(all(report.get(key) is False for key in (
        "whole_worker_native", "whole_node_native", "whole_chain_native", "production_activation",
        "package_retirement_accepted", "private_profiles_advertised"))
        and report.get("node_or_research_targets_executed") == 0,
        "actual joint17 Worker qualification exceeds its ordinary scope")
    for flag in ("all_nine_profiles_and_twenty_seven_complete_suites_executed",
                 "all_actual_worker_and_test_images_unchanged", "source_unchanged",
                 "native_inputs_unchanged", "original_deadlines_and_parallel_tests_unchanged"):
        require(report.get(flag) is True, "actual joint17 Worker completion differs: " + flag)
    require(before == after and isinstance(before, dict) and before,
            "actual joint17 Worker source interval differs")
    total, images = 0, {}
    for mode in MODES:
        profile = report["profiles"][mode]
        require(profile["status"] == "PASS" and profile["mode"] == mode
                and set(profile["suites"]) == set(SUITES)
                and profile["strict_clippy"] == {"status": "PASS", "exit_code": 0}
                and len(profile["actual_image_identities"]) == 4,
                "actual joint17 Worker profile differs")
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
                    "actual joint17 complete Worker suite differs")
            total += len(roster)
    require(len(images) == 36 and report["actual_rust_tests"] == total,
            "actual joint17 Worker images or executed test count differs")
    for name in ("branch_comparisons", "configuration_controls", "elf_controls", "workspace_rustfmt"):
        require(report[name]["status"] == "PASS", "actual joint17 Worker controls differ")
    binding = report["original_source_binding"]
    require(binding["schema"] == "trnm.worker-shell-program.parent-source-preservation.v1"
            and binding["parent"] == parent["previous_commit"]
            and binding["decisions_member_count"] == 31
            and binding["ordinary_required_symbols"] == 30 and binding["unit_required_symbols"] == 31
            and binding["prior_thirty_complete_members_unchanged"] is True
            and binding["journal_source_bytes_equal_actual_parent"] is True
            and binding["journal_modified_in_this_cohort"] is False
            and isinstance(binding["journal_repair_tests_inherited_from_parent"], list)
            and len(binding["journal_repair_tests_inherited_from_parent"]) == 7
            and len(set(binding["journal_repair_tests_inherited_from_parent"])) == 7
            and binding["ordinary_consumer_code_modified"] is True
            and binding["functional_equivalence_claim"] is False,
            "actual joint17 shell and inherited journal binding differs")
    return {"profiles": 9, "complete_suites": 27, "actual_images": 36,
            "actual_rust_tests": total, "decision_archive_members": 31,
            "ordinary_required_symbols": 30, "unit_required_symbols": 31,
            "original_source_binding": binding, "used_as_current_qualification": False}

def _parent_proof(root, info, observed):
    parent = info["actual_parent"]
    require(BASE_COMMIT is not None and isinstance(parent, dict),
            "marker-create awaits an actually published joint17 parent")
    refs = parent["reports"]
    raw = {name: _committed_reference(root, ref, observed) for name, ref in refs.items()}
    reports = {name: json.loads(value) for name, value in raw.items()}
    post_raw = _external_reference(parent["source_commit_binding"], observed)
    post = json.loads(post_raw)
    cap = reports["capture"]
    require(post.get("schema") == "trnm.joint17.source-commit.v1" and post.get("status") == "PASS"
            and post.get("commit") == parent["commit"] and post.get("tree") == parent["tree"]
            and post.get("parent") == parent["previous_commit"]
            and post["qualified_capture"]["identity"] == identity(raw["capture"]),
            "actual joint17 source-commit evidence differs")
    for key in ("all_qualified_sources_match_committed_blobs", "all_source_physical_modes_match_capture",
                "original_hooks_enabled"):
        require(post.get(key) is True, "actual joint17 commit proof differs: " + key)
    for key in ("execution_source_index_modified", "historical_reports_relabelled", "tests_reexecuted"):
        require(post.get(key) is False, "actual joint17 commit rewrote an execution or history")
    require(cap.get("schema") == "trnm.joint17.qualification-capture.v1" and cap.get("status") == "PASS"
            and cap.get("base") == parent["previous_commit"]
            and cap.get("source_bytes_and_modes_captured") is True
            and all(cap.get(k) is False for k in ("source_index_modified", "tests_reexecuted", "historical_reports_relabelled"))
            and post["sources"] == cap["sources"]
            and post["qualified_source_count"] == len(cap["sources"]),
            "actual joint17 capture/source-commit connection differs")
    sources = _source_rows(cap["sources"])
    facts = cap["facts"]
    require(facts["captured_source_count"] == len(sources)
            and facts["node_commands"] == 44 and facts["node_actual_cargo_executables"] == 6
            and facts["node_cli_invocations"] == 8 and facts["node_original_tests_per_profile"] == 5
            and facts["node_archive_members"] == {"initialization": 17, "directory_sync": 2}
            and facts["worker_profiles"] == 9 and facts["worker_complete_suites"] == 27
            and facts["worker_actual_final_images"] == 36, "actual joint17 capture counts differ")
    cap_directory = Path(refs["capture"]["relative_path"]).parent
    require(post["publication_identities"][refs["capture"]["relative_path"]] == identity(raw["capture"]),
            "committed joint17 capture publication identity differs")
    for role in ("node_qualification", "worker_qualification", "worker_source_before", "worker_source_after"):
        row = _report_role(cap, role, refs[role], raw[role])
        require(refs[role]["relative_path"] == (cap_directory / row["filename"]).as_posix()
                and post["publication_identities"][refs[role]["relative_path"]] == identity(raw[role]),
                "actual joint17 committed original report differs")
    _node_parent(reports["node_qualification"], parent)
    node = reports["node_qualification"]
    require(facts["node_source_count"] == len(node["source_after"]),
            "actual joint17 Node source count differs from its capture")
    for name, wanted in node["source_after"].items():
        _valid_identity(wanted)
        require(name in sources and {k: sources[name][k] for k in ("bytes", "sha256")} == wanted
                and sources[name]["posix_mode"] == node["source_modes_after"][name],
                "actual joint17 Node source is not its committed captured source")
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
            "joint17 captured Worker source evidence differs")
    retained = cap["retained_published_parent"]
    journal = reports["journal_capture"]
    transition = reports["journal_transition"]
    require(retained["schema"] == "trnm.joint17.retained-published-parent.v1"
            and retained["parent"] == parent["previous_commit"]
            and retained["predecessor"] == HISTORICAL_INCOMING_COMMIT
            and retained["qualified_capture"]["identity"] == identity(raw["journal_capture"])
            and retained["original_history_bytes_preserved"] is True
            and retained["prior_qualification_used_as_current"] is False,
            "joint17 does not retain the actual journal-repair ancestor")
    row = _report_role(cap, "published_parent_qualified_capture", refs["journal_capture"], raw["journal_capture"])
    require(refs["journal_capture"]["relative_path"] == (cap_directory / row["filename"]).as_posix()
            and post["publication_identities"][refs["journal_capture"]["relative_path"]] == identity(raw["journal_capture"]),
            "joint17 committed journal capture differs")
    require(journal.get("schema") == "trnm.remote808.qualification-capture.v1"
            and journal.get("status") == "PASS" and journal.get("base") == HISTORICAL_INCOMING_COMMIT
            and journal.get("source_bytes_and_modes_captured") is True
            and journal.get("source_index_modified") is False and journal.get("historical_reports_relabelled") is False
            and transition.get("schema") == "trnm.worker-journal.repair-source-transition.v1"
            and transition.get("status") == "SOURCE_TRANSITION_APPLIED_NOT_QUALIFIED"
            and transition.get("base") == HISTORICAL_INCOMING_COMMIT
            and transition.get("ordinary_consumer_code_modified") is True
            and transition.get("functional_equivalence_claim") is False,
            "actual journal ancestor was relabelled or changed")
    _report_role(journal, "journal_source_transition", refs["journal_transition"], raw["journal_transition"])
    journal_name = "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
    require(journal_name in sources and journal_name in before
            and before[journal_name] == {"bytes": 42158, "sha256": "d21b7835b49726447edbe40295663e40a314fb52ad967ad3f90b1fdf52814c15"}
            and {k: journal["sources"][journal_name][k] for k in ("bytes", "sha256")} == before[journal_name],
            "joint17 did not inherit the exact repaired journal")
    git_entries = {name: {"git_mode": row["mode"], "blob": row["blob"]} for name, row in sources.items()}
    for name, ref in refs.items():
        entry = {"git_mode": ref["mode"], "blob": ref["blob"]}
        require(ref["relative_path"] not in git_entries or git_entries[ref["relative_path"]] == entry,
                "committed parent reference collides with a source")
        git_entries[ref["relative_path"]] = entry
    for name, row in info["files"].items():
        current = _read(root, name, row["current"])
        observed[name] = current
        recovered = _project_chain(current[0], row["published_parent_projection"])
        entry = parent["source_git_blobs"][name]
        require(set(entry) == {"identity", "blob", "git_mode"}
                and entry["identity"] == identity(recovered)
                and entry["blob"] == _blob(recovered) and entry["git_mode"] == "100644"
                and {k: sources[name][k] for k in ("bytes", "sha256")} == identity(recovered)
                and sources[name]["blob"] == entry["blob"] and sources[name]["mode"] == entry["git_mode"],
                "complete current-to-published-joint17 inverse differs")
    return sources, before, {
        "schema": "trnm.node-marker-create.actual-joint17-parent-proof.v1",
        "commit": parent["commit"], "tree": parent["tree"], "previous_commit": parent["previous_commit"],
        "source_commit_binding": parent["source_commit_binding"], "committed_reports": refs,
        "source_count": len(sources), "git_entries": git_entries, "worker_scope": worker,
        "node_scope": info["parent_scope"], "journal_ancestor": retained,
        "historical_reports_relabelled": False, "used_as_current_qualification": False,
        "actual_parent_git_check_required": True,
    }

def _worker_inheritance(root, info, parent_sources, worker_before, observed):
    require(set(WORKER_METADATA) | set(WORKER_NATIVE_FILES) <= set(parent_sources),
            "actual joint17 capture omits a Worker publication")
    allowed = set(WORKER_METADATA) | set(SHARED_METADATA)
    refresh = {}
    for name, wanted in worker_before.items():
        value = _read(root, name)
        require(name not in observed or observed[name] == value, "Worker inherited source interval differs")
        observed[name] = value
        parent_row = parent_sources[name]
        require(stat.S_IMODE(value[1][2]) == parent_row["posix_mode"],
                "inherited Worker source physical mode differs: " + name)
        if identity(value[0]) != wanted:
            require(name in allowed, "Marker19 changed an inherited Worker input: " + name)
            refresh[name] = {"before": wanted, "after": identity(value[0])}
    for name in WORKER_NATIVE_FILES:
        value = _read(root, name)
        require(identity(value[0]) == {k: parent_sources[name][k] for k in ("bytes", "sha256")}
                and _blob(value[0]) == parent_sources[name]["blob"]
                and stat.S_IMODE(value[1][2]) == parent_sources[name]["posix_mode"],
                "actual joint17 Worker native or linker bytes changed")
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
                "shared metadata does not recover its exact published joint17 source")
        observed[name] = value
    return {"schema": "trnm.node-marker-create.inherited-worker-source.v1",
            "published_parent": info["actual_parent"]["commit"], "source_count": len(worker_before),
            "worker_executable_sources_unchanged": True, "native_and_linker_paths": list(WORKER_NATIVE_FILES),
            "eight_native_and_linker_bytes_unchanged": True, "source_bound_metadata_changes": refresh,
            "shared_metadata_whole_byte_inverses": list(SHARED_METADATA),
            "worker_decision_archive_members": 31, "worker_clock_archive_members": 2,
            "product_suite_scope": 27, "new_worker_qualification_claimed": False,
            "inherited_journal_cases_counted_again": False}

def current_binding(root=ROOT):
    root = Path(root)
    info, authority = _contract(root)
    require(BASE_COMMIT is not None and isinstance(info["actual_parent"], dict),
            "marker-create publication awaits the actual published joint17 parent")
    observed = {CONTRACT: authority}
    parent_sources, worker_before, parent_proof = _parent_proof(root, info, observed)
    _, _, history = _history(root, info, observed)
    inherited = _worker_inheritance(root, info, parent_sources, worker_before, observed)
    census_value = _read(root, CENSUS, CENSUS_PIN)
    observed[CENSUS] = census_value
    census = _module(root, CENSUS, census_value[0])
    require(set(census.GENERATED) == set(info["generated_publications"]),
            "dual Node publication exclusion roster differs")
    report_paths = [row["relative_path"] for row in info["actual_parent"]["reports"].values()]
    bound_inputs = sorted(set(info["bound_inputs"]) | set(worker_before) | set(WORKER_METADATA)
                          | set(WORKER_NATIVE_FILES) | set(report_paths))
    names = census.caller_sources(root, info["required_callers"], bound_inputs=bound_inputs)
    require(not set(names).intersection(census.GENERATED), "generated Node publication source cycle")
    before = {name: _read(root, name) for name in names}
    required = set(info["files"]) | set(PREPARED_CAPSULES) | {
        CONTRACT, PREFIX + "merged_projection.py", CENSUS, *report_paths}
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
        "inherited_worker_source": inherited, "source_interval_unchanged": True,
        "whole_node_qualified": False, "production_activation": False,
    }

def parent_git_entries(binding):
    require(binding.get("schema") == "trnm.node-initialization-current.merged-source-binding.v3"
            and binding.get("source_interval_unchanged") is True,
            "actual current binding is required for the Git parent check")
    proof = binding["actual_parent_proof"]
    require(proof["schema"] == "trnm.node-marker-create.actual-joint17-parent-proof.v1"
            and proof["commit"] == binding["actual_parent"]["commit"] == BASE_COMMIT
            and proof["actual_parent_git_check_required"] is True,
            "actual joint17 Git proof differs")
    return proof["git_entries"]
