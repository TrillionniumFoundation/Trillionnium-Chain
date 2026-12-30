"""Qualify explicit native AArch64 child selection in the real Worker.

The retained x86_64 qualifier remains unchanged. This namespace executes complete
default and child-selected all-targets tests and strict Clippy on actual ARM,
then binds the entire committed two-object archive to the real Cargo Worker.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import tomllib
import traceback
import types
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/worker_proc_children_aarch64_main_v1/"
FEATURE = "worker-proc-children-candidate"
PROFILE = "TRNM_WORKER_PROC_CHILDREN_PROFILE"
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
ANYHOW_SHA = "2a4385e2e34eb35d6b3efe798b9eb88096925d87726c0798709bf56d9ed84af3"
publish = None

def need(ok, message):
    if not ok:
        raise ValueError("Worker AArch64 child qualification: " + message)

def state(info):
    return tuple(getattr(info, name) for name in ("st_dev", "st_ino", "st_mode",
                 "st_nlink", "st_uid", "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns"))

def committed_publisher(root, head, source_roots):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root
         and re.fullmatch(r"[0-9a-f]{40}", head) is not None
         and Path(__file__).resolve(strict=True) == root / PREFIX / "qualify.py",
         "qualifier must execute its real committed current path")
    path = root / PREFIX / "publish.py"
    need(path.resolve(strict=True) == path, "canonical current publisher required")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and stat.S_IMODE(before.st_mode) == 0o644 and before.st_size < 1 << 20,
         "single bounded current publisher required")
    raw = path.read_bytes()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    def observe(*args):
        p = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch",
                            "-C", str(root), *args], env=env,
                           capture_output=True, timeout=120)
        need(p.returncode == 0 and not p.stderr, "real publisher Git observation")
        return p.stdout
    need(observe("rev-parse", "--show-toplevel").decode().strip() == str(root)
         and observe("rev-parse", "HEAD^{commit}").decode().strip() == head
         and observe("status", "--porcelain=v1", "--untracked-files=all") == b"",
         "actual clean publisher checkout required")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    expected = ("100644 blob " + blob + "\t" + PREFIX + "publish.py").encode() + b"\0"
    need(observe("ls-tree", "-z", head, "--", PREFIX + "publish.py") == expected,
         "current publisher differs from real Git HEAD")
    module = types.ModuleType("_committed_arm_child_ordinary_publisher")
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    need(state(path.lstat()) == state(before) and path.read_bytes() == raw
         and observe("rev-parse", "HEAD^{commit}").decode().strip() == head,
         "publisher bootstrap source interval")
    module.snapshot(root, head, **source_roots)
    return module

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
         and "host: aarch64-unknown-linux-gnu\n" in rustc, "qualified Rust/Cargo 1.95.0 native AArch64 required")
    sysroot = Path(command("rust-sysroot", [tools["rustc"], "--print", "sysroot"], timeout=30).decode().strip())
    need(sysroot.resolve(strict=True) == sysroot and library == sysroot / "lib", "actual Rust sysroot differs")
    need({name: artifact_identity(path) for name, path in tools.items()} == pins,
         "actual compiler or driver changed during version checks")
    return tools, pins, {"cargo": cargo, "rustc": rustc}

def loader_controls(executable, output, command, sources, target):
    names = tuple(sources) + tuple(publish.OUTPUTS)
    original = {name: publish.read_file(ROOT / name) for name in names}
    manifest = publish.MANIFEST
    encoded = publish.HEX
    source_cases = {
        "source": publish.CALLER,
        "source-binding": "hia/platform/worker_proc_children_consumer_v1/binding.rs",
        "source-adapter": publish.CRATE + "src/command_runtime_proc_children_hia.rs",
        "source-tests": publish.CRATE + "src/command_runtime_proc_children_tests.rs",
        "source-coexist-producer": "hia/platform/worker_proc_children_consumer_v1/coexist.py",
        "source-coexist-tests": "hia/tests/test_worker_proc_children_coexist.py",
    }
    need(set(source_cases.values()) <= set(sources), "ordinary callable source closure incomplete")
    cases = ("accepted", *source_cases, "crlf", "uppercase-hex", "hex-whitespace", "archive-byte",
             "self-consistent-archive", "hardlink", "symlink", "missing-source", "missing-row",
             "trailing-row", "wrong-host", "wrong-target", "wrong-endian", "wrong-width",
             "co-mutated-caller", "source-epoch", "source-mode",
             "co-mutated-source-epoch", "co-mutated-source-epoch-size")
    executable_pin = cargo_identity(executable, target)
    result = {"executable": executable_pin, "cases": [],
              "origin": "actual selected Cargo compiler-artifact custom-build executable"}
    for name in cases:
        folder = output / name; fixture = folder / "source"; out = folder / "out"
        fixture.mkdir(parents=True); out.mkdir()
        files = dict(original); error = None
        extra = {"CARGO_MANIFEST_DIR": str(fixture / publish.CRATE), "OUT_DIR": str(out),
                 "HOST": "aarch64-unknown-linux-gnu", "TARGET": "aarch64-unknown-linux-gnu",
                 "CARGO_CFG_TARGET_ENDIAN": "little", "CARGO_CFG_TARGET_POINTER_WIDTH": "64"}
        if name in source_cases:
            changed_source = source_cases[name]
            files[changed_source] += b"\n"
            error = "Worker proc children source binding changed: " + changed_source
        elif name == "co-mutated-caller":
            path = publish.CALLER
            old_pin = publish.identity(files[path])
            old = f"source {old_pin['bytes']} {old_pin['sha256']} {publish.SOURCE_MODES[path]:04o} {path}\n".encode()
            files[path] += b"\n"
            new_pin = publish.identity(files[path])
            new = f"source {new_pin['bytes']} {new_pin['sha256']} {publish.SOURCE_MODES[path]:04o} {path}\n".encode()
            need(files[manifest].count(old) == 1, "one exact actual caller source row")
            files[manifest] = files[manifest].replace(old, new)
            error = "Worker proc children finite combined caller changed: " + path
        elif name in ("co-mutated-source-epoch", "co-mutated-source-epoch-size"):
            path = publish.SOURCE_EPOCH_PATH
            old_pin = publish.identity(files[path])
            need(old_pin == publish.SOURCE_EPOCH and files[path].endswith(b"\n"),
                 "actual whole frozen source transition required")
            old = f"source {old_pin['bytes']} {old_pin['sha256']} {publish.SOURCE_MODES[path]:04o} {path}\n".encode()
            files[path] = files[path][:-1] + b" " if name == "co-mutated-source-epoch" else files[path] + b"\n"
            new_pin = publish.identity(files[path])
            new = f"source {new_pin['bytes']} {new_pin['sha256']} {publish.SOURCE_MODES[path]:04o} {path}\n".encode()
            need(files[manifest].count(old) == 1 and new_pin != old_pin,
                 "one actual source transition row and genuine changed bytes")
            if name == "co-mutated-source-epoch":
                need(new_pin["bytes"] == old_pin["bytes"], "same-length real transition mutation")
            files[manifest] = files[manifest].replace(old, new, 1)
            frozen_header = f"source-epoch {publish.SOURCE_EPOCH['bytes']} {publish.SOURCE_EPOCH['sha256']}\n".encode()
            need(files[manifest].count(frozen_header) == 1, "reviewed fixed header remains unchanged")
            error = "Worker proc children fixed combined source epoch file changed"
        elif name == "source-epoch":
            old = f"source-epoch {publish.SOURCE_EPOCH['bytes']} {publish.SOURCE_EPOCH['sha256']}\n".encode()
            new = f"source-epoch {publish.SOURCE_EPOCH['bytes']} {'0' * 64}\n".encode()
            need(old != new and files[manifest].count(old) == 1, "one actual nonzero frozen source epoch")
            files[manifest] = files[manifest].replace(old, new)
            error = "Worker proc children reviewed combined source epoch changed"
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
            extra["HOST"] = "x86_64-unknown-linux-gnu"; error = "Worker proc children host"
        elif name == "wrong-target":
            extra["TARGET"] = "x86_64-unknown-linux-gnu"; error = "Worker proc children target"
        elif name == "wrong-endian":
            extra["CARGO_CFG_TARGET_ENDIAN"] = "big"; error = "Worker ARM children endian"
        elif name == "wrong-width":
            extra["CARGO_CFG_TARGET_POINTER_WIDTH"] = "32"; error = "Worker ARM children pointer width"
        for path, raw in files.items():
            destination = fixture / path; destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            destination.chmod(publish.SOURCE_MODES[path] if path in publish.SOURCE_MODES else 0o644)
        source = fixture / publish.CALLER
        if name == "source-mode":
            source.chmod(0o600 if publish.SOURCE_MODES[publish.CALLER] != 0o600 else 0o644)
            error = "Worker proc children exact source permission changed: " + publish.CALLER
        elif name == "hardlink":
            os.link(source, folder / "alias"); error = "Worker proc children source is nonregular, multiply linked or oversized"
        elif name == "symlink":
            moved = folder / "linked-input"; source.rename(moved); source.symlink_to(moved)
            error = "noncanonical Worker proc children source"
        elif name == "missing-source":
            source.unlink(); error = "noncanonical Worker proc children source"
        command("loader-" + name, [executable], selected="aarch64-direct", expected_error=error,
                cwd=fixture / publish.CRATE, extra=extra, timeout=60)
        generated = {path.name: publish.identity(publish.read_file(path)) for path in out.iterdir()}
        need(generated == ({"libtrnm_worker_proc_children_hia.a": publish.ARCHIVE} if error is None else {}),
             "actual loader output or refusal atomicity differs: " + name)
        result["cases"].append({"name": name, "expected_error": error, "outputs": generated,
                                "manifest": publish.identity(files[manifest]),
                                "changed_bytes": {path: publish.identity(raw) for path, raw in files.items()
                                                  if raw != original[path]}})
    need(cargo_identity(executable, target) == executable_pin, "actual Cargo loader changed during controls")
    return result | {"accepted": 1, "refused": len(cases) - 1, "every_refusal_output_empty": True}

def unittest_complete(output, label, count):
    raw = publish.read_file(output / (label + ".stderr.raw"))
    observed = re.findall(rb"(?m)^Ran (\d+) tests? in ", raw)
    need(observed == [str(count).encode()] and b"\nOK\n" in raw and b"skipped=" not in raw,
         "complete original Python suite required: " + label)

def materialized_source_state(root, head):
    """Bind every materialized tracked source; absent sparse entries stay absent."""
    view, entries = publish.source_view(root, head)
    rows, absent = {}, []
    for name, (mode, oid) in entries.items():
        path = Path(root) / name
        if not path.exists() and not path.is_symlink():
            absent.append(name)
            continue
        raw, row = publish.read(path, 512 << 20)
        need(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == oid
             and bool(row["mode"] & 0o111) == (mode == "100755"),
             "materialized source differs from real Git: " + name)
        rows[name] = row
    return {"view": view, "sources": rows, "absent": absent}

def retained_copy(path, target, destination):
    original = cargo_identity(path, target)
    before = state(Path(path).lstat())
    with Path(path).open("rb") as incoming, Path(destination).open("xb") as outgoing:
        while chunk := incoming.read(1 << 20):
            outgoing.write(chunk)
        outgoing.flush()
        os.fchmod(outgoing.fileno(), 0o755)
        os.fsync(outgoing.fileno())
    retained = artifact_identity(destination, limit=2 << 30)
    need({k: retained[k] for k in ("bytes", "sha256")} ==
         {k: original[k] for k in ("bytes", "sha256")}
         and state(Path(path).lstat()) == before
         and cargo_identity(path, target) == original,
         "entire actual Cargo ELF differs from its independent retained copy")
    return original, retained

def ordinary_binary(output, command, cargo, env, selected, anyhow, qualifier, producer, proof, native):
    label = "selected" if selected else "default"
    features = ["--features", FEATURE] if selected else []
    raw = command(label + "-binary",
                  [cargo, "build", "--locked", "--offline", "-p", "trnm-worker-agent",
                   "--bin", "trnm-worker-agent", *features, "--message-format=json"],
                  selected="aarch64-direct" if selected else None, cwd=ROOT / "trillionnium")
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
        need(message.get("features") == ([FEATURE] if selected else []),
             "ordinary Worker artifact feature roster differs")
        if target.get("kind") == ["custom-build"]:
            loaders.update(Path(name) for name in message["filenames"])
        if target.get("kind") == ["bin"] and target.get("name") == "trnm-worker-agent" and message.get("executable"):
            binaries.append(Path(message["executable"]))
    need(len(binaries) == len(loaders) == len(anyhow_artifacts) == 1,
         "one actual Worker CLI, loader and anyhow artifact required")
    target = Path(env["CARGO_TARGET_DIR"])
    retained = output / (label + "-worker.actual-elf")
    binary_pin, copy_pin = retained_copy(binaries[0], target, retained)
    raw = proof.regular(retained)
    image = proof.elf_parts(raw)
    public = [s for s in image["symbols"] if s["name"] == publish.PUBLIC and s["index"] > 0]
    borrowed = [s for s in image["symbols"] if s["name"] == publish.BORROWED and s["index"] > 0]
    need((len(public), len(borrowed)) == ((1, 1) if selected else (0, 0)),
         "actual ordinary Worker native symbol selection differs")
    linkage = {"elf_policy": proof.executable_policy(retained)}
    if selected:
        linkage["direct_hia"] = qualifier.bind_child_step(
            proof, publish.read_file(native / "child-arm.o"), retained, publish.BORROWED)
        linkage["adapter"] = qualifier.bind_adapter(
            producer, proof, publish.read_file(native / "child-abi.o"), retained)
        need(linkage["direct_hia"]["full_text_bytes"] == 61484
             and len(linkage["direct_hia"]["functions"]) == 16
             and len(linkage["direct_hia"]["relocations"]) == 47
             and linkage["adapter"]["full_text_bytes"] == 76,
             "complete actual qualified direct object and adapter required")
    need(cargo_identity(binaries[0], target) == binary_pin,
         "actual Cargo Worker changed during complete ELF binding")
    return {"binary": binary_pin, "independent_retained_copy": copy_pin,
            "public_symbol_present": bool(public), "borrowed_symbol_present": bool(borrowed),
            "actual_linkage": linkage, "anyhow_artifact": anyhow_artifacts[0]}, next(iter(loaders))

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
        ("arm-profile-without-feature", [], "aarch64-direct",
         "Worker ARM children requires worker-proc-children-candidate"),
        ("arm-profile-noncanonical", ["--features", FEATURE], "aarch64-direct ",
         "worker-proc-children-candidate requires TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost without fallback"),
        ("retained-selfhost-on-arm", ["--features", FEATURE], "selfhost",
         "Worker proc children host"),
    )
    for name, features, profile, diagnostic in cases:
        command(name, [cargo, "check", "--locked", "--offline", "-p", "trnm-worker-agent", *features],
                selected=profile, expected_error=diagnostic, cwd=ROOT / "trillionnium")
    return len(cases)

def run(root, head, compiler, output, *, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root, arm_child_root,
        subreaper_parent_root, node_parent_root, predecessor_root, target=None):
    global publish
    root, compiler, out = Path(root), Path(compiler), Path(output)
    need(root == ROOT and platform.system() == "Linux" and platform.machine() == "aarch64",
         "actual current native Linux AArch64 qualification required")
    source_roots = {
        "baseline_root": Path(baseline_root), "source_parent_root": Path(source_parent_root),
        "incoming_root": Path(incoming_root), "publication_parent_root": Path(publication_parent_root),
        "subreaper_root": Path(subreaper_root), "bounded_root": Path(bounded_root),
        "arm_child_root": Path(arm_child_root), "subreaper_parent_root": Path(subreaper_parent_root),
        "node_parent_root": Path(node_parent_root), "predecessor_root": Path(predecessor_root)}
    publish = committed_publisher(root, head, source_roots)
    need(out.is_absolute() and out.resolve(strict=False) == out and not out.exists()
         and not out.is_relative_to(root) and not out.is_relative_to(compiler),
         "fresh canonical external qualification output required")
    if target is not None:
        target = Path(target)
        need(target.is_absolute() and target.resolve(strict=False) == target
             and not target.is_relative_to(root) and not target.is_relative_to(compiler)
             and (not target.exists() or target.is_dir()), "canonical external Cargo target required")
    out.mkdir(parents=True)
    env = environment(out, target)
    started = time.monotonic()
    report = {"schema": "trnm.worker-child-aarch64-main.qualification.v1",
              "status": "FAIL", "head": head, "commands": [],
              "ordinary_worker_proc_children_aarch64_qualified": False,
              "retained_x64_44_reexecuted": False, "self_hosted_compiler": False,
              "other_native_profiles_qualified": False, "whole_chain_qualified": False,
              "production_activation": False, "cargo_target_directory": env["CARGO_TARGET_DIR"],
              "rust_test_threads": 1}
    command = command_runner(out, report, env)
    try:
        before = publish.verify_existing(root, head, **source_roots)
        full_before = materialized_source_state(root, head)
        (out / "materialized-source-before.json").write_bytes(publish.encoded(full_before))
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], timeout=120)
        tools, pins, versions = compiler_inputs(env, command)
        tool_states = {name: state(path.lstat()) for name, path in tools.items()}
        report.update(source_before=before, versions=versions, tools_before=pins,
                      compiler_library_path=env["LD_LIBRARY_PATH"])
        cargo_home = Path(env["CARGO_HOME"]).resolve(strict=True)
        anyhow = anyhow_inputs(cargo_home)
        report["anyhow_before"] = anyhow
        command("retained-S-publication-controls",
                [sys.executable, "-I", "-B", "-S",
                 Path(arm_child_root) / "hia/tests/test_worker_proc_children_aarch64_consumer.py"],
                cwd=Path(arm_child_root), timeout=120)
        unittest_complete(out, "retained-S-publication-controls", 25)
        source_environment = {"TRNM_HIA_MAIN_" + name.upper(): str(path)
                              for name, path in source_roots.items()}
        command("main-source-controls",
                [sys.executable, "-I", "-B", "-S",
                 root / "hia/tests/test_worker_proc_children_aarch64_main.py"],
                extra=source_environment, timeout=600)
        unittest_complete(out, "main-source-controls", 25)
        qualifier = publish.load_committed(root, head, publish.CALLABLE + "qualify.py",
                                          "_ordinary_retained_child_arm_qualifier")
        callable_result = qualifier.qualify(root, head, compiler, out / "callable")
        need(callable_result["candidate_source_committed"] is True
             and callable_result["status"] == "PASS_ACTUAL_AARCH64_CALLABLE"
             and callable_result["retained_six_methods"] ==
             {"tests": 6, "failures": 0, "errors": 0, "skipped": 0},
             "current committed original six callable methods required")
        producer, _ = qualifier.own_producer(root, head)
        proof = sys.modules["child_arm_retained_elf_proof"]
        native = out / "callable/native"
        need(publish.identity(publish.read_file(native / "libtrnm_worker_proc_children_hia.a")) ==
             publish.ARCHIVE, "current callable archive differs from committed ordinary publication")
        report["current_callable_qualification"] = callable_result
        report["ordinary_worker_linkage"] = {}
        report["ordinary_test_counts"] = {}
        for selected in (False, True):
            label = "selected" if selected else "default"
            features = ["--features", FEATURE] if selected else []
            profile = "aarch64-direct" if selected else None
            required = (*ADAPTER_TESTS, *CONVERSION_TESTS) if selected else ADAPTER_TESTS
            command(label + "-tests",
                    [tools["cargo"], "test", "--locked", "--offline", "-p", "trnm-worker-agent",
                     "--all-targets", *features], selected=profile, cwd=root / "trillionnium",
                    required_passed=required)
            execution = report["commands"][-1]["rust_execution"]
            report["ordinary_test_counts"][label] = dict(execution)
            need(all(execution[key] == 0 for key in ("ignored", "filtered", "measured")),
                 "complete all-targets tests may not ignore, filter, or measure methods")
            command(label + "-clippy",
                    [tools["cargo"], "clippy", "--locked", "--offline", "-p", "trnm-worker-agent",
                     "--all-targets", *features, "--", "-D", "warnings"],
                    selected=profile, cwd=root / "trillionnium")
            evidence, loader = ordinary_binary(out, command, tools["cargo"], env, selected,
                                                 anyhow, qualifier, producer, proof, native)
            report["ordinary_worker_linkage"][label] = evidence
            if selected:
                report["actual_loader_controls"] = loader_controls(
                    loader, out / "loader-fixtures", command, before["sources"],
                    Path(env["CARGO_TARGET_DIR"]))
        report["profile_refusals"] = profile_refusals(command, tools["cargo"])
        report["source_after"] = publish.verify_existing(root, head, **source_roots)
        full_after = materialized_source_state(root, head)
        (out / "materialized-source-after.json").write_bytes(publish.encoded(full_after))
        report["tools_after"] = {name: artifact_identity(path) for name, path in tools.items()}
        report["anyhow_after"] = anyhow_inputs(cargo_home)
        need(publish.same(report["source_after"], before) and publish.same(full_after, full_before),
             "complete publication/materialized source/Git interval changed")
        need(report["tools_after"] == pins and report["anyhow_after"] == anyhow
             and {name: state(path.lstat()) for name, path in tools.items()} == tool_states,
             "compiler/tool/locked-anyhow interval changed")
        for row in report["commands"]:
            for stream in ("stdout", "stderr"):
                record = row[stream]
                need(publish.identity(publish.read_file(out / record["path"], 128 << 20)) ==
                     {k: record[k] for k in ("bytes", "sha256")}, "raw command stream readback differs")
        report.update(status="PASS_ORDINARY_WORKER_MAIN_AARCH64_CHILD_NATIVE",
                      ordinary_worker_proc_children_aarch64_qualified=True,
                      complete_materialized_source_count=len(full_before["sources"]),
                      complete_absent_tracked_count=len(full_before["absent"]),
                      source_interval_unchanged=True,
                      original_six_callable_methods_reexecuted=True)
        return report
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        (out / "report.json").write_bytes(publish.encoded(report))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target", type=Path)
    for name in ("baseline-root", "source-parent-root", "incoming-root", "publication-parent-root",
                 "subreaper-root", "bounded-root", "arm-child-root", "subreaper-parent-root", "node-parent-root", "predecessor-root"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    roots = {name: getattr(args, name) for name in (
        "baseline_root", "source_parent_root", "incoming_root", "publication_parent_root", "subreaper_root",
        "bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root")}
    result = run(args.root, args.head, args.compiler, args.output, target=args.target, **roots)
    print(json.dumps({"status": result["status"], "report": str(args.output / "report.json")}))

if __name__ == "__main__":
    main()
