#!/usr/bin/env python3
"""Refresh only the embedded native runner inventory; never scan host/private files."""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import subprocess
import os
import re
import shutil
import stat
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"

# The Worker candidate configurations authenticate these specific inputs
# before linking. Do not extend the generic inventory to arbitrary HIA or hex files.
WORKER_STATIC_INPUTS = (
    "hia/src/crypto/sha256_stream.hepta",
    "hia/src/worker_agent/execute_payload_digest.hepta",
    "hia/src/worker_agent/task_state_advance.hepta",
    "hia/toolchain.lock.json",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/payload_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/selfhost.hex",
)

TASK_LOCK_MANIFEST = "trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_source.json"
TASK_LOCK_MANIFEST_SHA256 = "ce77c4607a17e50a733c4f203206e6c38183abdd3aa335d5c706a9d7a4a21068"
TASK_LOCK_STATIC_INPUTS = (
    TASK_LOCK_MANIFEST,
    "trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_binding.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_sections.ld",
)

ACK_APPEND_MANIFEST = "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_source.json"
ACK_APPEND_MANIFEST_SHA256 = "027e723878c5f4bfa79ef6d76b0f3ffae4148ce903ac77e4efd6b689b39ae513"
ACK_APPEND_STATIC_INPUTS = (
    ACK_APPEND_MANIFEST,
    "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_binding.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_sections.ld",
)

LOG_APPEND_MANIFEST = "trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_source.json"
LOG_APPEND_MANIFEST_SHA256 = "392935f5118437967494a3b3dab9b9709648ef9842df05dbeb13b6c59790294e"
LOG_APPEND_STATIC_INPUTS = (
    LOG_APPEND_MANIFEST,
    "trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_binding.rs",
)

INGRESS_FLUSH_UPDATE_MANIFEST = "trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_source.json"
INGRESS_FLUSH_UPDATE_MANIFEST_SHA256 = "47c7971d5e92cb75bfeae00d7693954274d78398340e95b1b3bb9bdab9c3fcef"
INGRESS_FLUSH_UPDATE_STATIC_INPUTS = (
    INGRESS_FLUSH_UPDATE_MANIFEST,
    "trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_binding.rs",
)

PRIVATE_OWNER_BRIDGE_MANIFEST = "trillionnium/crates/trnm-worker-task-state-boundary/native/private_owner_bridge_source.json"
PRIVATE_OWNER_BRIDGE_MANIFEST_SHA256 = "184fd4ec88955e0fdff202bfb9a1dd381e0ed6efd48680cbbd46d6a7f577d8a6"
PRIVATE_OWNER_BRIDGE_BINDING_SHA256 = "10b9fb679d1570cdc1d746ef0004b14d991edcc64109c2fb212992e7edc167b3"
PRIVATE_OWNER_BRIDGE_STATIC_INPUTS = (
    PRIVATE_OWNER_BRIDGE_MANIFEST,
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_owner_bridge_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_owner_bridge_binding.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_owner_bridge_sections.ld",
)

# A distinct nineteen-object product. These pins do not rebind or replace the
# frozen sixteen-object owner above. Candidate source identities describe a
# separate checkout; this inventory continues to carry the unchanged originals.
PRIVATE_SUBMISSION_V6_MANIFEST = "trillionnium/crates/trnm-worker-task-state-boundary/native/private_submission_v6_source.json"
PRIVATE_SUBMISSION_V6_MANIFEST_SHA256 = "e00b1bf8c6568e828bffe1d0b3ee4ac03f39e2f3d7e9f248367efabac28d7204"
PRIVATE_SUBMISSION_V6_BINDING_SHA256 = "da4b1cbc38c4fc352035fffe2a706afb28748ff5e899051b7d7bae35632256db"
PRIVATE_SUBMISSION_V6_STATIC_INPUTS = (
    PRIVATE_SUBMISSION_V6_MANIFEST,
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_submission_v6_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_submission_v6_binding.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_submission_v6_sections.ld",
)
PRIVATE_SUBMISSION_V6_ARCHIVE = {
    "bytes": 1405708,
    "sha256": "1ae3857c117013f3a3dfd2ba31494cd3060dfb497140d7d3df7d41882c589e2e",
}
PRIVATE_SUBMISSION_V6_MEMBERS = (
    "auto-v2.o", "v2-replay.o", "manual-typed.o", "auto-v1.o", "clock.o", "clock-millis.o",
    "commitment.o", "manual-raw.o", "manual-policy.o", "auto-policy.o", "auto-record.o",
    "auto-replay.o", "typed-encode.o", "typed-prepare.o", "typed-record.o", "typed-tmpl.o",
    "custody-v3.o", "automatic-continuation-v3.o", "manual-continuation-v4.o",
)
PRIVATE_SUBMISSION_V6_PUBLIC = tuple("trnm_worker_private_" + name for name in (
    "automatic_acquire_v3", "automatic_diagnostic_release_v2", "automatic_prepare_v3",
    "automatic_release_v3", "automatic_resume_v3", "automatic_submission_v1",
    "automatic_submission_v2", "automatic_view_v3", "manual_acquire_v4", "manual_append_v1",
    "manual_destroy_v4", "manual_release_resources_v4", "manual_submission_v1", "manual_view_v4",
    "owner_context_v1", "raw_prepare_v4", "resource_acquire_v3", "resource_context_state_v3",
    "resource_fd_v3", "resource_metadata_v3", "resource_release_v3", "typed_prepare_v4", "typed_resume_v4",
))
PRIVATE_SUBMISSION_V6_GENUINE = (
    "wms_encode_hia", "wms_prepare_hia", "wms_record_hia", "wms_template_hia",
    "wpa_commitment_hia", "wpa_policy_hia", "wpa_record_hia", "wpa_replay_hia",
    "wpav2_replay_hia", "wpm_policy_hia", "wpov2_millis_hia",
)
PRIVATE_SUBMISSION_V6_GLOBALS = tuple(sorted((*PRIVATE_SUBMISSION_V6_PUBLIC, *PRIVATE_SUBMISSION_V6_GENUINE,
    "trnm_private_owner_now_ms_v2", "wpm_context", "wpm_context_acquire", "wpm_context_release",
    "wpm_create_dirs", "wpm_file_close", "wpm_file_metadata", "wpm_path_parent", "wpm_statx_state")))
PRIVATE_SUBMISSION_V6_CANDIDATES = tuple("trillionnium/crates/trnm-worker-agent/" + name for name in (
    "Cargo.toml", "build.rs", "private_submission_v6_build.rs", "src/commit_salt.rs", "src/main.rs",
    "src/private_native_v6/custody.rs", "src/private_submission_consumer_tests.rs",
    "src/private_submission_dispatch.rs", "src/private_submission_v6.rs",
))


def source_file(name):
    """Resolve only canonical, unaliased files beneath this repository root."""
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_./+-]+", name):
        raise ValueError(f"invalid source path: {name!r}")
    parts = name.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError(f"noncanonical source path: {name}")
    item = ROOT
    for index, part in enumerate(parts):
        item /= part
        metadata = item.lstat()
        if stat.S_ISLNK(metadata.st_mode):
            raise ValueError(f"linked source path: {name}")
        if index != len(parts) - 1 and not stat.S_ISDIR(metadata.st_mode):
            raise ValueError(f"not a source directory: {name}")
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
        raise ValueError(f"not an unaliased regular source file: {name}")
    return item


def task_lock_inputs():
    """Include the reviewed owner's entire source closure without a HIA glob."""
    raw = source_file(TASK_LOCK_MANIFEST).read_bytes()
    if sha256(raw).hexdigest() != TASK_LOCK_MANIFEST_SHA256:
        raise ValueError("reviewed Worker task-lock manifest identity differs")
    manifest = json.loads(raw)
    inputs = manifest["sources"]
    if (manifest["schema"] != "trnm.worker-task-lock-static-binding.v1"
            or manifest["target"] != "x86_64-unknown-linux-gnu"
            or len(inputs) != 109
            or manifest["linker_script"]["path"] != TASK_LOCK_STATIC_INPUTS[3]):
        raise ValueError("reviewed Worker task-lock source closure differs")
    for name, expected in inputs.items():
        content = source_file(name).read_bytes()
        if expected != {"bytes": len(content), "sha256": sha256(content).hexdigest()}:
            raise ValueError(f"Worker task-lock source identity differs: {name}")
    return set(inputs) | set(TASK_LOCK_STATIC_INPUTS)


def ack_append_inputs():
    """Retain the qualified Ack closure and four binding files explicitly."""
    raw = source_file(ACK_APPEND_MANIFEST).read_bytes()
    if sha256(raw).hexdigest() != ACK_APPEND_MANIFEST_SHA256:
        raise ValueError("reviewed Worker Ack manifest identity differs")
    manifest = json.loads(raw)
    inputs = manifest["sources"]
    if (manifest["schema"] != "trnm.worker-ack-append-static-binding.v1"
            or manifest["target"] != "x86_64-unknown-linux-gnu"
            or len(inputs) != 138
            or manifest["linker_script"]["path"] != ACK_APPEND_STATIC_INPUTS[3]):
        raise ValueError("reviewed Worker Ack source closure differs")
    for name, expected in inputs.items():
        content = source_file(name).read_bytes()
        if expected != {"bytes": len(content), "sha256": sha256(content).hexdigest()}:
            raise ValueError(f"Worker Ack source identity differs: {name}")
    return set(inputs) | set(ACK_APPEND_STATIC_INPUTS)


def log_append_inputs():
    """Carry the exact thin Log closure and reuse the existing shared owner."""
    raw = source_file(LOG_APPEND_MANIFEST).read_bytes()
    if sha256(raw).hexdigest() != LOG_APPEND_MANIFEST_SHA256:
        raise ValueError("reviewed Worker Log manifest identity differs")
    manifest = json.loads(raw)
    inputs = manifest["sources"]
    if (manifest["schema"] != "trnm.worker-log-append-static-binding.v1"
            or manifest["target"] != "x86_64-unknown-linux-gnu"
            or len(inputs) != 167
            or set(manifest["members"]) != {"log-adapter.o", "log-encoder.o"}
            or manifest["exports"] != ["trnm_worker_journal_append_log_borrowed_v1",
                                       "trnm_worker_journal_log_append_event_v1",
                                       "trnm_worker_journal_log_append_progress_v1"]
            or manifest["required_imports"] != ["trnm_worker_journal_append_v1"]
            or manifest["reader_or_cache_storage"] is not False
            or manifest["standalone_start"] is not False
            or manifest["one_append_reader_cache"] is not True
            or manifest["shared_linker_script"]["path"] != ACK_APPEND_STATIC_INPUTS[3]):
        raise ValueError("reviewed Worker Log source closure differs")
    for name, expected in inputs.items():
        content = source_file(name).read_bytes()
        if expected != {"bytes": len(content), "sha256": sha256(content).hexdigest()}:
            raise ValueError(f"Worker Log source identity differs: {name}")
    ack_raw = source_file(ACK_APPEND_MANIFEST).read_bytes()
    ack_identity = {"bytes": len(ack_raw), "sha256": sha256(ack_raw).hexdigest()}
    if (ack_identity["sha256"] != ACK_APPEND_MANIFEST_SHA256
            or manifest["shared_ack"]["manifest"] != ack_identity
            or manifest["shared_ack"]["source_inputs"] != 138):
        raise ValueError("Worker Log shared Ack manifest identity differs")
    ack = json.loads(ack_raw)
    if (manifest["shared_ack"]["archive"] != ack["archive"]
            or manifest["shared_ack"]["members"] != ack["members"]
            or manifest["shared_linker_script"] != ack["linker_script"]):
        raise ValueError("Worker Log shared Ack owner identity differs")
    expected_files = manifest["shared_ack"]["binding_files"]
    if set(expected_files) != {Path(name).name for name in ACK_APPEND_STATIC_INPUTS}:
        raise ValueError("Worker Log shared Ack binding roster differs")
    for name in ACK_APPEND_STATIC_INPUTS:
        content = source_file(name).read_bytes()
        if expected_files[Path(name).name] != {"bytes": len(content), "sha256": sha256(content).hexdigest()}:
            raise ValueError(f"Worker Log shared Ack binding identity differs: {name}")
    return set(inputs) | set(LOG_APPEND_STATIC_INPUTS) | {ACK_APPEND_STATIC_INPUTS[3]}


def ingress_flush_update_inputs():
    """Carry the complete import-free ingress input closure and its exact archive."""
    raw = source_file(INGRESS_FLUSH_UPDATE_MANIFEST).read_bytes()
    if sha256(raw).hexdigest() != INGRESS_FLUSH_UPDATE_MANIFEST_SHA256:
        raise ValueError("reviewed Worker ingress manifest identity differs")
    manifest = json.loads(raw)
    inputs = manifest["sources"]
    if (manifest["schema"] != "trnm.worker-ingress-flush-update-static.v1"
            or manifest["target"] != "x86_64-unknown-linux-gnu"
            or manifest["backend"] != "selfhost"
            or manifest["self_hosted"] is not True
            or manifest["fallback_used"] is not False
            or manifest["imports"] != []
            or manifest["symbol"] != "trnm_worker_ingress_flush_update_hia_v1"
            or len(inputs) != 15):
        raise ValueError("reviewed Worker ingress source closure differs")
    for name, expected in inputs.items():
        content = source_file(name).read_bytes()
        if expected != {"bytes": len(content), "sha256": sha256(content).hexdigest()}:
            raise ValueError(f"Worker ingress source identity differs: {name}")
    return set(inputs) | set(INGRESS_FLUSH_UPDATE_STATIC_INPUTS)


def private_owner_bridge_inputs():
    """Carry the admitted boundary prerequisite without selecting the Worker."""
    raw = source_file(PRIVATE_OWNER_BRIDGE_MANIFEST).read_bytes()
    if sha256(raw).hexdigest() != PRIVATE_OWNER_BRIDGE_MANIFEST_SHA256:
        raise ValueError("reviewed private-owner bridge manifest identity differs")
    manifest = json.loads(raw)
    inputs = manifest["sources"]
    if (manifest["schema"] != "trnm.worker-private-owner-rust-bridge.v2"
            or manifest["target"] != "x86_64-unknown-linux-gnu"
            or manifest["backend"] != "selfhost"
            or manifest["self_hosted"] is not True
            or manifest["whole_archive"] is not True
            or manifest["fallback_used"] is not False
            or manifest["worker_consumer_selected"] is not False
            or manifest["original_rust_error_equivalence"] is not False
            or manifest["allocator_panic_poisoning_clock_equivalence"] is not False
            or manifest["production_activation"] is not False
            or manifest["genuine_hia_objects"] != 11 or len(inputs) != 371
            or manifest["archive"] != {"bytes": 1381714,
                "sha256": "324523d0509ea25ad66e270d12ab53cf6b37333e31cd0c53cb482aceef9a50e7"}):
        raise ValueError("reviewed private-owner bridge scope or source closure differs")
    for name, expected in inputs.items():
        content = source_file(name).read_bytes()
        if expected != {"bytes": len(content), "sha256": sha256(content).hexdigest()}:
            raise ValueError(f"private-owner bridge source identity differs: {name}")
    encoded = source_file(PRIVATE_OWNER_BRIDGE_STATIC_INPUTS[1]).read_bytes()
    if re.fullmatch(rb"[0-9a-f\n]+", encoded) is None:
        raise ValueError("private-owner bridge archive encoding differs")
    archive = bytes.fromhex(encoded.decode("ascii"))
    if manifest["archive"] != {"bytes": len(archive), "sha256": sha256(archive).hexdigest()}:
        raise ValueError("private-owner bridge archive identity differs")
    binding = source_file(PRIVATE_OWNER_BRIDGE_STATIC_INPUTS[2]).read_bytes()
    if sha256(binding).hexdigest() != PRIVATE_OWNER_BRIDGE_BINDING_SHA256:
        raise ValueError("private-owner bridge typed binding identity differs")
    script = source_file(PRIVATE_OWNER_BRIDGE_STATIC_INPUTS[3]).read_bytes()
    if manifest["linker_script"] != {"bytes": len(script), "sha256": sha256(script).hexdigest()}:
        raise ValueError("private-owner bridge section plan identity differs")
    return set(inputs) | set(PRIVATE_OWNER_BRIDGE_STATIC_INPUTS)


def private_submission_v6_identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def private_submission_v6_archive_members(raw):
    """Read only the pinned GNU ar format; never invoke or extract its objects."""
    if not raw.startswith(b"!<arch>\n"):
        raise ValueError("private submission v6 archive header differs")
    offset, names, identities, table, metadata = 8, [], {}, None, set()
    while offset < len(raw):
        header = raw[offset:offset + 60]
        if len(header) != 60 or header[58:] != b"`\n" or not header[48:58].strip().isdigit():
            raise ValueError("private submission v6 archive member framing differs")
        size = int(header[48:58]); begin = offset + 60; end = begin + size
        if end + size % 2 > len(raw) or size % 2 and raw[end:end + 1] != b"\n":
            raise ValueError("private submission v6 archive member extent differs")
        token = header[:16].decode("ascii").rstrip()
        content = raw[begin:end]
        offset = end + size % 2
        if token in ("/", "//"):
            if token in metadata or names:
                raise ValueError("private submission v6 archive metadata differs")
            metadata.add(token)
            if token == "//":
                table = content
            continue
        if token.startswith("/"):
            if table is None or not token[1:].isdigit():
                raise ValueError("private submission v6 archive long name differs")
            at = int(token[1:])
            if at >= len(table) or at and table[at - 1:at] != b"\n":
                raise ValueError("private submission v6 archive long name boundary differs")
            stop = table.find(b"/\n", at)
            if stop < 0:
                raise ValueError("private submission v6 archive long name is unterminated")
            name = table[at:stop].decode("ascii")
        else:
            if not token.endswith("/"):
                raise ValueError("private submission v6 archive short name differs")
            name = token[:-1]
        if re.fullmatch(r"[A-Za-z0-9_.+-]+", name) is None or name in identities:
            raise ValueError("private submission v6 archive member identity is ambiguous")
        names.append(name)
        identities[name] = private_submission_v6_identity(content)
    if metadata != {"/", "//"}:
        raise ValueError("private submission v6 archive metadata roster differs")
    return names, identities


def private_submission_v6_binding(manifest, raw):
    """Require the typed binding to encode exactly this admitted source domain."""
    rows = [
        "// Generated by worker_private_submission_static_v6.package; checked before staging.",
        'pub const COMPILER_SHA256: &str = "' + manifest["compiler_sha256"] + '";',
        'pub const TOOLCHAIN_COMMIT: &str = "' + manifest["toolchain_commit"] + '";',
        'pub const MANIFEST_SHA256: &str = "' + sha256(raw).hexdigest() + '";',
        "pub const ARCHIVE_BYTES: usize = " + str(manifest["archive"]["bytes"]) + ";",
        'pub const ARCHIVE_SHA256: &str = "' + manifest["archive"]["sha256"] + '";',
        "pub const SCRIPT_BYTES: usize = " + str(manifest["linker_script"]["bytes"]) + ";",
        'pub const SCRIPT_SHA256: &str = "' + manifest["linker_script"]["sha256"] + '";',
        "pub const NATIVE_GLOBALS: &[&str] = &[",
    ]
    rows += ["    " + json.dumps(name) + "," for name in manifest["static_owner"]["defined_globals"]]
    rows += ["];", "pub const SOURCES: &[(&str, usize, &str)] = &["]
    rows += ["    (" + json.dumps(name) + ", " + str(value["bytes"]) + ", "
             + json.dumps(value["sha256"]) + ")," for name, value in manifest["sources"].items()]
    rows.extend(("];", "pub const CANDIDATE_SOURCES: &[(&str, usize, &str)] = &["))
    rows += ["    (" + json.dumps(name) + ", " + str(value["bytes"]) + ", "
             + json.dumps(value["sha256"]) + ")," for name, value in manifest["candidate_sources"].items()]
    return ("\n".join(rows + ["];", ""])).encode()


def private_submission_v6_inputs():
    """Admit the complete separate v6 package without changing frozen owners."""
    raw = source_file(PRIVATE_SUBMISSION_V6_MANIFEST).read_bytes()
    if sha256(raw).hexdigest() != PRIVATE_SUBMISSION_V6_MANIFEST_SHA256:
        raise ValueError("reviewed private submission v6 manifest identity differs")

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("private submission v6 manifest has duplicate fields")
        return result

    def valid_identity(value):
        return (isinstance(value, dict) and set(value) == {"bytes", "sha256"}
                and type(value["bytes"]) is int and 0 <= value["bytes"] <= 64 * 1024 * 1024
                and isinstance(value["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None)

    manifest = json.loads(raw, object_pairs_hook=unique)
    fields = set("allocator_panic_poisoning_clock_equivalence archive backend candidate_sources compiler_sha256 "
                 "complete_continuation_objects fallback_used genuine_hia_objects linker_script "
                 "original_rust_error_equivalence production_activation public_entries schema self_hosted sources "
                 "static_owner target toolchain_commit whole_archive worker_consumer_selected".split())
    if not isinstance(manifest, dict) or set(manifest) != fields:
        raise ValueError("private submission v6 manifest shape differs")
    inputs, candidate, owner = manifest["sources"], manifest["candidate_sources"], manifest["static_owner"]
    if (manifest["schema"] != "trnm.worker-private-submission-rust-bridge.v6"
            or manifest["target"] != "x86_64-unknown-linux-gnu" or manifest["backend"] != "selfhost"
            or manifest["compiler_sha256"] != "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
            or manifest["toolchain_commit"] != "f33d8da316de8fdf27b504371f1a5310997ff548"
            or any(manifest[key] is not True for key in ("self_hosted", "whole_archive"))
            or any(manifest[key] is not False for key in (
                "fallback_used", "worker_consumer_selected", "original_rust_error_equivalence",
                "allocator_panic_poisoning_clock_equivalence", "production_activation"))
            or manifest["genuine_hia_objects"] != 11 or manifest["complete_continuation_objects"] != 19
            or manifest["public_entries"] != list(PRIVATE_SUBMISSION_V6_PUBLIC)
            or manifest["archive"] != PRIVATE_SUBMISSION_V6_ARCHIVE
            or not valid_identity(manifest["linker_script"])
            or not isinstance(inputs, dict) or len(inputs) != 435
            or not isinstance(candidate, dict) or set(candidate) != set(PRIVATE_SUBMISSION_V6_CANDIDATES)
            or not all(valid_identity(value) for value in (*inputs.values(), *candidate.values()))
            or not isinstance(owner, dict)):
        raise ValueError("reviewed private submission v6 scope or source closure differs")
    if (owner.get("schema") != "trnm.worker-private-submission-portable-static-binding.v6"
            or owner.get("native_manifest_schema") != "trnm.worker-private-submission-static.v6"
            or owner.get("status") != "PASS" or owner.get("archive") != manifest["archive"]
            or owner.get("complete_continuation_objects") != 19
            or owner.get("member_order") != list(PRIVATE_SUBMISSION_V6_MEMBERS)
            or not isinstance(owner.get("members"), dict)
            or set(owner["members"]) != set(PRIVATE_SUBMISSION_V6_MEMBERS)
            or not all(valid_identity(value) for value in owner["members"].values())
            or owner.get("public") != list(PRIVATE_SUBMISSION_V6_PUBLIC)
            or owner.get("defined_globals") != list(PRIVATE_SUBMISSION_V6_GLOBALS)
            or not isinstance(owner.get("genuine_hia_objects"), dict)
            or set(owner["genuine_hia_objects"]) != set(PRIVATE_SUBMISSION_V6_GENUINE)
            or owner.get("runtime_imports") != ["__errno_location", "calloc", "clock_gettime", "free"]
            or owner.get("complete_archive_link_flags") != ["--whole-archive", "--no-whole-archive"]
            or owner.get("safe_rust_facade") != "worker_private_submission_facade_v6"
            or any(owner.get(key) is not True for key in (
                "rust_custodian_required_for_complete_entries", "archive_reproducible",
                "exactly_one_private_context_and_cache"))
            or any(owner.get(key) is not False for key in (
                "fallback_used", "frozen_v2_archive_relabelled", "runtime_host_business_proxy",
                "production_dispatch_changed", "production_activation", "semantic_qualification_by_this_build",
                "whole_worker_native"))
            or not isinstance(owner.get("sources"), dict) or len(owner["sources"]) != 428
            or any(inputs.get(name) != value for name, value in owner["sources"].items())):
        raise ValueError("private submission v6 nineteen-object owner shape differs")
    for name, expected in inputs.items():
        content = source_file(name).read_bytes()
        if expected != private_submission_v6_identity(content):
            raise ValueError(f"private submission v6 source identity differs: {name}")
    # Execute only the source-pinned, read-only transform after its entire
    # original input closure has passed. Never write candidate bytes here.
    transform_name = "hia/platform/worker_private_consumer_v3/transform.py"
    transform_path = source_file(transform_name)
    transform_raw = transform_path.read_bytes()
    if private_submission_v6_identity(transform_raw) != inputs.get(transform_name):
        raise ValueError("private submission v6 transform source changed")
    namespace = {"__file__": str(transform_path), "__name__": "private_submission_v6_inventory_transform"}
    exec(compile(transform_raw, str(transform_path), "exec", dont_inherit=True), namespace)
    effective = {name: private_submission_v6_identity(content) for name, content in namespace["preview"](ROOT).items()}
    if effective != candidate:
        raise ValueError("private submission v6 candidate source identities differ")
    encoded = source_file(PRIVATE_SUBMISSION_V6_STATIC_INPUTS[1]).read_bytes()
    if re.fullmatch(rb"[0-9a-f\n]+", encoded) is None:
        raise ValueError("private submission v6 archive encoding differs")
    archive = bytes.fromhex(encoded.decode("ascii"))
    canonical = archive.hex()
    if (manifest["archive"] != private_submission_v6_identity(archive)
            or encoded != ("\n".join(canonical[i:i + 128] for i in range(0, len(canonical), 128)) + "\n").encode()):
        raise ValueError("private submission v6 archive identity or canonical encoding differs")
    member_order, members = private_submission_v6_archive_members(archive)
    if member_order != owner["member_order"] or members != owner["members"]:
        raise ValueError("private submission v6 archive members differ")
    script = source_file(PRIVATE_SUBMISSION_V6_STATIC_INPUTS[3]).read_bytes()
    script_source = "hia/platform/worker_private_manual_append/owner_sections.ld"
    if (manifest["linker_script"] != private_submission_v6_identity(script)
            or owner.get("linker_script") != {"source": script_source, **manifest["linker_script"]}
            or inputs.get(script_source) != manifest["linker_script"]):
        raise ValueError("private submission v6 section plan identity differs")
    binding = source_file(PRIVATE_SUBMISSION_V6_STATIC_INPUTS[2]).read_bytes()
    if (sha256(binding).hexdigest() != PRIVATE_SUBMISSION_V6_BINDING_SHA256
            or binding != private_submission_v6_binding(manifest, raw)):
        raise ValueError("private submission v6 typed binding identity differs")
    return set(inputs) | set(PRIVATE_SUBMISSION_V6_STATIC_INPUTS)


def render():
    if shutil.which("rg"):
        args = ["rg", "--files", "trillionnium/crates", "config", "-g", "*.rs", "-g", "Cargo.toml", "-g", "*.json", "-g", "*.der"]
        paths = set(subprocess.check_output(args, cwd=ROOT, text=True).splitlines())
    else:
        # Hosted runners need not install ripgrep. Git applies the repository's
        # ignore rules and also includes new development sources before commit.
        raw = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others",
                                       "--exclude-standard", "--", "trillionnium/crates", "config"], cwd=ROOT)
        paths = {path for item in raw.split(b"\0") if item
                 for path in [item.decode("utf-8")]
                 if Path(path).suffix in {".rs", ".json", ".der"} or Path(path).name == "Cargo.toml"}
    paths.update(("trillionnium/Cargo.toml", "trillionnium/Cargo.lock", str(OUTPUT.relative_to(ROOT))))
    paths.update(WORKER_STATIC_INPUTS)
    paths.update(task_lock_inputs())
    paths.update(ack_append_inputs())
    paths.update(log_append_inputs())
    paths.update(ingress_flush_update_inputs())
    paths.update(private_owner_bridge_inputs())
    paths.update(private_submission_v6_inputs())
    rows = ["// Embedded exact bytes. Regenerate inventory when adding native source files.", "pub const FILES: &[(&str, &[u8])] = &["]
    for path in sorted(paths):
        source_file(path)
        rows.extend(("    (", f'        "{path}",', "        include_bytes!(concat!(", '            env!("CARGO_MANIFEST_DIR"),', f'            "/../../../{path}"', "        )),", "    ),"))
    rows.append("];")
    return "\n".join(rows) + "\n"

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = render()
    if args.check:
        if OUTPUT.read_text() != content:
            raise SystemExit("distributed native source inventory differs; refresh before freezing source")
    else:
        # Compilation must never observe a half-written include file.
        with tempfile.NamedTemporaryFile("w", dir=OUTPUT.parent, prefix=".distributed-inventory-", delete=False) as temporary:
            temporary.write(content)
            temporary.flush()
            os.fsync(temporary.fileno())
            pending = Path(temporary.name)
        try:
            pending.chmod(0o644)
            os.replace(pending, OUTPUT)
        finally:
            pending.unlink(missing_ok=True)
    print("distributed source inventory: PASS")
