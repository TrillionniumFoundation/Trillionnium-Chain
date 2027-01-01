"""Qualify HIA observed results with every retained ordinary Oracle feature."""
from __future__ import annotations
import argparse
import hashlib
import json
import itertools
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
from hia.platform.oracle_deviation_consumer_v1 import qualify as retained_deviation

ROOT = publish.ROOT
FEATURE = "oracle-observed-outcome-candidate"
PROFILE = "TRNM_ORACLE_OBSERVED_OUTCOME_PROFILE"
need, state = publish.require, publish.file_state
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
ADAPTER_TESTS = tuple("observed_outcome_hia::tests::" + name for name in (
    "original_result_match_covers_every_current_error_variant",
    "raw_abi_rejects_foreign_tags_versions_and_reserved_words",
    "original_report_order_payload_and_full_timestamp_width_are_retained",
    "adapter_rejects_foreign_outputs_without_falling_back",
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
            files[manifest] = files[manifest].replace(b"trnm-oracle-observed-outcome-selfhost-v1", b"foreign-snapshot-abi", 1)
            error = "Oracle observed outcome manifest header"
        elif name == "compiler-pin":
            files[manifest] = files[manifest].replace(publish.COMPILER["sha256"].encode(), b"0" * 64, 1)
            error = "Oracle observed outcome compiler differs"
        elif name == "hex-truncated":
            files[encoded] = files[encoded][:-2]
            error = "Oracle observed outcome archive hex geometry"
        elif name == "source":
            files[publish.CALLER] += b"\n"
            error = "Oracle observed outcome source binding changed: " + publish.CALLER
        elif name == "crlf":
            files[manifest] = files[manifest].replace(b"\n", b"\r\n")
            error = "noncanonical Oracle observed outcome manifest line ending"
        elif name == "uppercase-hex":
            files[encoded] = files[encoded].upper(); error = "noncanonical Oracle observed outcome archive hex"
        elif name == "hex-whitespace":
            files[encoded] += b"\n"; error = "Oracle observed outcome archive hex geometry"
        elif name in ("archive-byte", "self-consistent-archive"):
            archive = bytearray.fromhex(files[encoded].decode()); archive[-1] ^= 1
            files[encoded] = archive.hex().encode()
            if name == "self-consistent-archive":
                old = f"archive {publish.ARCHIVE['bytes']} {publish.ARCHIVE['sha256']}\n".encode()
                changed = publish.identity(archive)
                new = f"archive {changed['bytes']} {changed['sha256']}\n".encode()
                need(files[manifest].count(old) == 1, "one qualified archive row required")
                files[manifest] = files[manifest].replace(old, new)
            error = "Oracle observed outcome qualified archive identity changed"
        elif name == "missing-row":
            files[manifest] = b"\n".join(files[manifest].split(b"\n")[:-2]) + b"\n"
            error = "Oracle observed outcome manifest roster differs"
        elif name == "trailing-row":
            files[manifest] += b"unexpected\n"; error = "Oracle observed outcome manifest roster differs"
        elif name == "wrong-host":
            extra["HOST"] = "aarch64-unknown-linux-gnu"; error = "Oracle observed outcome host"
        elif name == "wrong-target":
            extra["TARGET"] = "aarch64-unknown-linux-gnu"; error = "Oracle observed outcome target"
        for path, raw in files.items():
            destination = fixture / path; destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw); destination.chmod(0o644)
        source = fixture / publish.CALLER
        if name == "hardlink":
            os.link(source, folder / "alias"); error = "Oracle observed outcome source is nonregular, multiply linked or oversized"
        elif name == "symlink":
            moved = folder / "linked-input"; source.rename(moved); source.symlink_to(moved)
            error = "noncanonical Oracle observed outcome source"
        elif name == "missing-source":
            source.unlink(); error = "noncanonical Oracle observed outcome source"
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


def selected_modules():
    return (("id", retained_id), ("policy", retained_policy),
            ("snapshot", retained_snapshot), ("deviation", retained_deviation))


def selection_label(release, selection):
    need(len(selection) == 4 and all(type(value) is bool for value in selection),
         "four independent feature selections required")
    return (("release-" if release else "checked-") + "observed-" +
            "-".join(name + str(int(value))
                     for (name, _), value in zip(selected_modules(), selection)))


def selection_features(selection):
    return sorted([FEATURE] + [module.FEATURE for (_, module), value
                               in zip(selected_modules(), selection) if value])


def selection_environment(selection):
    return {module.PROFILE: "selfhost" for (_, module), value
            in zip(selected_modules(), selection) if value}


def ordinary_artifact(output, command, cargo, env, release, native_code, prior,
                      selection, test_command):
    """Retain the actual just-executed test and loader before any later build."""
    label = selection_label(release, selection)
    need(test_command["name"] == label + "-tests" and test_command["returncode"] == 0,
         "the complete matching ordinary test must precede artifact capture")
    test_stderr = publish.read_file(output / test_command["stderr"]["path"])
    executed = re.findall(
        rb"(?m)^\s*Running unittests src/lib.rs \(([^\r\n]+)\)\r?$", test_stderr)
    need(len(executed) == 1, "one actually executed ordinary Oracle test path required")
    actual_test_path = Path(executed[0].decode())
    features = selection_features(selection)
    raw = command(label + "-artifact", [
        cargo, "test", "--locked", "--offline", "-p", "trnm-oracle",
        "--all-targets", "--no-run", "--message-format=json",
        *(["--release"] if release else []), "--features", ",".join(features)],
        selected="selfhost", extra=selection_environment(selection),
        cwd=ROOT / "trillionnium")
    manifest = str(ROOT / publish.CRATE / "Cargo.toml")
    tests, loaders, dependencies = [], set(), []
    for line in raw.splitlines():
        row = json.loads(line)
        if row.get("reason") != "compiler-artifact":
            continue
        if row.get("manifest_path") != manifest:
            dependencies.append(row)
            continue
        need(row.get("features") == features, "actual Cargo feature roster differs")
        target = row.get("target", {})
        if target.get("kind") == ["custom-build"]:
            loaders.update(Path(name) for name in row["filenames"])
        if (target.get("name") == "trnm_oracle" and target.get("kind") == ["lib"]
                and row.get("profile", {}).get("test") is True and row.get("executable")):
            need(row.get("fresh") is True,
                 "artifact observation rebuilt the just-executed test executable")
            tests.append(Path(row["executable"]))
    need(len(tests) == len(loaders) == 1 and tests[0] == actual_test_path,
         "Cargo metadata must identify the exact executed test and one loader")
    target = Path(env["CARGO_TARGET_DIR"])
    loader = next(iter(loaders))
    text, offset, original_test = cargo_text(tests[0], target)
    retained_test = retain_cargo_artifact(
        tests[0], target, output / (label + "-oracle.elf"), original_test)
    original_loader = cargo_identity(loader, target)
    retained_loader = retain_cargo_artifact(
        loader, target, output / (label + "-loader.elf"), original_loader)
    retained_raw = publish.read_file(Path(retained_test["path"]), limit=2 << 30)
    need(executable_text(retained_raw) == text, "retained complete executable text changed")

    def placement(module, code, selected):
        symbol = module.publish.native.SYMBOL
        exported = symbol_offset(retained_raw, symbol)
        need((exported is not None) == selected and (code in text) == selected,
             "independent native selection differs: " + symbol)
        row = {"selected": selected, "symbol": symbol, "symbol_text_offset": exported,
               "native_text": publish.identity(code)}
        if selected:
            archive = bytes.fromhex(module.publish.read_file(
                ROOT / module.publish.NATIVE / module.publish.HEX).decode("ascii"))
            module.publish.inspect_archive(archive)
            obj = module.publish.archive_member(archive)
            need(module.publish.native.elf_object(obj, symbol) == code,
                 "complete actual native object code differs")
            relative = symbol_offset(obj, symbol)
            need(type(relative) is int and 0 <= relative < len(code)
                 and type(exported) is int and exported >= relative,
                 "actual object export lies outside the complete native code")
            start = exported - relative
            need(text[start:start + len(code)] == code and text.count(code) == 1,
                 "complete native text must occupy one export-relative placement")
            row.update(object_export_text_offset=relative, native_text_placement=start)
        return row

    own = placement(SimpleNamespace(publish=publish), native_code, True)
    inherited = {}
    for (name, module), selected in zip(selected_modules(), selection):
        need(name in prior and prior[name][0] is module, "actual predecessor observation missing")
        inherited[name] = placement(module, prior[name][2], selected)
    text_path = output / (label + "-oracle.text.bin")
    with text_path.open("xb") as stream:
        stream.write(text)
    return {
        "binary": original_test, "loader": original_loader,
        "retained_cargo_artifacts": {"test": retained_test, "loader": retained_loader},
        "text": {"path": text_path.name, **publish.identity(text)},
        "actual_test_command": test_command["name"],
        "actual_executed_path": str(actual_test_path),
        "actual_test_stderr": dict(test_command["stderr"]),
        "fresh_artifact_observation": True, "observed_selection": own,
        "prior_selections": inherited, "dependencies": dependencies,
        "symbol": publish.native.SYMBOL, "symbol_text_offset": offset,
    }, loader


def profile_refusals(command, cargo):
    cases = (
        ("feature-without-profile", ["--features", FEATURE], None,
         "oracle-observed-outcome-candidate requires TRNM_ORACLE_OBSERVED_OUTCOME_PROFILE=selfhost without fallback"),
        ("profile-without-feature", [], "selfhost",
         "TRNM_ORACLE_OBSERVED_OUTCOME_PROFILE requires oracle-observed-outcome-candidate"),
        ("unsupported-profile", ["--features", FEATURE], "direct",
         "oracle-observed-outcome-candidate requires TRNM_ORACLE_OBSERVED_OUTCOME_PROFILE=selfhost without fallback"),
        ("noncanonical-profile", ["--features", FEATURE], "selfhost ",
         "oracle-observed-outcome-candidate requires TRNM_ORACLE_OBSERVED_OUTCOME_PROFILE=selfhost without fallback"),
    )
    for name, features, profile, diagnostic in cases:
        command(name, [cargo, "check", "--locked", "--offline", "-p", "trnm-oracle", *features],
                selected=profile, expected_error=diagnostic, cwd=ROOT / "trillionnium")
    command("injected-cfg-without-feature", [cargo, "check", "--locked", "--offline", "-p", "trnm-oracle"],
            expected_error="oracle_observed_outcome_hia requires oracle-observed-outcome-candidate",
            extra={"RUSTFLAGS": "--cfg oracle_observed_outcome_hia"}, cwd=ROOT / "trillionnium")
    return len(cases) + 1


def scalar_callable_controls(output, command, tools, archive, code):
    folder = output / "scalar-callable"
    folder.mkdir()
    archive_path = folder / publish.native.ARCHIVE
    archive_path.write_bytes(archive)
    archive_path.chmod(0o644)
    obj = publish.archive_member(archive)
    object_offset = symbol_offset(obj, publish.native.SYMBOL)
    need(type(object_offset) is int and 0 <= object_offset < len(code),
         "actual scalar object export required")
    expected = (
        "all_original_result_tags_match_the_retained_mapping",
        "full_width_foreign_tags_versions_and_reserved_words_are_rejected",
    )
    profiles = []
    for name, level in (("debug", "0"), ("release", "3")):
        executable = folder / (name + ".elf")
        command("scalar-" + name + "-compile", [
            tools["rustc"], "--edition=2021", "--test",
            ROOT / "hia/tests/rust_oracle_observed_outcome_callable.rs",
            "--crate-name", "oracle_observed_outcome_callable", "-D", "warnings",
            "-C", "opt-level=" + level, "-C", "debuginfo=1", "-C", "overflow-checks=yes",
            "-L", "native=" + str(folder), "-l", "static=trnm_oracle_observed_outcome_hia",
            "-o", executable], timeout=240)
        before = artifact_identity(executable, limit=2 << 30)
        raw = publish.read_file(executable, limit=2 << 30)
        text = executable_text(raw)
        offset = symbol_offset(raw, publish.native.SYMBOL)
        need(type(offset) is int and offset >= object_offset, "scalar export differs")
        start = offset - object_offset
        need(text[start:start + len(code)] == code and text.count(code) == 1,
             "complete scalar code placement differs")
        observed = command("scalar-" + name + "-tests",
                           [executable, "--test-threads=1", "--nocapture"], timeout=240)
        totals, names, passed = rust_observations(observed)
        need(tuple(sorted(names)) == expected and tuple(sorted(passed)) == expected
             and totals["passed"] == 2 and totals["failed"] == totals["ignored"] ==
             totals["measured"] == totals["filtered"] == 0, "complete scalar fixture required")
        calls_raw = publish.read_file(output / ("scalar-" + name + "-tests.stderr.raw"))
        counts = [int(value) for value in re.findall(
            rb"(?m)^observed_outcome_native_calls=(\d+)\r?$", calls_raw)]
        need(sorted(counts) == [21, 6149],
             "all actual scalar call counters must match the complete fixture")
        need(artifact_identity(executable, limit=2 << 30) == before
             and publish.read_file(archive_path) == archive,
             "scalar executable or archive changed")
        profiles.append({"profile": name, "executable": before, "tests": list(expected),
                         "native_calls_in_executed_fixture": sum(counts),
                         "complete_native_call_counters": counts,
                         "object_export_offset": object_offset, "symbol_offset": offset,
                         "complete_code_start": start, "native_code": publish.identity(code)})
    return {"profiles": profiles, "rust_tests": 4,
            "native_calls_in_executed_fixture": 12340}


def fault_provider_controls(output, command, report, tools, evidence, env):
    """Exercise two real foreign providers against the complete current Rust caller."""
    folder = output / "foreign-providers"
    folder.mkdir()
    target = Path(env["CARGO_TARGET_DIR"])
    dependencies = {}
    for name in ("hex", "serde", "serde_json", "sha2", "thiserror"):
        paths = set()
        for row in evidence["dependencies"]:
            if row.get("target", {}).get("name") != name:
                continue
            for path in row.get("filenames", []):
                if path.endswith(".rlib"):
                    paths.add(Path(path))
        need(len(paths) == 1, "one actual ordinary direct dependency required: " + name)
        path = paths.pop()
        need(path.is_relative_to(target), "foreign dependency path outside actual Cargo target")
        dependencies[name] = artifact_identity(path, limit=2 << 30)
    executables = {}
    for name in ("cc", "ar"):
        found = shutil.which(name, path=env["PATH"])
        need(found is not None, "actual foreign-provider build tool missing: " + name)
        path = Path(found).resolve(strict=True)
        executables[name] = artifact_identity(path, limit=2 << 30)
    before = publish.capture(ROOT, publish.SOURCES)
    results = []
    cases = (
        ("invalid-domain", "return UINT64_C(100);"),
        ("wrong-error-class", "return tag == 0 ? UINT64_C(8) : UINT64_C(257);"),
    )
    for label, body in cases:
        root = folder / label
        root.mkdir()
        c = root / "provider.c"
        obj = root / "provider.o"
        archive = root / publish.native.ARCHIVE
        binary = root / "complete-caller-test.elf"
        source = (
            "#include <stdint.h>\n"
            "__attribute__((noinline)) uint64_t trnm_oracle_observed_outcome_v1("
            "uint64_t tag, uint64_t revision, uint64_t reserved0, uint64_t reserved1) {\n"
            "    (void)tag; (void)revision; (void)reserved0; (void)reserved1;\n"
            "    " + body + "\n}\n").encode()
        c.write_bytes(source)
        c.chmod(0o644)
        command(label + "-compile-provider", [
            executables["cc"]["path"], "-std=c11", "-Wall", "-Wextra", "-Werror",
            "-fPIC", "-fno-lto", "-fcf-protection=none", "-fno-asynchronous-unwind-tables",
            "-fno-unwind-tables", "-fno-stack-protector", "-c", c, "-o", obj], timeout=240)
        command(label + "-archive-provider",
                [executables["ar"]["path"], "crsD", archive, obj], timeout=60)
        object_raw = publish.read_file(obj)
        archive_raw = publish.read_file(archive)
        need(command(label + "-archive-object-readback",
                     [executables["ar"]["path"], "p", archive, obj.name], timeout=60)
             == object_raw, "complete actual foreign-provider archive member differs")
        provider_code = publish.native.elf_object(object_raw, publish.native.SYMBOL)
        provider_offset = symbol_offset(object_raw, publish.native.SYMBOL)
        need(type(provider_offset) is int and 0 <= provider_offset < len(provider_code),
             "actual foreign-provider object export required")
        argv = [
            tools["rustc"], "--edition=2021", "--test", ROOT / publish.CALLER,
            "--crate-name", "oracle_observed_outcome_foreign_provider",
            "--cfg", 'feature="' + FEATURE + '"', "--cfg", "oracle_observed_outcome_hia",
            "-C", "opt-level=0", "-C", "debuginfo=1", "-C", "overflow-checks=yes",
        ]
        for name, record in dependencies.items():
            argv.extend(["--extern", name + "=" + record["path"]])
        for parent in sorted({str(Path(row["path"]).parent) for row in dependencies.values()}):
            argv.extend(["-L", "dependency=" + parent])
        argv.extend(["-L", "native=" + str(root),
                     "-l", "static=trnm_oracle_observed_outcome_hia", "-o", binary])
        command(label + "-compile-current-caller", argv,
                extra={"CARGO_MANIFEST_DIR": str(ROOT / publish.CRATE)}, timeout=240)
        binary_pin = artifact_identity(binary, limit=2 << 30)
        binary_raw = publish.read_file(binary, limit=2 << 30)
        text = executable_text(binary_raw)
        offset = symbol_offset(binary_raw, publish.native.SYMBOL)
        need(type(offset) is int and offset >= provider_offset,
             "foreign-provider export missing from the actual test executable")
        start = offset - provider_offset
        need(text[start:start + len(provider_code)] == provider_code,
             "actual complete foreign-provider object text was not linked")
        method = ADAPTER_TESTS[0]
        stdout = command(label + "-must-fail-original-differential",
                         [binary, "--exact", method, "--test-threads=1", "--nocapture"],
                         expected_error="test result: FAILED.", timeout=240)
        row = report["commands"][-1]
        need(row["returncode"] == 101 and not row["timed_out"]
             and re.search(rb"test result: FAILED\. 0 passed; 1 failed; 0 ignored; "
                           rb"0 measured; 121 filtered out;", stdout) is not None
             and ("test " + method + " ... FAILED").encode() in stdout,
             "foreign provider must reach and fail the real complete-caller differential")
        need(artifact_identity(binary, limit=2 << 30) == binary_pin,
             "foreign-provider full test executable changed")
        need(publish.read_file(c) == source and publish.read_file(obj) == object_raw
             and publish.read_file(archive) == archive_raw,
             "foreign-provider source, object or archive changed")
        results.append({
            "name": label, "actual_rust_returncode": 101, "failed_test": method,
            "rust_tests_failed": 1, "rust_tests_passed": 0, "filtered_tests": 121,
            "source": {"path": str(c), **publish.identity(source)},
            "object": {"path": str(obj), **publish.identity(object_raw)},
            "archive": {"path": str(archive), **publish.identity(archive_raw)},
            "executable": binary_pin, "provider_text": publish.identity(provider_code),
            "object_export_text_offset": provider_offset, "symbol_text_offset": offset,
            "complete_code_start": start, "command": row["name"],
            "production_loader_acceptance": False, "ordinary_qualification": False,
        })
    need(publish.capture(ROOT, publish.SOURCES) == before, "foreign control changed a source")
    for record in (*dependencies.values(), *executables.values()):
        need(artifact_identity(Path(record["path"]), limit=2 << 30) == record,
             "foreign control compiler or dependency changed")
    return {"cases": results, "count": 2, "actual_failed_rust_tests": 2,
            "dependencies": dependencies, "tools": executables,
            "source_interval_unchanged": True, "production_loader_acceptance": False}


def run(output, *, target=None):
    out = Path(output).absolute()
    need(out.resolve() == out and not out.exists() and not out.is_symlink()
         and not out.is_relative_to(ROOT), "fresh canonical external qualification output required")
    if target is not None:
        target = Path(target).absolute()
        need(target.resolve() == target and not target.is_symlink()
             and not target.is_relative_to(ROOT) and (not target.exists() or target.is_dir()),
             "canonical external Cargo target required")
    out.mkdir(parents=True)
    env = environment(out, target)
    started = time.monotonic()
    report = {
        "schema": "trnm.oracle-observed-outcome-consumer.qualification.v2",
        "status": "FAIL", "commands": [], "ordinary_oracle_observed_outcome_qualified": False,
        "whole_oracle_qualified": False, "whole_node_qualified": False,
        "whole_chain_native": False, "production_activation": False,
        "retirement_accepted": False, "physical_arm64_qualified": False,
        "cargo_target_directory": env["CARGO_TARGET_DIR"], "rust_test_threads": 1,
    }
    command = command_runner(out, report, env)
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], timeout=120)
        head = command("source-head-before",
                       ["git", "--no-replace-objects", "rev-parse", "HEAD"], timeout=60)
        report["source_git_head"] = head.decode().strip()
        before = publish.verify_existing()
        report["source_before"] = before
        tools, pins, versions = compiler_inputs(env, command)
        report.update(tools_before=pins, versions=versions,
                      compiler_library_path=env["LD_LIBRARY_PATH"])
        command("observed-source-controls", [
            sys.executable, "-B", "-m", "unittest", "-v",
            "hia.tests.test_oracle_observed_outcome_consumer",
            "hia.tests.test_oracle_observed_outcome_callable",
            "hia.tests.test_migration_external_oracle_observed_outcome_witness_paths"],
            timeout=240)
        unittest_complete(out, "observed-source-controls", 33)
        archive = bytes.fromhex(publish.read_file(ROOT / publish.NATIVE / publish.HEX).decode())
        code = publish.native.elf_object(publish.archive_member(archive), publish.native.SYMBOL)
        (out / "oracle-observed-outcome.text.bin").write_bytes(code)
        report["scalar_callable"] = scalar_callable_controls(out, command, tools, archive, code)

        inherited = retained_deviation.run(
            out / "retained-deviation", target=Path(env["CARGO_TARGET_DIR"]))
        need(inherited["status"] == "PASS_ORDINARY_ORACLE_DEVIATION_NATIVE"
             and inherited["total_with_retained_snapshot_policy_and_id"] == 4016
             and inherited["total_with_scalar_tests"] == 4040
             and inherited["retained_cargo_artifacts_verified"] == 32
             and inherited["retained_id_policy_snapshot_artifacts_verified"] == 32
             and inherited["strict_clippy_profiles_with_retained"] == 32,
             "one complete retained deviation, snapshot, policy and ID qualification required")
        receipt_paths = {
            "deviation": out / "retained-deviation/report.json",
            "snapshot": out / "retained-deviation/retained-snapshot/report.json",
            "policy": out / "retained-deviation/retained-snapshot/retained-policy/report.json",
            "id": out / "retained-deviation/retained-snapshot/retained-policy/retained-id/report.json",
        }
        receipt_raw = {name: publish.read_file(path) for name, path in receipt_paths.items()}
        receipts = {name: json.loads(raw) for name, raw in receipt_raw.items()}
        need(receipts["deviation"] == inherited,
             "complete retained deviation report readback differs")
        need(receipts["snapshot"]["status"] == "PASS_ORDINARY_ORACLE_SNAPSHOT_GUARDS_NATIVE"
             and receipts["snapshot"]["total_with_retained_policy_and_id"] == 1976,
             "complete original snapshot qualification required")
        need(receipts["policy"]["status"] == "PASS_ORDINARY_ORACLE_POLICY_NATIVE"
             and receipts["policy"]["total_with_original_id"] == 972,
             "complete original policy qualification required")
        need(receipts["id"]["status"] == "PASS_ORDINARY_ORACLE_ID_NATIVE"
             and receipts["id"]["total_passed_rust_tests"] == 480
             and len(receipts["id"]["commands"]) == 35,
             "unchanged complete original ID qualification required")
        report["retained_qualifications"] = {
            name: {"path": str(receipt_paths[name].relative_to(out)),
                   **publish.identity(raw), "status": receipts[name]["status"]}
            for name, raw in receipt_raw.items()
        }
        prior = {}
        for name, module in selected_modules():
            observed = module.publish.verify_existing()
            raw = bytes.fromhex(module.publish.read_file(
                ROOT / module.publish.NATIVE / module.publish.HEX).decode())
            machine = module.publish.native.elf_object(
                module.publish.archive_member(raw), module.publish.native.SYMBOL)
            prior[name] = (module, observed, machine)
        original_names = tuple(inherited["original_test_names"])
        need(len(original_names) == len(set(original_names)) == 118,
             "complete original Oracle test roster required")
        report["original_test_names"] = list(original_names)
        report["ordinary_oracle_linkage"] = {}
        passed_count = 0
        for release in (False, True):
            for selection in itertools.product((False, True), repeat=4):
                label = selection_label(release, selection)
                features = ["--features", ",".join(selection_features(selection))]
                profile = ["--release"] if release else []
                extra = selection_environment(selection)
                adapter_names = tuple(ADAPTER_TESTS) + tuple(
                    method for (_, module), value in zip(selected_modules(), selection)
                    if value for method in module.ADAPTER_TESTS)
                expected = tuple(sorted((*original_names, *adapter_names)))
                raw = command(label + "-tests", [
                    tools["cargo"], "test", "--locked", "--offline", "-p", "trnm-oracle",
                    "--all-targets", *profile, *features], selected="selfhost",
                    extra=extra, cwd=ROOT / "trillionnium",
                    required_passed=adapter_names, expected_names=expected)
                totals, names, passed = rust_observations(raw)
                need(totals["passed"] == len(expected)
                     and len(set(names)) == len(names) == len(passed)
                     and totals["failed"] == totals["ignored"] == totals["measured"] ==
                     totals["filtered"] == 0, "complete original and selected adapter tests required")
                passed_count += totals["passed"]
                test_command = dict(report["commands"][-1])
                # Retain the exact just-executed ELF before Clippy or another profile.
                evidence, loader = ordinary_artifact(
                    out, command, tools["cargo"], env, release, code, prior,
                    selection, test_command)
                report["ordinary_oracle_linkage"][label] = evidence
                if not release and not any(selection):
                    report["actual_loader_controls"] = loader_controls(
                        loader, out / "loader-fixtures", command, before["sources"],
                        Path(env["CARGO_TARGET_DIR"]))
                    report["foreign_provider_controls"] = fault_provider_controls(
                        out, command, report, tools, evidence, env)
                command(label + "-clippy", [
                    tools["cargo"], "clippy", "--locked", "--offline", "-p", "trnm-oracle",
                    "--all-targets", *profile, *features, "--", "-D", "warnings"],
                    selected="selfhost", extra=extra, cwd=ROOT / "trillionnium")
        report["profile_refusals"] = profile_refusals(command, tools["cargo"])
        report["source_after"] = publish.verify_existing()
        report["tools_after"] = {name: artifact_identity(path) for name, path in tools.items()}
        need(report["source_after"] == before and report["tools_after"] == pins,
             "observed source or compiler interval changed")
        need(command("source-head-after",
                     ["git", "--no-replace-objects", "rev-parse", "HEAD"], timeout=60) == head,
             "source Git context changed during qualification")
        for row in report["commands"]:
            for stream in ("stdout", "stderr"):
                record = row[stream]
                need(publish.identity(publish.read_file(out / record["path"])) ==
                     {key: record[key] for key in ("bytes", "sha256")},
                     "raw command stream readback differs")
        retained_count = 0
        need(len(report["ordinary_oracle_linkage"]) == 32,
             "all independent feature combinations and both Cargo profiles required")
        for evidence in report["ordinary_oracle_linkage"].values():
            for role, origin in (("test", "binary"), ("loader", "loader")):
                saved = evidence["retained_cargo_artifacts"][role]
                need(artifact_identity(Path(saved["path"]), limit=2 << 30) == saved
                     and all(saved[key] == evidence[origin][key]
                             for key in ("bytes", "sha256", "mode")),
                     "retained complete ordinary Observed Cargo ELF changed")
                retained_count += 1
        need(retained_count == 64, "32 test ELFs and 32 actual Cargo loaders required")
        inherited_count = 0
        for name, expected_count in (("deviation", 32), ("snapshot", 16),
                                     ("policy", 8), ("id", 8)):
            count = 0
            for evidence in receipts[name]["ordinary_oracle_linkage"].values():
                for saved in evidence["retained_cargo_artifacts"].values():
                    need(artifact_identity(Path(saved["path"]), limit=2 << 30) == saved,
                         "complete retained predecessor Cargo ELF changed")
                    count += 1
            need(count == expected_count, "complete predecessor Cargo artifact roster differs")
            inherited_count += count
        need(inherited_count == 64, "all retained predecessor Cargo executables required")
        scalar_count = 0
        for scalar in (report["scalar_callable"], receipts["deviation"]["scalar_callable"],
                       receipts["snapshot"]["scalar_callable"]):
            for profile in scalar["profiles"]:
                saved = profile["executable"]
                need(artifact_identity(Path(saved["path"]), limit=2 << 30) == saved,
                     "complete scalar test executable changed")
                scalar_count += 1
        need(scalar_count == 6, "six complete scalar test executables required")
        for name, (module, observed, _) in prior.items():
            need(module.publish.verify_existing() == observed,
                 "retained " + name + " publication or source changed")
        for name, raw in receipt_raw.items():
            need(publish.read_file(receipt_paths[name]) == raw,
                 "complete retained predecessor report changed")
        controls = report["foreign_provider_controls"]
        need(controls["count"] == 2 and controls["actual_failed_rust_tests"] == 2,
             "both real foreign providers must have been refused")
        for case in controls["cases"]:
            saved = case["executable"]
            need(artifact_identity(Path(saved["path"]), limit=2 << 30) == saved,
                 "complete foreign-provider test executable changed")
            for name in ("source", "object", "archive"):
                saved = case[name]
                need(publish.identity(publish.read_file(Path(saved["path"]))) ==
                     {key: saved[key] for key in ("bytes", "sha256")},
                     "foreign-provider build input or output changed")
        need(passed_count == 4144, "32 complete Observed profile test totals differ")
        report.update(
            status="PASS_ORDINARY_ORACLE_OBSERVED_OUTCOME_NATIVE",
            ordinary_oracle_observed_outcome_qualified=True, source_unchanged=True,
            original_tests_per_profile=118, selected_adapter_tests=len(ADAPTER_TESTS),
            profiles=32, total_passed_rust_tests=passed_count,
            total_with_retained_deviation=passed_count + 4016,
            total_with_scalar_tests=passed_count + 4016 + 4 + 16 + 8,
            retained_cargo_artifacts_verified=retained_count,
            retained_predecessor_cargo_artifacts_verified=inherited_count,
            retained_scalar_artifacts_verified=scalar_count,
            retained_foreign_provider_artifacts_verified=2,
            complete_elf_count=retained_count + inherited_count + scalar_count + 2,
            strict_clippy_profiles_with_retained=64)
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
