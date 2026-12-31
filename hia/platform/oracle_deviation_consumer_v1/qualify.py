"""Qualify signed Oracle deviation, actual Cargo linkage and all retained Oracle paths."""
from __future__ import annotations
import argparse
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import time
from types import SimpleNamespace
from . import publish
from hia.platform.oracle_id_consumer_v1 import qualify as retained_id
from hia.platform.oracle_policy_consumer_v1 import qualify as retained_policy
from hia.platform.oracle_snapshot_guards_consumer_v1 import qualify as retained_snapshot

ROOT = publish.ROOT
FEATURE = "oracle-deviation-candidate"
PROFILE = "TRNM_ORACLE_DEVIATION_PROFILE"
need, state = publish.require, publish.file_state
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
ADAPTER_TESTS = tuple("deviation_hia::tests::" + name for name in (
    "typed_halves_preserve_signed_extremes_and_saturation_order",
    "ordinary_snapshot_and_observation_reach_both_native_operations",
    "original_error_order_and_inclusive_positive_boundary_are_preserved",
    "foreign_words_and_out_of_contract_native_outputs_are_rejected",
))


def rust_observations(raw):
    rows = re.findall(rb"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", raw, re.M)
    totals = {name: sum(int(row[index]) for row in rows) for index, name in
              enumerate(("passed", "failed", "ignored", "measured", "filtered"))}
    names = [name.decode() for name in re.findall(rb"^test ([A-Za-z0-9_:]+) \.\.\.", raw, re.M)]
    passed = [name.decode() for name in re.findall(rb"^test ([A-Za-z0-9_:]+) \.\.\. ok\r?$", raw, re.M)]
    return {**totals, "summary_count": len(rows), "named_test_count": len(names)}, names, passed


def environment(output, target=None):
    publish.require(not any(value for key, value in os.environ.items()
                            if key.startswith("CARGO_TARGET_") and key.endswith("_RUNNER")),
                    "unbound Cargo test runner override")
    env = {key: value for key, value in os.environ.items()
           if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))
           and key not in {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                           "RUSTC_WORKSPACE_WRAPPER", "RUSTC_BOOTSTRAP", "CARGO_BUILD_TARGET",
                           "CARGO_BUILD_BUILD_DIR"}}
    env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",
               CARGO_TARGET_DIR=str(target or output / "cargo-target"), CARGO_BUILD_JOBS="2",
               RUST_TEST_THREADS="1", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never",
               RUST_BACKTRACE="0", RUST_LIB_BACKTRACE="0")
    return env


def executable_text(raw):
    publish.require(len(raw) >= 64, "short ordinary Oracle ELF")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    publish.require(head[0][:7] == b"\x7fELF\x02\x01\x01" and head[1] in (2, 3)
                    and head[2] == 62 and head[11] == 64, "ordinary Oracle ELF target differs")
    offset, count, names = head[6], head[12], head[13]
    publish.require(0 < count <= 4096 and names < count and offset + count * 64 <= len(raw),
                    "ordinary Oracle section geometry differs")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * 64) for i in range(count)]
    def payload(row):
        publish.require(row[4] + row[5] <= len(raw), "ordinary Oracle section outside ELF")
        return raw[row[4]:row[4] + row[5]]
    strings = payload(sections[names]); matches = []
    for row in sections:
        publish.require(row[0] < len(strings) and b"\0" in strings[row[0]:], "ordinary Oracle section name differs")
        if strings[row[0]:strings.index(0, row[0])] == b".text":
            publish.require(row[1:3] == (1, 6), "ordinary Oracle text flags differ")
            matches.append(payload(row))
    publish.require(len(matches) == 1, "one ordinary Oracle text section required")
    return matches[0]


def artifact_identity(path, limit=512 << 20, *, links=1):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical file required")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == links and before.st_size <= limit,
         "bounded regular file with exact link count required")
    digest = hashlib.sha256()
    count = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        need(state(os.fstat(stream.fileno())) == state(before), "file changed before read")
        while chunk := stream.read(1 << 20):
            count += len(chunk)
            need(count <= limit, "file grew beyond its bound")
            digest.update(chunk)
        need(count == before.st_size, "file extent differs from its complete read")
        need(state(os.fstat(stream.fileno())) == state(before), "file changed during read")
    need(state(path.lstat()) == state(before), "file path changed during read")
    return {"path": str(path), "bytes": before.st_size, "sha256": digest.hexdigest(),
            "device": before.st_dev, "inode": before.st_ino, "mode": stat.S_IMODE(before.st_mode),
            "uid": before.st_uid, "gid": before.st_gid, "links": before.st_nlink}


def symbol_offset(raw, wanted):
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    rows = [struct.unpack_from("<IIQQQQIIQQ", raw, head[6] + index * 64) for index in range(head[12])]
    def payload(row):
        need(row[1] != 8 and row[4] + row[5] <= len(raw), "ELF symbol section extent differs")
        return raw[row[4]:row[4] + row[5]]
    def string(table, offset):
        need(0 <= offset < len(table) and b"\0" in table[offset:], "ELF symbol string differs")
        return table[offset:table.index(0, offset)]
    names = payload(rows[head[13]])
    texts = [(index, row) for index, row in enumerate(rows) if string(names, row[0]) == b".text"]
    need(len(texts) == 1, "one executable text section required")
    text_index, text = texts[0]
    tables = [row for row in rows if row[1] == 2]
    need(len(tables) == 1, "one actual unstripped Cargo symbol table required")
    table = tables[0]
    need(table[9] == 24 and table[5] % 24 == 0 and table[6] < len(rows), "ELF symbol table shape differs")
    names = payload(rows[table[6]]); entries = payload(table); matches = []
    for offset in range(0, len(entries), 24):
        name, info, other, section, address, size = struct.unpack_from("<IBBHQQ", entries, offset)
        if string(names, name) == wanted.encode("ascii"):
            need(info >> 4 == 1 and other == 0 and section == text_index
                 and text[3] <= address < text[3] + text[5], "ordinary native export identity differs")
            matches.append(address - text[3])
    need(len(matches) <= 1, "duplicate ordinary native export")
    return matches[0] if matches else None


def compiler_inputs(env, command):
    tools = {}
    for name, selected in (("cargo", "cargo"), ("rustc", env.get("RUSTC", "rustc"))):
        found = shutil.which(selected, path=env["PATH"])
        need(found is not None, "required compiler tool unavailable: " + name)
        path = Path(found).resolve(strict=True)
        need(path.name == name, "use the actual pinned compiler, not a toolchain proxy")
        tools[name] = path
    env["RUSTC"] = str(tools["rustc"])
    # Cargo test children may execute rustc; its driver lives outside rustlib.
    library = tools["rustc"].parent.parent / "lib"
    need(library.resolve(strict=True) == library, "canonical compiler library directory required")
    env["LD_LIBRARY_PATH"] = str(library) + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    drivers = tuple(library.glob("librustc_driver-*.so"))
    need(len(drivers) == 1, "one actual compiler driver required")
    tools["driver"] = drivers[0]
    pins = {name: artifact_identity(path) for name, path in tools.items()}
    cargo = command("cargo-version", [tools["cargo"], "--version"], timeout=30).decode()
    rustc = command("rust-version", [tools["rustc"], "-Vv"], timeout=30).decode()
    need(cargo.split()[:2] == ["cargo", "1.95.0"] and "release: 1.95.0\n" in rustc
         and "commit-hash: " + RUST_COMMIT + "\n" in rustc
         and "host: x86_64-unknown-linux-gnu\n" in rustc, "qualified Rust/Cargo 1.95.0 x86_64 required")
    sysroot = Path(command("rust-sysroot", [tools["rustc"], "--print", "sysroot"], timeout=30).decode().strip())
    need(sysroot.resolve(strict=True) == sysroot and library == sysroot / "lib", "actual Rust sysroot differs")
    need({name: artifact_identity(path) for name, path in tools.items()} == pins,
         "actual compiler or driver changed during version checks")
    return tools, pins, {"cargo": cargo, "rustc": rustc}


def unittest_complete(output, label, count):
    raw = publish.read_file(output / (label + ".stderr.raw"))
    observed = re.findall(rb"(?m)^Ran (\d+) tests? in ", raw)
    need(observed == [str(count).encode()] and b"\nOK\n" in raw and b"skipped=" not in raw,
         "complete original Python suite required: " + label)


def cargo_text(path, target):
    path = Path(path); pin = cargo_identity(path, target); before = path.lstat()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        need(state(os.fstat(stream.fileno())) == state(before), "Cargo ELF changed before reading")
        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
            text = executable_text(mapped)
            export = symbol_offset(mapped, publish.native.SYMBOL)
        need(state(os.fstat(stream.fileno())) == state(before), "Cargo ELF changed during reading")
    need(state(path.lstat()) == state(before) and cargo_identity(path, target) == pin,
         "Cargo ELF or exact alias changed")
    return text, export, pin


def command_runner(output, report, environment):
    def command(name, argv, *, selected=None, expected_error=None, cwd=ROOT, extra=None,
                timeout=2400, required_passed=(), expected_names=None):
        env = dict(environment)
        if selected is not None:
            env[PROFILE] = selected
        if extra:
            env.update(extra)
        argv = list(map(str, argv)); started = time.monotonic(); timed_out = False
        try:
            process = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            timed_out = True
            process = SimpleNamespace(returncode=None, stdout=error.stdout or b"", stderr=error.stderr or b"")
        except OSError as error:
            process = SimpleNamespace(returncode=None, stdout=b"", stderr=(repr(error) + "\n").encode())
        row = {"name": name, "argv": argv, "cwd": str(cwd), "returncode": process.returncode,
               "elapsed_seconds": time.monotonic() - started, "timed_out": timed_out,
               "profile": selected, "expected_error": expected_error, "extra_environment": extra or {}}
        for stream in ("stdout", "stderr"):
            raw = getattr(process, stream); path = name + "." + stream + ".raw"
            with (output / path).open("xb") as file:
                file.write(raw)
            row[stream] = {"path": path, **publish.identity(raw)}
        row["passed"] = (not timed_out and type(process.returncode) is int
                         and (process.returncode == 0 if expected_error is None else
                              process.returncode != 0 and expected_error.encode() in process.stdout + process.stderr))
        if Path(argv[0]).name == "cargo" and len(argv) > 1 and argv[1] == "test" and expected_error is None and "--no-run" not in argv:
            totals, names, passed = rust_observations(process.stdout)
            row["rust_execution"] = totals; row["required_passed_tests"] = list(required_passed)
            row["passed"] = row["passed"] and totals["passed"] > 0 and totals["failed"] == 0
            row["passed"] = row["passed"] and set(required_passed) <= set(passed)
            if expected_names is not None:
                row["expected_test_names"] = list(expected_names)
                row["passed"] = (row["passed"] and sorted(names) == sorted(expected_names)
                                 and totals["passed"] == len(expected_names) and totals["ignored"] == 0)
        report["commands"].append(row)
        (output / "report.json").write_bytes(publish.encoded(report))
        need(row["passed"], "command failed its precise expectation; retained streams: " + name)
        return process.stdout
    return command


def loader_controls(executable, output, command, sources, target):
    names = tuple(sources) + tuple(publish.NATIVE + name for name in publish.OUTPUTS)
    original = {name: publish.read_file(ROOT / name) for name in names}
    manifest = publish.NATIVE + publish.MANIFEST
    encoded = publish.NATIVE + publish.HEX
    cases = ("accepted", "source", "crlf", "uppercase-hex", "hex-whitespace", "archive-byte",
             "self-consistent-archive", "hardlink", "symlink", "missing-source", "missing-row",
             "trailing-row", "wrong-host", "wrong-target", "manifest-header", "compiler-pin", "hex-truncated")
    code, _, executable_pin = cargo_text(executable, target)
    result = {"executable": executable_pin, "text": publish.identity(code), "cases": [],
              "origin": "actual selected Cargo compiler-artifact custom-build executable"}
    for name in cases:
        folder = output / name; fixture = folder / "source"; out = folder / "out"
        fixture.mkdir(parents=True); out.mkdir()
        files = dict(original); error = None
        extra = {"CARGO_MANIFEST_DIR": str(fixture / publish.CRATE), "OUT_DIR": str(out),
                 "HOST": "x86_64-unknown-linux-gnu", "TARGET": "x86_64-unknown-linux-gnu"}
        if name == "manifest-header":
            files[manifest] = files[manifest].replace(b"trnm-oracle-deviation-selfhost-v1", b"foreign-snapshot-abi", 1)
            error = "Oracle deviation manifest header"
        elif name == "compiler-pin":
            files[manifest] = files[manifest].replace(publish.COMPILER["sha256"].encode(), b"0" * 64, 1)
            error = "Oracle deviation compiler differs"
        elif name == "hex-truncated":
            files[encoded] = files[encoded][:-2]
            error = "Oracle deviation archive hex geometry"
        elif name == "source":
            files[publish.CALLER] += b"\n"
            error = "Oracle deviation source binding changed: " + publish.CALLER
        elif name == "crlf":
            files[manifest] = files[manifest].replace(b"\n", b"\r\n")
            error = "noncanonical Oracle deviation manifest line ending"
        elif name == "uppercase-hex":
            files[encoded] = files[encoded].upper(); error = "noncanonical Oracle deviation archive hex"
        elif name == "hex-whitespace":
            files[encoded] += b"\n"; error = "Oracle deviation archive hex geometry"
        elif name in ("archive-byte", "self-consistent-archive"):
            archive = bytearray.fromhex(files[encoded].decode()); archive[-1] ^= 1
            files[encoded] = archive.hex().encode()
            if name == "self-consistent-archive":
                old = f"archive {publish.ARCHIVE['bytes']} {publish.ARCHIVE['sha256']}\n".encode()
                changed = publish.identity(archive)
                new = f"archive {changed['bytes']} {changed['sha256']}\n".encode()
                need(files[manifest].count(old) == 1, "one qualified archive row required")
                files[manifest] = files[manifest].replace(old, new)
            error = "Oracle deviation qualified archive identity changed"
        elif name == "missing-row":
            files[manifest] = b"\n".join(files[manifest].split(b"\n")[:-2]) + b"\n"
            error = "Oracle deviation manifest roster differs"
        elif name == "trailing-row":
            files[manifest] += b"unexpected\n"; error = "Oracle deviation manifest roster differs"
        elif name == "wrong-host":
            extra["HOST"] = "aarch64-unknown-linux-gnu"; error = "Oracle deviation host"
        elif name == "wrong-target":
            extra["TARGET"] = "aarch64-unknown-linux-gnu"; error = "Oracle deviation target"
        for path, raw in files.items():
            destination = fixture / path; destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw); destination.chmod(0o644)
        source = fixture / publish.CALLER
        if name == "hardlink":
            os.link(source, folder / "alias"); error = "Oracle deviation source is nonregular, multiply linked or oversized"
        elif name == "symlink":
            moved = folder / "linked-input"; source.rename(moved); source.symlink_to(moved)
            error = "noncanonical Oracle deviation source"
        elif name == "missing-source":
            source.unlink(); error = "noncanonical Oracle deviation source"
        command("loader-" + name, [executable], selected="selfhost", expected_error=error,
                cwd=fixture / publish.CRATE, extra=extra, timeout=60)
        generated = {path.name: publish.identity(publish.read_file(path)) for path in out.iterdir()}
        need(generated == ({publish.native.ARCHIVE: publish.ARCHIVE} if error is None else {}),
             "actual loader output or refusal atomicity differs: " + name)
        result["cases"].append({"name": name, "expected_error": error, "outputs": generated,
                                "manifest": publish.identity(files[manifest]),
                                "changed_bytes": {path: publish.identity(raw) for path, raw in files.items()
                                                  if raw != original[path]}})
    need(cargo_identity(executable, target) == executable_pin, "actual Cargo loader changed during controls")
    return result | {"accepted": 1, "refused": len(cases) - 1, "every_refusal_output_empty": True}


def cargo_identity(path, target):
    """Observe only the actual Cargo test ELF or its two-name build-script pair."""
    path, target = Path(path).absolute(), Path(target).absolute()
    need(path.resolve(strict=True) == path and target.resolve(strict=True) == target
         and path.is_relative_to(target), "canonical Oracle Cargo artifact required")
    info = path.lstat()
    need(info.st_nlink in (1, 2), "unreviewed Cargo artifact aliases")
    parts = path.relative_to(target).parts
    need(parts and parts[0] in ("debug", "release"), "Cargo artifact profile differs")
    test = (len(parts) == 3 and parts[1] == "deps"
            and re.fullmatch(r"trnm_oracle-[0-9a-f]{16}", parts[2]) is not None)
    loader = (len(parts) == 4 and parts[1] == "build"
              and re.fullmatch(r"trnm-oracle-[0-9a-f]{16}", parts[2]) is not None
              and re.fullmatch(r"(?:build-script-build|build_script_build-[0-9a-f]{16})",
                               parts[3]) is not None)
    need(test or loader, "unexpected ordinary Oracle Cargo artifact")
    peers = []
    if info.st_nlink == 2:
        need(loader, "test ELF must have one physical link")
        candidates = (path.parent.glob("build_script_build-*") if path.name == "build-script-build"
                      else [path.parent / "build-script-build"])
        for peer in candidates:
            if peer == path or peer.is_symlink() or not peer.exists():
                continue
            other = peer.lstat()
            if (other.st_dev, other.st_ino) == (info.st_dev, info.st_ino):
                need(peer.resolve(strict=True) == peer and state(other) == state(info),
                     "Cargo loader alias differs")
                peers.append(peer)
        need(len(peers) == 1, "both exact Cargo loader names required")
    result = artifact_identity(path, limit=2 << 30, links=info.st_nlink)
    for peer in peers:
        need(state(peer.lstat()) == state(path.lstat()), "Cargo alias changed during read")
    return result | {"cargo_hardlink_peer": str(peers[0]) if peers else None}


def retain_cargo_artifact(path, target, destination, expected):
    """Keep the observed complete ELF before a later Cargo command can remove it."""
    path, destination = Path(path), Path(destination)
    need(cargo_identity(path, target) == expected, "observed Cargo artifact changed before retention")
    need(destination.is_absolute() and destination.parent.resolve(strict=True) == destination.parent
         and not destination.is_symlink(), "canonical retained Cargo artifact destination required")
    before = path.lstat(); digest = hashlib.sha256(); count = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as source:
        need(state(os.fstat(source.fileno())) == state(before), "Cargo artifact changed before copy")
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                             | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        with os.fdopen(descriptor, "wb") as saved:
            while chunk := source.read(1 << 20):
                count += len(chunk)
                need(count <= 2 << 30, "Cargo artifact grew beyond its complete-copy bound")
                digest.update(chunk)
                need(saved.write(chunk) == len(chunk), "short retained Cargo artifact write")
            need(count == before.st_size == expected["bytes"]
                 and digest.hexdigest() == expected["sha256"], "complete Cargo artifact copy differs")
            need(state(os.fstat(source.fileno())) == state(before), "Cargo artifact changed during copy")
            saved.flush(); os.fchmod(saved.fileno(), expected["mode"]); os.fsync(saved.fileno())
            retained_state = state(os.fstat(saved.fileno()))
        need(state(os.fstat(source.fileno())) == state(before), "Cargo artifact changed after copy")
    need(state(path.lstat()) == state(before) and cargo_identity(path, target) == expected,
         "Cargo artifact or exact alias changed during retention")
    need(state(destination.lstat()) == retained_state, "retained Cargo artifact path changed")
    retained = artifact_identity(destination, limit=2 << 30)
    need(state(destination.lstat()) == retained_state
         and all(retained[key] == expected[key] for key in ("bytes", "sha256", "mode"))
         and (retained["device"], retained["inode"]) != (expected["device"], expected["inode"]),
         "independent retained Cargo artifact identity differs")
    return retained


def selection_label(release, id_selected, policy_selected, snapshot_selected):
    return (("release-" if release else "checked-") + "deviation-id" + str(int(id_selected))
            + "-policy" + str(int(policy_selected)) + "-snapshot" + str(int(snapshot_selected)))


def selection_features(id_selected, policy_selected, snapshot_selected):
    return sorted([FEATURE] + ([retained_id.FEATURE] if id_selected else [])
                  + ([retained_policy.FEATURE] if policy_selected else [])
                  + ([retained_snapshot.FEATURE] if snapshot_selected else []))


def selection_environment(id_selected, policy_selected, snapshot_selected):
    return {**({retained_id.PROFILE: "selfhost"} if id_selected else {}),
            **({retained_policy.PROFILE: "selfhost"} if policy_selected else {}),
            **({retained_snapshot.PROFILE: "selfhost"} if snapshot_selected else {})}


def ordinary_artifact(output, command, cargo, env, selected, release, native_code, *, id_selected=False, id_code=None, policy_selected=False, policy_code=None, snapshot_selected=False, snapshot_code=None):
    label = selection_label(release, id_selected, policy_selected, snapshot_selected)
    need(selected and id_code is not None and policy_code is not None and snapshot_code is not None,
         "snapshot artifact requires all actual native code observations")
    feature_names = selection_features(id_selected, policy_selected, snapshot_selected)
    features = ["--features", ",".join(feature_names)]
    profile = ["--release"] if release else []
    raw = command(label + "-artifact", [
        cargo, "test", "--locked", "--offline", "-p", "trnm-oracle",
        "--all-targets", "--no-run", "--message-format=json", *profile, *features],
        selected="selfhost", extra=selection_environment(id_selected, policy_selected, snapshot_selected),
        cwd=ROOT / "trillionnium")
    expected_manifest = str(ROOT / publish.CRATE / "Cargo.toml")
    executables, loaders, dependency_messages = [], set(), []
    for line in raw.splitlines():
        message = json.loads(line)
        if message.get("reason") != "compiler-artifact":
            continue
        if message.get("manifest_path") != expected_manifest:
            dependency_messages.append(message)
            continue
        target = message.get("target", {})
        need(message.get("features") == feature_names,
             "ordinary Oracle artifact feature roster differs")
        if target.get("kind") == ["custom-build"]:
            loaders.update(Path(name) for name in message["filenames"])
        if (target.get("name") == "trnm_oracle" and target.get("kind") == ["lib"]
                and message.get("profile", {}).get("test") is True and message.get("executable")):
            executables.append(Path(message["executable"]))
    need(len(executables) == len(loaders) == 1, "one actual Oracle test ELF and loader required")
    target = Path(env["CARGO_TARGET_DIR"]); loader = next(iter(loaders))
    text, offset, binary_pin = cargo_text(executables[0], target)
    retained_binary = retain_cargo_artifact(
        executables[0], target, output / (label + "-oracle.elf"), binary_pin)
    loader_pin = cargo_identity(loader, target)
    retained_loader = retain_cargo_artifact(
        loader, target, output / (label + "-loader.elf"), loader_pin)
    present, complete = offset is not None, native_code in text
    need(present == selected and complete == selected, "ordinary Oracle native selection differs")
    published_archive = bytes.fromhex(publish.read_file(
        ROOT / publish.NATIVE / publish.HEX).decode("ascii"))
    publish.inspect_archive(published_archive)
    native_object = publish.archive_member(published_archive)
    need(publish.native.elf_object(native_object, publish.native.SYMBOL) == native_code,
         "actual snapshot object text differs from the complete qualified code")
    object_export = symbol_offset(native_object, publish.native.SYMBOL)
    need(type(object_export) is int and 0 <= object_export < len(native_code),
         "actual snapshot object export must lie in its complete text")
    native_start = offset - object_export
    need(native_start >= 0 and text[native_start:native_start + len(native_code)] == native_code
         and text.count(native_code) == 1,
         "complete native Oracle code and actual object export must share one placement")
    retained_raw = publish.read_file(Path(retained_binary["path"]), limit=2 << 30)
    id_offset = symbol_offset(retained_raw, retained_id.publish.native.SYMBOL)
    need((id_offset is not None) == id_selected and (id_code in text) == id_selected,
         "independent ordinary ID native selection differs")
    if id_selected:
        need(text[id_offset:id_offset + len(id_code)] == id_code and text.count(id_code) == 1,
             "complete ID machine code must begin at its actual export")
    policy_offset = symbol_offset(retained_raw, retained_policy.publish.native.SYMBOL)
    need((policy_offset is not None) == policy_selected and (policy_code in text) == policy_selected,
         "independent ordinary policy native selection differs")
    policy_start = policy_object_export = None
    if policy_selected:
        policy_archive = bytes.fromhex(retained_policy.publish.read_file(
            ROOT / retained_policy.publish.NATIVE / retained_policy.publish.HEX).decode("ascii"))
        retained_policy.publish.inspect_archive(policy_archive)
        policy_object = retained_policy.publish.archive_member(policy_archive)
        need(retained_policy.publish.native.elf_object(
             policy_object, retained_policy.publish.native.SYMBOL) == policy_code,
             "complete retained policy object code differs")
        policy_object_export = symbol_offset(policy_object, retained_policy.publish.native.SYMBOL)
        need(type(policy_object_export) is int and policy_offset >= policy_object_export,
             "retained policy export lies outside its complete code")
        policy_start = policy_offset - policy_object_export
        need(text[policy_start:policy_start + len(policy_code)] == policy_code
             and text.count(policy_code) == 1, "complete retained policy code placement differs")
    snapshot_offset = symbol_offset(retained_raw, retained_snapshot.publish.native.SYMBOL)
    need((snapshot_offset is not None) == snapshot_selected and (snapshot_code in text) == snapshot_selected,
         "independent ordinary snapshot native selection differs")
    snapshot_start = snapshot_object_export = None
    if snapshot_selected:
        snapshot_archive = bytes.fromhex(retained_snapshot.publish.read_file(
            ROOT / retained_snapshot.publish.NATIVE / retained_snapshot.publish.HEX).decode("ascii"))
        retained_snapshot.publish.inspect_archive(snapshot_archive)
        snapshot_object = retained_snapshot.publish.archive_member(snapshot_archive)
        need(retained_snapshot.publish.native.elf_object(
             snapshot_object, retained_snapshot.publish.native.SYMBOL) == snapshot_code,
             "complete retained snapshot object code differs")
        snapshot_object_export = symbol_offset(snapshot_object, retained_snapshot.publish.native.SYMBOL)
        need(type(snapshot_object_export) is int and snapshot_offset >= snapshot_object_export,
             "retained snapshot export lies outside its complete code")
        snapshot_start = snapshot_offset - snapshot_object_export
        need(text[snapshot_start:snapshot_start + len(snapshot_code)] == snapshot_code
             and text.count(snapshot_code) == 1, "complete retained snapshot code placement differs")
    text_path = output / (label + "-oracle.text.bin")
    with text_path.open("xb") as stream:
        stream.write(text)
    evidence = {"binary": binary_pin, "loader": loader_pin,
                "retained_cargo_artifacts": {"test": retained_binary, "loader": retained_loader},
                "text": {"path": text_path.name, **publish.identity(text)},
                "symbol": publish.native.SYMBOL, "symbol_text_offset": offset,
                "object_export_text_offset": object_export, "native_text_placement": native_start,
                "public_symbol_present": present, "complete_native_text_present": complete,
                "native_text": publish.identity(native_code), "dependencies": dependency_messages,
                "id_selection": {"selected": id_selected, "symbol": retained_id.publish.native.SYMBOL,
                                 "symbol_text_offset": id_offset, "native_text": publish.identity(id_code)}}
    evidence["policy_selection"] = {
        "selected": policy_selected, "symbol": retained_policy.publish.native.SYMBOL,
        "symbol_text_offset": policy_offset, "object_export_text_offset": policy_object_export,
        "native_text_placement": policy_start, "native_text": publish.identity(policy_code)}
    evidence["snapshot_selection"] = {
        "selected": snapshot_selected, "symbol": retained_snapshot.publish.native.SYMBOL,
        "symbol_text_offset": snapshot_offset, "object_export_text_offset": snapshot_object_export,
        "native_text_placement": snapshot_start, "native_text": publish.identity(snapshot_code)}
    return evidence, loader


def profile_refusals(command, cargo):
    cases = (
        ("feature-without-profile", ["--features", FEATURE], None,
         "oracle-deviation-candidate requires TRNM_ORACLE_DEVIATION_PROFILE=selfhost without fallback"),
        ("profile-without-feature", [], "selfhost",
         "TRNM_ORACLE_DEVIATION_PROFILE requires oracle-deviation-candidate"),
        ("unsupported-profile", ["--features", FEATURE], "direct",
         "oracle-deviation-candidate requires TRNM_ORACLE_DEVIATION_PROFILE=selfhost without fallback"),
        ("noncanonical-profile", ["--features", FEATURE], "selfhost ",
         "oracle-deviation-candidate requires TRNM_ORACLE_DEVIATION_PROFILE=selfhost without fallback"),
    )
    for name, features, profile, diagnostic in cases:
        command(name, [cargo, "check", "--locked", "--offline", "-p", "trnm-oracle", *features],
                selected=profile, expected_error=diagnostic, cwd=ROOT / "trillionnium")
    command("injected-cfg-without-feature", [cargo, "check", "--locked", "--offline", "-p", "trnm-oracle"],
            expected_error="oracle_deviation_hia requires oracle-deviation-candidate",
            extra={"RUSTFLAGS": "--cfg oracle_deviation_hia"}, cwd=ROOT / "trillionnium")
    return len(cases) + 1


def scalar_callable_controls(output, command, tools, archive, code):
    folder = output / "scalar-callable"
    folder.mkdir()
    archive_path = folder / publish.native.ARCHIVE
    archive_path.write_bytes(archive); archive_path.chmod(0o644)
    obj = publish.archive_member(archive)
    object_offset = symbol_offset(obj, publish.native.SYMBOL)
    need(type(object_offset) is int, "actual scalar object export required")
    expected = tuple(sorted((
        "equality_precedes_zero_and_preserves_signed_extremes",
        "every_i8_pair_matches_the_original_rust_function",
        "full_width_signed_order_and_word_carries_match",
        "saturation_before_division_matches_the_original_order",
        "floor_division_and_cap_boundaries_match",
        "deterministic_full_width_pairs_match",
        "boundary_operation_preserves_zero_limit_and_u32_width",
        "foreign_operations_reserved_words_and_narrow_overflow_are_rejected",
    )))
    profiles = []
    for name, level in (("debug", "0"), ("release", "3")):
        executable = folder / (name + ".elf")
        command("scalar-" + name + "-compile", [
            tools["rustc"], "--edition=2021", "--test",
            ROOT / "hia/tests/rust_oracle_deviation_callable.rs",
            "--crate-name", "oracle_deviation_callable", "-D", "warnings",
            "-C", "opt-level=" + level, "-C", "debuginfo=1", "-C", "overflow-checks=yes",
            "-L", "native=" + str(folder), "-l", "static=trnm_oracle_deviation_hia",
            "-o", executable], timeout=240)
        before = artifact_identity(executable, limit=2 << 30)
        raw = publish.read_file(executable, limit=2 << 30)
        text = executable_text(raw)
        offset = symbol_offset(raw, publish.native.SYMBOL)
        need(type(offset) is int and offset >= object_offset, "scalar executable export differs")
        start = offset - object_offset
        need(text[start:start + len(code)] == code and text.count(code) == 1,
             "complete scalar code placement differs")
        observed = command("scalar-" + name + "-tests",
                           [executable, "--test-threads=1", "--nocapture"], timeout=240)
        totals, names, passed = rust_observations(observed)
        need(tuple(sorted(names)) == expected and tuple(sorted(passed)) == expected
             and totals["passed"] == 8 and totals["failed"] == totals["ignored"] ==
             totals["measured"] == totals["filtered"] == 0, "complete scalar fixture required")
        calls_raw = publish.read_file(output / ("scalar-" + name + "-tests.stderr.raw"))
        counts = [int(value) for value in re.findall(rb"(?m)^native_calls=(\d+)\r?$", calls_raw)]
        need(len(counts) == 8 and sum(counts) == 186760,
             "all actual scalar call counters must match the complete fixture")
        need(artifact_identity(executable, limit=2 << 30) == before
             and archive_path.read_bytes() == archive, "scalar executable or archive changed")
        profiles.append({"profile": name, "executable": before, "tests": list(expected),
                         "native_calls_in_executed_fixture": sum(counts),
                         "complete_native_call_counters": counts,
                         "object_export_offset": object_offset, "symbol_offset": offset,
                         "complete_code_start": start, "native_code": publish.identity(code)})
    return {"profiles": profiles, "rust_tests": 16, "native_calls_in_executed_fixture": 373520}


def run(output, *, target=None):
    out = Path(output).absolute()
    need(out.resolve() == out and not out.exists() and not out.is_symlink()
         and not out.is_relative_to(ROOT), "fresh canonical external qualification output required")
    if target is not None:
        target = Path(target).absolute()
        need(target.resolve() == target and not target.is_symlink() and not target.is_relative_to(ROOT)
             and (not target.exists() or target.is_dir()), "canonical external Cargo target required")
    out.mkdir(parents=True)
    env = environment(out, target)
    started = time.monotonic()
    report = {"schema": "trnm.oracle-deviation-consumer.qualification.v1", "status": "FAIL",
              "commands": [], "ordinary_oracle_deviation_qualified": False,
              "whole_oracle_qualified": False, "production_activation": False,
              "physical_arm64_qualified": False, "cargo_target_directory": env["CARGO_TARGET_DIR"],
              "rust_test_threads": 1}
    command = command_runner(out, report, env)
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], timeout=120)
        head = command("source-head-before", ["git", "--no-replace-objects", "rev-parse", "HEAD"], timeout=60)
        report["source_git_head"] = head.decode().strip()
        before = publish.verify_existing()
        report["source_before"] = before
        tools, pins, versions = compiler_inputs(env, command)
        report.update(tools_before=pins, versions=versions, compiler_library_path=env["LD_LIBRARY_PATH"])
        command("deviation-source-controls", [sys.executable, "-B", "-m", "unittest", "-v",
                "hia.tests.test_oracle_deviation_consumer",
                "hia.tests.test_oracle_deviation_callable",
                "hia.tests.test_migration_external_oracle_deviation_witness_paths"], timeout=240)
        unittest_complete(out, "deviation-source-controls", 33)
        archive = bytes.fromhex(publish.read_file(ROOT / publish.NATIVE / publish.HEX).decode())
        code = publish.native.elf_object(publish.archive_member(archive), publish.native.SYMBOL)
        (out / "oracle-deviation.text.bin").write_bytes(code)
        report["scalar_callable"] = scalar_callable_controls(out, command, tools, archive, code)
        inherited = retained_snapshot.run(out / "retained-snapshot", target=Path(env["CARGO_TARGET_DIR"]))
        need(inherited["status"] == "PASS_ORDINARY_ORACLE_SNAPSHOT_GUARDS_NATIVE"
             and inherited["total_with_retained_policy_and_id"] == 1976
             and inherited["retained_cargo_artifacts_verified"] == 16
             and inherited["retained_id_policy_artifacts_verified"] == 16,
             "complete retained ID, policy and snapshot ordinary qualification required")
        inherited_receipt = publish.identity(publish.read_file(out / "retained-snapshot/report.json"))
        original_policy_path = out / "retained-snapshot/retained-policy/report.json"
        original_policy_raw = publish.read_file(original_policy_path)
        original_policy = json.loads(original_policy_raw)
        need(original_policy["status"] == "PASS_ORDINARY_ORACLE_POLICY_NATIVE"
             and original_policy["total_with_original_id"] == 972,
             "complete original policy qualification required")
        original_id_path = out / "retained-snapshot/retained-policy/retained-id/report.json"
        original_id_raw = publish.read_file(original_id_path)
        original_id = json.loads(original_id_raw)
        need(original_id["status"] == "PASS_ORDINARY_ORACLE_ID_NATIVE"
             and original_id["total_passed_rust_tests"] == 480
             and len(original_id["commands"]) == 35,
             "unchanged complete original ID qualification required")
        report["retained_snapshot_qualification"] = {
            "path": "retained-snapshot/report.json", **inherited_receipt,
            "status": inherited["status"], "passed_rust_tests_with_id_and_policy": 1976}
        prior = {}
        for name, module in (("id", retained_id), ("policy", retained_policy), ("snapshot", retained_snapshot)):
            observed = module.publish.verify_existing()
            raw = bytes.fromhex(module.publish.read_file(ROOT / module.publish.NATIVE / module.publish.HEX).decode())
            machine = module.publish.native.elf_object(module.publish.archive_member(raw), module.publish.native.SYMBOL)
            prior[name] = (module, observed, machine)
        original_names = tuple(inherited["original_test_names"])
        need(len(original_names) == 118 and len(set(original_names)) == 118,
             "complete original Oracle test roster required")
        report["original_test_names"] = list(original_names)
        report["ordinary_oracle_linkage"] = {}
        total_passed = 0
        for release in (False, True):
            for id_selected in (False, True):
                for policy_selected in (False, True):
                    for snapshot_selected in (False, True):
                        label = selection_label(release, id_selected, policy_selected, snapshot_selected)
                        features = ["--features", ",".join(selection_features(id_selected, policy_selected, snapshot_selected))]
                        profile = ["--release"] if release else []
                        extra = selection_environment(id_selected, policy_selected, snapshot_selected)
                        adapter_names = (*ADAPTER_TESTS,
                                         *(retained_id.ADAPTER_TESTS if id_selected else ()),
                                         *(retained_policy.ADAPTER_TESTS if policy_selected else ()),
                                         *(retained_snapshot.ADAPTER_TESTS if snapshot_selected else ()))
                        expected = tuple(sorted((*original_names, *adapter_names)))
                        raw = command(label + "-tests", [tools["cargo"], "test", "--locked", "--offline",
                                      "-p", "trnm-oracle", "--all-targets", *profile, *features],
                                      selected="selfhost", extra=extra, cwd=ROOT / "trillionnium",
                                      required_passed=adapter_names, expected_names=expected)
                        totals, names, passed = rust_observations(raw)
                        need(totals["passed"] == len(expected) and len(set(names)) == len(names) == len(passed)
                             and totals["failed"] == totals["ignored"] == totals["measured"] ==
                             totals["filtered"] == 0, "complete original Oracle and adapter test roster required")
                        total_passed += totals["passed"]
                        command(label + "-clippy", [tools["cargo"], "clippy", "--locked", "--offline",
                                "-p", "trnm-oracle", "--all-targets", *profile, *features, "--", "-D", "warnings"],
                                selected="selfhost", extra=extra, cwd=ROOT / "trillionnium")
                        evidence, loader = ordinary_artifact(
                            out, command, tools["cargo"], env, True, release, code,
                            id_selected=id_selected, id_code=prior["id"][2],
                            policy_selected=policy_selected, policy_code=prior["policy"][2],
                            snapshot_selected=snapshot_selected, snapshot_code=prior["snapshot"][2])
                        report["ordinary_oracle_linkage"][label] = evidence
                        if not release and not id_selected and not policy_selected and not snapshot_selected:
                            report["actual_loader_controls"] = loader_controls(
                                loader, out / "loader-fixtures", command, before["sources"],
                                Path(env["CARGO_TARGET_DIR"]))
        report["profile_refusals"] = profile_refusals(command, tools["cargo"])
        report["source_after"] = publish.verify_existing()
        report["tools_after"] = {name: artifact_identity(path) for name, path in tools.items()}
        need(report["source_after"] == before and report["tools_after"] == pins,
             "deviation source or compiler interval changed")
        need(command("source-head-after", ["git", "--no-replace-objects", "rev-parse", "HEAD"], timeout=60) == head,
             "source Git context changed during qualification")
        for row in report["commands"]:
            for stream in ("stdout", "stderr"):
                record = row[stream]
                need(publish.identity(publish.read_file(out / record["path"])) ==
                     {key: record[key] for key in ("bytes", "sha256")},
                     "raw command stream readback differs")
        retained_count = 0
        for evidence in report["ordinary_oracle_linkage"].values():
            for name, origin in (("test", "binary"), ("loader", "loader")):
                saved = evidence["retained_cargo_artifacts"][name]
                need(artifact_identity(Path(saved["path"]), limit=2 << 30) == saved
                     and all(saved[key] == evidence[origin][key]
                             for key in ("bytes", "sha256", "mode")),
                     "retained complete deviation Cargo ELF changed")
                retained_count += 1
        need(retained_count == 32, "sixteen test ELFs and sixteen Cargo loaders required")
        for name, (module, observed, _) in prior.items():
            need(module.publish.verify_existing() == observed,
                 "retained " + name + " source or publication changed")
        need(publish.identity(publish.read_file(out / "retained-snapshot/report.json")) == inherited_receipt
             and publish.read_file(original_policy_path) == original_policy_raw
             and publish.read_file(original_id_path) == original_id_raw,
             "retained ID, policy or snapshot qualification receipt changed")
        inherited_count = 0
        for inherited_report, expected_count in ((inherited, 16), (original_policy, 8), (original_id, 8)):
            count = 0
            for evidence in inherited_report["ordinary_oracle_linkage"].values():
                for saved in evidence["retained_cargo_artifacts"].values():
                    need(artifact_identity(Path(saved["path"]), limit=2 << 30) == saved,
                         "complete retained Oracle Cargo ELF changed")
                    count += 1
            need(count == expected_count, "complete retained Cargo artifact roster differs")
            inherited_count += count
        for observed_scalar in (report["scalar_callable"], inherited["scalar_callable"]):
            for profile in observed_scalar["profiles"]:
                saved = profile["executable"]
                need(artifact_identity(Path(saved["path"]), limit=2 << 30) == saved,
                     "complete scalar test executable changed")
        need(total_passed == 2040, "sixteen complete deviation, ID, policy and snapshot profile totals differ")
        report.update(status="PASS_ORDINARY_ORACLE_DEVIATION_NATIVE",
                      ordinary_oracle_deviation_qualified=True, source_unchanged=True,
                      original_tests_per_profile=118, selected_adapter_tests=len(ADAPTER_TESTS),
                      profiles=16, total_passed_rust_tests=total_passed,
                      total_with_retained_snapshot_policy_and_id=total_passed + 1976,
                      total_with_scalar_tests=total_passed + 1976 + 16 + 8,
                      retained_cargo_artifacts_verified=retained_count,
                      retained_id_policy_snapshot_artifacts_verified=inherited_count,
                      strict_clippy_profiles_with_retained=32)
        return report
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error),
                           "notes": list(getattr(error, "__notes__", ()))}
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        (out / "report.json").write_bytes(publish.encoded(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", type=Path)
    args = parser.parse_args()
    report = run(args.output, target=args.target_dir)
    print(json.dumps({"status": report["status"], "commands": len(report["commands"]),
                      "elapsed_seconds": report["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
