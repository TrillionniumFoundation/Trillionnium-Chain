"""Execute ordinary Node default/selected consumers and retain original command streams."""
from __future__ import annotations

import argparse
import hashlib
from contextlib import ExitStack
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
FEATURE = "trnm-pon-node/hia-mempool-durable-native"
PROFILE = "TRNM_MEMPOOL_DURABLE_PROFILE"
ADAPTER_TESTS = tuple("store::mempool::durable_decision_tests::" + name for name in (
    "selected_batch_adapter_stops_at_first_whole_group_overflow",
    "selected_binding_adapter_checks_every_identifier_and_raw_byte",
    "terminal_nonce_errors_are_delayed_through_original_short_circuits",
    "terminal_capacity_refusals_preserve_record_before_byte_order"))
LIFECYCLE_TEST = "cache_gc_supports_4500_actual_signed_raws_beyond_v1_lifetime_with_bounded_retained_pool"


def rust_observations(raw):
    rows = re.findall(rb"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", raw, re.M)
    totals = {name: sum(int(row[index]) for row in rows) for index, name in
              enumerate(("passed", "failed", "ignored", "measured", "filtered"))}
    names = [name.decode() for name in re.findall(rb"^test ([A-Za-z0-9_:]+) \.\.\.", raw, re.M)]
    passed = [name.decode() for name in re.findall(rb"^test ([A-Za-z0-9_:]+) \.\.\. ok\r?$", raw, re.M)]
    return {**totals, "summary_count": len(rows), "named_test_count": len(names)}, names, passed


def environment(output, target=None):
    env = {key: value for key, value in os.environ.items()
           if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))
           and key not in {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                           "RUSTC_WORKSPACE_WRAPPER", "RUSTC_BOOTSTRAP", "LD_LIBRARY_PATH",
                           "LD_PRELOAD", "LD_AUDIT"}}
    env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",
               CARGO_TARGET_DIR=str(target or output / "cargo-target"), CARGO_BUILD_JOBS="2")
    return env


def loader_identity(path):
    publish.require(path.is_absolute() and path.resolve(strict=True) == path and not path.is_symlink(),
                    "normal compiler loader directory must be canonical")
    value = path.lstat()
    publish.require(stat.S_ISDIR(value.st_mode), "normal compiler loader path must be a directory")
    return {"path": str(path), "device": value.st_dev, "inode": value.st_ino,
            "mode": value.st_mode, "uid": value.st_uid, "gid": value.st_gid}


def executable_text(raw):
    publish.require(len(raw) >= 64, "short ordinary Node ELF")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    publish.require(head[0][:7] == b"\x7fELF\x02\x01\x01" and head[1] in (2, 3)
                    and head[2] == 62 and head[11] == 64, "ordinary Node ELF target differs")
    offset, count, names = head[6], head[12], head[13]
    publish.require(0 < count <= 4096 and names < count and offset + count * 64 <= len(raw),
                    "ordinary Node section geometry differs")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * 64) for i in range(count)]
    def payload(row):
        publish.require(row[4] + row[5] <= len(raw), "ordinary Node section outside ELF")
        return raw[row[4]:row[4] + row[5]]
    strings = payload(sections[names]); matches = []
    for row in sections:
        publish.require(row[0] < len(strings) and b"\0" in strings[row[0]:], "ordinary Node section name differs")
        if strings[row[0]:strings.index(0, row[0])] == b".text":
            publish.require(row[1:3] == (1, 6), "ordinary Node text flags differ")
            matches.append(payload(row))
    publish.require(len(matches) == 1, "one ordinary Node text section required")
    return matches[0]


def cargo_text(path, target):
    from . import test_runner
    path = Path(path)
    pin = test_runner.cargo_identity(path, target)
    before = path.lstat()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        publish.require(publish.file_state(os.fstat(stream.fileno())) == publish.file_state(before),
                        "Cargo artifact changed before reading")
        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
            text = executable_text(mapped)
        publish.require(publish.file_state(os.fstat(stream.fileno())) == publish.file_state(before),
                        "Cargo artifact changed during reading")
    publish.require(publish.file_state(path.lstat()) == publish.file_state(before)
                    and test_runner.cargo_identity(path, target) == pin,
                    "Cargo artifact identity or allowed alias changed")
    return text, pin


def verify_retained_cli(retained):
    from . import test_runner
    publish.require(test_runner.identity(Path(retained["path"]), limit=2 << 30) == retained,
                    "retained ordinary Node CLI identity changed")


def retain_cli(path, target, destination, expected):
    """Keep this complete observed CLI before another Cargo build can replace it."""
    from . import test_runner
    path, target, destination = Path(path), Path(target), Path(destination)
    publish.require(test_runner.cargo_identity(path, target) == expected,
                    "observed ordinary Node CLI changed before retention")
    publish.require(destination.is_absolute()
                    and destination.parent.resolve(strict=True) == destination.parent
                    and not destination.is_symlink() and not destination.is_relative_to(target),
                    "independent canonical retained CLI destination required")
    before = path.lstat(); digest = hashlib.sha256(); count = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as source:
        publish.require(publish.file_state(os.fstat(source.fileno())) == publish.file_state(before),
                        "ordinary Node CLI changed before copy")
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                             | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        with os.fdopen(descriptor, "wb") as saved:
            while chunk := source.read(1 << 20):
                count += len(chunk)
                publish.require(count <= 2 << 30, "ordinary Node CLI grew beyond its copy bound")
                digest.update(chunk)
                publish.require(saved.write(chunk) == len(chunk), "short retained ordinary Node CLI write")
            publish.require(count == before.st_size == expected["bytes"]
                            and digest.hexdigest() == expected["sha256"],
                            "complete ordinary Node CLI copy differs")
            publish.require(publish.file_state(os.fstat(source.fileno())) == publish.file_state(before),
                            "ordinary Node CLI changed during copy")
            saved.flush(); os.fchmod(saved.fileno(), expected["mode"]); os.fsync(saved.fileno())
            retained_state = publish.file_state(os.fstat(saved.fileno()))
        publish.require(publish.file_state(os.fstat(source.fileno())) == publish.file_state(before),
                        "ordinary Node CLI changed after copy")
    publish.require(publish.file_state(path.lstat()) == publish.file_state(before)
                    and test_runner.cargo_identity(path, target) == expected,
                    "ordinary Node CLI or allowed alias changed during retention")
    publish.require(publish.file_state(destination.lstat()) == retained_state,
                    "retained ordinary Node CLI path changed")
    retained = test_runner.identity(destination, limit=2 << 30)
    publish.require(publish.file_state(destination.lstat()) == retained_state
                    and all(retained[key] == expected[key] for key in ("bytes", "sha256", "mode"))
                    and (retained["device"], retained["inode"]) != (expected["device"], expected["inode"]),
                    "independent retained ordinary Node CLI differs")
    verify_retained_cli(retained)
    return retained


def loader_controls(executable, output, command, sources, target):
    """Execute the selected Cargo-produced build script against isolated exact inputs."""
    names = tuple(sources) + tuple(publish.NATIVE + name for name in publish.OUTPUTS)
    original = {name: publish.read_file(ROOT / name) for name in names}
    manifest_name = publish.NATIVE + publish.MANIFEST
    batch_name = publish.NATIVE + publish.PRODUCTS["batch"]["hex"]
    cases = ["accepted", "source", "crlf", "uppercase-hex", "hex-whitespace",
             "batch-self-consistent", "gc-self-consistent", "hardlink", "symlink", "trailing-row"]
    from . import test_runner
    code, executable_pin = cargo_text(executable, target)
    evidence = {"executable": {"path": str(executable), **executable_pin},
                "text": publish.identity(code),
                "origin": "actual selected Cargo compiler-artifact custom-build executable", "cases": []}
    for name in cases:
        folder = output / name; fixture = folder / "source"; out = folder / "out"
        fixture.mkdir(parents=True); out.mkdir()
        files = dict(original); expected = None
        if name == "source":
            files[publish.ORIGINAL_OWNER] += b"\n"
            expected = "durable source binding changed: " + publish.ORIGINAL_OWNER
        elif name == "crlf":
            files[manifest_name] = files[manifest_name].replace(b"\n", b"\r\n")
            expected = "noncanonical durable manifest line ending"
        elif name == "uppercase-hex":
            files[batch_name] = files[batch_name].upper()
            expected = "noncanonical durable archive hex"
        elif name == "hex-whitespace":
            files[batch_name] += b"\n"
            expected = "durable archive hex geometry"
        elif name.endswith("-self-consistent"):
            label = name.split("-", 1)[0]; row = publish.PRODUCTS[label]
            path = publish.NATIVE + row["hex"]
            raw = bytearray.fromhex(files[path].decode()); raw[-1] ^= 1
            changed = publish.identity(raw)
            files[path] = raw.hex().encode()
            old = f"archive {label} {row['bytes']} {row['sha256']}\n".encode()
            new = f"archive {label} {changed['bytes']} {changed['sha256']}\n".encode()
            publish.require(files[manifest_name].count(old) == 1, "one original archive manifest row required")
            files[manifest_name] = files[manifest_name].replace(old, new)
            expected = "durable qualified archive identity changed: " + label
        elif name == "trailing-row":
            files[manifest_name] += b"unexpected\n"
            expected = "durable manifest roster differs"
        for path, raw in files.items():
            destination = fixture / path; destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw); destination.chmod(0o644)
        source = fixture / publish.ORIGINAL_OWNER
        if name == "hardlink":
            os.link(source, folder / "second-link")
            expected = "nonregular, multiply linked or oversized durable source"
        elif name == "symlink":
            original_path = folder / "linked-input"; source.rename(original_path); source.symlink_to(original_path)
            expected = "noncanonical durable source"
        command("loader-" + name, [executable], selected="selfhost", expected_error=expected,
                cwd=fixture / publish.CRATE,
                extra={"CARGO_MANIFEST_DIR": str(fixture / publish.CRATE), "OUT_DIR": str(out),
                       "HOST": "x86_64-unknown-linux-gnu", "TARGET": "x86_64-unknown-linux-gnu"}, timeout=60)
        generated = {path.name: publish.identity(publish.read_file(path)) for path in out.iterdir()}
        if expected is None:
            wanted = {"libtrnm_mempool_durable_batch_v1.a": {key: publish.PRODUCTS["batch"][key] for key in ("bytes", "sha256")},
                      "libtrnm_mempool_terminal_gc_selfhost.a": {key: publish.PRODUCTS["gc"][key] for key in ("bytes", "sha256")}}
            publish.require(generated == wanted, "actual selected Cargo loader emitted different archives")
        else:
            publish.require(not generated, "actual loader refusal wrote a partial output archive")
        evidence["cases"].append({"name": name, "expected_error": expected, "outputs": generated,
                                  "manifest": publish.identity(files[manifest_name]),
                                  "changed_bytes": {path: publish.identity(raw) for path, raw in files.items()
                                                    if raw != original[path]}})
    evidence.update(accepted=1, refused=len(cases) - 1, every_refusal_output_empty=True)
    publish.require(test_runner.cargo_identity(executable, target) == executable_pin,
                    "actual selected Cargo loader artifact changed during controls")
    return evidence


def run(output, *, standalone=True, target=None, extended=False, full_suite_timeout=7200):
    publish.require(type(full_suite_timeout) is int and 2400 <= full_suite_timeout <= 14400,
                    "full Cargo suite timeout must be between 2400 and 14400 seconds")
    out = Path(output).absolute()
    publish.require(out.resolve() == out and not out.exists() and not out.is_symlink()
                    and not out.is_relative_to(ROOT), "fresh canonical external qualification output required")
    if target is not None:
        target = Path(target).absolute()
        publish.require(target.resolve() == target and not target.is_symlink() and not target.is_relative_to(ROOT)
                        and (not target.exists() or target.is_dir()), "canonical external Cargo target directory required")
    before = publish.verify_existing()
    from hia.platform.node_integrated_source_v2 import publish as integrated
    integrated_names = integrated.source_names()
    integrated_sources = publish.capture(ROOT, integrated_names)
    out.mkdir(parents=True)
    env = environment(out, target)
    raw_sources = publish.encoded(integrated_sources)
    (out / "integrated-source-map.json").write_bytes(raw_sources)
    result = {"schema": "trnm.mempool-durable-node.qualification.v1", "status": "FAIL",
              "source_before": before, "commands": [], "ordinary_node_execution_qualified": False,
              "production_activation": False, "whole_chain_native": False,
              "sqlite_owner": "retained ordinary Rust transaction", "started_monotonic": time.monotonic()}
    result["integrated_source_map"] = {"path": "integrated-source-map.json", "count": len(integrated_sources),
                                       **publish.identity(raw_sources)}
    result["cargo_target_directory"] = env["CARGO_TARGET_DIR"]
    result["full_cargo_suite_timeout_seconds"] = full_suite_timeout
    result["individual_test_elf_timeout_seconds"] = 2400
    contexts = ExitStack()
    cargo_loader = None
    cargo_loader_pin = None

    def command(name, argv, *, selected=None, expected_error=None, cwd=ROOT, extra=None, timeout=2400,
                required_passed=(), expected_names=None, expected_passed=None):
        current = dict(env)
        if selected is not None:
            current[PROFILE] = selected
        if extra:
            current.update(extra)
        argv = list(map(str, argv))
        # A Cargo all-targets command runs many independent test executables.
        # Its total interval is distinct from each unchanged test ELF budget.
        runner_timeout = min(timeout, 2400)
        if argv[:2] == ["cargo", "test"] and "--all-targets" in argv and expected_error is None:
            timeout = full_suite_timeout
        current["TRNM_DURABLE_TEST_TIMEOUT_SECONDS"] = str(runner_timeout)
        if argv[0] == "cargo":
            publish.require(cargo_loader is not None and loader_identity(cargo_loader) == cargo_loader_pin,
                            "normal compiler loader directory changed")
            current["LD_LIBRARY_PATH"] = str(cargo_loader)
        start = time.monotonic()
        timed_out = False
        try:
            proc = subprocess.run(argv, cwd=cwd, env=current, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            timed_out = True
            proc = SimpleNamespace(returncode=None, stdout=error.stdout or b"", stderr=error.stderr or b"")
        row = {"name": name, "argv": argv, "cwd": str(cwd), "returncode": proc.returncode,
               "elapsed_seconds": time.monotonic() - start, "profile": selected,
               "expected_error": expected_error, "extra_environment": extra or {}, "timed_out": timed_out,
               "command_timeout_seconds": timeout, "individual_test_elf_timeout_seconds": runner_timeout}
        if argv[0] == "cargo":
            row["normal_cargo_loader_directory"] = str(cargo_loader)
        for stream in ("stdout", "stderr"):
            raw = getattr(proc, stream); path = name + "." + stream + ".raw"
            (out / path).write_bytes(raw)
            row[stream] = {"path": path, **publish.identity(raw)}
        row["passed"] = not timed_out and (proc.returncode == 0 if expected_error is None else
                         proc.returncode != 0 and expected_error.encode() in proc.stdout + proc.stderr)
        if argv[0] == "cargo" and expected_error is None:
            row["sqlite_boundary_unqualified"] = b"trnm SQLite I/O boundary UNQUALIFIED:" in proc.stdout + proc.stderr
            row["passed"] = row["passed"] and not row["sqlite_boundary_unqualified"]
        if argv[:2] == ["cargo", "test"] and expected_error is None:
            observed, names, passed = rust_observations(proc.stdout)
            row["rust_execution"] = observed
            row["required_passed_tests"] = list(required_passed)
            row["expected_test_names"] = list(expected_names) if expected_names is not None else None
            row["expected_passed"] = expected_passed
            row["passed"] = row["passed"] and observed["passed"] > 0 and observed["failed"] == 0
            row["passed"] = row["passed"] and set(required_passed) <= set(passed)
            if expected_names is not None:
                row["passed"] = row["passed"] and sorted(names) == sorted(expected_names)
            if expected_passed is not None:
                row["passed"] = row["passed"] and observed["passed"] == expected_passed and observed["ignored"] == 0
        result["commands"].append(row)
        (out / "report.json").write_bytes(publish.encoded(result))
        publish.require(row["passed"], "command failed its precise expectation; retained streams: " + name)
        return proc.stdout

    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], timeout=120)
        rustc = Path(shutil.which(env.get("RUSTC", "rustc"), path=env["PATH"]) or "").resolve(strict=True)
        env["RUSTC"] = str(rustc)
        version = command("rust-version", [rustc, "--version", "--verbose"], timeout=30).decode()
        publish.require("release: 1.95.0\n" in version and "host: x86_64-unknown-linux-gnu\n" in version,
                        "qualified Rust 1.95.0 x86_64 compiler required")
        result["rust_compiler"] = {"version": version, "path": str(rustc), **publish.identity(publish.read_file(rustc))}
        raw_sysroot = command("rust-sysroot", [rustc, "--print", "sysroot"], timeout=30).decode()
        publish.require(raw_sysroot.endswith("\n") and raw_sysroot.count("\n") == 1,
                        "one actual compiler sysroot required")
        sysroot = Path(raw_sysroot[:-1])
        publish.require(sysroot.is_absolute() and sysroot.resolve(strict=True) == sysroot
                        and sysroot == rustc.parent.parent, "actual compiler sysroot differs from its layout")
        cargo_loader = sysroot / "lib"
        cargo_loader_pin = loader_identity(cargo_loader)
        result["normal_cargo_loader_directory"] = cargo_loader_pin
        command("publication-controls", [sys.executable, "-B", "-m", "unittest", "-v",
                                        "hia.tests.test_mempool_durable_node_publication"], timeout=120)
        if standalone:
            command("batch-original-native", [sys.executable, "-B", "-m",
                    "hia.platform.mempool_durable_batch_v1.qualify", "--out", out / "standalone-batch"])
            command("gc-original-native", [sys.executable, "-B", "-m", "unittest", "-v",
                    "hia.tests.test_mempool_terminal_gc"],
                    extra={"TRNM_TGC_QUALIFICATION_DIR": str(out / "standalone-gc")})
        from . import test_runner
        host_directory = out / "host"
        host_env = contexts.enter_context(test_runner.host(ROOT, host_directory, Path(env["CARGO_TARGET_DIR"])))
        env.update(host_env)
        workspace = ROOT / "trillionnium"
        if extended:
            lifecycle = out / "selected-4500-lifecycle"
            command("selected-4500-lifecycle", ["cargo", "test", "--locked", "--offline", "-p", "trnm-pon-node",
                    "--features", FEATURE, "--test", "local_mempool",
                    LIFECYCLE_TEST,
                    "--", "--ignored", "--exact", "--nocapture"], selected="selfhost", cwd=workspace,
                    extra={"LOCAL_POOL_V2_EVIDENCE_DIR": str(lifecycle)},
                    expected_names=(LIFECYCLE_TEST,), expected_passed=1)
            lifecycle_raw = publish.read_file(lifecycle / "summary.json")
            observed = json.loads(lifecycle_raw)
            publish.require(observed["valid_raw_admissions"] == 4500 and observed["actual_activated_blocks"] == 563,
                            "explicit selected lifecycle observation count differs")
            result["selected_4500_lifecycle"] = {"path": "selected-4500-lifecycle/summary.json",
                                                 **publish.identity(lifecycle_raw), "observed": observed}
        packages = ["-p", "trnm-mempool", "-p", "trnm-pon-node"]
        result["ordinary_node_linkage"] = {}
        retained_directory = out / "retained-ordinary-cli"
        retained_directory.mkdir()
        native = {}
        for label, row in publish.PRODUCTS.items():
            archive = bytes.fromhex(publish.read_file(ROOT / publish.NATIVE / row["hex"]).decode())
            native[label] = publish.native_text(publish.archive_member(archive, row["member"]), row["symbol"])
        for selected in (False, True):
            label = "selected" if selected else "default"
            features = ["--features", FEATURE] if selected else []
            profile = "selfhost" if selected else None
            command(label + "-tests", ["cargo", "test", "--locked", "--offline", *packages,
                    "--all-targets", *features], cwd=workspace, selected=profile, required_passed=ADAPTER_TESTS)
            command(label + "-clippy", ["cargo", "clippy", "--locked", "--offline", *packages,
                    "--all-targets", *features, "--", "-D", "warnings"], cwd=workspace, selected=profile)
            raw = command(label + "-binary", ["cargo", "build", "--locked", "--offline", "-p", "trnm-pon-node",
                    "--bin", "trnm-pon-node", *features, "--message-format=json"], cwd=workspace, selected=profile)
            binaries = []; loader_binaries = set()
            for line in raw.splitlines():
                message = json.loads(line)
                if (message.get("reason") == "compiler-artifact"
                        and message.get("target", {}).get("kind") == ["custom-build"]
                        and message.get("manifest_path") == str(workspace / "crates/trnm-mempool/Cargo.toml")):
                    if selected:
                        publish.require("hia-mempool-durable-native" in message.get("features", [])
                                        and "hia-mempool-qos-native" not in message["features"],
                                        "actual selected M05 custom-build features differ")
                    loader_binaries.update(Path(name) for name in message["filenames"])
                if message.get("reason") == "compiler-artifact" and message.get("executable"):
                    if message["target"]["name"] == "trnm-pon-node" and message["target"]["kind"] == ["bin"]:
                        binaries.append(Path(message["executable"]))
            publish.require(len(binaries) == 1, "one actual ordinary Node executable required")
            text, binary_pin = cargo_text(binaries[0], Path(env["CARGO_TARGET_DIR"]))
            symbols = command(label + "-symbols", ["nm", "--defined-only", binaries[0]], timeout=60)
            inventory = {line.split()[-1].decode() for line in symbols.splitlines() if line.split()}
            publish.require(test_runner.cargo_identity(binaries[0], Path(env["CARGO_TARGET_DIR"])) == binary_pin,
                            "ordinary Node ELF changed during symbol/text inspection")
            evidence = {"binary": binary_pin, "text": publish.identity(text), "native": {}}
            for logical, code in native.items():
                symbol = publish.PRODUCTS[logical]["symbol"]
                present = symbol in inventory; full_code = code in text
                publish.require(present == selected and full_code == selected,
                                "actual ordinary Node profile symbol/machine-text selection differs: " + logical)
                evidence["native"][logical] = {"public_symbol_present": present, "complete_text_present": full_code,
                                                 "native_text": publish.identity(code)}
            evidence["retained_binary"] = {
                "origin": "actual Cargo compiler-artifact CLI observed by this qualifier",
                "cargo_command": label + "-binary", "inspection_command": label + "-symbols",
                "cwd": str(workspace), "profile": profile, "observed": binary_pin,
                "source_snapshot": {"publication": publish.identity(publish.encoded(before)),
                                    "integrated_source_map": result["integrated_source_map"]},
                "retained": retain_cli(binaries[0], Path(env["CARGO_TARGET_DIR"]),
                                       retained_directory / (label + "-trnm-pon-node"), binary_pin)}
            result["ordinary_node_linkage"][label] = evidence
            if selected:
                publish.require(len(loader_binaries) == 1, "one actual selected M05 Cargo build-script artifact required")
                result["actual_loader_controls"] = loader_controls(
                    next(iter(loader_binaries)), out / "loader-fixtures", command, before["sources"],
                    Path(env["CARGO_TARGET_DIR"]))
        cases = (
            ("feature-without-profile", ["--features", "hia-mempool-durable-native"], None,
             "requires TRNM_MEMPOOL_DURABLE_PROFILE=selfhost without fallback", {}),
            ("profile-without-feature", [], "selfhost", "requires hia-mempool-durable-native", {}),
            ("unsupported-profile", ["--features", "hia-mempool-durable-native"], "direct",
             "requires TRNM_MEMPOOL_DURABLE_PROFILE=selfhost without fallback", {}),
            ("noncanonical-profile", ["--features", "hia-mempool-durable-native"], "selfhost ",
             "requires TRNM_MEMPOOL_DURABLE_PROFILE=selfhost without fallback", {}),
            ("direct-test-abi", ["--features", "hia-mempool-durable-native"], "selfhost",
             "Direct packed GC test ABI cannot select the ordinary Selfhost archive",
             {"RUSTFLAGS": "--cfg trnm_tgc_direct_test_abi"}),
        )
        for name, features, profile, message, extra in cases:
            command(name, ["cargo", "check", "--locked", "--offline", "-p", "trnm-mempool", *features],
                    selected=profile, cwd=workspace, expected_error=message, extra=extra)
        if extended:
            coexist = FEATURE + ",trnm-pon-node/hia-mempool-qos-native"
            qos = {"TRNM_MEMPOOL_QOS_PROFILE": "selfhost"}
            command("coexist-m05-tests", ["cargo", "test", "--locked", "--offline", "-p", "trnm-mempool",
                    "--lib", "--features", "hia-mempool-durable-native,hia-mempool-qos-native"],
                    selected="selfhost", cwd=workspace, extra=qos)
            command("coexist-node-adapters", ["cargo", "test", "--locked", "--offline", "-p", "trnm-pon-node",
                    "--features", coexist, "--lib", "durable_decision_tests"],
                    selected="selfhost", cwd=workspace, extra=qos, required_passed=ADAPTER_TESTS,
                    expected_names=ADAPTER_TESTS, expected_passed=4)
            command("coexist-node-pool", ["cargo", "test", "--locked", "--offline", "-p", "trnm-pon-node",
                    "--features", coexist, "--test", "local_mempool", "--test", "pool_mining"],
                    selected="selfhost", cwd=workspace, extra=qos)
            command("coexist-clippy", ["cargo", "clippy", "--locked", "--offline", *packages,
                    "--all-targets", "--features", coexist, "--", "-D", "warnings"],
                    selected="selfhost", cwd=workspace, extra=qos)
            native = {"TRNM_NODE_INIT_IO_PROFILE": "selfhost"}
            boundary_features = FEATURE + ",trnm-pon-node/hia-node-init-io-native"
            command("node-boundary-native-tests", ["cargo", "test", "--locked", "--offline",
                    "-p", "trnm-sqlite-io-boundary", "--lib", "--features", "hia-node-init-io-native"],
                    cwd=workspace, extra=native)
            command("durable-node-boundary-integration", ["cargo", "test", "--locked", "--offline",
                    "-p", "trnm-pon-node", "--features", boundary_features,
                    "--test", "local_mempool", "--test", "native_node"],
                    selected="selfhost", cwd=workspace, extra=native)
            command("durable-node-boundary-clippy", ["cargo", "clippy", "--locked", "--offline",
                    "-p", "trnm-sqlite-io-boundary", "-p", "trnm-pon-node", "--all-targets",
                    "--features", boundary_features, "--", "-D", "warnings"],
                    selected="selfhost", cwd=workspace, extra=native)
        contexts.close()
        host_report = publish.read_file(host_directory / "report.json")
        result["host_runner"] = {"report": "host/report.json", **publish.identity(host_report),
                                  "context_exited_successfully": True}
        after = publish.verify_existing(); result["source_after"] = after
        publish.require(after == before, "source/archive changed during ordinary Node qualification")
        publish.require(integrated.source_names() == integrated_names
                        and publish.capture(ROOT, integrated_names) == integrated_sources,
                        "integrated source closure changed during ordinary Node qualification")
        publish.require(set(result["ordinary_node_linkage"]) == {"default", "selected"},
                        "both ordinary Node CLI observations required")
        for label, evidence in result["ordinary_node_linkage"].items():
            saved = evidence["retained_binary"]
            publish.require(saved["observed"] == evidence["binary"]
                            and saved["cargo_command"] == label + "-binary"
                            and saved["source_snapshot"] == {
                                "publication": publish.identity(publish.encoded(before)),
                                "integrated_source_map": result["integrated_source_map"]},
                            "retained ordinary Node CLI snapshot binding changed")
            verify_retained_cli(saved["retained"])
        result["retained_ordinary_cli_verified"] = 2
        result.update(status="PASS_ORDINARY_NODE_DURABLE_NATIVE", source_unchanged=True,
                      ordinary_node_execution_qualified=True,
                      standalone_original_native_requalified=standalone,
                      profile_refusals=len(cases), extended_composition_qualified=extended)
        return result
    finally:
        try:
            contexts.close()
        except BaseException as error:
            result["status"] = "FAIL_HOST_RUNNER_CLEANUP"
            result["host_cleanup_error"] = {"type": type(error).__name__, "message": str(error)}
            raise
        finally:
            result["elapsed_seconds"] = time.monotonic() - result.pop("started_monotonic")
            (out / "report.json").write_bytes(publish.encoded(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--skip-standalone", action="store_true")
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--extended", action="store_true")
    parser.add_argument("--full-suite-timeout-seconds", type=int, default=7200,
                        help="total all-targets Cargo test interval; each test ELF remains limited to 2400 seconds")
    args = parser.parse_args()
    report = run(args.output, standalone=not args.skip_standalone, target=args.target_dir,
                 extended=args.extended, full_suite_timeout=args.full_suite_timeout_seconds)
    print(json.dumps({"status": report["status"], "commands": len(report["commands"]),
                      "elapsed_seconds": report["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
