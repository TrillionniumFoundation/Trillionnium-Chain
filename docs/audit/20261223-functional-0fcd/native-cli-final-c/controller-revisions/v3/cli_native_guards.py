"""Finite CLI/source guards for the final Native controller; no work at import."""
from __future__ import annotations

import hashlib
import errno
import json
from pathlib import Path
import re
import subprocess

A_COMMIT = "a5c88c2d22a23b5a613ad8369684fb3bd09b8362"
B_COMMIT = "4fc999640173c949c2bacf8e6544b8982c9047bb"
HIA_TOOLCHAIN_HEAD = "f33d8da316de8fdf27b504371f1a5310997ff548"
A_SNAPSHOT_SHA = "b1f0ba4996bbd15004a161544087918e3b5527cc056d50e2a66956c86357f9c7"
A_CONTROLLER_SHA = "08ac1311e9507be4fba5ee8fc2f670b01c2d8b4066ffb0f83f21585eefff674e"
A_SETTINGS_SHA = "167f395d14b83067f6cddf8303d28d5ba3e49ffec4fbe2ea3d0a1263394e825d"
A_ELF_REFERENCE_SHA = "6963cea144cf3bd3d9fd1e0e5d66eb911881a7096313f4032743188096117d73"
A_GAP_INVENTORY_PIN = {"bytes": 6925, "sha256": "16095d060ac506c80197d3fab0224537bfec0949408b7a0b5439a5c31333d09a"}
AUDIT_PREFIX = "docs/audit/20261223-functional-0fcd/"
DA = "trillionnium/crates/trnm-data-availability/"
CLI_MAIN = DA + "src/bin/trnm-cell.rs"
CLI_MODULE = DA + "src/bin/cell_bep52/mod.rs"
CLI_TEST = DA + "tests/cell_bep52_release_cli.rs"
INTEGRATION_FILES = (
    "config/pon/pq-cross-branch-corpus-v1.json",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "docs/development/specs/pon/CELL_BEP52_PEER_V1.md",
    "scripts/ci/check_pq_research_integration.py",
    "scripts/ci/test_pq_research_integration.py",
    CLI_MODULE, CLI_MAIN, CLI_TEST,
)
CLI_METHODS = (
    "cli_bep52_fetches_complete_version_then_cache_only_still_reads_all_content",
    "cli_bep52_rejects_all_owner_inputs_before_cache_open_or_dial",
    "cli_bep52_one_connection_budget_covers_all_members_and_reports_failure",
    "cli_bep52_refused_endpoint_and_retry_share_the_release_reservation",
    "cli_bep52_metadata_only_cache_cannot_produce_a_completion_marker",
    "cli_bep52_publication_race_preserves_owner_file_and_completed_readback",
    "cli_bep52_bounds_descriptor_io_deadline_and_refuses_existing_marker",
)
CLI_STAGES = ("cli-workspace-metadata", "cli-build", "cli-test-roster",
              "cli-functional-tests", "cli-scoped-clippy")
COMMON_KEYS = {"home", "cargo_home", "rust_bin", "hia_compiler", "hia_toolchain_root"}
EMISSION_NAMES = ("node_directory_sync_selfhost.manifest.json",
                  "libtrnm_node_directory_sync_hia.a", "node_directory_sync_step.o",
                  "node_directory_sync_transport.o")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def regular(path):
    require(path.is_absolute() and path.resolve() == path and path.is_file(),
            "Missing, noncanonical, or linked regular file: " + str(path))
    return path


def source_name(name):
    require(isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts
            and "\0" not in name, "Invalid source name: " + repr(name))
    return name


def disjoint(left, right):
    return left != right and left not in right.parents and right not in left.parents


def cargo_config_snapshot(root, cargo_home):
    """Record every Cargo config discovery candidate, including absence.

    This prepared controller has no approved present configuration. A present
    file is hashed for review, not silently accepted. Its contents are not copied
    into public evidence, because host configuration may contain credentials.
    """
    names = {directory / ".cargo" / name
             for directory in (root, *root.parents) for name in ("config", "config.toml")}
    names.update(cargo_home / name for name in ("config", "config.toml"))
    observed = {}
    for path in sorted(names):
        try:
            if path.resolve() != path or path.is_symlink():
                row = {"state": "linked_or_noncanonical"}
            elif not path.exists():
                row = {"state": "absent"}
            elif not path.is_file():
                row = {"state": "nonregular"}
            else:
                row = {"state": "present", **identity(path.read_bytes())}
        except OSError as error:
            row = {"state": "unreadable", "error_type": type(error).__name__, "errno": error.errno}
        observed[str(path)] = row
    return observed


def admit_cargo_configurations(observed):
    unexpected = {name: value for name, value in observed.items() if value != {"state": "absent"}}
    require(not unexpected,
            "Cargo configuration needs exact source review before admission; current approved "
            "configuration set is empty: " + json.dumps(unexpected, sort_keys=True))
    return {"policy": "all_discovery_candidates_absent", "candidate_count": len(observed),
            "reviewed_present_configuration_pins": {}, "implicit_wrapper_or_rustflags_allowed": False}


def git(root, env, *args):
    return subprocess.check_output(
        ["/usr/bin/git", "--no-optional-locks", "--no-replace-objects", *args],
        cwd=root, env=env, timeout=60)


def tree_blobs(root, env, commit, names):
    names = sorted(set(source_name(name) for name in names))
    require(names, "Empty source tree comparison")
    raw = git(root, env, "ls-tree", "-r", "-z", commit, "--", *names)
    rows = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, kind, blob = metadata.decode().split()
        name = raw_name.decode()
        require(name not in rows and name in names and kind == "blob"
                and mode in ("100644", "100755"), "Unexpected tree object: " + name)
        rows[name] = {"mode": mode, "git_blob": blob}
    require(set(rows) == set(names), "Reference tree does not contain every bound source")
    return rows


class Reference:
    """Pinned A evidence is a continuity baseline, never a C PASS receipt."""

    def __init__(self, directory):
        self.directory = directory
        require(directory.is_absolute() and directory.resolve() == directory
                and directory.is_dir(), "Canonical reference directory required")
        contract_path = regular(directory / "contract.json")
        self.contract = json.loads(contract_path.read_bytes())
        require(self.contract["schema"] == "chain-final-cli-native-reference-v1"
                and self.contract["a_code_commit"] == A_COMMIT
                and self.contract["integration_base"] == B_COMMIT
                and self.contract["hia_toolchain_head"] == HIA_TOOLCHAIN_HEAD
                and self.contract["qualification_of_future_cli_commit"] is False,
                "Historical reference contract differs")
        self.external_paths = [contract_path]
        require(set(self.contract["references"]) == {
            "a-input-settings.json", "a-input-source-manifest.json", "a-original-elf-identities.json",
            "a-sources.before.json", "integration-runbook.txt", "legacy-frozen-source-observation.json",
            "observed-source-impact.json", "report.zh-CN.md", "run_final_native_controller.a.py"},
            "Complete original reference roster required")
        for name, pin in self.contract["references"].items():
            require(Path(name).name == name, "Reference file must be a basename")
            path = regular(directory / name)
            require(identity(path.read_bytes()) == pin, "Reference bytes differ: " + name)
            self.external_paths.append(path)
        require(identity((directory / "a-sources.before.json").read_bytes())["sha256"]
                == A_SNAPSHOT_SHA, "Pinned original A source snapshot differs")
        require(identity((directory / "run_final_native_controller.a.py").read_bytes())["sha256"]
                == A_CONTROLLER_SHA, "Pinned original 18-stage controller differs")
        require(identity((directory / "a-input-settings.json").read_bytes())["sha256"]
                == A_SETTINGS_SHA, "Pinned original environment settings differ")
        require(identity((directory / "a-original-elf-identities.json").read_bytes())["sha256"]
                == A_ELF_REFERENCE_SHA, "Pinned original A ELF identities differ")
        self.sources = json.loads((directory / "a-sources.before.json").read_bytes())
        require(self.sources["git"]["head"] == A_COMMIT, "Reference source HEAD differs")
        self.settings = json.loads((directory / "a-input-settings.json").read_bytes())
        self.elfs = json.loads((directory / "a-original-elf-identities.json").read_bytes())
        require(set(self.elfs) == {mode + "/" + role for mode in ("default", "selected")
                                 for role in ("ordinary", "unit", "integration")},
                "A historical ELF roster differs")
        impact = json.loads((directory / "observed-source-impact.json").read_bytes())
        require(set(impact["proposed_eight_file_source_set"]) == set(INTEGRATION_FILES),
                "Reviewed eight-path integration scope differs")
        self.inventory_path = regular(directory / "a-artifact-inventory.json")
        inventory_raw = self.inventory_path.read_bytes()
        require(identity(inventory_raw) == A_GAP_INVENTORY_PIN,
                "Exact reviewed A artifact-gap inventory differs")
        self.inventory = json.loads(inventory_raw)
        require(self.inventory["schema"] == "chain-original-a-elf-availability-v1"
                and self.inventory["paths_observed"] == self.inventory["absent_at_recorded_paths"] == 12
                and self.inventory["roles_with_both_recorded_copies_absent"] == 6
                and self.inventory["actual_artifact_hashes_obtained"] == 0
                and self.inventory["continuous_historical_elf_preservation_confirmed"] is False
                and self.inventory["source_receipt"] == {
                    "path": "reference/a-original-elf-identities.json", "bytes": 2666,
                    "sha256": A_ELF_REFERENCE_SHA}
                and set(self.inventory["roles"]) == set(self.elfs),
                "Pinned historical-gap scope or receipt binding differs")
        for role, original in self.elfs.items():
            record = self.inventory["roles"][role]
            require(record["original_a_receipt_identity"] == original["identity"]
                    and record["available_matching_copies"] == 0,
                    "Historical-gap role or expected A bytes differ: " + role)
            for kind, key in (("capture", "path"), ("cargo", "cargo_path")):
                require(record[kind] == {
                    "path": original[key], "exists": False, "type": "absent_at_recorded_path",
                    "stat_error": "ENOENT", "dev": None, "ino": None, "mode": None,
                    "nlink": None, "bytes": None, "sha256": None},
                    "Historical-gap path/state is not the reviewed exact ENOENT: " + role + "/" + kind)
        self.external_paths.append(self.inventory_path)
        self.historical_before = None
        self.toolchain_before = None
        self.source_proof = None

    def settings_and_fresh_targets(self, root, out, settings):
        require(all(settings[key] == self.settings[key] for key in COMMON_KEYS),
                "Original home/Cargo/toolchain/compiler environment changed")
        require(settings["emission_dir"] == self.settings["emission_dir"],
                "This controller permits only the original exact emission directory")
        cargo_root = Path(settings["cargo_target_root"])
        require(not cargo_root.exists() and cargo_root.parent.is_dir()
                and cargo_root.parent.resolve() == cargo_root.parent,
                "C needs a fresh, absent Cargo target root with an existing canonical parent")
        protected = {root, Path(self.settings["cargo_target_root"]),
                     Path(self.settings["emission_dir"])}
        protected.update(Path(item["path"]).parents[2] for item in self.elfs.values())
        require(disjoint(cargo_root, out), "C output and Cargo target roots must be separate")
        for old in protected:
            require(disjoint(cargo_root, old) and disjoint(out, old),
                    "Fresh output/target overlaps a protected root: " + str(old))
        return {"fresh_cargo_target_root": str(cargo_root),
                "protected_existing_roots": sorted(map(str, protected)),
                "old_node_elf_reuse_permitted": False, "emission_reuse_requires_exact_binding": True}

    def validate_manifest_rows(self, rows):
        require(isinstance(rows, list) and rows, "Final formatted-source manifest needs files")
        names = []
        for row in rows:
            require(isinstance(row, dict), "Manifest file row must be an object")
            name = source_name(row["path"])
            require(type(row.get("bytes")) is int and row["bytes"] >= 0
                    and isinstance(row.get("sha256"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
                    "Every final manifest row requires exact bytes and SHA-256: " + name)
            names.append(name)
        require(len(names) == len(set(names)), "Duplicate final source manifest path")
        require(set(INTEGRATION_FILES) <= set(names), "Final manifest omits actual integration input")
        return names

    def baseline_sources(self, current):
        for name, pin in self.sources["files"].items():
            require(name in current, "Original protected source omitted: " + name)
            if name not in INTEGRATION_FILES:
                require(current[name] == pin, "Unapproved change to A source: " + name)

    def audit_additions(self, document):
        require(isinstance(document, dict) and isinstance(document.get("files"), list)
                and document["files"], "Explicit nonempty audit-additions files manifest required")
        require(document.get("schema") == "chain-audit-cli-evidence-additions-v1"
                and document.get("prefix") == AUDIT_PREFIX
                and document.get("base_commit") == B_COMMIT,
                "Audit-additions schema, prefix, or exact B base differs")
        for key in ("base_head", "base_commit", "integration_base"):
            if key in document:
                require(document[key] == B_COMMIT, "Audit-additions base differs")
        rows = {}
        for row in document["files"]:
            name = source_name(row["path"])
            require(name.startswith(AUDIT_PREFIX) and name not in rows,
                    "Audit addition is outside its exact prefix or duplicated: " + name)
            require(type(row.get("bytes")) is int and row["bytes"] >= 0
                    and isinstance(row.get("sha256"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
                    and isinstance(row.get("git_blob"), str)
                    and re.fullmatch(r"[0-9a-f]{40}", row["git_blob"])
                    and row.get("mode") in ("100644", "100755"),
                    "Audit addition needs exact bytes/SHA/blob/mode: " + name)
            require(row.get("status") == "A", "Audit evidence may only be added")
            rows[name] = {key: row[key] for key in ("bytes", "sha256", "git_blob", "mode")}
        require(not set(rows).intersection(INTEGRATION_FILES), "Audit and source sets must be separate")
        if "file_count" in document:
            require(document["file_count"] == len(rows), "Audit-additions file_count differs")
        return rows

    def original_audit_tree(self, root, env):
        raw = git(root, env, "ls-tree", "-r", "-z", B_COMMIT, "--", AUDIT_PREFIX)
        rows = {}
        for record in raw.split(b"\0"):
            if not record:
                continue
            metadata, raw_name = record.split(b"\t", 1)
            mode, kind, blob = metadata.decode().split()
            name = source_name(raw_name.decode())
            require(name.startswith(AUDIT_PREFIX) and name not in rows and kind == "blob"
                    and mode in ("100644", "100755"), "Original B audit tree contains an invalid object")
            rows[name] = {"mode": mode, "git_blob": blob}
        require(rows, "Original B audit tree is absent")
        return rows

    def audit_source_continuity(self, current, entries, additions, original):
        require(not set(additions).intersection(original), "Audit addition overwrites an original B path")
        require(set(current) == set(additions) | set(original), "Audit source snapshot roster differs")
        for name, pin in original.items():
            require(current[name]["git_blob"] == pin["git_blob"]
                    and entries.get(name) == (pin["mode"], pin["git_blob"]),
                    "Original B audit bytes or mode changed: " + name)
        for name, pin in additions.items():
            require(current[name] == {key: pin[key] for key in ("bytes", "sha256", "git_blob")}
                    and entries.get(name) == (pin["mode"], pin["git_blob"]),
                    "Explicit new audit evidence bytes or mode differ: " + name)
        return {"original_b_audit_files": len(original), "explicit_audit_additions": len(additions),
                "total_audit_files": len(current), "original_b_audit_files_unchanged": True,
                "audit_additions_do_not_expand_native_test_scope": True}

    def admission(self, root, env, expected_head, integration_base, observed_git, audit_additions):
        require(re.fullmatch(r"[0-9a-f]{40}", expected_head) is not None
                and expected_head not in (A_COMMIT, B_COMMIT), "Exact new C commit is required")
        require(observed_git["head"] == expected_head, "Checkout is not requested C HEAD")
        require(integration_base == B_COMMIT, "Unexpected docs-only integration base")
        require(git(root, env, "merge-base", B_COMMIT, expected_head).decode().strip() == B_COMMIT,
                "C does not descend from the approved B baseline")
        records = git(root, env, "diff", "--no-renames", "--name-status", "-z",
                      B_COMMIT, expected_head, "--").split(b"\0")
        require(records.pop() == b"" and len(records) % 2 == 0, "Malformed exact C delta")
        actual = {}
        for at in range(0, len(records), 2):
            status, name = records[at].decode(), records[at + 1].decode()
            require(name not in actual and status in ("A", "M"), "Unexpected C delta operation")
            actual[source_name(name)] = status
        wanted = {name: ("A" if name in (CLI_MODULE, CLI_TEST) else "M")
                  for name in INTEGRATION_FILES}
        wanted.update({name: "A" for name in audit_additions})
        require(actual == wanted,
                "C delta is not exactly the eight source paths plus explicit audit additions")
        # B was docs-only. Verify that assertion instead of trusting the label.
        between = git(root, env, "diff", "--name-only", "-z", A_COMMIT, B_COMMIT, "--")
        require(all(name.startswith(b"docs/audit/20261223-functional-0fcd/")
                    for name in between.split(b"\0") if name), "B contains a non-audit source change")
        return {"expected_head": expected_head, "integration_base": integration_base,
                "actual_changed_files": actual, "actual_changed_file_count": len(actual),
                "actual_source_change_count": len(INTEGRATION_FILES),
                "actual_audit_addition_count": len(audit_additions),
                "a_to_b_only_audit_docs": True}

    def publication_sources(self, root, manifest_names):
        merged = {}
        per_manifest = {}
        for manifest_name in manifest_names:
            document = json.loads(regular(root / manifest_name).read_bytes())
            groups = (("source_files", "support_files", "tooling_files", "caller_sources")
                      if "caller_sources" in document else ("sources",))
            names = set()
            for group in groups:
                rows = document[group]
                require(isinstance(rows, dict) and rows, "Publication source group missing")
                for name, pin in rows.items():
                    source_name(name)
                    require(isinstance(pin, dict) and set(pin) == {"bytes", "sha256"}
                            and type(pin["bytes"]) is int and pin["bytes"] >= 0
                            and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]),
                            "Malformed publication source pin: " + name)
                    require(name not in merged or merged[name] == pin,
                            "Publication source identities disagree: " + name)
                    merged[name] = pin
                    names.add(name)
            require(not names.intersection(INTEGRATION_FILES),
                    "CLI integration intersects an existing publication source closure")
            per_manifest[manifest_name] = sorted(names)
        return merged, per_manifest

    def source_continuity(self, root, env, current, publication_pins, publications, per_manifest):
        self.baseline_sources(current)
        for name, pin in publication_pins.items():
            require({key: current[name][key] for key in ("bytes", "sha256")} == pin,
                    "Original publication no longer binds current bytes: " + name)
        reused = sorted(set(publication_pins) | set(publications))
        old_tree = tree_blobs(root, env, A_COMMIT, reused)
        require(all(current[name]["git_blob"] == pin["git_blob"]
                    for name, pin in old_tree.items()), "Publication/emission closure differs from A")
        self.source_proof = {
            "a_reference_source_count": len(self.sources["files"]),
            "a_reference_sources_retained": True,
            "current_source_count": len(current),
            "publication_source_sets": per_manifest,
            "publication_source_intersection_with_actual_integration": [],
            "publication_and_bound_source_tree_identical_to_a": True,
            "source_differences_permitted_only_in": list(INTEGRATION_FILES),
            "new_cli_test_explicitly_bound": CLI_TEST,
            "legacy_embedded_inventory_regenerated": False,
        }
        return self.source_proof

    def emission_and_tools(self, settings, external, tools):
        build = Path(settings["emission_dir"])
        for name in EMISSION_NAMES:
            path = str(build / name)
            require(external[path] == self.sources["external_inputs"][path],
                    "Original emission byte identity changed: " + path)
        require(tools == self.sources["tools"], "Original exact compiler/tool bytes differ")

    def observe_pinned_historical_gap(self):
        require(identity(regular(self.inventory_path).read_bytes()) == A_GAP_INVENTORY_PIN,
                "Reviewed historical-gap inventory changed")
        receipt_path = regular(self.directory / "a-original-elf-identities.json")
        receipt_pin = {"bytes": 2666, "sha256": A_ELF_REFERENCE_SHA}
        require(identity(receipt_path.read_bytes()) == receipt_pin, "Original A artifact receipt changed")
        roles, observed_paths = {}, []
        for role, original in sorted(self.elfs.items()):
            copies = {}
            for kind, key in (("capture", "path"), ("cargo", "cargo_path")):
                path = Path(original[key])
                try:
                    path.lstat()
                except OSError as error:
                    require(error.errno == errno.ENOENT,
                            "Historical path has an error other than the pinned ENOENT: " + str(path))
                else:
                    raise ValueError("Historical path is present; pinned absence no longer holds: " + str(path))
                copies[kind] = dict(self.inventory["roles"][role][kind])
                observed_paths.append(str(path))
            roles[role] = {"original_a_receipt_identity": dict(original["identity"]),
                           "copies": copies, "available_matching_copies": 0}
        require(len(observed_paths) == len(set(observed_paths)) == 12,
                "Historical observation did not cover exactly the twelve reviewed paths")
        return {"inventory": {"path": str(self.inventory_path), **A_GAP_INVENTORY_PIN},
                "original_receipt": {"path": str(receipt_path), **receipt_pin},
                "roles": roles, "historical_a_continuous_physical_preservation": False,
                "available_elf_count": 0, "missing_paths": len(observed_paths),
                "original_receipts_retained": True}

    def start_interval(self, common, git_snapshot, settings, env):
        self.historical_before = self.observe_pinned_historical_gap()
        self.toolchain_before, _ = git_snapshot(Path(settings["hia_toolchain_root"]), env)
        require(self.toolchain_before["head"] == HIA_TOOLCHAIN_HEAD,
                "Historical HIA toolchain HEAD differs")
        return {"historical_a_artifact_observation": self.historical_before,
                "historical_a_continuous_physical_preservation": False,
                "available_elf_count": 0, "missing_paths": 12, "original_receipts_retained": True,
                "hia_toolchain_git": self.toolchain_before}

    def checkpoint(self, common, git_snapshot, settings, env):
        require(self.observe_pinned_historical_gap() == self.historical_before,
                "Pinned historical artifact observation changed")
        current, _ = git_snapshot(Path(settings["hia_toolchain_root"]), env)
        require(current == self.toolchain_before, "HIA toolchain HEAD/index interval changed")
        return {"historical_a_continuous_physical_preservation": False,
                "available_elf_count": 0, "missing_paths": 12, "original_receipts_retained": True,
                "historical_observation_unchanged": True, "hia_toolchain_git_unchanged": True}


def cli_metadata(raw):
    data = json.loads(raw)
    require(len(data["workspace_members"]) == 29 and isinstance(data["resolve"], dict)
            and data["resolve"].get("nodes"), "Complete locked offline metadata is required")
    return {"workspace_packages": 29, "dependency_nodes": len(data["resolve"]["nodes"]),
            "full_resolve_present": True}


def cli_roster(raw):
    text = raw.decode("utf-8")
    names = re.findall(r"(?m)^([^\s]+): test$", text)
    require(len(names) == len(set(names)) == len(CLI_METHODS)
            and set(names) == set(CLI_METHODS)
            and re.search(r"(?m)^7 tests, 0 benchmarks$", text),
            "Actual CLI harness list differs from the seven reviewed methods")
    return {"actual_listed_methods": names, "listed_test_count": len(names), "benchmarks": 0}


def cli_result(raw):
    text = raw.decode("utf-8")
    summaries = re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                           r"(\d+) measured; (\d+) filtered out; finished in [0-9.]+s$", text)
    require(summaries == [("7", "0", "0", "0", "0")], "CLI test outcome/count differs")
    rows = re.findall(r"(?m)^test ([^\s]+) \.\.\. (ok|FAILED|ignored)$", text)
    names = [name for name, status in rows]
    require(len(names) == len(set(names)) == len(CLI_METHODS)
            and set(names) == set(CLI_METHODS) and all(status == "ok" for _, status in rows),
            "CLI actual executed method roster/status differs")
    return {"tests_passed": 7, "failed": 0, "ignored": 0, "filtered_out": 0,
            "methods": names, "loopback_tcp_only": True,
            "late_post_link_fsync_failure_injection_tested": False}


def capture_cli_artifacts(raw, root, target, out, common):
    objects = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line]
    finished = [row for row in objects if row.get("reason") == "build-finished"]
    require(len(finished) == 1 and finished[0].get("success") is True,
            "CLI Cargo build did not finish successfully")
    selected = {}
    for row in objects:
        if row.get("reason") != "compiler-artifact" or not row.get("executable"):
            continue
        target_info = row.get("target", {})
        name, kind = target_info.get("name"), target_info.get("kind")
        role = ("test" if name == "cell_bep52_release_cli" and kind == ["test"]
                and row["profile"]["test"] is True else
                "ordinary" if name == "trnm-cell" and kind == ["bin"]
                and row["profile"]["test"] is False else None)
        if role is None:
            continue
        require("cli/" + role not in selected, "Duplicate CLI executable artifact: " + role)
        require(target_info["src_path"] == str(root / (CLI_TEST if role == "test" else CLI_MAIN)),
                "CLI artifact source path differs")
        executable = regular(Path(row["executable"]))
        require(executable.is_relative_to(target), "CLI executable did not come from fresh target")
        binary = executable.read_bytes()
        require(binary[:6] == b"\x7fELF\x02\x01" and len(binary) >= 64
                and int.from_bytes(binary[18:20], "little") == 62
                and int.from_bytes(binary[16:18], "little") in (2, 3),
                "CLI artifact is not an ELF64 little-endian x86-64 executable")
        path = out / (role + ".elf")
        with path.open("xb") as stream:
            stream.write(binary)
        path.chmod(0o700)
        pin = common.file_identity(path)
        require(common.file_identity(executable, single_link=False) == pin,
                "CLI build/capture source interval changed")
        selected["cli/" + role] = {"path": str(path), "cargo_path": str(executable), "identity": pin}
    require(set(selected) == {"cli/test", "cli/ordinary"},
            "One fresh ordinary CLI executable and its exact integration harness are required")
    return selected
