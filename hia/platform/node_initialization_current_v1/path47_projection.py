"""Actual path47 sources with a separately admitted published Owner35 parent.
Complete Owner35 and nested Names29 inverse views remain historical; every current
census and archive binds actual path47 bytes. This module executes no product.
"""
from __future__ import annotations
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import stat
import sys
import threading
ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_initialization_current_v1/"
CONTRACT = PREFIX + "path47_parent_contract.json"
CURRENT_PROJECTION = PREFIX + "path47_projection.py"
CONTRACT_PIN = {'bytes': 7341, 'sha256': '890fd629075b385d1284547bde08946868fce1928b074177a74661977f355a0d'}
BASE_COMMIT = None
NAMES_PROJECTION = "hia/platform/node_directory_names29_v1/merged_projection.py"
NAMES_SOURCE = PREFIX + "directory_names29_source.py"
NAMES_QUALIFICATION = PREFIX + "directory_names29_qualification.py"
DATABASE_SOURCE = PREFIX + "db_metadata_source.py"
OWNER_SOURCE = PREFIX + "owner_metadata_source.py"
OWNER_PROJECTION = PREFIX + "owner35_projection.py"
PATH_SOURCE = PREFIX + "path_primitives_source.py"
CENSUS = PREFIX + "source_census.py"
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
BUILD = "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs"
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
GENERATED = tuple(NATIVE + name + suffix for name in (
    "node_init_io", "node_directory_sync", "node_db_metadata_statx", "node_owner_metadata_statx",
    "node_path_primitives")
    for suffix in ("_selfhost.hex", "_selfhost.manifest.json", "_binding.rs"))
PARENT_GENERATED = GENERATED[:12]
CHANGED = {STORE, LIBRARY, BUILD, CENSUS}
OPAQUE = "config/pon/pq-cross-branch-corpus-v1.json"
INVERSE_SOURCES = CHANGED | {OPAQUE}
REPORT_ROLES = ("capture", "node_qualification", "worker_qualification",
                "worker_source_before", "worker_source_after")
_LOCK = threading.RLock()

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def _blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def _frame(st):
    return tuple(getattr(st, key) for key in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))

def _read(root, name, expected=None):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root
            and isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts,
            "path47 canonical root and relative source required")
    path = root / name
    require(path.resolve() == path, "path47 source is linked")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "path47 source must be one regular file")
    raw = path.read_bytes()
    require(_frame(path.lstat()) == _frame(before), "path47 source changed while reading")
    if expected is not None:
        require(identity(raw) == expected, "path47 source identity differs: " + name)
    return raw, _frame(before)

def _external(reference):
    require(isinstance(reference, dict) and set(reference) == {"path", "identity"},
            "path47 external reference shape differs")
    path = Path(reference["path"])
    require(path.is_absolute(), "path47 external source path is relative")
    return _read(path.parent, path.name, reference["identity"])

def _load(root, name, raw=None):
    before = _read(root, name)
    if raw is not None:
        require(raw == before[0], "path47 loaded source differs from its file")
    spec = importlib.util.spec_from_file_location("_path47_" + name.replace("/", "_"), Path(root) / name)
    module = importlib.util.module_from_spec(spec)
    with _LOCK:
        saved = list(sys.path)
        try:
            sys.path.insert(0, str(Path(root) / PREFIX))
            exec(compile(before[0], str(Path(root) / name), "exec"), module.__dict__)
        finally:
            sys.path[:] = saved
    require(_read(root, name) == before, "path47 imported source changed")
    return module


def _contract(root, require_parent=True):
    require(CONTRACT_PIN is not None, "path47 parent contract is not pinned")
    raw, frame = _read(root, CONTRACT, CONTRACT_PIN)
    value = json.loads(raw)
    require(value.get("schema") == "trnm.node-path47.actual-owner35-parent-contract.v1"
            and value.get("generated_publications") == list(GENERATED)
            and value.get("current_archive_members") == {
                "initialization": 29, "directory_sync": 2,
                "database_metadata": 2, "owner_metadata": 2, "path_primitives": 12}
            and value.get("parent_archive_members") == {
                "initialization": 29, "directory_sync": 2, "database_metadata": 2, "owner_metadata": 2}
            and value.get("original_node_commands") == 44
            and value.get("original_binding_tests") == 52
            and value.get("worker_scope") == {"profiles": 9, "complete_suites": 27, "actual_images": 36}
            and value.get("old_qualification_used_as_current") is False
            and value.get("whole_node_qualified") is False,
            "path47 contract scope differs")
    parent = value.get("actual_parent")
    if parent is None:
        require(BASE_COMMIT is None and value.get("source_changes") is None,
                "path47 pending definition invents an actual parent")
        require(not require_parent, "path47 awaits the actual pushed Owner35 parent")
    else:
        require(isinstance(parent, dict) and parent.get("kind") == "ACTUAL_PUBLISHED_OWNER35"
                and isinstance(BASE_COMMIT, str) and re.fullmatch("[0-9a-f]{40}", BASE_COMMIT) is not None
                and parent.get("commit") == BASE_COMMIT
                and re.fullmatch("[0-9a-f]{40}", parent.get("tree", "")) is not None
                and re.fullmatch("[0-9a-f]{40}", parent.get("previous_commit", "")) is not None
                and len({parent["commit"], parent["previous_commit"],
                         "8089632b9307882fdade69e20d951bcdcf6d3d15"}) == 3
                and set(parent.get("reports", {})) == set(REPORT_ROLES)
                and isinstance(value.get("source_changes"), dict)
                and INVERSE_SOURCES == set(value["source_changes"]),
                "path47 actual Owner35 parent differs")
    return value, (raw, frame)

def _source_rows(rows):
    require(isinstance(rows, dict) and rows, "path47 parent source map is empty")
    for name, row in rows.items():
        require(Path(name).as_posix() == name and not Path(name).is_absolute()
                and ".." not in Path(name).parts
                and set(row) == {"bytes", "sha256", "mode", "blob", "posix_mode"}
                and type(row["bytes"]) is int and row["bytes"] >= 0
                and re.fullmatch("[0-9a-f]{64}", row["sha256"]) is not None
                and re.fullmatch("[0-9a-f]{40}", row["blob"]) is not None
                and type(row["posix_mode"]) is int and 0 <= row["posix_mode"] <= 0o7777
                and row["mode"] == ("100755" if row["posix_mode"] & 0o111 else "100644"),
                "path47 parent source row differs: " + name)
    return rows

def _report(root, row, observed):
    require(set(row) == {"relative_path", "identity", "blob", "mode"}
            and row["mode"] == "100644", "path47 committed report reference differs")
    value = _read(root, row["relative_path"], row["identity"])
    require(stat.S_IMODE(value[1][2]) == 0o644 and _blob(value[0]) == row["blob"],
            "path47 committed report bytes or mode differ")
    observed[row["relative_path"]] = value
    return value[0]

def _interval(root, observed):
    require(all(_read(root, name) == value for name, value in observed.items()),
            "path47 current input interval changed")

def _path(root):
    module = _load(root, PATH_SOURCE)
    proof = module.consumer_binding(root)
    require(proof["complete_source_inverses_verified"] is True
            and proof["store_layer_order"] == ["owner35", "path_canonicalize"]
            and len(proof["sources"]) == 49
            and set(proof["recovered_owner35_sources"]) == CHANGED
            and proof["path_archive_members"] == 12
            and proof["ordinary_canonicalize_routes"] == 1
            and proof["generic_cwd_callback_routes"] == 1
            and proof["default_and_nonordinary_routes_preserved"] is True
            and proof["source_view_is_git_parent"] is False
            and proof["actual_parent_admitted_here"] is False,
            "path47 complete production inverse differs")
    return module, proof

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


class Owner35View:
    """Exact published-owner view recovered from the four complete path inverses."""
    def __init__(self, root, parent_sources):
        self.root = Path(root)
        self.parent_sources = parent_sources
        self.info, _ = _contract(root)
        self.path, self.path_proof = _path(root)
        self.observed = {}
        self.modules = {}
        self.reader = self.load(OWNER_PROJECTION)

    def actual(self, name):
        value = _read(self.root, name)
        require(name not in self.observed or self.observed[name] == value,
                "path47 inverse-view actual interval differs")
        self.observed[name] = value
        return value

    def read(self, view_root, name, expected=None):
        require(Path(view_root) == self.root, "owner35 inverse reader escaped its root")
        raw, frame = self.actual(name)
        if name in INVERSE_SOURCES:
            raw = _recover_change(self.root, name, raw, self.info, self.path)
            parent = self.parent_sources[name]
            require(identity(raw) == {k: parent[k] for k in ("bytes", "sha256")}
                    and _blob(raw) == parent["blob"]
                    and stat.S_IMODE(frame[2]) == parent["posix_mode"],
                    "path47 inverse differs from the actually published owner35 blob")
        if expected is not None:
            require(identity(raw) == expected, "retained owner35 view pin differs: " + name)
        return raw, frame

    def load(self, name, *, fresh=False):
        if not fresh and name in self.modules:
            return self.modules[name]
        raw, frame = self.actual(name)
        row = self.parent_sources[name]
        require(identity(raw) == {k: row[k] for k in ("bytes", "sha256")}
                and _blob(raw) == row["blob"] and stat.S_IMODE(frame[2]) == row["posix_mode"],
                "retained owner35 module is not its actual committed source: " + name)
        module = _load(self.root, name, raw)
        if not fresh:
            self.modules[name] = module
        if name in (DATABASE_SOURCE, OWNER_SOURCE):
            original = module.read
            def read_source(root, relative, mode=0o644):
                require(Path(root) == self.root, "retained consumer view escaped its root")
                value = original(root, relative, mode)
                require(value == self.actual(relative), "retained source actual read interval differs")
                return self.read(root, relative)
            module.read = read_source
        elif name == NAMES_SOURCE:
            original = module.regular
            def read_names(path, mode=0o644):
                path = Path(path)
                try:
                    relative = path.relative_to(self.root).as_posix()
                except ValueError as error:
                    raise ValueError("Names source inverse view escaped its root") from error
                raw = original(path, mode)
                require(raw == self.actual(relative)[0], "Names source actual interval differs")
                return self.read(self.root, relative)[0]
            module.regular = read_names
            module.database_source = lambda root=self.root: self.load(DATABASE_SOURCE, fresh=fresh)
        elif name == NAMES_QUALIFICATION:
            module.source = self.load(NAMES_SOURCE, fresh=fresh)
            module.parent_source = self.load(PREFIX + "directory_joint27_source.py", fresh=fresh)
        elif name == NAMES_PROJECTION:
            original_module = module._module
            def load_names_retained(root, relative, raw):
                require(Path(root) == self.root, "retained Names projection escaped its root")
                if relative in (DATABASE_SOURCE, NAMES_SOURCE, NAMES_QUALIFICATION):
                    require(raw == self.actual(relative)[0], "retained Names module bytes differ")
                    return self.load(relative, fresh=fresh)
                return original_module(root, relative, raw)
            module._read = self.read
            module._module = load_names_retained
        elif name == OWNER_PROJECTION:
            original_read = module._read
            def read_owner(root, relative, expected=None):
                if Path(root) == self.root:
                    return self.read(root, relative, expected)
                return original_read(root, relative, expected)
            def load_owner_retained(root, relative, raw=None):
                require(Path(root) == self.root, "retained owner35 module escaped its root")
                if raw is not None:
                    require(raw == self.read(root, relative)[0], "retained owner35 module bytes differ")
                # Each nested Names29View may mutate its aliases; retain the
                # original loader's independent module lifetime per request.
                return self.load(relative, fresh=True)
            module._read = read_owner
            module._load = load_owner_retained
        return module

    def check(self):
        _interval(self.root, self.observed)
        require(self.path.consumer_binding(self.root) == self.path_proof,
                "path47 source proof changed across retained reading")

    def historical(self):
        result = self.reader.historical_projection(self.root)
        self.check()
        require(result["proof"]["historical_bytes_are_compilation_sources"] is False,
                "owner35 historical projection became a compilation source")
        return result

def _parent_documents(root, info, observed):
    parent = info["actual_parent"]
    raw = {name: _report(root, ref, observed) for name, ref in parent["reports"].items()}
    reports = {name: json.loads(value) for name, value in raw.items()}
    post_raw, post_frame = _external(parent["source_commit_binding"])
    post = json.loads(post_raw)
    cap = reports["capture"]
    require(post.get("schema") == "trnm.owner35.source-commit.v1"
            and post.get("status") == "PASS"
            and post.get("commit") == parent["commit"] and post.get("tree") == parent["tree"]
            and post.get("parent") == parent["previous_commit"]
            and post["qualified_capture"]["identity"] == identity(raw["capture"])
            and cap.get("schema") == "trnm.owner35.qualification-capture.v1"
            and cap.get("status") == "PASS" and cap.get("base") == parent["previous_commit"]
            and cap.get("source_bytes_and_modes_captured") is True
            and post["sources"] == cap["sources"]
            and post["qualified_source_count"] == len(cap["sources"])
            and cap["open_global_gates"] == 9 and cap["retired_packages"] == 0,
            "actual Owner35 capture/source-commit connection differs")
    for key in ("all_qualified_sources_match_committed_blobs",
                "all_source_physical_modes_match_capture", "original_hooks_enabled"):
        require(post.get(key) is True, "actual Owner35 publication gate differs: " + key)
    for key in ("execution_source_index_modified", "historical_reports_relabelled", "tests_reexecuted"):
        require(post.get(key) is False, "actual Owner35 publication scope differs: " + key)
    for key in ("source_index_modified", "historical_reports_relabelled", "tests_reexecuted"):
        require(cap.get(key) is False, "actual Owner35 capture scope differs: " + key)
    sources = _source_rows(cap["sources"])
    directory = Path(parent["reports"]["capture"]["relative_path"]).parent
    require(post["publication_identities"][parent["reports"]["capture"]["relative_path"]]
            == identity(raw["capture"]), "Owner35 committed capture identity differs")
    names = [row["filename"] for row in cap["original_reports"].values()]
    require(len(names) == len(set(names)), "Owner35 original report names collide")
    for role in REPORT_ROLES[1:]:
        row = cap["original_reports"][role]
        ref = parent["reports"][role]
        require(row["original_bytes_preserved"] is True
                and row["original"]["identity"] == row["captured"]["identity"] == identity(raw[role])
                and Path(row["filename"]).name == row["filename"]
                and ref["relative_path"] == (directory / row["filename"]).as_posix()
                and post["publication_identities"][ref["relative_path"]] == identity(raw[role]),
                "actual Owner35 original report link differs: " + role)
    require(_external(parent["source_commit_binding"]) == (post_raw, post_frame),
            "Owner35 source-commit reference changed")
    return sources, reports, raw, post


MODES = ("default", "feature-unselected", "task-lock", "ack", "log-and-ack",
         "ingress", "four-combined", "decisions", "all-current")
SUITES = ("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio")
JOURNAL_TESTS = ('worker_journal::task_identity_optimistic_commit_tests::blocked_data_sync_allows_a_later_commit_and_recomputes_the_stale_identity', 'worker_journal::task_identity_optimistic_commit_tests::failed_data_sync_leaves_absent_or_existing_state_unchanged', 'worker_journal::task_identity_optimistic_commit_tests::directory_sync_error_retains_the_published_target_and_releases_ownership', 'worker_journal::task_identity_optimistic_commit_tests::replaced_snapshot_lock_inode_is_refused_before_publication', 'worker_journal::task_identity_optimistic_commit_tests::state_recheck_requires_exact_bytes_and_the_original_inode', 'worker_journal::task_identity_optimistic_commit_tests::prepublication_cleanup_does_not_unlink_a_replacement_temporary', 'worker_journal::task_identity_optimistic_commit_tests::one_wait_budget_spans_acquisitions_rechecks_and_every_conflict_retry')

def _valid_identity(value):
    require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] >= 0
            and isinstance(value["sha256"], str)
            and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
            "source identity shape differs")
    return value

def _node_parent(report, parent):
    require(report.get("schema") == "trnm.node-initialization-current.initialization-qualification.v11"
            and report.get("status") == "PASS" and report.get("actual_parent", {}).get("commit") == parent["previous_commit"]
            and report.get("whole_node_qualified") is False and report.get("production_activation") is False
            and report.get("research_targets_executed") == 0
            and report.get("actual_cargo_artifacts") == 6 and report.get("actual_cli_invocations") == 8
            and report.get("original_tests_per_profile") == 5
            and report.get("initialization_archive_members_verified") == 29
            and report.get("directory_archive_members_verified") == 2
            and report.get("database_metadata_archive_members_verified") == 2
            and report.get("owner_metadata_archive_members_verified") == 2
            and report.get("full_archive_members_verified") == 35,
            "actual Owner35 Node qualification scope differs")
    require(len(report["commands"]) == 44 and all(
        row["returncode"] == 0 and row["timed_out"] is False and row["launch_error"] is None
        for row in report["commands"]), "actual Owner35 Node command completion differs")
    require(report["source_before"] == report["source_after"]
            and report["source_modes_before"] == report["source_modes_after"]
            and set(report["source_before"]) == set(report["source_modes_before"]),
            "actual Owner35 Node source interval differs")
    for flag in ("node_cleanup_qualified", "node_marker_validation_qualified", "node_path_validation_qualified",
                 "node_guard_validation_qualified", "node_schema_validation_qualified",
                 "node_directory_sync_qualified", "node_marker_metadata_statx_qualified",
                 "node_marker_open_qualified", "node_path_metadata_statx_qualified", "node_owner_lock_qualified",
                 "node_marker_create_qualified", "node_path_exists_qualified",
                 "node_directory_permissions_qualified", "node_directory_create_all_qualified",
                 "node_directory_metadata_statx_qualified", "node_directory_names_qualified",
                 "node_db_metadata_statx_qualified", "node_owner_metadata_statx_qualified"):
        require(report.get(flag) is True, "actual Owner35 Node qualification flag differs: " + flag)
    require(set(report["modes"]) == {"default", "selected"}, "actual Owner35 Node profiles differ")
    for name, count in (("elf_controls", 92), ("directory_elf_controls", 7),
                        ("database_metadata_elf_controls", 7), ("owner_metadata_elf_controls", 7)):
        controls = report[name]
        require(controls["status"] == "PASS" and len(controls["cases"]) == count
                and controls["mutants_executed"] == 0, "actual Owner35 Node memory controls differ")
    regressions = report["binding_regressions"]
    require(all(regressions[k] == 52 for k in ("tests_started", "tests_finished", "tests_passed"))
            and len(regressions["tests"]) == len(set(regressions["tests"])) == 52,
            "actual Owner35 binding regressions differ")

def _worker_parent(report, parent, before, after):
    require(report.get("schema") == "trnm.worker-current-inherited-shell-program-consumer.v5"
            and report.get("status") == "PASS" and report.get("parent") == parent["previous_commit"]
            and set(report.get("profiles", {})) == set(MODES)
            and report.get("complete_suite_executions") == 27,
            "actual Owner35 Worker qualification scope differs")
    require(all(report.get(key) is False for key in (
        "whole_worker_native", "whole_node_native", "whole_chain_native", "production_activation",
        "package_retirement_accepted", "private_profiles_advertised"))
        and report.get("node_or_research_targets_executed") == 0,
        "actual Owner35 Worker qualification exceeds its ordinary scope")
    for flag in ("all_nine_profiles_and_twenty_seven_complete_suites_executed",
                 "all_actual_worker_and_test_images_unchanged", "source_unchanged",
                 "native_inputs_unchanged", "original_deadlines_and_parallel_tests_unchanged"):
        require(report.get(flag) is True, "actual Owner35 Worker completion differs: " + flag)
    require(before == after and isinstance(before, dict) and before,
            "actual Owner35 Worker source interval differs")
    total, images = 0, {}
    for mode in MODES:
        profile = report["profiles"][mode]
        require(profile["status"] == "PASS" and profile["mode"] == mode
                and set(profile["suites"]) == set(SUITES)
                and profile["strict_clippy"] == {"status": "PASS", "exit_code": 0}
                and len(profile["actual_image_identities"]) == 4,
                "actual Owner35 Worker profile differs")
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
                    "actual Owner35 complete Worker suite differs")
            total += len(roster)
    require(len(images) == 36 and report["actual_rust_tests"] == total,
            "actual Owner35 Worker images or executed test count differs")
    for name in ("branch_comparisons", "configuration_controls", "elf_controls", "workspace_rustfmt"):
        require(report[name]["status"] == "PASS", "actual Owner35 Worker controls differ")
    binding = report["original_source_binding"]
    require(binding["schema"] == "trnm.worker-inherited-shell.parent-source-preservation.v5"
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
            and binding["actual_directory_names29_inherited_v1_v2_v3_v4_support_unchanged"] is True
            and len(binding["retained_parent_support"]) == 20,
            "actual Owner35 inherited shell and journal binding differs")
    require(set(JOURNAL_TESTS) <= set(report["profiles"]["default"]["suites"]["trnm-worker-agent"]["roster"]),
            "actual Owner35 omitted inherited journal tests")
    return {"profiles": 9, "complete_suites": 27, "actual_images": 36,
            "actual_rust_tests": total, "decision_archive_members": 31,
            "ordinary_required_symbols": 30, "unit_required_symbols": 31,
            "original_source_binding": binding, "used_as_current_qualification": False}



def _context(root, info, observed):
    sources, reports, raw, post = _parent_documents(root, info, observed)
    view = Owner35View(root, sources)
    parent = info["actual_parent"]
    _node_parent(reports["node_qualification"], parent)
    worker = _worker_parent(reports["worker_qualification"], parent,
                            reports["worker_source_before"], reports["worker_source_after"])
    facts = reports["capture"]["facts"]
    require(facts["captured_source_count"] == len(sources)
            and facts["node_archive_members"] == info["parent_archive_members"],
            "Owner35 captured archive/source scope differs")
    for key, expected in (
            ("node_commands", 44), ("node_actual_cargo_executables", 6),
            ("node_cli_invocations", 8), ("node_original_tests_per_profile", 5),
            ("worker_profiles", 9), ("worker_complete_suites", 27),
            ("worker_actual_final_images", 36)):
        require(facts[key] == expected, "Owner35 captured product scope differs: " + key)
    node = reports["node_qualification"]
    require(facts["node_source_count"] == len(node["source_after"]),
            "Owner35 Node source count differs")
    for name, wanted in node["source_after"].items():
        row = sources[name]
        require(wanted == {k: row[k] for k in ("bytes", "sha256")}
                and row["posix_mode"] == node["source_modes_after"][name],
                "Owner35 qualified Node source is outside its capture")
    worker_before = reports["worker_source_before"]
    require(facts["worker_source_count"] == len(worker_before)
            and facts["worker_actual_rust_tests"] == worker["actual_rust_tests"],
            "Owner35 qualified Worker source/test count differs")
    for name, wanted in worker_before.items():
        require(wanted == {k: sources[name][k] for k in ("bytes", "sha256")},
                "Names29 Worker input is outside its captured sources")
    retained_info, retained_authority = view.reader._contract(Path(root))
    require(retained_info["actual_parent"]["commit"] == parent["previous_commit"]
            and view.reader.BASE_COMMIT == parent["previous_commit"],
            "retained Owner35 reader does not bind its actual Names29 parent")
    retained_observed = {view.reader.CONTRACT: retained_authority}
    _, _, ancestor = view.reader._parent_proof(Path(root), retained_info, retained_observed)
    retained = reports["capture"]["retained_published_parent"]
    require(retained["schema"] == "trnm.owner35.retained-published-parent.v1"
            and retained["parent"] == parent["previous_commit"]
            and retained["qualified_capture"]["identity"] ==
                retained_info["actual_parent"]["reports"]["capture"]["identity"]
            and retained["original_history_bytes_preserved"] is True
            and retained["prior_qualification_used_as_current"] is False,
            "Owner35 actual Names29 and complete ancestor history differ")
    old_history = view.historical()
    retained_owner = view.reader.owner_metadata_consumer_binding(Path(root))
    retained_names = view.reader.names_consumer_binding(Path(root))
    retained_database = view.reader.database_consumer_binding(Path(root))
    require(retained_owner == node["owner_metadata_consumer_binding"]
            and retained_names == node["directory_names_consumer_binding"]
            and retained_database == node["db_metadata_consumer_binding"]
            and len(retained_owner["sources"]) == 15
            and len(retained_names["sources"]) == 82
            and len(retained_database["sources"]) == 30,
            "complete retained owner35 consumer source bindings differ")
    for name, row in view.path_proof["recovered_owner35_sources"].items():
        expected = sources[name]
        require(row == {**{k: expected[k] for k in ("bytes", "sha256")}, "mode": expected["posix_mode"]},
                "path47 recovered source does not equal its actual Owner35 capture")
    for name in CHANGED:
        expected = sources[name]
        require(info["source_changes"][name] == {
            "before": {k: expected[k] for k in ("bytes", "sha256")},
            "after": view.path_proof["sources"][name],
            "mode": expected["posix_mode"], "path_inverse": True},
            "path47 actual-parent source inverse authority differs")
    publications = parent["publications"]
    require(set(publications) == {Path(name).name for name in PARENT_GENERATED},
            "Owner35 parent must bind its twelve actual generated metadata files")
    for name in PARENT_GENERATED:
        row = sources[name]
        require(publications[Path(name).name] == {
            "bytes": row["bytes"], "sha256": row["sha256"],
            "blob": row["blob"], "git_mode": row["mode"]},
            "Owner35 parent metadata differs from its capture")
    git_entries = {name: {"git_mode": row["mode"], "blob": row["blob"]}
                   for name, row in sources.items()}
    for row in parent["reports"].values():
        entry = {"git_mode": row["mode"], "blob": row["blob"]}
        require(row["relative_path"] not in git_entries
                or git_entries[row["relative_path"]] == entry, "Owner35 report/source collision")
        git_entries[row["relative_path"]] = entry
    view.check()
    proof = {
        "schema": "trnm.node-path47.actual-owner35-parent-proof.v1",
        "commit": parent["commit"], "tree": parent["tree"],
        "previous_commit": parent["previous_commit"],
        "source_commit_binding": parent["source_commit_binding"],
        "committed_reports": parent["reports"], "source_count": len(sources),
        "git_entries": git_entries, "node_scope": info["parent_archive_members"],
        "worker_scope": worker, "retained_owner35_names29_ancestor": ancestor,
        "retained_owner35_source_proof": retained_owner,
        "retained_owner35_names_source_proof": retained_names,
        "retained_owner35_database_source_proof": retained_database,
        "historical_reports_relabelled": False, "used_as_current_qualification": False,
        "actual_parent_git_check_required": True}
    return view, sources, reports, old_history, proof

def _recover_change(root, name, raw, info, owner):
    row = info["source_changes"][name]
    require(set(row) in (
        {"before", "after", "mode", "path_inverse"},
        {"before", "after", "mode", "before_hex", "after_hex"},
        {"before", "after", "mode", "complete_inverse"}),
        "path47 exact source-change shape differs")
    require(identity(raw) == row["after"]
            and stat.S_IMODE(_read(root, name)[1][2]) == row["mode"],
            "path47 source-change current bytes/mode differ")
    if row.get("path_inverse") is True:
        require(name in CHANGED, "path47 inverse applied outside its four production sources")
        before = owner.recover_file(name, raw, root=root)
    elif "complete_inverse" in row:
        require(name == OPAQUE, "path47 provenance inverse used outside the existing map")
        description = row["complete_inverse"]
        require(description["source"] == row["after"] and description["target"] == row["before"],
                "path47 provenance inverse endpoint differs")
        chunks, unchanged, cursor = [], [], 0
        for edit in description["edits"]:
            at = edit["offset"]
            removed = bytes.fromhex(edit["remove_hex"])
            inserted = bytes.fromhex(edit["insert_hex"])
            require(type(at) is int and cursor <= at <= len(raw)
                    and raw[at:at + len(removed)] == removed,
                    "path47 provenance inverse region differs")
            unchanged.append({"offset": cursor, **identity(raw[cursor:at])})
            chunks.extend((raw[cursor:at], inserted))
            cursor = at + len(removed)
        unchanged.append({"offset": cursor, **identity(raw[cursor:])})
        chunks.append(raw[cursor:])
        before = b"".join(chunks)
        require(unchanged == description["unchanged"], "path47 retained provenance ranges differ")
        old, current = json.loads(before), json.loads(raw)
        expected = copy.deepcopy(old)
        for path in (STORE, LIBRARY):
            parent_row = info["actual_parent"]["source_git_blobs"][path]
            require(old["pinned_blobs"][path] == parent_row["blob"],
                    "path47 retained provenance does not bind the actual Owner35 blob")
            expected["pinned_blobs"][path] = _blob(_read(root, path)[0])
        require(current == expected, "path47 provenance changed fields beyond two existing pins")
    else:
        before = bytes.fromhex(row["before_hex"])
        require(bytes.fromhex(row["after_hex"]) == raw,
                "path47 control inverse does not cover every actual byte")
    require(identity(before) == row["before"], "path47 whole-source inverse differs")
    return before


def _worker_inheritance(root, info, parent_sources, worker_before, observed):
    owner, _ = _path(root)
    refresh, changed_support = {}, {}
    for name, wanted in worker_before.items():
        value = _read(root, name)
        row = parent_sources[name]
        require(stat.S_IMODE(value[1][2]) == row["posix_mode"],
                "path47 inherited Worker physical mode differs")
        if identity(value[0]) != wanted:
            if name in WORKER_METADATA:
                refresh[name] = {"before": wanted, "after": identity(value[0])}
            else:
                require(name in info["source_changes"],
                        "path47 changed an undeclared inherited Worker source: " + name)
                recovered = _recover_change(root, name, value[0], info, owner)
                require(identity(recovered) == wanted and _blob(recovered) == row["blob"],
                        "path47 Worker support does not recover its exact Names29 parent")
                changed_support[name] = {"before": wanted, "after": identity(value[0])}
        require(name not in observed or observed[name] == value, "path47 Worker input interval differs")
        observed[name] = value
    for name in WORKER_NATIVE_FILES:
        value = _read(root, name)
        row = parent_sources[name]
        require(identity(value[0]) == {k: row[k] for k in ("bytes", "sha256")}
                and _blob(value[0]) == row["blob"] and stat.S_IMODE(value[1][2]) == row["posix_mode"],
                "path47 changed actual Names29 Worker native or linker bytes")
        observed[name] = value
    return {
        "schema": "trnm.node-path47.inherited-worker-source.v1",
        "published_parent": info["actual_parent"]["commit"], "source_count": len(worker_before),
        "worker_executable_sources_unchanged": True,
        "native_and_linker_paths": list(WORKER_NATIVE_FILES),
        "eight_native_and_linker_bytes_unchanged": True,
        "source_bound_metadata_changes": refresh, "node_caller_support_changes": changed_support,
        "node_caller_support_complete_parent_inverses": True,
        "worker_decision_archive_members": 31, "worker_clock_archive_members": 2,
        "product_suite_scope": 27, "new_worker_qualification_claimed": False,
        "inherited_journal_cases_counted_again": False}

def _consumer_map(root, old, owner_proof):
    names = set(old["sources"]) | set(owner_proof["sources"])
    observed = {name: _read(root, name) for name in names}
    for name, wanted in owner_proof["sources"].items():
        require(identity(observed[name][0]) == wanted
                and stat.S_IMODE(observed[name][1][2]) == owner_proof["source_modes"][name],
                "path47 current consumer source differs")
    _interval(root, observed)
    return ({name: identity(value[0]) for name, value in observed.items()},
            {name: stat.S_IMODE(value[1][2]) for name, value in observed.items()})

def _consumer_view(root):
    info, authority = _contract(root)
    observed = {CONTRACT: authority}
    sources, _, _, _ = _parent_documents(root, info, observed)
    view = Owner35View(root, sources)
    return info, observed, view

def historical_projection(root=ROOT):
    info, observed, view = _consumer_view(root)
    result = view.historical()
    _interval(root, observed)
    result["path47_inverse"] = view.path_proof
    result["retained_owner35_only"] = True
    return result

def recover_twentyone_consumers(current_sources, *, root=ROOT):
    _, observed, view = _consumer_view(root)
    old = view.path.recover_consumers(current_sources, root=root)
    restored = view.reader.recover_twentyone_consumers(old, root=root)
    view.check()
    _interval(root, observed)
    return restored

def _retained_consumer_binding(root, kind):
    info, observed, view = _consumer_view(root)
    if kind == "database_metadata":
        retained = view.reader.database_consumer_binding(root)
    elif kind == "owner_metadata":
        retained = view.reader.owner_metadata_consumer_binding(root)
    elif kind == "names":
        retained = view.reader.names_consumer_binding(root)
    else:
        retained = view.reader.directory_consumer_binding(root, kind)
    current, modes = _consumer_map(root, retained, view.path_proof)
    view.check()
    _interval(root, observed)
    return {
        "schema": "trnm.node-path47.retained-consumer-binding.v1",
        "consumer": kind, "sources": current, "source_modes": modes,
        "actual_parent": info["actual_parent"],
        "retained_owner35_proof": retained,
        "retained_proof_is_current_qualification": False,
        "path_primitives_source_transition": view.path_proof,
        "complete_source_inverses_verified": True,
        "actual_current_source_bytes_bound": True,
        "source_interval_unchanged": True,
        "whole_node_qualified": False}

def directory_consumer_binding(root, leaf_name):
    require(leaf_name in ("permissions", "mkdir", "metadata"), "path47 retained directory leaf differs")
    return _retained_consumer_binding(root, leaf_name)

def names_consumer_binding(root):
    return _retained_consumer_binding(root, "names")

def database_consumer_binding(root):
    return _retained_consumer_binding(root, "database_metadata")

def owner_metadata_consumer_binding(root):
    return _retained_consumer_binding(root, "owner_metadata")

def path_primitives_consumer_binding(root):
    return _path(root)[1]

def _committed_reference(root, reference, observed):
    return _report(root, reference, observed)

def _parent_proof(root, info, observed):
    _, sources, reports, _, proof = _context(root, info, observed)
    return sources, reports["worker_source_before"], proof

def pre_census_parent_binding(root=ROOT):
    root = Path(root)
    require(_read(Path(__file__).absolute().parent, Path(__file__).name) ==
            _read(root, CURRENT_PROJECTION), "executing path47 projection differs from its source")
    info, authority = _contract(root)
    observed = {CONTRACT: authority}
    view, sources, reports, _, parent_proof = _context(root, info, observed)
    inherited = _worker_inheritance(root, info, sources, reports["worker_source_before"], observed)
    view.check()
    _interval(root, observed)
    return {
        "schema": "trnm.node-path47.pre-census-parent-binding.v1",
        "actual_parent": info["actual_parent"], "actual_parent_proof": parent_proof,
        "path_primitives_source_transition": view.path_proof,
        "inherited_worker_source": inherited,
        "full_source_census_performed": False, "source_interval_unchanged": True,
        "whole_node_qualified": False, "production_activation": False}


def current_binding(root=ROOT):
    root = Path(root)
    require(_read(Path(__file__).absolute().parent, Path(__file__).name) ==
            _read(root, CURRENT_PROJECTION), "executing path47 projection differs from its source")
    info, authority = _contract(root)
    observed = {CONTRACT: authority}
    view, sources, reports, old_history, parent_proof = _context(root, info, observed)
    inherited = _worker_inheritance(root, info, sources, reports["worker_source_before"], observed)
    census_value = _read(root, CENSUS)
    require(identity(census_value[0]) == view.path_proof["sources"][CENSUS],
            "path47 actual source census differs from its production binding")
    census = _load(root, CENSUS, census_value[0])
    require(set(census.GENERATED) == set(GENERATED), "path47 generated metadata roster differs")
    required_callers = info["required_callers"]
    require(isinstance(required_callers, list)
            and len(required_callers) == len(set(required_callers))
            and set(view.path_proof["sources"]) | {CONTRACT, CURRENT_PROJECTION}
                <= set(required_callers),
            "path47 current caller/source-helper roster is incomplete")
    bound_inputs = ((set(reports["node_qualification"]["source_after"])
                     | set(reports["worker_source_before"]) | set(WORKER_METADATA)
                     | set(WORKER_NATIVE_FILES)
                     | {row["relative_path"] for row in info["actual_parent"]["reports"].values()})
                    - set(GENERATED))
    names = census.caller_sources(root, required_callers, bound_inputs=sorted(bound_inputs))
    require(not set(names).intersection(GENERATED), "path47 generated source cycle")
    before = {name: _read(root, name) for name in names}
    required = set(required_callers) | set(observed) | set(view.observed)
    require(required <= set(before)
            and all(before[name] == value for name, value in observed.items())
            and all(before[name] == value for name, value in view.observed.items()),
            "path47 actual census omits a current source or retained input")
    require(census.caller_sources(root, required_callers, bound_inputs=sorted(bound_inputs)) == names,
            "path47 source inventory changed during census")
    _interval(root, before)
    view.check()
    database_binding = database_consumer_binding(root)
    names_binding = names_consumer_binding(root)
    owner_binding = owner_metadata_consumer_binding(root)
    _interval(root, before)
    store_chain = {
        "current": identity(before[STORE][0]),
        "actual_published_parent": {k: sources[STORE][k] for k in ("bytes", "sha256")},
        "path47_complete_inverse": view.path_proof["source_layers"],
        "retained_owner35": old_history["proof"]["store_chain"]}
    library_chain = {
        "current": identity(before[LIBRARY][0]),
        "actual_published_parent": {k: sources[LIBRARY][k] for k in ("bytes", "sha256")},
        "path47_complete_inverse": view.path_proof["source_layers"],
        "retained_owner35": old_history["proof"]["library_chain"]}
    return {
        "schema": "trnm.node-initialization-current.merged-source-binding.v4",
        "sources": {name: identity(value[0]) for name, value in before.items()},
        "source_modes": {name: stat.S_IMODE(value[1][2]) for name, value in before.items()},
        "store_chain": store_chain, "library_chain": library_chain,
        "original_tests": old_history["proof"]["original_tests"],
        "actual_parent": info["actual_parent"], "actual_parent_proof": parent_proof,
        "historical_projection": old_history["proof"],
        "retained_names29_view_is_current_qualification": False,
        "retained_owner35_view_is_current_qualification": False,
        "inherited_worker_source": inherited,
        "directory_names29_source_binding": names_binding,
        "db_metadata_source_transition": database_binding,
        "owner_metadata_source_transition": owner_binding,
        "path_primitives_source_transition": view.path_proof,
        "source_interval_unchanged": True,
        "whole_node_qualified": False, "production_activation": False}

def parent_git_entries_before_census(binding):
    require(binding.get("schema") == "trnm.node-path47.pre-census-parent-binding.v1"
            and binding.get("full_source_census_performed") is False
            and binding.get("source_interval_unchanged") is True,
            "path47 actual pre-census binding required")
    proof = binding["actual_parent_proof"]
    require(proof["schema"] == "trnm.node-path47.actual-owner35-parent-proof.v1"
            and proof["commit"] == binding["actual_parent"]["commit"] == BASE_COMMIT
            and proof["actual_parent_git_check_required"] is True,
            "path47 actual parent Git proof differs")
    return proof["git_entries"]

def parent_git_entries(binding):
    require(binding.get("schema") == "trnm.node-initialization-current.merged-source-binding.v4"
            and binding.get("source_interval_unchanged") is True,
            "path47 actual current binding required")
    proof = binding["actual_parent_proof"]
    require(proof["schema"] == "trnm.node-path47.actual-owner35-parent-proof.v1"
            and proof["commit"] == binding["actual_parent"]["commit"] == BASE_COMMIT
            and proof["actual_parent_git_check_required"] is True,
            "path47 actual parent Git proof differs")
    return proof["git_entries"]

def published_sources(root=ROOT):
    info, authority = _contract(root)
    observed = {CONTRACT: authority}
    sources, _, _, _ = _parent_documents(root, info, observed)
    _interval(root, observed)
    return sources
