"""Qualify ordinary Oracle ID selection, real Cargo linkage and retained errors."""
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

ROOT = publish.ROOT
FEATURE = "oracle-id-candidate"
PROFILE = "TRNM_ORACLE_ID_PROFILE"
need, state = publish.require, publish.file_state
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
ADAPTER_TESTS = tuple("id_hia::tests::" + name for name in (
    "public_source_parser_uses_the_native_callable",
    "public_snapshot_constructor_uses_native_feed_and_source_validation",
    "deserialized_source_reaches_native_validation_in_original_order",
    "typed_errors_keep_raw_strings_and_display_text",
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
             "trailing-row", "wrong-host", "wrong-target")
    code, _, executable_pin = cargo_text(executable, target)
    result = {"executable": executable_pin, "text": publish.identity(code), "cases": [],
              "origin": "actual selected Cargo compiler-artifact custom-build executable"}
    for name in cases:
        folder = output / name; fixture = folder / "source"; out = folder / "out"
        fixture.mkdir(parents=True); out.mkdir()
        files = dict(original); error = None
        extra = {"CARGO_MANIFEST_DIR": str(fixture / publish.CRATE), "OUT_DIR": str(out),
                 "HOST": "x86_64-unknown-linux-gnu", "TARGET": "x86_64-unknown-linux-gnu"}
        if name == "source":
            files[publish.CALLER] += b"\n"
            error = "Oracle ID source binding changed: " + publish.CALLER
        elif name == "crlf":
            files[manifest] = files[manifest].replace(b"\n", b"\r\n")
            error = "noncanonical Oracle ID manifest line ending"
        elif name == "uppercase-hex":
            files[encoded] = files[encoded].upper(); error = "noncanonical Oracle ID archive hex"
        elif name == "hex-whitespace":
            files[encoded] += b"\n"; error = "Oracle ID archive hex geometry"
        elif name in ("archive-byte", "self-consistent-archive"):
            archive = bytearray.fromhex(files[encoded].decode()); archive[-1] ^= 1
            files[encoded] = archive.hex().encode()
            if name == "self-consistent-archive":
                old = f"archive {publish.ARCHIVE['bytes']} {publish.ARCHIVE['sha256']}\n".encode()
                changed = publish.identity(archive)
                new = f"archive {changed['bytes']} {changed['sha256']}\n".encode()
                need(files[manifest].count(old) == 1, "one qualified archive row required")
                files[manifest] = files[manifest].replace(old, new)
            error = "Oracle ID qualified archive identity changed"
        elif name == "missing-row":
            files[manifest] = b"\n".join(files[manifest].split(b"\n")[:-2]) + b"\n"
            error = "Oracle ID manifest roster differs"
        elif name == "trailing-row":
            files[manifest] += b"unexpected\n"; error = "Oracle ID manifest roster differs"
        elif name == "wrong-host":
            extra["HOST"] = "aarch64-unknown-linux-gnu"; error = "Oracle ID host"
        elif name == "wrong-target":
            extra["TARGET"] = "aarch64-unknown-linux-gnu"; error = "Oracle ID target"
        for path, raw in files.items():
            destination = fixture / path; destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw); destination.chmod(0o644)
        source = fixture / publish.CALLER
        if name == "hardlink":
            os.link(source, folder / "alias"); error = "Oracle ID source is nonregular, multiply linked or oversized"
        elif name == "symlink":
            moved = folder / "linked-input"; source.rename(moved); source.symlink_to(moved)
            error = "noncanonical Oracle ID source"
        elif name == "missing-source":
            source.unlink(); error = "noncanonical Oracle ID source"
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


def ordinary_artifact(output, command, cargo, env, selected, release, native_code):
    label = ("release-" if release else "checked-") + ("selected" if selected else "default")
    features = ["--features", FEATURE] if selected else []
    profile = ["--release"] if release else []
    raw = command(label + "-artifact", [
        cargo, "test", "--locked", "--offline", "-p", "trnm-oracle",
        "--all-targets", "--no-run", "--message-format=json", *profile, *features],
        selected="selfhost" if selected else None, cwd=ROOT / "trillionnium")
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
        need(message.get("features") == ([FEATURE] if selected else []),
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
    if selected:
        need(text[offset:offset + len(native_code)] == native_code and text.count(native_code) == 1,
             "complete native Oracle code must start at its exported symbol")
    text_path = output / (label + "-oracle.text.bin")
    with text_path.open("xb") as stream:
        stream.write(text)
    evidence = {"binary": binary_pin, "loader": loader_pin,
                "retained_cargo_artifacts": {"test": retained_binary, "loader": retained_loader},
                "text": {"path": text_path.name, **publish.identity(text)},
                "symbol": publish.native.SYMBOL, "symbol_text_offset": offset,
                "public_symbol_present": present, "complete_native_text_present": complete,
                "native_text": publish.identity(native_code), "dependencies": dependency_messages}
    return evidence, loader


def profile_refusals(command, cargo):
    cases = (
        ("feature-without-profile", ["--features", FEATURE], None,
         "oracle-id-candidate requires TRNM_ORACLE_ID_PROFILE=selfhost without fallback"),
        ("profile-without-feature", [], "selfhost",
         "TRNM_ORACLE_ID_PROFILE requires oracle-id-candidate"),
        ("unsupported-profile", ["--features", FEATURE], "direct",
         "oracle-id-candidate requires TRNM_ORACLE_ID_PROFILE=selfhost without fallback"),
        ("noncanonical-profile", ["--features", FEATURE], "selfhost ",
         "oracle-id-candidate requires TRNM_ORACLE_ID_PROFILE=selfhost without fallback"),
    )
    for name, features, profile, diagnostic in cases:
        command(name, [cargo, "check", "--locked", "--offline", "-p", "trnm-oracle", *features],
                selected=profile, expected_error=diagnostic, cwd=ROOT / "trillionnium")
    return len(cases)


def run(output, *, target=None):
    out = Path(output).absolute()
    need(out.resolve() == out and not out.exists() and not out.is_symlink()
         and not out.is_relative_to(ROOT), "fresh canonical external qualification output required")
    if target is not None:
        target = Path(target).absolute()
        need(target.resolve() == target and not target.is_symlink() and not target.is_relative_to(ROOT)
             and (not target.exists() or target.is_dir()), "canonical external Cargo target required")
    out.mkdir(parents=True); env = environment(out, target)
    started = time.monotonic()
    report = {"schema": "trnm.oracle-id-consumer.qualification.v1", "status": "FAIL",
              "commands": [], "ordinary_oracle_id_qualified": False,
              "whole_oracle_qualified": False, "production_activation": False,
              "physical_arm64_qualified": False, "cargo_target_directory": env["CARGO_TARGET_DIR"],
              "rust_test_threads": 1}
    command = command_runner(out, report, env)
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], timeout=120)
        before = publish.verify_existing(); report["source_before"] = before
        tools, pins, versions = compiler_inputs(env, command)
        report.update(tools_before=pins, versions=versions, compiler_library_path=env["LD_LIBRARY_PATH"])
        command("publication-controls", [sys.executable, "-B", "-m", "unittest", "-v",
                "hia.tests.test_oracle_id_consumer"], timeout=120)
        unittest_complete(out, "publication-controls", 12)
        archive = bytes.fromhex(publish.read_file(ROOT / publish.NATIVE / publish.HEX).decode())
        code = publish.native.elf_object(publish.archive_member(archive), publish.native.SYMBOL)
        (out / "original-oracle-id.text.bin").write_bytes(code)
        report["ordinary_oracle_linkage"] = {}
        original_names = None
        for release in (False, True):
            for selected in (False, True):
                label = ("release-" if release else "checked-") + ("selected" if selected else "default")
                features = ["--features", FEATURE] if selected else []
                profile = ["--release"] if release else []
                expected = (tuple(sorted((*original_names, *ADAPTER_TESTS))) if selected
                            else original_names)
                raw = command(label + "-tests", [tools["cargo"], "test", "--locked", "--offline",
                        "-p", "trnm-oracle", "--all-targets", *profile, *features],
                        selected="selfhost" if selected else None, cwd=ROOT / "trillionnium",
                        required_passed=ADAPTER_TESTS if selected else (),
                        expected_names=expected)
                totals, names, passed = rust_observations(raw)
                need(totals["passed"] == (122 if selected else 118)
                     and totals["failed"] == totals["ignored"] == totals["measured"] == totals["filtered"] == 0
                     and len(names) == len(set(names)) == len(passed) == totals["passed"],
                     "complete original Oracle test roster required")
                if original_names is None:
                    need(not selected and not set(ADAPTER_TESTS).intersection(names),
                         "default original roster required first")
                    original_names = tuple(sorted(names))
                    report["original_test_names"] = list(original_names)
                command(label + "-clippy", [tools["cargo"], "clippy", "--locked", "--offline",
                        "-p", "trnm-oracle", "--all-targets", *profile, *features, "--", "-D", "warnings"],
                        selected="selfhost" if selected else None, cwd=ROOT / "trillionnium")
                evidence, loader = ordinary_artifact(out, command, tools["cargo"], env, selected, release, code)
                report["ordinary_oracle_linkage"][label] = evidence
                if selected and not release:
                    report["actual_loader_controls"] = loader_controls(
                        loader, out / "loader-fixtures", command, before["sources"], Path(env["CARGO_TARGET_DIR"]))
        report["profile_refusals"] = profile_refusals(command, tools["cargo"])
        report["source_after"] = publish.verify_existing()
        report["tools_after"] = {name: artifact_identity(path) for name, path in tools.items()}
        need(report["source_after"] == before and report["tools_after"] == pins,
             "source or compiler interval changed")
        for row in report["commands"]:
            for stream in ("stdout", "stderr"):
                record = row[stream]
                need(publish.identity(publish.read_file(out / record["path"])) ==
                     {key: record[key] for key in ("bytes", "sha256")}, "raw command stream readback differs")
        retained_count = 0
        for evidence in report["ordinary_oracle_linkage"].values():
            for name, origin in (("test", "binary"), ("loader", "loader")):
                retained = evidence["retained_cargo_artifacts"][name]
                need(artifact_identity(Path(retained["path"]), limit=2 << 30) == retained
                     and all(retained[key] == evidence[origin][key]
                             for key in ("bytes", "sha256", "mode")),
                     "retained Cargo ELF changed before qualification completed")
                retained_count += 1
        need(retained_count == 8, "four complete ordinary test ELFs and four Cargo loaders required")
        report["retained_cargo_artifacts_verified"] = retained_count
        report.update(status="PASS_ORDINARY_ORACLE_ID_NATIVE", ordinary_oracle_id_qualified=True,
                      source_unchanged=True, original_tests_per_profile=118, selected_adapter_tests=4,
                      profiles=4, total_passed_rust_tests=480)
        return report
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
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
