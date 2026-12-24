"""Qualify the genuine automatic continuation and live error-construction boundary."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import stat
import subprocess
import time
import traceback

from hia.platform.worker_private_manual_submission import original
from . import build, compose
from hia.platform.worker_private_manual_continuation_v4 import qualify as manual_qualification

HERE, ROOT = build.HERE, build.ROOT
PREFIX = b"TRNM_AUTOMATIC_V5_OBSERVATION "
STEPS = ("initial", "raw-followup", "typed-followup", "automatic-followup")
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def sources():
    names = set(build.sources()) | set(original.PINS) | {"hia/platform/worker_private_manual_pending_error_bridge/adapter.rs", "hia/platform/worker_private_automatic_poison_error_bridge/adapter.rs", "hia/platform/worker_private_pending_error_bridge/adapter.rs", "hia/platform/worker_private_automatic_submission_v2/serde_error.rs"}
    return {name: identity(ROOT / name) for name in sorted(names)}


def command(root, name, argv, *, cwd=ROOT, env=None, timeout=30, failed=False):
    out = root / name
    out.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(out / "source-before.json", before)
    started = time.monotonic()
    code, expired = None, False
    try:
        with (out / "stdout.raw").open("wb") as stdout, (out / "stderr.raw").open("wb") as stderr:
            code = subprocess.run(list(map(str, argv)), cwd=cwd, env=env, stdout=stdout,
                                  stderr=stderr, timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        expired = True
    finally:
        after = sources()
        save(out / "source-after.json", after)
        save(out / "command.json", {"argv": list(map(str, argv)), "cwd": str(cwd),
            "exit_code": code, "timed_out": expired, "timeout_seconds": timeout,
            "seconds": time.monotonic() - started, "source_unchanged": before == after,
            "stdout": identity(out / "stdout.raw"), "stderr": identity(out / "stderr.raw")})
    require(before == after and not expired, "Command source changed or timed out: " + name)
    require(code == (1 if failed else 0), "Retained command failed: " + name)
    return (out / "stdout.raw").read_bytes(), (out / "stderr.raw").read_bytes()


def snapshot(root, output):
    output.mkdir()
    rows = {}
    for path in sorted(root.rglob("*")):
        info, name = path.lstat(), path.relative_to(root).as_posix()
        row = {"mode": stat.S_IMODE(info.st_mode), "uid": info.st_uid, "gid": info.st_gid,
               "device": info.st_dev, "inode": info.st_ino, "links": info.st_nlink}
        if stat.S_ISDIR(info.st_mode):
            row["kind"] = "directory"
        elif stat.S_ISREG(info.st_mode):
            raw = path.read_bytes()
            target = output / "bytes" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            row.update({"kind": "file", "bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                        "retained_bytes": target.relative_to(output).as_posix()})
        elif stat.S_ISLNK(info.st_mode):
            row.update({"kind": "symlink", "target": os.readlink(path)})
        else:
            raise ValueError("Unexpected observation file: " + str(path))
        rows[name] = row
    save(output / "filesystem.json", rows)
    return rows


def projection(rows):
    keys = {"kind", "mode", "uid", "gid", "links", "bytes", "sha256", "target"}
    return {name: {key: value for key, value in row.items() if key in keys} for name, row in rows.items()}


def history(output, role, case, executable, fixture, config, seed=None, second=None):
    output.mkdir(parents=True, exist_ok=False)
    filesystem = output / "filesystem"
    filesystem.mkdir()
    journal = filesystem / "initial.log"
    if case in ("retained", "conflicting-identity", "tampered", "duplicate-conflict"):
        require(seed is not None, "Missing genuine original prior record")
        raw = seed
        if case == "tampered":
            row = json.loads(seed)
            row["salt_hex"] = "44" * 32
            raw = json.dumps(row, separators=(",", ":")).encode() + b"\n"
        elif case == "duplicate-conflict":
            require(second is not None, "Missing genuine original second record")
            raw += second
        journal.write_bytes(raw)
    literals = {"incomplete": b"{}", "empty-row": b"\n", "utf8-1": b"\xff\n",
                "utf8-2": b"\xe1\x80\n", "utf8-3": b"\xf1\x80\x80\n",
                "json-eof": b"{\n", "json-missing-field": b"{}\n",
                "json-string": b'{"ts_unix_ms":"actual borrowed string"}\n'}
    if case in literals:
        journal.write_bytes(literals[case])
    if case == "private-permissions":
        journal.touch()
    if case == "parent-file":
        (filesystem / "bad").write_bytes(b"parent is a regular file")
        (filesystem / "bad").chmod(0o600)
    if case == "symlink":
        (filesystem / "target").write_bytes(b"owned target remains unchanged")
        (filesystem / "target").chmod(0o600)
        journal.symlink_to("target")
    if case == "initial-capacity":
        with journal.open("wb") as stream:
            stream.truncate(64 * 1024 * 1024 + 1)
    if journal.exists() and not journal.is_symlink():
        journal.chmod(0o644 if case == "private-permissions" else 0o600)
    inputs = output / "input.json"
    save(inputs, config)
    argv = [str(executable), role, case, str(filesystem), str(inputs)]
    environment = {key: value for key, value in os.environ.items()
                   if key not in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")}
    environment.update(LD_PRELOAD=str(fixture), LC_ALL="C", RUST_BACKTRACE="0")
    save(output / "launch.json", {"argv": argv, "fresh_process": True, "timeout_seconds": 30,
         "fixture": identity(fixture), "LD_PRELOAD": str(fixture), "role": role, "case": case,
         "own_process_errno_control": config["errno_fault"], "ptrace": False})
    before = sources()
    save(output / "source-before.json", before)
    snapshot(filesystem, output / "before")
    start = time.monotonic()
    deadline = start + 30
    rows, process, code, expired = [], None, None, False
    steps = STEPS if config["followups"] else ("initial",)
    with (output / "stdout.raw").open("wb") as stdout, (output / "stderr.raw").open("wb") as stderr:
        try:
            process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=stderr, env=environment, start_new_session=True)
            with selectors.DefaultSelector() as ready:
                ready.register(process.stdout, selectors.EVENT_READ)
                for index, step in enumerate(steps):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not ready.select(remaining):
                        expired = True
                        raise TimeoutError("Automatic continuation observation timed out")
                    line = process.stdout.readline()
                    stdout.write(line); stdout.flush()
                    require(line.startswith(PREFIX) and line.endswith(b"\n"), "Missing continuation observation frame")
                    row = json.loads(line[len(PREFIX):])
                    require(row["role"] == role and row["step"] == step, "Observation order differs")
                    where = output / f"{index:02d}-{step}"
                    row["filesystem"] = snapshot(filesystem, where)
                    row["filesystem_projection"] = projection(row["filesystem"])
                    save(where / "observation.json", row)
                    rows.append(row)
                    process.stdin.write(b"\n"); process.stdin.flush()
                process.stdin.close()
                code = process.wait(timeout=max(0.001, deadline - time.monotonic()))
                tail = process.stdout.read()
                stdout.write(tail)
                require(code == 0 and not tail, "Observer exit/trailing output differs")
        except subprocess.TimeoutExpired:
            expired = True
            raise
        finally:
            if process is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            if process is not None:
                code = process.returncode
                stdout.write(process.stdout.read())
                process.stdout.close()
            after = sources()
            save(output / "source-after.json", after)
            save(output / "process.json", {"role": role, "case": case, "exit_code": code,
                "pid": process.pid if process else None, "timed_out": expired, "timeout_seconds": 30,
                "seconds": time.monotonic() - start, "source_unchanged": before == after,
                "completed_observations": len(rows)})
    require(before == after, "Observation source changed")
    return rows


def assert_release(row, held, has_file, unwind=False):
    r = row["release"]
    require(r is not None and r["native_status"] == 0 and r["during_unwind"] is unwind,
            "Native token release missing or failed")
    expected = "Held" if held else "Uninitialized"
    require(r["rust_lock_before_native_release"] == r["rust_lock_after_native_release"] == expected,
            "Rust guard lifetime differs during native cleanup")
    require(r["rust_poison_before_native_release"] == r["rust_poison_after_native_release"]
            == (False if held else None), "Mutex poisoned before ordinary guard Drop")
    n = r["native"]
    require(n["version"] == 3 and n["context_before_close"] == n["context_after_close"] == int(held)
            and n["context_after_release"] == n["mapping_release_return"] == 0,
            "Native cleanup did not retain/release the same context")
    if has_file:
        require(n["file_close_return"] == 0 and n["fd_after_close"] == -9,
                "Retained File was not actually closed before Rust guard Drop")
    else:
        require(n["file_close_return"] == n["fd_after_close"] == -(1 << 63),
                "An absent File was treated as owned")


def compare_automatic_pair(case, old, new, config):
    require(len(old) == len(new), "Original/native observation counts differ")
    for left, right in zip(old, new, strict=True):
        require(left["outcome"] == right["outcome"], "Original/native complete error/value mismatch: " + case)
        require(left["clock_calls"] == right["clock_calls"], "Clock call count differs: " + case)
        require(left["filesystem_projection"] == right["filesystem_projection"],
                "Actual journal bytes/metadata differ: " + case)
        require(left["after"]["open_files"] == right["after"]["open_files"] == [],
                "A complete call leaked its retained File")
        require(left["after"]["owner"]["lock"] == right["after"]["owner"]["lock"]
                and left["after"]["owner"]["poisoned"] == right["after"]["owner"]["poisoned"],
                "Actual Rust mutex state differs")
    row = new[0]
    phases = [p for p in row["phases"] if "phase" in p]
    names = [p["phase"] for p in phases]
    if case == "clock-error":
        require(names == ["NeedsResources", "AwaitClock"] and row["clock_calls"] == 1,
                "Panic did not occur at its unique actual Rust clock boundary")
        for side in (old, new):
            first = side[0]
            require(first["outcome"]["kind"] == "panic" and first["outcome"]["payload_type"] == "String"
                    and first["after"]["owner"]["poisoned"] is True and len(first["hooks"]) == 1,
                    "Original/continuation did not unwind and poison its real guard")
            hook = first["hooks"][0]["phase"]
            require(hook["owner"]["lock"] == "Held" and hook["owner"]["poisoned"] is False
                    and len(hook["open_files"]) == 1 and "FLOCK" in hook["open_files"][0]["fdinfo"],
                    "Panic hook did not observe the original resource ordering")
            require([p["clock_calls"] for p in side[1:]] == [0, 1, 0]
                    and all(p["outcome"]["downcasts"]["str"] == "submission owner lock poisoned" for p in side[1:]),
                    "Poisoned followups do not share the original lock/clock behavior")
            identities = [p["after"]["owner"]["mutex_identity"] for p in side]
            require(len(set(identities)) == 1, "Followups did not use the same real Rust mutex")
        assert_release(row, True, True, True)
    elif row["outcome"]["kind"] == "ok":
        require(names == (["NeedsResources", "SuccessHeld"] if case == "retained"
                          else ["NeedsResources", "AwaitClock", "SuccessHeld"]),
                "Retained/new continuation phases differ")
        require(row["clock_calls"] == (0 if case == "retained" else 1),
                "Retained branch sampled a clock or new branch replayed it")
        if case != "retained":
            expected = sha256(f'{config["initial"]["task"]}|{config["initial"]["result"]}|{config["initial"]["salt"]}|{config["initial"]["worker"]}'.encode()).hexdigest()
            require(phases[1]["commitment_hex_ascii"] == expected
                    and phases[1]["resources"]["clock_calls"] == row["clock_calls_before"],
                    "Actual commitment did not complete before the first clock")
            require(phases[1]["file"] == phases[2]["file"] and phases[1]["file"] is not None,
                    "Continuation did not retain its same File descriptor")
            millis = config["seconds"] * 1000 + config["nanoseconds"] // 1_000_000
            result = phases[-1]["result_words"]
            require(result[29] | (result[30] << 64) == millis and result[31] == 1,
                    "Original u128 clock sample was narrowed/replayed")
        assert_release(row, True, True)
        require(row["phases"][-1]["owned_success_while_held"]["resources"]["owner"]["lock"] == "Held",
                "Owned return value constructed after guard release")
    else:
        require(row["outcome"]["kind"] == "error", "Unexpected continuation outcome")
        factory = [p for p in row["phases"] if "factory_before" in p]
        require(len(factory) == 1 and factory[0]["owned_error_while_held"] == row["outcome"],
                "Genuine owned error did not survive cleanup unchanged")
        early = case in ("invalid-worker", "invalid-result", "invalid-salt", "parent-file")
        held, has_file = not early, case not in ("invalid-worker", "invalid-result", "invalid-salt", "parent-file", "path-nul", "symlink")
        require(names == (["RequestError"] if early else ["NeedsResources", "FailureHeld"]),
                "Normal error was returned at the wrong resource phase")
        for observation in (factory[0]["factory_before"], factory[0]["factory_after"]):
            require(observation["owner"]["lock"] == ("Uninitialized" if early else "Held")
                    and observation["owner"]["poisoned"] == (None if early else False)
                    and len(observation["open_files"]) == int(has_file),
                    "Error factory did not execute with the original optional File/guard lifetime")
        assert_release(row, held, has_file)
    return {"status": "PASS", "ordinary_complete_function_comparisons": len(old),
            "actual_error_value_clock_filesystem_equal": True, "phases": names,
            "strong_arbitrary_allocation_unwind_equivalence": False}


def compare_pair(case, old, new, config):
    require(len(old) == len(new) == (4 if config["followups"] else 1),
            "Versioned complete history roster differs")
    if case in ("typed-clock-error", "mixed-success"):
        result = manual_qualification.compare_pair(case, old, new, config)
        # The frozen manual checks cover the complete raw/typed entries. Also
        # qualify each successful selected automatic entry's full phase boundary.
        for index in ((3,) if case == "typed-clock-error" else (0, 3)):
            selected = json.loads(json.dumps(config))
            selected["initial"] = config[STEPS[index]]
            compare_automatic_pair("new", [old[index]], [new[index]], selected)
    else:
        result = compare_automatic_pair(case, old, new, config)
        if case == "clock-error":
            manual_qualification.compare_pair("automatic-clock-error", old, new, config)
    for left, right in zip(old, new, strict=True):
        if right["step"] != "automatic-followup" or right["outcome"]["kind"] != "error":
            continue
        require(right["outcome"]["downcasts"]["str"] == "submission owner lock poisoned",
                "Unexpected automatic followup error")
        loans = [point for point in right["phases"] if "poison_factory_before" in point]
        require(len(loans) == 1 and loans[0]["operation_stage"] == 3
                and loans[0]["owned_error_while_held"] == left["outcome"] == right["outcome"],
                "Automatic error factory did not use the real failed-lock loan")
        phases = [point["phase"] for point in right["phases"] if "phase" in point]
        require(phases == ["NeedsResources", "PoisonedHeld"],
                "Automatic failed lock did not retain its actual guard")
        for point in (loans[0]["poison_factory_before"], loans[0]["poison_factory_after"]):
            require(point["owner"]["lock"] == "Held" and point["owner"]["poisoned"] is True
                    and point["owner"]["native_context_state"] == 0 and point["open_files"] == [],
                    "Automatic poison factory crossed the original lock/resource boundary")
        release = right["release"]
        require(release is not None and release["native_status"] == 0
                and release["during_unwind"] is False
                and release["rust_lock_before_native_release"] == release["rust_lock_after_native_release"] == "Held"
                and release["rust_poison_before_native_release"] is True
                and release["rust_poison_after_native_release"] is True,
                "Actual PoisonError guard dropped before pending native cleanup")
        native = release["native"]
        require(native["version"] == 3 and native["previous_phase"] == 2
                and native["context_before_close"] == native["context_after_close"]
                == native["context_after_release"] == 0
                and native["file_close_return"] == native["fd_after_close"] == -(1 << 63)
                and native["mapping_release_return"] == 0,
                "Failed original lock entered native resources or leaked its pending frame")
        require(right["after"]["owner"]["lock"] == "Poisoned"
                and right["after"]["owner"]["poisoned"] is True,
                "The real failed-lock guard was not naturally released")
    result.update(complete_original_pairs=len(old),
                  selected_automatic_entry="Owner::prepare_automatic_v5",
                  frozen_automatic_v3_timing_observation_preserved=True)
    return result


def ownership_controls(output, compiler, parent):
    canonical = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner.rs"
    prefix = ('extern crate self as trnm_worker_task_state_boundary;\n'
        '#[path=' + json.dumps(str(canonical)) + '] pub mod private_owner;\n'
        '#[path=' + json.dumps(str(parent)) + '] pub mod custody_boundary;\n'
        'pub use custody_boundary::automatic_v5 as private_automatic_continuation;\n'
        'use private_automatic_continuation::{Pending,BorrowedPendingFailure,BorrowedPoisonedOwner};\n')
    cases = {
        "clone": ('fn bad(p: Pending<\'_>) { let _ = p.clone(); }', "E0599"),
        "send": ('fn require_send<T: Send>() {} fn bad<\'a>() { require_send::<Pending<\'a>>(); }', "E0277"),
        "failure-send": ('fn require_send<T: Send>() {} fn bad<\'a>() { require_send::<BorrowedPendingFailure<\'a>>(); }', "E0277"),
        "failure-sync": ('fn require_sync<T: Sync>() {} fn bad<\'a>() { require_sync::<BorrowedPendingFailure<\'a>>(); }', "E0277"),
        "borrow-release": ('fn bad(p: Pending<\'_>) { let loan=p.failure().unwrap(); drop(p); let _=loan.status(); }', "E0505"),
        "file-borrow-release": ('fn bad(p: Pending<\'_>) { let fd=p.file().unwrap(); drop(p); let _=std::os::fd::AsRawFd::as_raw_fd(&fd); }', "E0505"),
        "forge-failure": ('fn bad(p: &Pending<\'_>) { let _=BorrowedPendingFailure { pending:p }; }', "E0451"),
        "reconstruct-owner": ('fn bad(p: Pending<\'_>) { let _=Pending { ..p }; }', "E0509"),
        "private-token": ('fn bad(p: Pending<\'_>) { let _=p.token; }', "E0616"),
        "reuse-consumed-clock": ('fn bad(p: Pending<\'_>) { let _=p.sample_and_resume(||0); let _=p.phase(); }', "E0382"),
        "poison-send": ('fn require_send<T: Send>() {} fn bad<\'a>() { require_send::<BorrowedPoisonedOwner<\'a>>(); }', "E0277"),
        "poison-sync": ('fn require_sync<T: Sync>() {} fn bad<\'a>() { require_sync::<BorrowedPoisonedOwner<\'a>>(); }', "E0277"),
        "poison-borrow-release": ('fn bad(p: Pending<\'_>) { let loan=p.poisoned_owner().unwrap(); drop(p); let _=loan.owner_is_poisoned(); }', "E0505"),
        "forge-poison": ('fn bad(p: &Pending<\'_>) { let _=BorrowedPoisonedOwner { pending:p }; }', "E0451"),
    }
    out = output / "ownership"
    out.mkdir()
    results = []
    for name, (body, expected) in cases.items():
        source = out / (name + ".rs")
        source.write_text(prefix + body + "\n")
        _, stderr = command(out, name, [compiler, "--edition=2021", "--crate-name", "ownership_control",
            "--crate-type=lib", "--emit=metadata", "-o", out / (name + ".rmeta"), source], failed=True)
        require(("error[" + expected + "]").encode() in stderr, "Ownership rejection had another cause: " + name)
        results.append({"case": name, "diagnostic": expected, "rejected": True, "source": identity(source)})
    return results


def poison_allocator_control(output, project, modules, exact, compiler, cargo, target, environment, library, fixture):
    source = project / "src/poison.rs"
    source.write_bytes(exact + modules + (HERE / "poison_observation.rs").read_bytes())
    with (project / "Cargo.toml").open("a") as stream:
        stream.write('\n[[bin]]\nname="poison_guard_observer"\npath="src/poison.rs"\n')
    command(output, "poison-observer-build", [cargo, "rustc", "--offline", "--locked", "--release",
        "--manifest-path", project / "Cargo.toml", "--target-dir", target, "--bin", "poison_guard_observer", "--", "-Dwarnings",
        "-L", "native=" + str(output), "-l", "dylib=trnm_continuation_fixture",
        "-L", "native=" + str(library.parent), "-l", "dylib=trnm_worker_private_manual_continuation_v4",
        "-C", "link-arg=-Wl,-rpath," + str(output), "-C", "link-arg=-Wl,-rpath," + str(library.parent)],
        env=environment, timeout=120)
    executable = output / "poison-guard-observer"
    shutil.copy2(target / "release/poison_guard_observer", executable)
    observations = {}
    for role in ("original", "native"):
        files = output / ("poison-allocator-" + role + "-files")
        files.mkdir()
        env = {k: v for k, v in environment.items() if k not in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT")}
        env.update(LD_PRELOAD=str(fixture), RUST_BACKTRACE="0", LC_ALL="C")
        raw, _ = command(output, "poison-allocator-" + role, [executable, role, files], env=env)
        observations[role] = json.loads(raw)
        snapshot(files, output / ("poison-allocator-" + role + "-snapshot"))
    old, new = observations["original"]["observations"], observations["native"]["observations"]
    require([r["operation"] for r in old] == [r["operation"] for r in new] == ["raw", "typed", "automatic"],
            "Actual poison allocator operation roster differs")
    for left, right in zip(old, new, strict=True):
        for key in ("operation", "clock_calls", "error", "journal_exists", "owner_poisoned_after"):
            require(left[key] == right[key], "Original poison outcome differs")
        require(left["error"] == "submission owner lock poisoned" and left["journal_exists"] is False
                and left["owner_poisoned_after"] is True, "Poison observer changed actual owner state")
        require(left["events"][-1] == {"bytes": 72, "lock_state": 2, "poisoned": True},
                "Original error allocation did not retain actual PoisonError guard")
        require(right["events"][-1] == left["events"][-1],
                "Selected full entry constructed the genuine poison error after its guard released")
    result = {"status": "OBSERVED", "raw_typed_genuine_error_allocation_guard_equal": True,
              "selected_automatic_error_allocation_guard_equal": True,
              "all_allocation_sequences_equal": False, "observations": observations,
              "observer": identity(executable), "source": identity(source), "compiler": identity(compiler)}
    save(output / "poison-allocation-observation.json", result)
    return result


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    state = {"schema": "trnm.worker-private-automatic-continuation-qualification.v5", "status": "INCOMPLETE",
             "scope": "Versioned automatic entry retaining the genuine failed-lock guard through the original error allocation",
             "whole_worker_native": False, "production_activation": False, "legacy_entries_use_rust_custodian": False,
             "ptrace_used": False, "clock_replayed": False, "original_body_modified": False,
             "arbitrary_allocation_panic_equivalence": False, "complete_raw_typed_v4_operations": True, "legacy_v3_timing_observation_preserved": True}
    try:
        command(output, "preflight", ["bash", "scripts/project-preflight.sh", "--audit"])
        head, _ = command(output, "head", ["git", "--no-replace-objects", "rev-parse", "HEAD"])
        library, native = build.build(output / "native")
        _, original_proof = original.compile_original(output / "original")
        exact, declarations = original.fixture_source()
        require(exact == (output / "original/reference.rs").read_bytes(), "Original prefix changed")
        project = output / "observer-project"
        (project / "src").mkdir(parents=True)
        marker = '[lib]\ncrate-type=["cdylib"]\n'
        require(original.MANIFEST.count(marker) == 1, "Original manifest target differs")
        (project / "Cargo.toml").write_text(original.MANIFEST.replace(marker,
            '[[bin]]\nname="continuation_observer"\npath="src/main.rs"\n', 1))
        shutil.copyfile(output / "original/project/Cargo.lock", project / "Cargo.lock")
        parent = project / "src/custody_parent.rs"
        parent.write_bytes(compose.parent_source())
        canonical = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner.rs"
        mapper = HERE.parent / "worker_private_pending_error_bridge/adapter.rs"
        manual_mapper = HERE.parent / "worker_private_manual_pending_error_bridge/adapter.rs"
        poison_mapper = HERE.parent / "worker_private_automatic_poison_error_bridge/adapter.rs"
        modules = ('\nextern crate self as trnm_worker_task_state_boundary;\n'
            '#[path=' + json.dumps(str(canonical)) + ']\npub mod private_owner;\n'
            '#[path=' + json.dumps(str(parent)) + ']\npub mod custody_boundary;\n'
            'pub use custody_boundary::automatic_v5 as private_automatic_continuation;\n'
            'pub use custody_boundary::manual as private_manual_continuation;\n'
            '#[path=' + json.dumps(str(mapper)) + ']\npub mod pending_error_bridge;\n'
            '#[path=' + json.dumps(str(manual_mapper)) + ']\npub mod manual_pending_error_bridge;\n'
            '#[path=' + json.dumps(str(poison_mapper)) + ']\npub mod automatic_poison_error_bridge;\n').encode()
        suffix = (HERE / "qualification.rs").read_bytes()
        (project / "src/main.rs").write_bytes(exact + modules + suffix)
        save(output / "original-prefix-binding.json", {"prefix": identity(output / "original/reference.rs"),
            "declarations": {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest()} for name, raw in declarations.items()},
            "complete_observer": identity(project / "src/main.rs"), "suffix": identity(HERE / "qualification.rs"),
            "custody_parent": identity(parent), "sealed_mapper": identity(mapper),
            "manual_mapper": identity(manual_mapper), "automatic_poison_mapper": identity(poison_mapper),
            "catch_inside_rust": True, "unchanged_original_clock_called_directly": True,
            "existing_extern_c_oracle_called_through_panic": False})
        compiler, cargo = (Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo"))
        version, _ = command(output, "rust-version", [compiler, "-Vv"])
        require(("commit-hash: " + RUST_COMMIT + "\n").encode() in version and compiler.parent == cargo.parent,
                "Pinned Rust/Cargo family required")
        cc, cxx = (Path(shutil.which(name)).resolve(strict=True) for name in ("cc", "c++"))
        fixture = output / "libtrnm_continuation_fixture.so"
        command(output, "clock-fixture-build", [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-fPIC", "-shared",
            ROOT / "hia/platform/worker_clock/qualification/clock_fixture.c", HERE.parent / "worker_private_automatic_continuation_v3/fault_fixture.c",
            "-Wl,-soname,libtrnm_continuation_fixture.so", "-o", fixture])
        environment = dict(os.environ, CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true")
        target = output / "original/project/target"
        command(output, "observer-build", [cargo, "rustc", "--offline", "--locked", "--release",
            "--manifest-path", project / "Cargo.toml", "--target-dir", target, "--bin", "continuation_observer", "--", "-Dwarnings",
            "-L", "native=" + str(output), "-l", "dylib=trnm_continuation_fixture",
            "-L", "native=" + str(library.parent), "-l", "dylib=trnm_worker_private_manual_continuation_v4",
            "-C", "link-arg=-Wl,-rpath," + str(output), "-C", "link-arg=-Wl,-rpath," + str(library.parent)],
            cwd=project, env=environment, timeout=120)
        executable = output / "continuation-observer"
        shutil.copy2(target / "release/continuation_observer", executable)
        base = {"seconds": 1_700_000_000, "nanoseconds": 123_456_789, "path": "initial.log", "errno_fault": 0,
                "operation": "automatic", "followups": False, "shared_history": False}
        for name, task in zip(STEPS, (9000, 9001, 9002, 9003), strict=True):
            worker, result, salt = "continuation-worker", "11" * 32, "22" * 32
            base[name] = {"task": task, "worker": worker, "result": result, "salt": salt,
                "commitment": sha256(f"{task}|{result}|{salt}|{worker}".encode()).hexdigest(),
                "raw_line": '{"continuation_probe":"raw","task_id":9001}'}
        save(output / "inputs.json", base)
        artifacts = {str(path): identity(path) for path in (library, executable, fixture, compiler, cargo, cc, cxx)}
        save(output / "artifacts-before.json", artifacts)
        cases = ("new", "new-alt", "retained", "wide-clock", "invalid-worker", "invalid-result", "invalid-salt",
            "parent-file", "path-nul", "symlink", "private-permissions", "incomplete", "empty-row", "utf8-1", "utf8-2", "utf8-3",
            "json-eof", "json-missing-field", "json-string", "conflicting-identity", "tampered", "duplicate-conflict",
            "initial-capacity", "clock-error", "flock-error", "metadata-error", "typed-clock-error", "mixed-success")
        histories, comparisons, seed, second = {}, {}, None, None
        for case in cases:
            config = json.loads(json.dumps(base))
            if case == "new-alt": config["initial"]["salt"] = "44" * 32
            if case == "retained": config["initial"]["salt"] = "33" * 32
            if case == "wide-clock": config["seconds"] = (1 << 63) - 1
            if case.startswith("invalid-"):
                config["initial"] [{"invalid-worker": "worker", "invalid-result": "result", "invalid-salt": "salt"}[case]] = ""
                config["path"] = "absent/initial.log"
            if case == "parent-file": config["path"] = "bad/initial.log"
            if case == "path-nul": config["path"] = "initial\0.log"
            if case == "conflicting-identity": config["initial"]["result"] = "55" * 32
            if case == "flock-error": config["errno_fault"] = 1
            if case == "metadata-error": config["errno_fault"] = 2
            if case in ("clock-error", "typed-clock-error", "mixed-success"):
                config["followups"] = True
            if case == "typed-clock-error":
                config.update(operation="typed", path="absent/initial.log")
            if case == "mixed-success":
                require(seed is not None, "Mixed full operation lacks genuine original seed")
                config["shared_history"] = True
                config["raw-followup"]["raw_line"] = seed[:-1].decode()
            pair = histories[case] = {}
            for role in ("original", "native-continuation"):
                pair[role] = history(output / "histories" / case / role, role, case, executable, fixture, config, seed, second)
                save(output / "completed-histories.json", histories)
            comparisons[case] = compare_pair(case, pair["original"], pair["native-continuation"], config)
            save(output / "completed-comparisons.json", comparisons)
            if case in ("new", "new-alt"):
                raw = (output / "histories" / case / "original/filesystem/initial.log").read_bytes()
                if case == "new": seed = raw
                else: second = raw
        ownership = ownership_controls(output, compiler, parent)
        allocator = poison_allocator_control(output, project, modules, exact, compiler, cargo, target, environment, library, fixture)
        lint = output / "facade-lint"
        (lint / "src").mkdir(parents=True)
        (lint / "Cargo.toml").write_text(original.MANIFEST.replace('crate-type=["cdylib"]', 'crate-type=["rlib"]'))
        shutil.copyfile(output / "original/project/Cargo.lock", lint / "Cargo.lock")
        (lint / "src/lib.rs").write_bytes(modules)
        command(output, "facade-clippy", [cargo, "clippy", "--offline", "--locked", "--lib",
            "--manifest-path", lint / "Cargo.toml", "--target-dir", target, "--", "-D", "warnings"],
            env=environment, timeout=120)
        command(output, "new-rust-format", [compiler.parent / "rustfmt", "--edition", "2021", "--check",
            HERE / "rust_boundary.rs", HERE / "qualification.rs", HERE / "poison_observation.rs"])
        require(artifacts == {name: identity(name) for name in artifacts}, "Qualified artifact/tool changed")
        save(output / "artifacts-after.json", artifacts)
        require(original.fixture_source() == (exact, declarations), "Original functions changed")
        require(sources() == before, "Qualification source changed")
        state.update({"status": "PASS", "head": head.decode().strip(), "source_unchanged": True,
            "histories": histories, "comparisons": comparisons, "native": native["artifact"],
            "native_inspection": native["inspection"], "original": original_proof["artifact"],
            "fresh_processes": len(cases) * 2, "paired_histories": len(cases),
            "complete_original_function_pairs": sum(len(pair["original"]) for pair in histories.values()),
            "all_three_new_operations_share_actual_custodian": True,
            "selected_automatic_poison_factory_timing_observed": True,
            "actual_poison_guard_factory_observation": allocator,
            "actual_error_factories_precede_native_cleanup": True,
            "genuine_hia_replay_hash_record_append_executed": True,
            "original_clock_u128_preserved": True, "retained_success_uses_zero_clock": True,
            "ownership_compile_fail_controls": ownership, "native_protocol_changed": False})
    except Exception as error:
        state["status"] = "FAIL"
        state["error"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        after = sources()
        save(output / "source-after.json", after)
        state["source_unchanged"] = before == after
        save(output / "result.json", state)
    return state


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({"status": result["status"], "pairs": result["complete_original_function_pairs"]}))
