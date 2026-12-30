"""Retained serial ARM Cargo, compiler and complete-artifact utilities.

All copied utilities have the original AST. Only this new module's explicit
configure function supplies its own committed current publisher. No historical
module, ROOT, globals, or source guard is modified.
"""
from __future__ import annotations
import hashlib,io,json,os,re,shutil,stat,subprocess,tarfile,time,tomllib
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[3]
publish=None

def configure(module):
 global publish
 need(publish is None and module.ROOT==ROOT and Path(module.__file__).resolve(strict=True)==ROOT/"hia/platform/worker_task_directory_aarch64_consumer_v1/publish.py","new utility must use its own actual current publisher")
 publish=module
FEATURE = "worker-proc-children-candidate"

PROFILE = "TRNM_WORKER_PROC_CHILDREN_PROFILE"

RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"

ANYHOW_SHA = "2a4385e2e34eb35d6b3efe798b9eb88096925d87726c0798709bf56d9ed84af3"

def need(ok, message):
    if not ok:
        raise ValueError("Worker AArch64 child qualification: " + message)

def state(info):
    return tuple(getattr(info, name) for name in ("st_dev", "st_ino", "st_mode",
                 "st_nlink", "st_uid", "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns"))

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
