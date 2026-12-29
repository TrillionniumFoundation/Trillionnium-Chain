"""Qualify the real ordinary Worker proc selector and preserved error/owner semantics."""
from __future__ import annotations
import argparse
import hashlib
import io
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
import tarfile
import time
import tomllib
from types import SimpleNamespace
from . import publish
ROOT = publish.ROOT
FEATURE = "worker-proc-children-candidate"
PROFILE = "TRNM_WORKER_PROC_CHILDREN_PROFILE"
need, state = publish.require, publish.file_state
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
ANYHOW_SHA = "2a4385e2e34eb35d6b3efe798b9eb88096925d87726c0798709bf56d9ed84af3"
TEST_PREFIX = "command_runtime_exec::unix::descendant_owner::children_selection_tests::"
ADAPTER_TESTS = tuple(TEST_PREFIX + name for name in (
    "selected_children_preserve_order_duplicates_zero_and_full_unsigned_range",
    "selected_children_preserve_every_rust_whitespace_and_non_whitespace",
    "selected_children_keep_complete_utf8_then_original_integer_error_order",
    "selected_children_integer_refusal_retries_a_complete_scan_without_partial_success",
    "selected_children_keep_expired_deadline_and_utf8_non_retryable",
    "selected_children_match_original_at_the_complete_one_mib_reader_bound",
    "selected_children_real_ordinary_scan_observes_live_unreaped_and_reaped_child",
    "selected_children_preserve_order_uniqueness_and_error_precedence",
    "selected_children_preserve_unicode_whitespace",
    "selected_children_accept_the_complete_original_mebibyte",
    "selected_children_numeric_error_restarts_the_complete_union",
    "selected_children_utf8_error_is_not_retryable",
    "ordinary_children_scan_reads_live_unreaped_and_reaped_children",
    "ordinary_children_scan_unions_children_from_distinct_tasks",
    "original_children_reader_bound_and_not_found_precede_native_admission",
    "ordinary_children_scan_keeps_the_original_expired_deadline",
))
CONVERSION_TEST = "command_runtime_exec::native_proc_children::tests::children_conversion_keeps_typed_errors_through_original_context"
CONVERSION_TESTS = (CONVERSION_TEST,
    "command_runtime_exec::native_proc_children::tests::conversion_keeps_standard_errors_visible_through_anyhow_context")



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
    publish.require(len(raw) >= 64, "short ordinary Worker ELF")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    publish.require(head[0][:7] == b"\x7fELF\x02\x01\x01" and head[1] in (2, 3)
                    and head[2] == 62 and head[11] == 64, "ordinary Worker ELF target differs")
    offset, count, names = head[6], head[12], head[13]
    publish.require(0 < count <= 4096 and names < count and offset + count * 64 <= len(raw),
                    "ordinary Worker section geometry differs")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * 64) for i in range(count)]
    def payload(row):
        publish.require(row[4] + row[5] <= len(raw), "ordinary Worker section outside ELF")
        return raw[row[4]:row[4] + row[5]]
    strings = payload(sections[names]); matches = []
    for row in sections:
        publish.require(row[0] < len(strings) and b"\0" in strings[row[0]:], "ordinary Worker section name differs")
        if strings[row[0]:strings.index(0, row[0])] == b".text":
            publish.require(row[1:3] == (1, 6), "ordinary Worker text flags differ")
            matches.append(payload(row))
    publish.require(len(matches) == 1, "one ordinary Worker text section required")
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



def cargo_identity(path, target):
    """Bind genuine Cargo ELF aliases without relaxing source-file admission."""
    path, target = Path(path).absolute(), Path(target).absolute()
    need(path.resolve(strict=True) == path and target.resolve(strict=True) == target
         and path.is_relative_to(target), "canonical Cargo artifact required")
    info = path.lstat()
    need(info.st_nlink in (1, 2), "unreviewed Cargo artifact aliases")
    peers = []
    if info.st_nlink == 2:
        parts = path.relative_to(target).parts
        need(parts[0] in ("debug", "release"), "Cargo artifact profile differs")
        if len(parts) == 2 and parts[1] == "trnm-worker-agent":
            candidates = (path.parent / "deps").glob("trnm_worker_agent-*")
            pattern = r"trnm_worker_agent-[0-9a-f]{16}"
        elif len(parts) == 3 and parts[1] == "deps" and re.fullmatch(r"trnm_worker_agent-[0-9a-f]{16}", parts[2]):
            candidates, pattern = [path.parent.parent / "trnm-worker-agent"], r"trnm-worker-agent"
        elif len(parts) == 4 and parts[1] == "build" and re.fullmatch(r"trnm-worker-agent-[0-9a-f]{16}", parts[2]):
            need(re.fullmatch(r"(?:build-script-build|build_script_build-[0-9a-f]{16})", parts[3]),
                 "unknown Cargo build-script artifact name")
            if parts[3] == "build-script-build":
                candidates = path.parent.glob("build_script_build-*")
                pattern = r"build_script_build-[0-9a-f]{16}"
            else:
                candidates, pattern = [path.parent / "build-script-build"], r"build-script-build"
        else:
            raise ValueError("Worker proc qualifier: unknown Cargo artifact hardlink shape")
        for peer in candidates:
            if peer == path or not re.fullmatch(pattern, peer.name) or peer.is_symlink():
                continue
            other = peer.lstat()
            if (other.st_dev, other.st_ino) == (info.st_dev, info.st_ino):
                need(peer.resolve(strict=True) == peer and state(other) == state(info), "Cargo alias differs")
                peers.append(peer)
        need(len(peers) == 1, "both exact Cargo hardlink names must be observed")
    result = artifact_identity(path, limit=2 << 30, links=info.st_nlink)
    for peer in peers:
        need(state(peer.lstat()) == state(path.lstat()), "Cargo alias changed during read")
    return result | {"cargo_hardlink_peer": str(peers[0]) if peers else None}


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


def anyhow_inputs(home):
    packages = [row for row in tomllib.loads(publish.read_file(ROOT / "trillionnium/Cargo.lock").decode())["package"]
                if row["name"] == "anyhow"]
    need(len(packages) == 1 and packages[0]["version"] == "1.0.103"
         and packages[0]["checksum"] == ANYHOW_SHA, "ordinary anyhow lock identity differs")
    archives = list(Path(home).glob("registry/cache/*/anyhow-1.0.103.crate"))
    need(len(archives) == 1, "one exact cached anyhow archive required")
    archive = archives[0]; raw = publish.read_file(archive)
    need(publish.identity(raw)["sha256"] == ANYHOW_SHA, "locked anyhow archive bytes differ")
    source = Path(home) / "registry/src" / archive.parent.name / "anyhow-1.0.103"
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as bundle:
        for member in bundle.getmembers():
            if member.isdir():
                continue
            name = Path(member.name)
            need(member.isfile() and not name.is_absolute() and ".." not in name.parts
                 and name.parts[0] == "anyhow-1.0.103" and len(name.parts) > 1,
                 "nonregular or noncanonical anyhow source entry")
            relative = Path(*name.parts[1:]).as_posix()
            need(relative not in files, "duplicate anyhow source entry")
            content = bundle.extractfile(member).read()
            need(publish.read_file(source / relative) == content, "cached anyhow source differs: " + relative)
            files[relative] = publish.identity(content)
    need("src/error.rs" in files and "Cargo.toml" in files, "actual anyhow implementation absent")
    return {"version": "1.0.103", "archive": {"path": str(archive), **publish.identity(raw)},
            "source_root": str(source), "files": files}


def loader_controls(executable, output, command, sources, target):
    names = tuple(sources) + tuple(publish.NATIVE + name for name in publish.OUTPUTS)
    original = {name: publish.read_file(ROOT / name) for name in names}
    manifest = publish.NATIVE + publish.MANIFEST
    encoded = publish.NATIVE + publish.HEX
    source_cases = {
        "source": publish.CALLER,
        "source-binding": publish.PREFIX + "binding.rs",
        "source-adapter": publish.CRATE + "src/command_runtime_proc_children_hia.rs",
        "source-tests": publish.CRATE + "src/command_runtime_proc_children_tests.rs",
        "source-coexist-producer": publish.PREFIX + "coexist.py",
        "source-coexist-tests": "hia/tests/test_worker_proc_children_coexist.py",
    }
    need(set(source_cases.values()) <= set(sources), "ordinary callable source closure incomplete")
    cases = ("accepted", *source_cases, "crlf", "uppercase-hex", "hex-whitespace", "archive-byte",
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
        if name in source_cases:
            changed_source = source_cases[name]
            files[changed_source] += b"\n"
            error = "Worker proc children source binding changed: " + changed_source
        elif name == "crlf":
            files[manifest] = files[manifest].replace(b"\n", b"\r\n")
            error = "noncanonical Worker proc children manifest line ending"
        elif name == "uppercase-hex":
            files[encoded] = files[encoded].upper(); error = "noncanonical Worker proc children archive hex"
        elif name == "hex-whitespace":
            files[encoded] += b"\n"; error = "Worker proc children archive hex geometry"
        elif name in ("archive-byte", "self-consistent-archive"):
            archive = bytearray.fromhex(files[encoded].decode()); archive[-1] ^= 1
            files[encoded] = archive.hex().encode()
            if name == "self-consistent-archive":
                old = f"archive {publish.ARCHIVE['bytes']} {publish.ARCHIVE['sha256']}\n".encode()
                changed = publish.identity(archive)
                new = f"archive {changed['bytes']} {changed['sha256']}\n".encode()
                need(files[manifest].count(old) == 1, "one qualified archive row required")
                files[manifest] = files[manifest].replace(old, new)
            error = "Worker proc children qualified archive identity changed"
        elif name == "missing-row":
            files[manifest] = b"\n".join(files[manifest].split(b"\n")[:-2]) + b"\n"
            error = "Worker proc children manifest roster differs"
        elif name == "trailing-row":
            files[manifest] += b"unexpected\n"; error = "Worker proc children manifest roster differs"
        elif name == "wrong-host":
            extra["HOST"] = "aarch64-unknown-linux-gnu"; error = "Worker proc children host"
        elif name == "wrong-target":
            extra["TARGET"] = "aarch64-unknown-linux-gnu"; error = "Worker proc children target"
        for path, raw in files.items():
            destination = fixture / path; destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw); destination.chmod(0o644)
        source = fixture / publish.CALLER
        if name == "hardlink":
            os.link(source, folder / "alias"); error = "Worker proc children source is nonregular, multiply linked or oversized"
        elif name == "symlink":
            moved = folder / "linked-input"; source.rename(moved); source.symlink_to(moved)
            error = "noncanonical Worker proc children source"
        elif name == "missing-source":
            source.unlink(); error = "noncanonical Worker proc children source"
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
        if Path(argv[0]).name == "cargo" and len(argv) > 1 and argv[1] == "test" and expected_error is None:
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


def ordinary_binary(output, command, cargo, env, selected, anyhow, native_code):
    label = "selected" if selected else "default"
    features = ["--features", FEATURE] if selected else []
    raw = command(label + "-binary", [cargo, "build", "--locked", "--offline", "-p", "trnm-worker-agent",
                  "--bin", "trnm-worker-agent", *features, "--message-format=json"],
                  selected="selfhost" if selected else None, cwd=ROOT / "trillionnium")
    binaries, loaders, anyhow_artifacts = [], set(), []
    expected_manifest = str(ROOT / publish.CRATE / "Cargo.toml")
    for line in raw.splitlines():
        message = json.loads(line)
        if message.get("reason") != "compiler-artifact":
            continue
        target = message.get("target", {})
        if target.get("name") == "anyhow" and "lib" in target.get("kind", []):
            need(message.get("manifest_path") == str(Path(anyhow["source_root"]) / "Cargo.toml"),
                 "Cargo used another anyhow implementation")
            anyhow_artifacts.append(message)
        if message.get("manifest_path") != expected_manifest:
            continue
        need(message.get("features") == ([FEATURE] if selected else []), "ordinary Worker artifact feature roster differs")
        if target.get("kind") == ["custom-build"]:
            loaders.update(Path(name) for name in message["filenames"])
        if target.get("kind") == ["bin"] and target.get("name") == "trnm-worker-agent" and message.get("executable"):
            binaries.append(Path(message["executable"]))
    need(len(binaries) == len(loaders) == len(anyhow_artifacts) == 1, "one actual Worker CLI, loader and anyhow artifact required")
    text, offset, binary_pin = cargo_text(binaries[0], Path(env["CARGO_TARGET_DIR"]))
    present, complete = offset is not None, native_code in text
    need(present == selected and complete == selected, "actual ordinary Worker native selection differs")
    if selected:
        need(text[offset:offset + len(native_code)] == native_code and text.count(native_code) == 1,
             "complete native code must start at its actual exported symbol")
    text_path = output / (label + "-worker.text.bin")
    with text_path.open("xb") as stream:
        stream.write(text)
    evidence = {"binary": binary_pin, "text": {"path": text_path.name, **publish.identity(text)},
                "symbol": publish.native.SYMBOL, "symbol_text_offset": offset,
                "public_symbol_present": present, "complete_native_text_present": complete,
                "native_text": publish.identity(native_code), "anyhow_artifact": anyhow_artifacts[0]}
    return evidence, next(iter(loaders))


def profile_refusals(command, cargo):
    cases = (
        ("feature-without-profile", ["--features", FEATURE], None,
         "worker-proc-children-candidate requires TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost without fallback"),
        ("profile-without-feature", [], "selfhost",
         "TRNM_WORKER_PROC_CHILDREN_PROFILE requires worker-proc-children-candidate"),
        ("unsupported-profile", ["--features", FEATURE], "direct",
         "worker-proc-children-candidate requires TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost without fallback"),
        ("noncanonical-profile", ["--features", FEATURE], "selfhost ",
         "worker-proc-children-candidate requires TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost without fallback"),
    )
    for name, features, profile, diagnostic in cases:
        command(name, [cargo, "check", "--locked", "--offline", "-p", "trnm-worker-agent", *features],
                selected=profile, expected_error=diagnostic, cwd=ROOT / "trillionnium")
    return len(cases)


def extended_profiles(command, cargo):
    profiles = {
        "worker-collector-candidate": "TRNM_WORKER_COLLECTOR_PROFILE",
        "worker-pipe-drain-candidate": "TRNM_WORKER_PIPE_DRAIN_PROFILE",
        "worker-pidfd-candidate": "TRNM_WORKER_PIDFD_PROFILE",
        "worker-waitid-candidate": "TRNM_WORKER_WAITID_PROFILE",
        "worker-group-signal-candidate": "TRNM_WORKER_GROUP_SIGNAL_PROFILE",
    }
    cases = [(name.removeprefix("worker-").removesuffix("-candidate"), [name]) for name in profiles]
    cases.append(("all-five", list(profiles)))
    required = (*ADAPTER_TESTS, *CONVERSION_TESTS)
    for label, names in cases:
        command("coexist-" + label, [cargo, "test", "--locked", "--offline", "-p", "trnm-worker-agent",
                "--bin", "trnm-worker-agent", "--features", ",".join([FEATURE, *names]), "command_runtime_exec::"],
                selected="selfhost", cwd=ROOT / "trillionnium", required_passed=required,
                extra={profiles[name]: "selfhost" for name in names})
    command("coexist-all-five-clippy", [cargo, "clippy", "--locked", "--offline", "-p", "trnm-worker-agent",
            "--all-targets", "--features", ",".join([FEATURE, *profiles]), "--", "-D", "warnings"],
            selected="selfhost", cwd=ROOT / "trillionnium", extra={value: "selfhost" for value in profiles.values()})
    six_profiles = {"worker-proc-identity-candidate": "TRNM_WORKER_PROC_IDENTITY_PROFILE", **profiles}
    additional = [("proc-identity", ["worker-proc-identity-candidate"]), ("all-six", list(six_profiles))]
    for label, names in additional:
        command("coexist-" + label, [cargo, "test", "--locked", "--offline", "-p", "trnm-worker-agent",
                "--bin", "trnm-worker-agent", "--features", ",".join([FEATURE, *names]), "command_runtime_exec::"],
                selected="selfhost", cwd=ROOT / "trillionnium", required_passed=required,
                extra={six_profiles[name]: "selfhost" for name in names})
    command("coexist-all-six-clippy", [cargo, "clippy", "--locked", "--offline", "-p", "trnm-worker-agent",
            "--all-targets", "--features", ",".join([FEATURE, *six_profiles]), "--", "-D", "warnings"],
            selected="selfhost", cwd=ROOT / "trillionnium", extra={value: "selfhost" for value in six_profiles.values()})
    return {"cases": len(cases) + len(additional), "features": [FEATURE, *six_profiles],
            "all_five_strict_clippy": True, "all_six_strict_clippy": True,
            "v59_owned_process_features_imported": False, "physical_arm64_qualified": False}


def unittest_complete(output, label, count):
    raw = publish.read_file(output / (label + ".stderr.raw"))
    observed = re.findall(rb"(?m)^Ran (\d+) tests? in ", raw)
    need(observed == [str(count).encode()] and b"\nOK\n" in raw and b"skipped=" not in raw,
         "complete original Python suite required: " + label)


def run(output, *, target=None, standalone=True, extended=False):
    out = Path(output).absolute()
    need(out.resolve() == out and not out.exists() and not out.is_symlink()
         and not out.is_relative_to(ROOT), "fresh canonical external qualification output required")
    if target is not None:
        target = Path(target).absolute()
        need(target.resolve() == target and not target.is_symlink() and not target.is_relative_to(ROOT)
             and (not target.exists() or target.is_dir()), "canonical external Cargo target required")
    out.mkdir(parents=True); env = environment(out, target)
    started = time.monotonic()
    report = {"schema": "trnm.worker-proc-children-consumer.qualification.v1", "status": "FAIL",
              "commands": [], "ordinary_worker_proc_children_qualified": False,
              "whole_worker_qualified": False, "production_activation": False,
              "physical_arm64_qualified": False, "cargo_target_directory": env["CARGO_TARGET_DIR"],
              "rust_test_threads": 1}
    command = command_runner(out, report, env)
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], timeout=120)
        before = publish.verify_existing(); report["source_before"] = before
        if extended:
            from . import coexist
            coexist_before = coexist.verify_existing()
            report["coexist_source_before"] = coexist_before
        tools, pins, versions = compiler_inputs(env, command)
        report.update(tools_before=pins, versions=versions, compiler_library_path=env["LD_LIBRARY_PATH"])
        cargo_home = Path(env["CARGO_HOME"]).resolve(strict=True)
        anyhow = anyhow_inputs(cargo_home); report["anyhow_before"] = anyhow
        command("publication-controls", [sys.executable, "-B", "-m", "unittest", "-v",
                "hia.tests.test_worker_proc_children_consumer"], timeout=120)
        unittest_complete(out, "publication-controls", 16)
        if extended:
            command("coexist-publication-controls", [sys.executable, "-B", "-m", "unittest", "-v",
                    "hia.tests.test_worker_proc_children_coexist"], timeout=120)
            unittest_complete(out, "coexist-publication-controls", 15)
        if standalone:
            command("retained-callable-native", [sys.executable, "-B", "-m", "unittest", "-v",
                    "hia.tests.test_worker_proc_children_callable"],
                    extra={"TRNM_PROC_CHILDREN_CALLABLE_EVIDENCE": str(out / "standalone")})
            unittest_complete(out, "retained-callable-native", 9)
        archive = bytes.fromhex(publish.read_file(ROOT / publish.NATIVE / publish.HEX).decode())
        code = publish.native.elf_object(publish.archive_member(archive), publish.native.SYMBOL)
        (out / "original-proc.text.bin").write_bytes(code)
        report["ordinary_worker_linkage"] = {}
        for selected in (False, True):
            label = "selected" if selected else "default"
            features = ["--features", FEATURE] if selected else []
            profile = "selfhost" if selected else None
            required = (*ADAPTER_TESTS, *CONVERSION_TESTS) if selected else ADAPTER_TESTS
            command(label + "-tests", [tools["cargo"], "test", "--locked", "--offline", "-p", "trnm-worker-agent",
                    "--all-targets", *features], selected=profile, cwd=ROOT / "trillionnium", required_passed=required)
            command(label + "-clippy", [tools["cargo"], "clippy", "--locked", "--offline", "-p", "trnm-worker-agent",
                    "--all-targets", *features, "--", "-D", "warnings"], selected=profile, cwd=ROOT / "trillionnium")
            evidence, loader = ordinary_binary(out, command, tools["cargo"], env, selected, anyhow, code)
            report["ordinary_worker_linkage"][label] = evidence
            if selected:
                report["actual_loader_controls"] = loader_controls(loader, out / "loader-fixtures", command,
                                                                    before["sources"], Path(env["CARGO_TARGET_DIR"]))
        report["profile_refusals"] = profile_refusals(command, tools["cargo"])
        if extended:
            report["extended_profiles"] = extended_profiles(command, tools["cargo"])
        report["source_after"] = publish.verify_existing()
        if extended:
            report["coexist_source_after"] = coexist.verify_existing()
            need(report["coexist_source_after"] == coexist_before, "complete coexist source/output interval changed")
        report["anyhow_after"] = anyhow_inputs(cargo_home)
        report["tools_after"] = {name: artifact_identity(path) for name, path in tools.items()}
        need(report["source_after"] == before and report["anyhow_after"] == anyhow
             and report["tools_after"] == pins, "source, compiler or actual anyhow interval changed")
        for row in report["commands"]:
            for stream in ("stdout", "stderr"):
                record = row[stream]
                need(publish.identity(publish.read_file(out / record["path"])) ==
                     {key: record[key] for key in ("bytes", "sha256")}, "raw command stream readback differs")
        report.update(status="PASS_ORDINARY_WORKER_PROC_CHILDREN_NATIVE", ordinary_worker_proc_children_qualified=True,
                      source_unchanged=True, standalone_original_native_requalified=standalone,
                      extended_composition_qualified=extended)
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
    parser.add_argument("--skip-standalone", action="store_true")
    parser.add_argument("--extended", action="store_true")
    args = parser.parse_args()
    report = run(args.output, target=args.target_dir, standalone=not args.skip_standalone, extended=args.extended)
    print(json.dumps({"status": report["status"], "commands": len(report["commands"]),
                      "elapsed_seconds": report["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
