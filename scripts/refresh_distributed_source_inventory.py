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
PRIVATE_OWNER_BRIDGE_MANIFEST_SHA256 = "92ceae1a25d3d375953a3ebf5b502e54ac5a51bf3ee5c79c5df14519f3ab1e9d"
PRIVATE_OWNER_BRIDGE_BINDING_SHA256 = "69292767f0054d89aa1f204be07283a09ed68ecd76a11bf1ce06a09419a3c94c"
PRIVATE_OWNER_BRIDGE_STATIC_INPUTS = (
    PRIVATE_OWNER_BRIDGE_MANIFEST,
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_owner_bridge_selfhost.hex",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_owner_bridge_binding.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/native/private_owner_bridge_sections.ld",
)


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
