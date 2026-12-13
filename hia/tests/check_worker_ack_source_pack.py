"""Verify and build the actual embedded Ack/TaskLock Worker source pack.

--controls-only checks owned path-refusal fixtures without running Cargo.
The complete gate compiles the real include_bytes! inventory, extracts it into
a fresh directory without Git, builds both explicit native profiles there, and
checks the final ELF against the exact archives carried by that source pack.
--with-log additionally selects the thin Event/Progress owner while retaining
both original owners and their complete checks. It shares Ack's single reader
and section script and performs no additional native source compilation.
--with-ingress adds the import-free HIA ingress update. It authenticates the
complete source closure and all instruction bytes from the extracted archive.
The private-owner Rust prerequisite is carried with its complete bindings but
remains unselected in the ordinary Worker; all six native entries must be absent.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time
import traceback
from unittest.mock import patch

from hia.platform.auth_delta_candidate import run_signed_h1 as rust_tools
from hia.platform.worker_journal_ack_append import static_build as ack_static
from hia.platform.worker_journal_log_append import static_build as log_static
from hia.platform.worker_ingress_flush_update import static_build as ingress_static
from hia.platform.worker_task_lock import static_build as lock_static
from hia.platform.worker_journal_write.contract import elf
from hia.tests import check_worker_ack_append_consumer as ack_consumer

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts/refresh_distributed_source_inventory.py"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/native"
LOCK_PIN = "ce77c4607a17e50a733c4f203206e6c38183abdd3aa335d5c706a9d7a4a21068"
ACK_PIN = "027e723878c5f4bfa79ef6d76b0f3ffae4148ce903ac77e4efd6b689b39ae513"
LOG_PIN = "392935f5118437967494a3b3dab9b9709648ef9842df05dbeb13b6c59790294e"
INGRESS_PIN = "47c7971d5e92cb75bfeae00d7693954274d78398340e95b1b3bb9bdab9c3fcef"
INGRESS_BINDING_PIN = "9fc3b0d26989adfa49133f05e8575ff3280a36044c83298d4689895e46841c76"
LEGACY_INPUTS = {
    "hia/src/crypto/sha256_stream.hepta",
    "hia/src/worker_agent/execute_payload_digest.hepta",
    "hia/src/worker_agent/task_state_advance.hepta",
    "hia/toolchain.lock.json",
    BOUNDARY + "/payload_selfhost.hex",
    BOUNDARY + "/selfhost.hex",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    digest, length = sha256(), 0
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
            length += len(block)
    return {"bytes": length, "sha256": digest.hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def load_generator():
    spec = importlib.util.spec_from_file_location("qualified_distributed_source_inventory", GENERATOR)
    require(spec is not None and spec.loader is not None, "Missing inventory generator")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot(generator, names, root=ROOT):
    with patch.object(generator, "ROOT", root):
        return {name: identity(generator.source_file(name)) for name in sorted(names)}


def verified_log_binding(generator):
    """Validate the actual thin artifact and the existing shared dependency."""
    require(generator.LOG_APPEND_MANIFEST_SHA256 == LOG_PIN,
            "Reviewed thin Log source-pack identity changed")
    required = generator.log_append_inputs()
    raw = generator.source_file(generator.LOG_APPEND_MANIFEST).read_bytes()
    require(sha256(raw).hexdigest() == LOG_PIN, "Native Log source manifest differs")
    manifest = json.loads(raw)
    encoded = generator.source_file(BOUNDARY + "/log_append_selfhost.hex").read_bytes()
    require(re.fullmatch(rb"[0-9a-f\n\r\t ]+", encoded) is not None,
            "Unexpected thin Log archive encoding")
    archive = bytes.fromhex(encoded.decode("ascii"))
    require(manifest["archive"] == {"bytes": len(archive), "sha256": sha256(archive).hexdigest()},
            "Native Log archive identity differs")
    require(log_static.rust_binding(manifest, raw)
            == generator.source_file(BOUNDARY + "/log_append_binding.rs").read_bytes(),
            "Native Log generated typed binding differs")
    require(manifest["shared_linker_script"] == {
        "path": generator.ACK_APPEND_STATIC_INPUTS[3],
        **identity(generator.source_file(generator.ACK_APPEND_STATIC_INPUTS[3])),
    }, "Thin Log source pack introduced a different reader layout")
    return required, manifest


def verified_ingress_binding(generator):
    require(generator.INGRESS_FLUSH_UPDATE_MANIFEST_SHA256 == INGRESS_PIN,
            "Reviewed ingress source-pack identity changed")
    required = generator.ingress_flush_update_inputs()
    raw = generator.source_file(generator.INGRESS_FLUSH_UPDATE_MANIFEST).read_bytes()
    require(sha256(raw).hexdigest() == INGRESS_PIN, "Native ingress source manifest differs")
    manifest = json.loads(raw)
    encoded = generator.source_file(BOUNDARY + "/ingress_flush_update_selfhost.hex").read_bytes()
    require(re.fullmatch(rb"[0-9a-f\n\r\t ]+", encoded) is not None,
            "Unexpected ingress archive encoding")
    archive = bytes.fromhex(encoded.decode("ascii"))
    require(manifest["archive"] == {"bytes": len(archive), "sha256": sha256(archive).hexdigest()},
            "Native ingress archive identity differs")
    require(identity(generator.source_file(BOUNDARY + "/ingress_flush_update_binding.rs"))["sha256"]
            == INGRESS_BINDING_PIN, "Native ingress generated typed binding differs")
    return required, manifest


def verified_inventory(generator, *, with_log=False, with_ingress=False):
    require(generator.TASK_LOCK_MANIFEST_SHA256 == LOCK_PIN
            and generator.ACK_APPEND_MANIFEST_SHA256 == ACK_PIN
            and set(generator.WORKER_STATIC_INPUTS) == LEGACY_INPUTS,
            "Retained source-pack identities or old static inputs changed")
    rendered = generator.render()
    require(generator.OUTPUT.read_text() == rendered, "Refresh the exact embedded source inventory first")
    names = re.findall(r'^        "([A-Za-z0-9_./+\-]+)",$', rendered, re.MULTILINE)
    require(names and names == sorted(set(names)), "Embedded source path roster is ambiguous")
    required = (set(generator.task_lock_inputs()) | set(generator.ack_append_inputs()) | LEGACY_INPUTS)
    require(required <= set(names), "Embedded inventory omitted a reviewed native source or artifact")
    manifests = {}
    for owner, static, pin in (("task_lock", lock_static, LOCK_PIN), ("ack_append", ack_static, ACK_PIN)):
        base = ROOT / BOUNDARY
        raw = (base / (owner + "_source.json")).read_bytes()
        require(sha256(raw).hexdigest() == pin, "Native source manifest differs")
        manifest = json.loads(raw)
        encoded = (base / (owner + "_selfhost.hex")).read_bytes()
        require(re.fullmatch(rb"[0-9a-f\n\r\t ]+", encoded) is not None, "Unexpected native archive encoding")
        archive = bytes.fromhex(encoded.decode("ascii"))
        require(manifest["archive"] == {"bytes": len(archive), "sha256": sha256(archive).hexdigest()}
                and static.rust_binding(manifest, raw) == (base / (owner + "_binding.rs")).read_bytes(),
                "Native archive or generated typed binding differs")
        script = manifest["linker_script"]
        require(script == {"path": BOUNDARY + "/" + owner + "_sections.ld",
                           **identity(base / (owner + "_sections.ld"))}, "Native section script differs")
        manifests[owner] = manifest
    if with_log:
        required, manifest = verified_log_binding(generator)
        require(set(required) <= set(names), "Embedded inventory omitted a thin Log source or binding")
        require(manifest["shared_ack"]["archive"] == manifests["ack_append"]["archive"]
                and manifest["shared_ack"]["members"] == manifests["ack_append"]["members"],
                "Thin Log did not select the same already-verified shared owner")
        manifests["log_append"] = manifest
    if with_ingress:
        required, manifest = verified_ingress_binding(generator)
        require(set(required) <= set(names), "Embedded inventory omitted an ingress source or binding")
        manifests["ingress_flush_update"] = manifest
    required = generator.private_owner_bridge_inputs()
    require(required <= set(names), "Embedded inventory omitted a private-owner bridge source or binding")
    manifests["private_owner_bridge"] = json.loads(
        generator.source_file(generator.PRIVATE_OWNER_BRIDGE_MANIFEST).read_bytes())
    return names, manifests


def path_controls(generator, output, *, with_log=False, with_ingress=False):
    """All mutations stay in fresh, owned fixtures outside the repository."""
    output.mkdir(parents=True, exist_ok=False)
    fixture, outside = output / "root", output / "owned-outside"
    fixture.mkdir()
    outside.mkdir()
    (fixture / "allowed").mkdir()
    (fixture / "allowed/good.rs").write_bytes(b"owned good source\n")
    (fixture / "allowed/name-with+punctuation.rs").write_bytes(b"owned punctuation source\n")
    (outside / "sentinel").write_bytes(b"owned sentinel must remain exact\n")
    (fixture / "leaf-link").symlink_to(outside / "sentinel")
    (fixture / "directory-link").symlink_to(outside, target_is_directory=True)
    os.link(outside / "sentinel", fixture / "hard-link")
    os.mkfifo(fixture / "owned-fifo", 0o600)
    sentinel = identity(outside / "sentinel")
    cases = [
        ("absolute", str(outside / "sentinel")),
        ("parent", "../owned-outside/sentinel"),
        ("interior-parent", "allowed/../../owned-outside/sentinel"),
        ("dot", "./allowed/good.rs"),
        ("interior-dot", "allowed/./good.rs"),
        ("empty-component", "allowed//good.rs"),
        ("leading-slash", "/allowed/good.rs"),
        ("trailing-slash", "allowed/good.rs/"),
        ("backslash", "allowed\\good.rs"),
        ("drive-prefix", "C:/allowed/good.rs"),
        ("newline", "allowed/good.rs\n"),
        ("quote", 'allowed/"good.rs'),
        ("nul", "allowed/good.rs\0"),
        ("unicode", "allowed/源.rs"),
        ("empty", ""),
        ("none", None),
        ("integer", 7),
        ("list", ["allowed/good.rs"]),
        ("leaf-symlink", "leaf-link"),
        ("parent-symlink", "directory-link/sentinel"),
        ("hard-link", "hard-link"),
        ("fifo", "owned-fifo"),
        ("directory", "allowed"),
        ("missing", "allowed/missing.rs"),
        ("file-as-parent", "allowed/good.rs/child"),
    ]
    results = []
    with patch.object(generator, "ROOT", fixture):
        for name in ("allowed/good.rs", "allowed/name-with+punctuation.rs"):
            require(generator.source_file(name) == fixture / name, "Canonical owned path was refused")
        for label, supplied in cases:
            try:
                generator.source_file(supplied)
            except (ValueError, FileNotFoundError, NotADirectoryError) as error:
                results.append({"case": label, "path": supplied, "status": "REJECTED", "reason": str(error)})
            else:
                raise ValueError("Unsafe source path was accepted: " + label)
    owners = [
        ("task_lock", generator.task_lock_inputs, generator.TASK_LOCK_MANIFEST),
        ("ack_append", generator.ack_append_inputs, generator.ACK_APPEND_MANIFEST),
        ("private_owner_bridge", generator.private_owner_bridge_inputs,
         generator.PRIVATE_OWNER_BRIDGE_MANIFEST),
    ]
    if with_log:
        owners.append(("log_append", generator.log_append_inputs, generator.LOG_APPEND_MANIFEST))
    if with_ingress:
        owners.append(("ingress_flush_update", generator.ingress_flush_update_inputs,
                       generator.INGRESS_FLUSH_UPDATE_MANIFEST))
    for owner, function, relative in owners:
        target = fixture / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        original = (ROOT / relative).read_bytes()
        target.write_bytes(original + b"\n")
        with patch.object(generator, "ROOT", fixture):
            try:
                function()
            except ValueError as error:
                require("manifest identity differs" in str(error), "Manifest rejection happened at the wrong boundary")
                results.append({"case": owner + "-manifest-byte", "status": "REJECTED", "reason": str(error)})
            else:
                raise ValueError("Changed pinned manifest was accepted")
        target.write_bytes(original)
        first = next(iter(json.loads(original)["sources"]))
        source = fixture / first
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(b"owned deliberately changed source\n")
        with patch.object(generator, "ROOT", fixture):
            try:
                function()
            except ValueError as error:
                require("source identity differs" in str(error), "Source rejection happened at the wrong boundary")
                results.append({"case": owner + "-source-byte", "status": "REJECTED", "reason": str(error)})
            else:
                raise ValueError("Changed reviewed source byte was accepted")
    if with_log:
        # Each replacement is a new owned copy. Resolve and validate the real
        # canonical path first, then substitute only that one known input.
        resolve = generator.source_file
        mutations = [
            ("log-shared-ack-" + Path(name).name, name, generator.log_append_inputs,
             "shared Ack manifest identity differs" if name == generator.ACK_APPEND_MANIFEST
             else "shared Ack binding identity differs")
            for name in generator.ACK_APPEND_STATIC_INPUTS
        ]
        mutations += [
            ("log-native-archive-byte", BOUNDARY + "/log_append_selfhost.hex",
             lambda: verified_log_binding(generator), "Native Log archive identity differs"),
            ("log-native-binding-byte", BOUNDARY + "/log_append_binding.rs",
             lambda: verified_log_binding(generator), "Native Log generated typed binding differs"),
        ]
        changed = output / "changed-binding-bytes"
        changed.mkdir()
        for label, name, verify, message in mutations:
            original_path = resolve(name)
            original = original_path.read_bytes()
            if name.endswith(".hex"):
                mutated = (b"1" if original[:1] == b"0" else b"0") + original[1:]
            else:
                mutated = original + b"\n"
            replacement = changed / label
            replacement.write_bytes(mutated)

            def replaced(requested, *, selected=name, owned=replacement):
                actual = resolve(requested)
                return owned if requested == selected else actual

            with patch.object(generator, "source_file", replaced):
                try:
                    verify()
                except ValueError as error:
                    require(message in str(error), "Shared-owner rejection happened at the wrong boundary")
                    results.append({"case": label, "status": "REJECTED", "reason": str(error)})
                else:
                    raise ValueError("Changed thin/shared native binding was accepted: " + label)
            require(original_path.read_bytes() == original, "A real native binding was changed by a control")
    if with_ingress:
        resolve = generator.source_file
        changed = output / "changed-ingress-bytes"
        changed.mkdir()
        for label, name, message in (
            ("ingress-native-archive-byte", BOUNDARY + "/ingress_flush_update_selfhost.hex",
             "Native ingress archive identity differs"),
            ("ingress-native-binding-byte", BOUNDARY + "/ingress_flush_update_binding.rs",
             "Native ingress generated typed binding differs"),
        ):
            original_path = resolve(name)
            original = original_path.read_bytes()
            mutated = ((b"1" if original[:1] == b"0" else b"0") + original[1:]
                       if name.endswith(".hex") else original + b"\n")
            replacement = changed / label
            replacement.write_bytes(mutated)

            def replaced(requested, *, selected=name, owned=replacement):
                actual = resolve(requested)
                return owned if requested == selected else actual

            with patch.object(generator, "source_file", replaced):
                try:
                    verified_ingress_binding(generator)
                except ValueError as error:
                    require(message in str(error), "Ingress rejection happened at the wrong boundary")
                    results.append({"case": label, "status": "REJECTED", "reason": str(error)})
                else:
                    raise ValueError("Changed ingress native binding was accepted: " + label)
            require(original_path.read_bytes() == original, "A real ingress binding was changed by a control")
    resolve = generator.source_file
    changed = output / "changed-private-owner-bridge-bytes"
    changed.mkdir()
    for label, name, message in (
        ("private-bridge-archive-byte", generator.PRIVATE_OWNER_BRIDGE_STATIC_INPUTS[1],
         "private-owner bridge archive identity differs"),
        ("private-bridge-binding-byte", generator.PRIVATE_OWNER_BRIDGE_STATIC_INPUTS[2],
         "private-owner bridge typed binding identity differs"),
        ("private-bridge-section-plan-byte", generator.PRIVATE_OWNER_BRIDGE_STATIC_INPUTS[3],
         "private-owner bridge section plan identity differs"),
    ):
        original_path = resolve(name)
        original = original_path.read_bytes()
        mutated = ((b"1" if original[:1] == b"0" else b"0") + original[1:]
                   if name.endswith(".hex") else original + b"\n")
        replacement = changed / label
        replacement.write_bytes(mutated)

        def replaced(requested, *, selected=name, owned=replacement):
            actual = resolve(requested)
            return owned if requested == selected else actual

        with patch.object(generator, "source_file", replaced):
            try:
                generator.private_owner_bridge_inputs()
            except ValueError as error:
                require(message in str(error), "Private bridge rejection happened at the wrong boundary")
                results.append({"case": label, "status": "REJECTED", "reason": str(error)})
            else:
                raise ValueError("Changed private-owner bridge binding was accepted: " + label)
        require(original_path.read_bytes() == original, "A real private bridge binding changed during a control")
    require(identity(outside / "sentinel") == sentinel
            and len(results) == 34 + 8 * int(with_log) + 4 * int(with_ingress),
            "Owned path controls changed their sentinel or omitted a case")
    result = {"status": "PASS", "canonical_paths": 2, "rejected_paths_and_identities": results,
              "outside_owned_sentinel_unchanged": True, "host_private_directories_scanned": False}
    save(output / "result.json", result)
    return result


def extracted_snapshot(generator, root, expected_names):
    names, directories = [], set()
    expected_directories = {parent.as_posix() for name in expected_names
                            for parent in Path(name).parents if parent.as_posix() != "."}
    for directory, children, files in os.walk(root, followlinks=False):
        for name in children:
            item = Path(directory) / name
            require(stat.S_ISDIR(item.lstat().st_mode), "Linked or irregular extracted source directory")
            directories.add(item.relative_to(root).as_posix())
        for name in files:
            names.append((Path(directory) / name).relative_to(root).as_posix())
    require(set(names) == set(expected_names) and directories == expected_directories,
            "Extracted source pack contains missing or extra files/directories")
    require(not (root / ".git").exists(), "Source-pack proof unexpectedly depends on a Git checkout")
    return snapshot(generator, names, root)


class Commands:
    def __init__(self, output, generator, names):
        self.output, self.generator = output, generator
        self.names = sorted(set(names) | {
            GENERATOR.relative_to(ROOT).as_posix(), Path(__file__).relative_to(ROOT).as_posix(),
            Path(ack_consumer.__file__).relative_to(ROOT).as_posix(),
            Path(ack_consumer.retained.__file__).relative_to(ROOT).as_posix(),
            Path(ack_static.__file__).relative_to(ROOT).as_posix(),
            Path(log_static.__file__).relative_to(ROOT).as_posix(),
            Path(ingress_static.__file__).relative_to(ROOT).as_posix(),
            Path(lock_static.__file__).relative_to(ROOT).as_posix(),
            Path(rust_tools.__file__).relative_to(ROOT).as_posix(),
        })
        self.expected = snapshot(generator, self.names)
        self.pack, self.pack_expected, self.records = None, None, []
        save(output / "source-before.json", self.expected)

    def run(self, name, argv, *, env=None, cwd=ROOT, timeout=240):
        directory = self.output / "commands" / f"{len(self.records):03d}-{name}"
        directory.mkdir(parents=True, exist_ok=False)
        before = snapshot(self.generator, self.names)
        save(directory / "source-before.json", before)
        require(before == self.expected, "Source-pack inputs changed before " + name)
        pack_before = None
        if self.pack is not None:
            pack_before = extracted_snapshot(self.generator, self.pack, self.pack_expected)
            require(pack_before == self.pack_expected, "Extracted source changed before " + name)
            save(directory / "pack-before.json", pack_before)
        argv = list(map(str, argv))
        executable = Path(argv[0]).resolve(strict=True)
        tool_before = identity(executable)
        start = time.monotonic()
        code, timed_out, launch_error = None, False, None
        with (directory / "stdout.raw").open("wb") as stdout, (directory / "stderr.raw").open("wb") as stderr:
            try:
                process = subprocess.run(argv, cwd=cwd, env=env, stdout=stdout, stderr=stderr, timeout=timeout)
                code = process.returncode
            except subprocess.TimeoutExpired:
                timed_out = True
            except OSError as error:
                launch_error = repr(error)
        after = snapshot(self.generator, self.names)
        save(directory / "source-after.json", after)
        pack_after = None
        if self.pack is not None:
            pack_after = extracted_snapshot(self.generator, self.pack, self.pack_expected)
            save(directory / "pack-after.json", pack_after)
        row = {
            "name": name, "argv": argv, "cwd": str(cwd), "exit_code": code,
            "timed_out": timed_out, "launch_error": launch_error, "timeout_seconds": timeout,
            "seconds": time.monotonic() - start, "executable": str(executable),
            "executable_before": tool_before, "executable_after": identity(executable),
            "source_unchanged": before == after == self.expected,
            "pack_unchanged": pack_before == pack_after == self.pack_expected,
            "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
            "ack_profile": (env or os.environ).get("TRNM_WORKER_ACK_APPEND_PROFILE"),
            "task_lock_profile": (env or os.environ).get("TRNM_WORKER_TASK_LOCK_PROFILE"),
            "log_profile": (env or os.environ).get("TRNM_WORKER_LOG_APPEND_PROFILE"),
            "ingress_profile": (env or os.environ).get("TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE"),
        }
        save(directory / "command.json", row)
        self.records.append({"directory": str(directory), **row})
        save(self.output / "commands.json", self.records)
        require(row["source_unchanged"] and row["pack_unchanged"]
                and row["executable_before"] == row["executable_after"],
                "Source-pack command changed a frozen source or executable: " + name)
        require(code == 0 and not timed_out and launch_error is None,
                "Source-pack command failed; retained raw streams: " + str(directory))
        return subprocess.CompletedProcess(argv, code, (directory / "stdout.raw").read_bytes(),
                                           (directory / "stderr.raw").read_bytes())


def fixed_toolchain(commands):
    def recorded(argv, *, data=None, env=None, timeout=240, cwd=ROOT):
        require(data is None, "Unexpected fixed toolchain input")
        return commands.run("rust-toolchain", argv, env=env, timeout=timeout, cwd=cwd)

    with patch.object(rust_tools, "call", recorded):
        cargo, env, runtime = rust_tools.toolchain()
    for key in ("TRNM_WORKER_TASK_STATE_PROFILE", "TRNM_WORKER_PAYLOAD_DIGEST_PROFILE",
                "TRNM_WORKER_TASK_LOCK_PROFILE", "TRNM_WORKER_ACK_APPEND_PROFILE",
                "TRNM_WORKER_LOG_APPEND_PROFILE", "TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE"):
        env.pop(key, None)
    return cargo, env, runtime


def extract_inventory(commands, generator, names, env, runtime):
    source = commands.output / "extract.rs"
    extractor = commands.output / "extract-embedded-source"
    code = r'''use std::{fs, io::{self, Write}, path::PathBuf};
mod inventory { include!(@INVENTORY@); }
fn main() -> io::Result<()> {
    let root = PathBuf::from(std::env::args_os().nth(1).expect("new output root"));
    fs::create_dir(&root)?;
    let mut previous = "";
    let mut total = 0usize;
    for &(name, bytes) in inventory::FILES {
        assert!(name > previous);
        assert!(name.bytes().all(|b| b.is_ascii_alphanumeric() || b"_./+-".contains(&b)));
        assert!(name.split('/').all(|part| !part.is_empty() && part != "." && part != ".."));
        let path = root.join(name);
        fs::create_dir_all(path.parent().expect("source parent"))?;
        let mut file = fs::OpenOptions::new().write(true).create_new(true).open(path)?;
        file.write_all(bytes)?;
        total += bytes.len();
        previous = name;
    }
    println!("{{\"files\":{},\"bytes\":{}}}", inventory::FILES.len(), total);
    Ok(())
}
'''.replace("@INVENTORY@", json.dumps(str(generator.OUTPUT)))
    source.write_text(code)
    compile_env = {**env, "CARGO_MANIFEST_DIR": str(ROOT / "trillionnium/crates/trnm-pon-node")}
    compiled = commands.run("compile-real-include-bytes", [env["RUSTC"], "--edition=2021", "-Dwarnings",
                            "-Cdebuginfo=0", "-Copt-level=0", source, "-o", extractor],
                            env=compile_env, timeout=60)
    require(not compiled.stdout and not compiled.stderr, "Embedded extractor compilation emitted diagnostics")
    pack = commands.output / "source-pack"
    executed = commands.run("extract-real-include-bytes", [extractor, pack], env=runtime, timeout=60)
    require(not executed.stderr, "Embedded extractor emitted diagnostics")
    actual = extracted_snapshot(generator, pack, names)
    expected = {name: commands.expected[name] for name in names}
    require(actual == expected, "Actual include_bytes extraction changed source bytes")
    size = sum(row["bytes"] for row in actual.values())
    require(json.loads(executed.stdout) == {"files": len(names), "bytes": size},
            "Actual embedded extraction count differs")
    commands.pack, commands.pack_expected = pack, expected
    save(commands.output / "extracted-source.json", actual)
    save(commands.output / "source-pack-ready.json", {
        "files": len(names), "bytes": size, "source_root": str(pack),
        "actual_include_bytes_extraction": True, "git_metadata_present": False,
        "extractor": identity(extractor), "extractor_source": identity(source),
    })
    return pack


def unpack_archive(commands, pack, owner, manifest):
    """Recover reference objects from the exact archive shipped in this pack."""
    output = commands.output / (owner + "-archive")
    output.mkdir()
    encoded = (pack / BOUNDARY / (owner + "_selfhost.hex")).read_bytes()
    require(re.fullmatch(rb"[0-9a-f\n\r\t ]+", encoded) is not None, "Extracted archive encoding differs")
    raw = bytes.fromhex(encoded.decode("ascii"))
    require(manifest["archive"] == {"bytes": len(raw), "sha256": sha256(raw).hexdigest()},
            "Extracted source-pack archive differs")
    archive = output / "owner.a"
    archive.write_bytes(raw)
    if owner == "ack_append":
        members = [name for name, _ in ack_static.MEMBERS]
    elif owner == "task_lock":
        members = list(lock_static.MEMBERS)
    elif owner == "log_append":
        members = [name for name, _ in log_static.MEMBERS]
    else:
        raise ValueError("Unknown source-pack native owner: " + owner)
    ar = Path("/usr/bin/ar").resolve(strict=True)
    listing = commands.run(owner + "-archive-members", [ar, "t", archive], timeout=30)
    require(not listing.stderr and listing.stdout == ("\n".join(members) + "\n").encode()
            and set(members) == set(manifest["members"]), "Extracted archive member roster differs")
    objects = output / "objects"
    objects.mkdir()
    for member in members:
        response = commands.run(owner + "-read-" + member, [ar, "p", archive, member], timeout=30)
        require(not response.stderr, "Archive member read emitted diagnostics")
        (objects / member).write_bytes(response.stdout)
        require(identity(objects / member) == manifest["members"][member],
                "Extracted archive member bytes differ: " + member)
    native = output / "native"
    native.mkdir()
    if owner == "ack_append":
        for member, relative in ack_static.MEMBERS:
            target = native / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(objects / member, target)
        _, sections, _, _ = elf((objects / "append-shared.o").read_bytes())
        reader = native / "append/reader/owner.elf"
        reader.parent.mkdir(parents=True, exist_ok=True)
        reader.write_bytes(sections[".wja_read_rx"]["data"] + sections[".wja_read_rw"]["data"])
    elif owner == "task_lock":
        for member in members:
            shutil.copyfile(objects / member, native / member)
        _, sections, _, _ = elf((objects / "adapter.o").read_bytes())
        reader = native / "lock/owner.elf"
        reader.parent.mkdir()
        reader.write_bytes(sections[".wtl_lock_rx"]["data"] + sections[".wtl_lock_rw"]["data"])
    else:
        # The thin archive carries no reader image. Its exact objects use the
        # already recovered Ack reader/cache and are checked in the final ELF.
        for member, relative in log_static.MEMBERS:
            shutil.copyfile(objects / member, native / relative)
        reader = None
    save(output / "recovered.json", {"archive": identity(archive),
         "members": {name: identity(objects / name) for name in members},
         "reader_image": identity(reader) if reader else None,
         "shared_reader_owner": "ack_append" if owner == "log_append" else None,
         "origin": "actual-extracted-source-pack-archive"})
    return output


def unpack_ingress_archive(commands, pack, manifest):
    """Read the exact one-object ingress archive actually extracted from Rust."""
    output = commands.output / "ingress-archive"
    output.mkdir()
    encoded = (pack / BOUNDARY / "ingress_flush_update_selfhost.hex").read_bytes()
    require(re.fullmatch(rb"[0-9a-f\n\r\t ]+", encoded) is not None,
            "Extracted ingress archive encoding differs")
    archive = output / "owner.a"
    archive.write_bytes(bytes.fromhex(encoded.decode("ascii")))
    require(identity(archive) == manifest["archive"], "Extracted ingress archive identity differs")
    ar = Path("/usr/bin/ar").resolve(strict=True)
    members = commands.run("ingress-archive-members", [ar, "t", archive], timeout=30)
    require(not members.stderr and members.stdout == b"ingress_update.o\n",
            "Extracted ingress archive member roster differs")
    member = commands.run("ingress-read-object", [ar, "p", archive, "ingress_update.o"], timeout=30)
    require(not member.stderr, "Ingress archive member read emitted diagnostics")
    obj = output / "ingress_update.o"
    obj.write_bytes(member.stdout)
    require(identity(obj) == manifest["renamed_object"], "Extracted ingress object identity differs")
    shutil.copyfile(pack / BOUNDARY / "ingress_flush_update_source.json",
                    output / "ingress_flush_update_source.json")
    save(output / "recovered.json", {"archive": identity(archive), "object": identity(obj),
         "origin": "actual-extracted-source-pack-archive", "git_metadata_required": False})
    return output


def build_worker(commands, pack, target, cargo, env, manifests, *, with_log=False, with_ingress=False):
    workspace = pack / "trillionnium"
    rust_tools.check_cargo_context(workspace, env)
    metadata = commands.run("pack-workspace-metadata", [cargo, "metadata", "--locked", "--offline",
                            "--no-deps", "--format-version=1", "--manifest-path", workspace / "Cargo.toml"],
                            env=env, cwd=workspace)
    graph = json.loads(metadata.stdout)
    require(graph["workspace_root"] == str(workspace) and len(graph["workspace_members"]) == 28
            and set(graph["workspace_members"]) == {package["id"] for package in graph["packages"]}
            and all(Path(package["manifest_path"]).is_relative_to(workspace / "crates")
                    for package in graph["packages"]), "Extracted Cargo workspace graph differs")
    selected = {**env, "TRNM_WORKER_ACK_APPEND_PROFILE": "selfhost",
                "TRNM_WORKER_TASK_LOCK_PROFILE": "selfhost"}
    if with_log:
        selected["TRNM_WORKER_LOG_APPEND_PROFILE"] = "selfhost"
    if with_ingress:
        selected["TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE"] = "selfhost"
    rust_tools.check_cargo_context(workspace, selected)
    features = ["worker-task-lock-candidate", "worker-task-state-candidate"]
    build = commands.run("build-native-worker-from-pack", [cargo, "build", "--locked", "--offline",
                         "--manifest-path", workspace / "Cargo.toml", "--target-dir", target,
                         "-p", "trnm-worker-agent", "--bin", "trnm-worker-agent",
                         "--features", ",".join(features), "--message-format=json"],
                         env=selected, cwd=workspace)
    rust_tools.check_cargo_context(workspace, selected)
    events = [json.loads(line) for line in build.stdout.splitlines()]
    require(events and events[-1] == {"reason": "build-finished", "success": True},
            "Cargo did not complete the extracted native Worker build")
    agent = workspace / "crates/trnm-worker-agent"
    found = [event for event in events if event.get("reason") == "compiler-artifact"
             and event.get("manifest_path") == str(agent / "Cargo.toml") and event.get("executable")]
    require(len(found) == 1 and found[0]["target"]["kind"] == ["bin"]
            and found[0]["target"]["name"] == "trnm-worker-agent"
            and found[0]["target"]["src_path"] == str(agent / "src/main.rs")
            and found[0]["profile"]["test"] is False and found[0]["features"] == features,
            "Extracted build produced an unexpected Worker artifact")
    binary = Path(found[0]["executable"]).resolve(strict=True)
    require(binary.is_relative_to(target), "Worker artifact escaped the selected target")
    preserved = commands.output / "worker-from-source-pack"
    before = identity(binary)
    shutil.copyfile(binary, preserved)
    require(before == identity(binary) == identity(preserved), "Extracted Worker changed during preservation")
    ack = unpack_archive(commands, pack, "ack_append", manifests["ack_append"])
    lock = unpack_archive(commands, pack, "task_lock", manifests["task_lock"])
    recovered = {"ack_append": ack, "task_lock": lock}
    inspection = {
        "artifact": identity(preserved),
        "ack_append": ack_consumer.inspect_image(preserved, ack, True),
        "task_lock": lock_static.inspect_static_consumer(preserved, lock / "native"),
    }
    raw = preserved.read_bytes()
    _, _, symbols, _ = elf(raw)
    private = manifests["private_owner_bridge"]
    require(not any(row["name"] in private["six_public_entries"] and row["section"]
                    for row in symbols(".symtab")),
            "Unselected source-pack Worker linked the private-owner prerequisite")
    inspection["private_owner_bridge"] = {
        "complete_source_inputs_carried": len(private["sources"]),
        "worker_consumer_selected": False, "public_native_entries_in_worker": [],
    }
    if with_log:
        log = unpack_archive(commands, pack, "log_append", manifests["log_append"])
        recovered["log_append"] = log
        objects = {name: log / "objects" / name for name, _ in log_static.MEMBERS}
        require(not any(row["name"] in log_static.DEFINITIONS and not row["section"]
                        for row in symbols(".dynsym")), "Thin native Log operation remained a runtime import")
        thin = log_static.inspect_thin_objects(objects)
        text = log_static.inspect_thin_text(raw, objects)
        require(inspection["ack_append"]["reader_image_exact"]
                and inspection["ack_append"]["single_embedded_reader_cache"],
                "Thin Log must share the already-qualified Ack reader/cache")
        inspection["log_append"] = {
            "artifact": identity(preserved), "thin_object_contract": thin, "text": text,
            "shared_append_objects": len(ack_static.MEMBERS), "thin_objects": len(log_static.MEMBERS),
            "shared_linker_script": manifests["log_append"]["shared_linker_script"],
            "one_append_reader_cache": True, "second_reader_image_in_archive": False,
            "rwx": False, "executable_stack": False, "relro": True,
        }
    else:
        require(not any(row["name"] in log_static.DEFINITIONS and row["section"]
                        for row in symbols(".symtab")), "Unselected source-pack build contains native Log")
    if with_ingress:
        manifest = manifests["ingress_flush_update"]
        ingress = unpack_ingress_archive(commands, pack, manifest)
        inspection["ingress_flush_update"] = {
            "artifact": identity(preserved),
            "text": ingress_static.inspect_linked_text(raw, ingress),
            "archive": identity(ingress / "owner.a"),
            "source_inputs": len(manifest["sources"]),
        }
        require(identity(ingress / "owner.a") == manifest["archive"]
                and identity(ingress / "ingress_update.o") == manifest["renamed_object"],
                "Recovered ingress reference bytes changed during final ELF checks")
    else:
        require(not any(row["name"] == ingress_static.SYMBOL and row["section"]
                        for row in symbols(".symtab")), "Unselected source-pack build contains native ingress")
    for owner, directory in recovered.items():
        require(identity(directory / "owner.a") == manifests[owner]["archive"]
                and {name: identity(directory / "objects" / name) for name in manifests[owner]["members"]}
                == manifests[owner]["members"], "Recovered native reference bytes changed during final ELF checks")
    require(identity(preserved) == before
            and all(inspection[owner]["artifact"] == before for owner in recovered),
            "Final owner checks did not inspect the same preserved Worker bytes")
    save(commands.output / "final-worker.json", inspection)
    return inspection


def qualify(output, target=None, *, controls_only=False, reuse_target=False,
            with_log=False, with_ingress=False):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Source-pack evidence must be outside the repository")
    output.mkdir(parents=True, exist_ok=False)
    generator = load_generator()
    stage, commands = "path-controls", None
    small_names = [GENERATOR.relative_to(ROOT).as_posix(), Path(__file__).relative_to(ROOT).as_posix(),
                   generator.TASK_LOCK_MANIFEST, generator.ACK_APPEND_MANIFEST]
    private = json.loads(generator.source_file(generator.PRIVATE_OWNER_BRIDGE_MANIFEST).read_bytes())
    small_names += [*private["sources"], *generator.PRIVATE_OWNER_BRIDGE_STATIC_INPUTS]
    if with_log:
        log_manifest = json.loads(generator.source_file(generator.LOG_APPEND_MANIFEST).read_bytes())
        small_names += [*log_manifest["sources"], *generator.LOG_APPEND_STATIC_INPUTS,
                        *generator.ACK_APPEND_STATIC_INPUTS]
    if with_ingress:
        ingress_manifest = json.loads(generator.source_file(generator.INGRESS_FLUSH_UPDATE_MANIFEST).read_bytes())
        small_names += [*ingress_manifest["sources"], *generator.INGRESS_FLUSH_UPDATE_STATIC_INPUTS]
    small_before = snapshot(generator, small_names)
    save(output / "controls-source-before.json", small_before)
    try:
        controls = path_controls(generator, output / "path-controls", with_log=with_log,
                                 with_ingress=with_ingress)
        small_after = snapshot(generator, small_names)
        save(output / "controls-source-after.json", small_after)
        require(small_before == small_after, "Path-control sources changed during execution")
        if controls_only:
            result = {"schema": "trnm.worker-ack-source-pack-controls.v1", "status": "PASS",
                      "mode": "controls-only", "controls": controls, "source_unchanged": True,
                      "source_pack_extracted": False, "worker_built": False}
            if with_log:
                result["schema"] = "trnm.worker-log-source-pack-controls.v1"
                result["with_log"] = True
            if with_ingress:
                result["schema"] = "trnm.worker-ingress-source-pack-controls.v1"
                result["with_ingress"] = True
        else:
            stage = "current-embedded-inventory"
            names, manifests = verified_inventory(generator, with_log=with_log, with_ingress=with_ingress)
            commands = Commands(output, generator, names)
            target = Path(target or output / "target").resolve()
            require(not target.is_relative_to(ROOT) and not target.is_relative_to(output / "source-pack"),
                    "Cargo target must be outside both source trees")
            require(not target.exists() or reuse_target, "Select --reuse-target for an existing build cache")
            target.mkdir(parents=True, exist_ok=True)
            stage = "fixed-rust-toolchain"
            cargo, env, runtime = fixed_toolchain(commands)
            stage = "actual-include-bytes-extraction"
            pack = extract_inventory(commands, generator, names, env, runtime)
            stage = "native-worker-build-and-elf"
            inspection = build_worker(commands, pack, target, cargo, env, manifests,
                                      with_log=with_log, with_ingress=with_ingress)
            after = snapshot(generator, commands.names)
            save(output / "source-after.json", after)
            pack_after = extracted_snapshot(generator, pack, names)
            save(output / "pack-after.json", pack_after)
            require(after == commands.expected and pack_after == commands.pack_expected,
                    "Final source-pack identity changed")
            result = {
                "schema": "trnm.worker-ack-embedded-source-pack.v1", "status": "PASS",
                "files": len(names), "bytes": sum(row["bytes"] for row in pack_after.values()),
                "ack_source_inputs": 138, "task_lock_source_inputs": 109,
                "retained_old_static_inputs": sorted(LEGACY_INPUTS),
                "ack_binding_files": list(generator.ACK_APPEND_STATIC_INPUTS),
                "task_lock_binding_files": list(generator.TASK_LOCK_STATIC_INPUTS),
                "controls": controls, "source_pack": str(pack), "source_pack_extracted": True,
                "actual_include_bytes_extraction": True, "git_metadata_present": False,
                "worker_built": True, "final_worker": inspection,
                "source_unchanged": True, "source_pack_unchanged": True,
                "original_worker_tests_run": False, "whole_worker_native": False,
                "production_activation": False,
            }
            if with_log:
                result.update({"schema": "trnm.worker-log-embedded-source-pack.v1", "with_log": True,
                               "log_source_inputs": 167,
                               "log_binding_files": list(generator.LOG_APPEND_STATIC_INPUTS),
                               "shared_append_script": generator.ACK_APPEND_STATIC_INPUTS[3],
                               "one_append_reader_cache": True})
            if with_ingress:
                result.update({"schema": "trnm.worker-ingress-embedded-source-pack.v1", "with_ingress": True,
                               "ingress_source_inputs": 15,
                               "ingress_binding_files": list(generator.INGRESS_FLUSH_UPDATE_STATIC_INPUTS)})
        save(output / "result.json", result)
        return result
    except Exception as error:
        (output / "failure.txt").write_text(traceback.format_exc())
        save(output / "result.json", {
            "schema": "trnm.worker-ack-source-pack-failure.v1", "status": "FAIL",
            "stage": stage, "error": repr(error), "controls_only": controls_only,
            "with_log": with_log, "with_ingress": with_ingress,
            "commands_completed": len(commands.records) if commands else 0,
            "failure_observations_retained": True,
        })
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--reuse-target", action="store_true")
    parser.add_argument("--with-log", action="store_true")
    parser.add_argument("--with-ingress", action="store_true")
    args = parser.parse_args()
    result = qualify(args.output, args.target_dir, controls_only=args.controls_only,
                     reuse_target=args.reuse_target, with_log=args.with_log, with_ingress=args.with_ingress)
    print(json.dumps({"status": result["status"], "controls_only": args.controls_only,
                      "files": result.get("files"), "worker_built": result["worker_built"],
                      "with_log": args.with_log, "with_ingress": args.with_ingress,
                      "output": str(args.output.resolve())}, sort_keys=True))
