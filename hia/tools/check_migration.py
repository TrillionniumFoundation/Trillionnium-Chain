#!/usr/bin/env python3
"""Check complete ownership and refuse premature old-stack retirement."""
from pathlib import Path
import argparse
import hashlib
import json
import lzma
import types

ROOT = Path(__file__).resolve().parents[2]

_WORKER_CHILDREN_HELPER_ID = {
    "bytes": 15961,
    "sha256": "4b8fd9960a6b2431a1f6b16cecabe419632e4033910965b08a383d73f401446c",
}


def _worker_children_relation(root):
    path = Path(root) / "hia/tools/worker_children_merged_migration_v1.py"
    before = path.lstat()
    state = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                           value.st_size, value.st_uid, value.st_gid,
                           value.st_mtime_ns, value.st_ctime_ns)
    raw = path.read_bytes()
    if (path.resolve(strict=True) != path or not path.is_file()
            or before.st_nlink != 1 or state(path.lstat()) != state(before)
            or {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            != _WORKER_CHILDREN_HELPER_ID):
        raise ValueError("Worker child-list migration helper identity differs")
    module = types.ModuleType("_trnm_worker_children_merged_migration_v1")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


_WORKER_SUBREAPER_HELPER_ID = {'bytes': 26279, 'sha256': 'd00ab6b1b5e364e8c66bca83b2ba0b54dbcf9064245d4e057ceaaeb1321f9abf'}


def _worker_subreaper_relation(root):
    path = Path(root) / 'hia/tools/worker_subreaper_merged_migration_v1.py'
    before = path.lstat()
    state = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                           value.st_size, value.st_uid, value.st_gid,
                           value.st_mtime_ns, value.st_ctime_ns)
    raw = path.read_bytes()
    if (path.resolve(strict=True) != path or not path.is_file()
            or before.st_nlink != 1 or state(path.lstat()) != state(before)
            or {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            != _WORKER_SUBREAPER_HELPER_ID):
        raise ValueError('Worker subreaper migration helper identity differs')
    module = types.ModuleType('_trnm_worker_subreaper_merged_migration_v1')
    module.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


_WORKER_FOLLOWUP_HELPER_ID = {'bytes': 3870, 'sha256': 'c2b844d56a78cbf36855f8818c6bc78a1b27882f92770859941f3238e54e406d'}


def _worker_followup_relation(root):
    path = Path(root) / 'hia/tools/worker_followup_combined_migration_v1.py'
    before = path.lstat()
    state = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                           value.st_size, value.st_uid, value.st_gid,
                           value.st_mtime_ns, value.st_ctime_ns)
    raw = path.read_bytes()
    if (path.resolve(strict=True) != path or not path.is_file()
            or before.st_nlink != 1 or state(path.lstat()) != state(before)
            or {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            != _WORKER_FOLLOWUP_HELPER_ID):
        raise ValueError('Worker combined migration helper identity differs')
    module = types.ModuleType('_trnm_worker_followup_combined_migration_v1')
    module.__file__ = str(path)
    exec(compile(raw, str(path), 'exec', dont_inherit=True), module.__dict__)
    return module


_WORKER_FOLLOWUP_MAIN_HELPER_ID = {'bytes': 3854, 'sha256': '05eccff695eb7baa9399dd666a8ad38c71f772d6b5a95c65da3e668e9f13cb88'}


def _worker_followup_main_relation(root):
    path = Path(root) / 'hia/tools/worker_followup_main_migration_v1.py'
    before = path.lstat()
    state = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                           value.st_size, value.st_uid, value.st_gid,
                           value.st_mtime_ns, value.st_ctime_ns)
    raw = path.read_bytes()
    if (path.resolve(strict=True) != path or not path.is_file()
            or before.st_nlink != 1 or state(path.lstat()) != state(before)
            or {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            != _WORKER_FOLLOWUP_MAIN_HELPER_ID):
        raise ValueError('Worker main successor migration helper identity differs')
    module = types.ModuleType('_trnm_worker_followup_main_migration_v1')
    module.__file__ = str(path)
    exec(compile(raw, str(path), 'exec', dont_inherit=True), module.__dict__)
    return module


def migration_inventory(root=ROOT):
    """Compose additive ownership while preserving the frozen v1 source bytes."""
    base_path = "config/hia-migration-v1.json"
    raw = (root / base_path).read_bytes()
    expected = {"path": base_path, "bytes": 613313,
                "sha256": "143c65f248708c024288872e8cfe7e99094eaf59a294f3357cefea0fd1557b34"}
    actual = {"path": base_path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    if actual != expected:
        raise ValueError("Frozen migration v1 identity differs")

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate migration extension field")
        return result

    inventory = json.loads(raw)
    extra = json.loads((root / "config/hia-migration-additions-v2.json").read_bytes(),
                       object_pairs_hook=unique)
    fields = {"schema", "base", "caller_extensions", "native_foundations",
              "whole_chain_native", "production_activation"}
    if (not isinstance(extra, dict) or set(extra) != fields
            or extra["schema"] != "trnm.hia.migration.additions.v2"
            or extra["base"] != expected
            or extra["whole_chain_native"] is not False
            or extra["production_activation"] is not False):
        raise ValueError("Invalid additive migration contract")
    _worker_followup_main_relation(root).validate_relation(root, extra)
    records = inventory["components"] + inventory["native_foundations"]
    by_id = {row["id"]: row for row in records}
    callers = extra["caller_extensions"]
    if not isinstance(callers, dict):
        raise ValueError("Invalid migration caller extensions")
    for name, paths in callers.items():
        if (name not in by_id or not isinstance(paths, list) or not paths
                or any(not isinstance(path, str) for path in paths)
                or len(paths) != len(set(paths))
                or set(paths) & set(by_id[name]["tests"])):
            raise ValueError("Invalid or replacing migration caller extension")
        by_id[name]["tests"].extend(paths)
    additions = extra["native_foundations"]
    if not isinstance(additions, list):
        raise ValueError("Invalid additional migration foundations")
    known = set(by_id)
    for row in additions:
        if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                or row["id"] in known
                or row.get("node_integration_complete") is not False
                or row.get("retirement_accepted") is not False):
            raise ValueError("Replacing or prematurely accepted migration foundation")
        known.add(row["id"])
        inventory["native_foundations"].append(row)
    return inventory


# The retained initialization qualification explicitly registers these exact
# ordinary Rust/C boundary witnesses as test callers. This finite owner/path
# authority is not a native-source exception and does not admit arbitrary
# files outside hia/. Every prior witness must remain registered.
_NODE_TEST_PREFIX = "trillionnium/crates/trnm-sqlite-io-boundary/"
_NODE_TEST_WITNESSES = {
    "platform/sqlite-node-init-marker-encode": frozenset({
        _NODE_TEST_PREFIX + "src/node_init_marker_validation.rs",
        _NODE_TEST_PREFIX + "unix_layout_witness.c",
        _NODE_TEST_PREFIX + "src/node_init_path_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_guard_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_schema_validation.rs",
    }),
    "platform/node-init-io-v1": frozenset({
        _NODE_TEST_PREFIX + "src/node_init_marker_validation.rs",
        _NODE_TEST_PREFIX + "unix_layout_witness.c",
        _NODE_TEST_PREFIX + "src/node_init_path_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_guard_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_schema_validation.rs",
    }),
    "platform/node-init-cleanup-v1": frozenset({
        _NODE_TEST_PREFIX + "src/node_init_marker_validation.rs",
        _NODE_TEST_PREFIX + "unix_layout_witness.c",
        _NODE_TEST_PREFIX + "src/node_init_path_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_guard_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_schema_validation.rs",
    }),
    "platform/node-init-marker-validation-v1": frozenset({
        _NODE_TEST_PREFIX + "src/node_init_marker_validation.rs",
        _NODE_TEST_PREFIX + "unix_layout_witness.c",
        _NODE_TEST_PREFIX + "src/node_init_path_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_guard_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_schema_validation.rs",
    }),
    "platform/node-init-path-validation-v1": frozenset({
        _NODE_TEST_PREFIX + "src/node_init_path_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_guard_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_schema_validation.rs",
    }),
    "platform/node-init-guards-v1": frozenset({
        _NODE_TEST_PREFIX + "src/node_init_guard_validation.rs",
        _NODE_TEST_PREFIX + "src/node_init_schema_validation.rs",
    }),
    "platform/node-init-schema-v1": frozenset({
        _NODE_TEST_PREFIX + "src/node_init_schema_validation.rs",
    }),
    "platform/node-directory-create-all-v1": frozenset({
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs",
    }),
    "platform/node-directory-metadata-statx-v1": frozenset({
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs",
    }),
    "platform/node-directory-names-v1": frozenset({
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs",
    }),
    "platform/node-directory-permissions-v1": frozenset({
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs",
    }),
    "platform/node-path-exists-v1": frozenset({
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_exists.rs",
    }),
}


# Finite actual Worker process-I/O caller witnesses. These are test/caller
# authorities only: native sources remain inside hia/ and cannot use this list.
_WORKER_PROCESS_IO_TEST_WITNESSES = {
    "platform/worker-waitid-v1": frozenset({
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_waitid.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_waitid_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_waitid_hia_tests.rs",
    }),
    "platform/worker-pidfd-v1": frozenset({
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs",
    }),
    "platform/worker-group-signal-v1": frozenset({
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_group_signal.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_group_signal_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_group_signal_hia_tests.rs",
    }),
}


# Exact ordinary proc callers; Rust witnesses do not become HIA sources.
_WORKER_PROC_IDENTITY_TEST_WITNESSES = {
    "worker-agent/proc-identity": frozenset({
        "trillionnium/crates/trnm-worker-agent/Cargo.toml",
        "trillionnium/crates/trnm-worker-agent/build.rs",
        "trillionnium/crates/trnm-worker-agent/build_worker_proc_identity.rs",
        "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs",
        "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs",
    }),
}


_MEMPOOL_DURABLE_CALLERS = frozenset({
    "trillionnium/crates/trnm-mempool/Cargo.toml",
    "trillionnium/crates/trnm-mempool/build.rs",
    "trillionnium/crates/trnm-mempool/durable_build.rs",
    "trillionnium/crates/trnm-mempool/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/src/store/mempool.rs",
    "trillionnium/crates/trnm-pon-node/src/store/mempool_durable_tests.rs",
    "trillionnium/crates/trnm-pon-node/src/pool_run_control_tests.rs",
    "trillionnium/crates/trnm-pon-node/src/pool_reconcile_control_tests.rs",
    "trillionnium/crates/trnm-pon-node/tests/local_mempool.rs",
    "trillionnium/crates/trnm-pon-node/tests/pool_mining.rs",
    "trillionnium/crates/trnm-pon-node/tests/public_pool_v3.rs",
    "trillionnium/crates/trnm-pon-node/tests/public_pool_cli.rs",
})
# Exact ordinary callers and retained test inputs for these two decisions only.
# This finite authority neither admits Rust as a native source nor retires M05.
_MEMPOOL_DURABLE_TEST_WITNESSES = {
    "mempool/durable-batch-v1": _MEMPOOL_DURABLE_CALLERS,
    "mempool/terminal-cache-gc-v1": _MEMPOOL_DURABLE_CALLERS,
}


# Finite ordinary Executor callers and bound artifacts; native ownership stays in HIA.
_EXECUTOR_SCHEDULE_TEST_WITNESSES = {
    "executor/schedule": frozenset({
        "trillionnium/crates/trnm-executor/Cargo.toml",
        "trillionnium/crates/trnm-executor/build.rs",
        "trillionnium/crates/trnm-executor/build_schedule_native.rs",
        "trillionnium/crates/trnm-executor/src/lib.rs",
        "trillionnium/crates/trnm-executor/src/schedule_native.rs",
        "trillionnium/crates/trnm-executor/native/executor_schedule_selfhost.manifest",
        "trillionnium/crates/trnm-executor/native/executor_schedule_selfhost.hex",
    }),
}


_EXECUTOR_PROFILE_TEST_WITNESSES = {
    'executor/profile-native-v1': frozenset({
        'trillionnium/crates/trnm-executor/Cargo.toml',
        'trillionnium/crates/trnm-executor/build.rs',
        'trillionnium/crates/trnm-executor/build_profile_native.rs',
        'trillionnium/crates/trnm-executor/native/executor_profile_selfhost.hex',
        'trillionnium/crates/trnm-executor/native/executor_profile_selfhost.manifest',
        'trillionnium/crates/trnm-executor/src/lib.rs',
        'trillionnium/crates/trnm-executor/src/profile_native.rs',
    }),
}


# Exact incoming subreaper caller authority.
_WORKER_SUBREAPER_TEST_WITNESSES = {
    'platform/worker-subreaper-consumer-v1': frozenset({
        'trillionnium/crates/trnm-worker-agent/Cargo.toml',
        'trillionnium/crates/trnm-worker-agent/build.rs',
        'trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs',
        'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs',
        'trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs',
    }),
}


def external_test_witnesses(records):
    """Validate exact owner-bound caller authorities, never native-source exemptions."""
    present = {row["id"] for row in records}
    authorities = {**_NODE_TEST_WITNESSES, **_WORKER_PROCESS_IO_TEST_WITNESSES,
                   **_MEMPOOL_DURABLE_TEST_WITNESSES, **_WORKER_PROC_IDENTITY_TEST_WITNESSES,
                   **_EXECUTOR_SCHEDULE_TEST_WITNESSES, **_EXECUTOR_PROFILE_TEST_WITNESSES,
                   **_worker_children_relation(ROOT).external_witnesses(),
                   **_WORKER_SUBREAPER_TEST_WITNESSES}
    expected = {(owner, path) for owner, paths in authorities.items()
                if owner in present for path in paths}
    observed = set()
    for row in records:
        for name in row["tests"]:
            if not isinstance(name, str):
                raise ValueError("Invalid migration test path")
            if name.startswith("hia/"):
                continue
            pair = (row["id"], name)
            if pair not in expected:
                raise ValueError("Unregistered external migration test witness: " + name)
            observed.add(pair)
    if observed != expected:
        raise ValueError("Retained Node test witness roster differs")
    return frozenset(path for _, path in observed)


def source_inventory(inventory, root=ROOT):
    """Account for kernels, runtime owners and their native qualification callers."""
    components = inventory["components"]
    foundations = inventory.get("native_foundations", [])
    if not isinstance(components, list) or not isinstance(foundations, list):
        raise ValueError("Invalid native source inventory")
    records = components + foundations
    ids = [row["id"] for row in records]
    if any(not isinstance(value, str) for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("Duplicate or invalid HIA component identity")
    if any(row.get("node_integration_complete") is not False for row in components):
        raise ValueError("Unwitnessed kernel node integration")
    declared = [row["source"] for row in components]
    tests = []
    for row in records:
        roster = row.get("tests")
        if (not isinstance(roster, list) or not roster
                or any(not isinstance(name, str) for name in roster)
                or len(set(roster)) != len(roster)):
            raise ValueError("Invalid migration test roster: " + row["id"])
        tests.extend(roster)
    for row in foundations:
        if (not isinstance(row["sources"], list) or not row["sources"]
                or row["node_integration_complete"] is not False
                or row["retirement_accepted"] is not False):
            raise ValueError("Unwitnessed runtime owner integration or retirement")
        declared.extend(row["sources"])
    if set(tests) & {name for name in declared if isinstance(name, str)}:
        raise ValueError("A native source cannot substitute for a migration test caller")
    if any(not isinstance(name, str) or not name.startswith("hia/") for name in declared):
        raise ValueError("Escaping native source path")
    external_witness_paths = external_test_witnesses(records)
    references = declared + tests
    for name in references:
        if not isinstance(name, str):
            raise ValueError("Invalid migration source/test path")
        relative = Path(name)
        if (relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name
                or (not name.startswith("hia/") and name not in external_witness_paths)):
            raise ValueError("Escaping migration source/test path")
        current = root
        for part in relative.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("Aliased migration source/test: " + name)
        if not current.is_file():
            raise ValueError("Missing migration source/test: " + name)
    actual = {p.relative_to(root).as_posix() for p in (root / "hia").rglob("*.hepta")}
    if len(declared) != len(set(declared)) or set(declared) != actual:
        raise ValueError("HIA source inventory differs from the complete HIA tree")
    if any(not row["source"].startswith("hia/src/") for row in components):
        raise ValueError("Kernel source is outside hia/src")
    return len(components), len(foundations), len(actual)


def compiler_qualification(revision):
    root = ROOT / "hia/qualification"
    binding = json.loads((root / "compiler-binding.json").read_text())
    if binding["toolchain_revision"] != revision or binding["whole_chain_native"] is not False:
        raise ValueError("Compiler qualification revision/scope differs")
    for key in ("outer_report", "nested_report"):
        name = binding[key]
        if not isinstance(name, str) or Path(name).name != name or (root / name).is_symlink():
            raise ValueError("Invalid compiler report path")
    raw = (root / binding["outer_report"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != binding["outer_sha256"]:
        raise ValueError("Cold report hash differs")
    outer = json.loads(raw)
    if (outer["status"] != "COLD_SELFHOST_REPLAY_PASS" or not all(outer["checks"].values())
            or outer["qualification_wall_limit_seconds"] != 180
            or outer["cleanup_wall_limit_seconds"] != 3
            or len(outer["source_manifest"]) != binding["source_inputs"]):
        raise ValueError("Original compiler cold qualification did not pass")
    compressed = (root / binding["nested_report"]).read_bytes()
    if hashlib.sha256(compressed).hexdigest() != binding["compressed_sha256"]:
        raise ValueError("Compressed compiler report hash differs")
    size = binding["uncompressed_bytes"]
    if type(size) is not int or not 0 < size <= 64 * 1024 * 1024:
        raise ValueError("Invalid compiler report size")
    with lzma.open(root / binding["nested_report"], "rb") as stream:
        nested = stream.read(size + 1)
    if (len(nested) != size or hashlib.sha256(nested).hexdigest() != binding["uncompressed_sha256"]
            or binding["uncompressed_sha256"] != outer["nested_report_sha256"]):
        raise ValueError("Full nested compiler report differs")
    observed = json.loads(nested)
    if (observed["status"] != "SELF_HOSTED_FIXED_CORE_PASS"
            or not observed["checks"] or not all(observed["checks"].values())):
        raise ValueError("Nested compiler checks did not all pass")
    return {"compiler_sha256": binding["compiler_sha256"],
            "outer_checks": len(outer["checks"]), "nested_checks": len(observed["checks"]),
            "wall_seconds": outer["wall_elapsed_ns"] / 1e9}



def original_portable_packages(portable):
    auxiliary = {row["package"] for row in portable["packages"] if row.get("migration_auxiliary") is True}
    if auxiliary != {"trnm-worker-task-state-boundary", "trnm-w1-tile-bridge",
                     "trnm-generation-prepare-boundary", "trnm-pq-public-verify-bridge"}:
        raise ValueError("Unexpected auxiliary migration boundary package")
    public_verify = [row for row in portable["packages"]
                     if row["package"] == "trnm-pq-public-verify-bridge"]
    if (len(public_verify) != 1
            or public_verify[0]["path"] != "trillionnium/crates/trnm-pq-public-verify-bridge"
            or public_verify[0]["module"] != "M01"
            or public_verify[0].get("migration_auxiliary") is not True
            or public_verify[0].get("consensus_authority") is not False
            or public_verify[0].get("production_activation") is not False):
        raise ValueError("Invalid explicit borrowed public verification auxiliary boundary")
    return {row["package"]: row for row in portable["packages"] if row["package"] not in auxiliary}

def check(require_retirement=False):
    inventory = migration_inventory()
    portable = json.loads((ROOT / "config/portability-inventory-v1.json").read_text())
    lock = json.loads((ROOT / "hia/toolchain.lock.json").read_text())
    if inventory["schema"] != "trnm.hia.migration.v1" or inventory["baseline_toolchain"] != lock["revision"]:
        raise ValueError("Migration schema/toolchain identity differs")
    original = original_portable_packages(portable)
    rows = inventory["legacy_packages"]
    if len(rows) != len(original) or {row["package"] for row in rows} != set(original):
        raise ValueError("Migration inventory omitted or duplicated an original package")
    components = inventory["components"]
    kernels, foundations, all_sources = source_inventory(inventory)
    ids = {row["id"] for row in components}
    for row in rows:
        original_row = original[row["package"]]
        if row["legacy_path"] != original_row["path"] or row["module"] != original_row["module"]:
            raise ValueError("Original source ownership changed")
        if not set(row["components"]) <= ids:
            raise ValueError("Unknown component assigned to an original package")
        if row["retirement_accepted"] is not False or not (ROOT / row["legacy_path"]).is_dir():
            raise ValueError("This migration has no accepted full-package retirement witness")
    if (inventory["status"] != "IN_PROGRESS" or inventory["whole_chain_native"] is not False
            or inventory["old_stack_can_be_removed"] is not False
            or inventory["production_activation"] is not False
            or inventory["historical_failures_preserved"] is not True):
        raise ValueError("Unwitnessed whole-project completion or retirement claim")
    archive = ROOT / inventory["history_archive"]
    if not archive.is_file():
        raise ValueError("Missing retained history archive index")
    compiler = compiler_qualification(lock["revision"])
    if require_retirement:
        pending = [row["package"] for row in rows if not row["retirement_accepted"]]
        raise ValueError("Old stack retirement is not accepted: " + ", ".join(pending))
    return {"result": "PASS", "native_source_units": kernels,
            "native_foundations": foundations, "all_hia_source_files": all_sources,
            "legacy_packages_accounted_for": len(rows), "retired_packages": 0,
            "open_gates": [row["id"] for row in inventory["blocking_gates"] if row["state"] != "CLOSED"],
            "archive_index_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "retained_compiler_qualification": compiler,
            "whole_chain_native": False, "old_stack_can_be_removed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-retirement", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.require_retirement), sort_keys=True))
    except (ValueError, KeyError, OSError) as error:
        parser.exit(2, str(error) + "\n")


if __name__ == "__main__":
    main()
