"""Qualify the genuine raw/typed continuations and live error-construction boundary."""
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

HERE, ROOT = build.HERE, build.ROOT
PREFIX = b"TRNM_MANUAL_CONTINUATION_OBSERVATION "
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
    names = set(build.sources()) | set(original.PINS) | {"hia/platform/worker_private_manual_pending_error_bridge/adapter.rs", "hia/platform/worker_private_pending_error_bridge/adapter.rs", "hia/platform/worker_private_automatic_submission_v2/serde_error.rs"}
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


def assert_manual_release(row, *, rust_held, native_held, file_owned, poisoned=False, unwind=False):
    value = row["release"]
    require(value is not None and value["native_status"] == value["destroy_status"] == 0
            and value["mapping_release_return"] == 0 and value["during_unwind"] is unwind,
            "Manual two-phase cleanup failed or was omitted")
    before = "Held" if rust_held else "Uninitialized"
    require(value["rust_lock_before_native_release"] == value["rust_lock_after_native_release"] == before,
            "Actual Rust guard did not survive native resource cleanup")
    expected_poison = poisoned if rust_held else None
    require(value["rust_poison_before_native_release"] == value["rust_poison_after_native_release"] == expected_poison,
            "Rust poison changed before its real guard destructor")
    final_poison = (poisoned or unwind) if rust_held else None
    final_lock = ("Poisoned" if final_poison else "Available") if rust_held else "Uninitialized"
    require(value["rust_lock_after_guard_drop"] == final_lock
            and value["rust_poison_after_guard_drop"] == final_poison,
            "Actual guard destructor did not precede typed outer cleanup")
    native = value["native"]
    require(native["version"] == 4 and native["reserved"] == 0
            and native["context_before_close"] == native["context_after_close"] == int(native_held)
            and native["context_after_release"] == 0,
            "Native context/File cleanup order differs")
    if file_owned:
        require(native["file_close_return"] == 0 and native["fd_after_close"] == -9,
                "Actual File was not closed before Rust guard drop")
    else:
        require(native["file_close_return"] == native["fd_after_close"] == -(1 << 63),
                "Absent File was incorrectly treated as owned")


def compare_pair(case, old, new, config):
    require(len(old) == len(new) == (4 if config["followups"] else 1), "History roster differs")
    for left, right in zip(old, new, strict=True):
        require(left["outcome"] == right["outcome"], "Complete original error/value differs: " + case)
        require(left["clock_calls"] == right["clock_calls"], "Actual clock count differs: " + case)
        require(left["filesystem_projection"] == right["filesystem_projection"], "Complete filesystem bytes differ: " + case)
        require(left["after"]["open_files"] == right["after"]["open_files"] == [], "Completed call leaked its File")
        for key in ("lock", "poisoned", "initialized"):
            require(left["after"]["owner"][key] == right["after"]["owner"][key], "Actual Rust custodian differs")
    first = new[0]
    phases = [p for p in first["phases"] if "phase" in p]
    names = [p["phase"] for p in phases]
    operation = config["operation"]
    if case.endswith("clock-error"):
        require(first["outcome"]["kind"] == "panic" and first["outcome"]["payload_type"] == "String"
                and first["clock_calls"] == 1, "Clock error did not reach the actual original Rust panic")
        for side in (old, new):
            hook = side[0]["hooks"][0]["phase"]
            require(len(side[0]["hooks"]) == 1, "Clock panic hook count differs")
            if operation == "typed":
                require(hook["owner"]["lock"] == "Uninitialized" and hook["owner"]["poisoned"] is None
                        and hook["open_files"] == [] and side[0]["filesystem_projection"] == {},
                        "Typed clock panic touched parent/File/custodian before the original boundary")
                require(all(p["outcome"]["kind"] == "ok" for p in side[1:]),
                        "Typed pre-lock panic incorrectly poisoned complete followups")
            else:
                require(hook["owner"]["lock"] == "Held" and hook["owner"]["poisoned"] is False
                        and len(hook["open_files"]) == 1 and "FLOCK" in hook["open_files"][0]["fdinfo"],
                        "Automatic panic did not retain the actual original File/guard")
                require(all(p["outcome"]["downcasts"]["str"] == "submission owner lock poisoned" for p in side[1:]),
                        "Complete followups do not use the same poisoned custodian")
            require([p["clock_calls"] for p in side[1:]] == [0, 1, 0 if operation == "automatic" else 1],
                    "Complete mixed followup clock order differs")
            identities = [p["after"]["owner"]["mutex_identity"] for p in side[1:]]
            require(len(set(identities)) == 1 and identities[0] is not None, "Three complete entries did not share one Rust mutex")
        if operation == "typed":
            require(names == ["AwaitClock"], "Typed pre-clock phase differs")
            assert_manual_release(first, rust_held=False, native_held=False, file_owned=False, unwind=True)
        else:
            require(names == ["NeedsResources", "AwaitClock"], "Frozen automatic panic phase differs")
        for row in new[1:3]:
            if operation == "automatic":
                loans = [p for p in row["phases"] if "poison_factory_before" in p]
                require(len(loans) == 1 and loans[0]["owned_error_while_held"] == row["outcome"],
                        "Poison factory did not retain its genuine failed-lock guard")
                for point in (loans[0]["poison_factory_before"], loans[0]["poison_factory_after"]):
                    require(point["owner"]["lock"] == "Held" and point["owner"]["poisoned"] is True
                            and point["open_files"] == [] and point["owner"]["native_context_state"] == 0,
                            "Poison error was constructed after releasing its real guard")
                assert_manual_release(row, rust_held=True, native_held=False, file_owned=False, poisoned=True)
            else:
                assert_manual_release(row, rust_held=True, native_held=True, file_owned=True)
    elif operation == "automatic":
        require(config["shared_history"] and all(row["outcome"]["kind"] == "ok" for row in new),
                "Mixed complete success history failed")
        require([row["clock_calls"] for row in new] == [1, 0, 1, 1], "Mixed complete clock roster differs")
        for side in (old, new):
            require(len({row["after"]["owner"]["mutex_identity"] for row in side}) == 1,
                    "Mixed complete operations did not share their actual mutex")
        for row in new[1:3]:
            assert_manual_release(row, rust_held=True, native_held=True, file_owned=True)
        require(len(first["filesystem_projection"]) == len(new[-1]["filesystem_projection"]) == 1,
                "Mixed history did not use the same journal")
    else:
        typed = operation == "typed"
        require(first["clock_calls"] == int(typed), "Raw sampled clock or typed skipped its actual clock")
        if typed:
            await_clock = phases[0]
            require(await_clock["phase"] == "AwaitClock" and await_clock["templates_completed"] is True
                    and await_clock["sampled_clock_calls"] == 0 and await_clock["file"] is None
                    and await_clock["native_context_held"] is False
                    and await_clock["resources"]["owner"]["lock"] == "Uninitialized",
                    "Both real templates did not precede the unique clock and resource acquisition")
        if first["outcome"]["kind"] == "ok":
            require(names == (["AwaitClock", "NeedsResources", "SuccessHeld"] if typed
                              else ["NeedsResources", "SuccessHeld"]), "Complete success phases differ")
            require(phases[-1]["resources"]["owner"]["lock"] == "Held"
                    and phases[-1]["file"] is not None and phases[-1]["native_context_held"] is True,
                    "Success was exposed after premature cleanup")
            if typed:
                words = phases[-1]["typed_result_words"]
                millis = max(0, config["seconds"] * 1000 + config["nanoseconds"] // 1_000_000)
                require(words[13] | (words[14] << 64) == millis and words[15] == 1,
                        "Typed Rust u128 sample was narrowed or replayed")
            assert_manual_release(first, rust_held=True, native_held=True, file_owned=True)
        else:
            require(first["outcome"]["kind"] == "error", "Unexpected ordinary outcome")
            factory = [p for p in first["phases"] if "factory_before" in p]
            require(len(factory) == 1 and factory[0]["owned_error_while_held"] == first["outcome"],
                    "Real normal error did not survive cleanup")
            early = factory[0]["operation_stage"] in (1, 2)
            has_file = not early and factory[0]["operation_stage"] >= 5
            expected = ["RequestError"] if early else ["NeedsResources", "FailureHeld"]
            require(names == (["AwaitClock"] + expected if typed else expected), "Error phase/order differs")
            for point in (factory[0]["factory_before"], factory[0]["factory_after"]):
                require(point["owner"]["lock"] == ("Uninitialized" if early else "Held")
                        and point["owner"]["poisoned"] == (None if early else False)
                        and len(point["open_files"]) == int(has_file), "Error factory moved across the actual resource lifetime")
            assert_manual_release(first, rust_held=not early, native_held=not early, file_owned=has_file)
    return {"status": "PASS", "complete_original_pairs": len(old), "phases": names,
            "same_actual_rust_custodian": True, "arbitrary_allocator_equivalence": False,
            "frozen_automatic_poison_factory_timing_closed": False}


def ownership_controls(output, compiler, parent):
    canonical = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner.rs"
    prefix = ('extern crate self as trnm_worker_task_state_boundary;\n'
        '#[path=' + json.dumps(str(canonical)) + '] pub mod private_owner;\n'
        '#[path=' + json.dumps(str(parent)) + '] pub mod custody_boundary;\n'
        'pub use custody_boundary::manual as private_manual_continuation;\n'
        'use private_manual_continuation::{Pending,BorrowedPendingFailure,BorrowedPoisonedOwner};\n')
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
        "reuse-consumed-clock": ('fn bad(p: Pending<\'_>) { let _=p.sample_and_prepare(||0); let _=p.phase(); }', "E0382"),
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
        "-L", "native=" + str(output), "-l", "dylib=trnm_manual_continuation_fixture",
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
        if left["operation"] in ("raw", "typed"):
            require(right["events"][-1] == left["events"][-1], "New genuine poison error allocated after its actual guard released")
        else:
            require(right["events"][-1] == {"bytes": 72, "lock_state": 3, "poisoned": True},
                    "Frozen automatic boundary no longer matches the explicitly retained timing observation")
    result = {"status": "OBSERVED", "raw_typed_genuine_error_allocation_guard_equal": True,
              "frozen_automatic_error_allocation_guard_equal": False,
              "all_allocation_sequences_equal": False, "observations": observations,
              "observer": identity(executable), "source": identity(source), "compiler": identity(compiler)}
    save(output / "poison-allocation-observation.json", result)
    return result


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    state = {"schema": "trnm.worker-private-manual-continuation-qualification.v4", "status": "INCOMPLETE",
             "scope": "Complete raw/typed continuations sharing the real automatic Rust custodian",
             "whole_worker_native": False, "production_activation": False, "legacy_entries_use_rust_custodian": False,
             "ptrace_used": False, "clock_replayed": False, "original_body_modified": False,
             "arbitrary_allocator_equivalence": False, "frozen_automatic_poison_factory_timing_closed": False}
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
        automatic_mapper = HERE.parent / "worker_private_pending_error_bridge/adapter.rs"
        manual_mapper = HERE.parent / "worker_private_manual_pending_error_bridge/adapter.rs"
        modules = ('\nextern crate self as trnm_worker_task_state_boundary;\n'
            '#[path=' + json.dumps(str(canonical)) + ']\npub mod private_owner;\n'
            '#[path=' + json.dumps(str(parent)) + ']\npub mod custody_boundary;\n'
            'pub use custody_boundary::automatic as private_automatic_continuation;\n'
            'pub use custody_boundary::manual as private_manual_continuation;\n'
            '#[path=' + json.dumps(str(automatic_mapper)) + ']\npub mod pending_error_bridge;\n'
            '#[path=' + json.dumps(str(manual_mapper)) + ']\npub mod manual_pending_error_bridge;\n').encode()
        (project / "src/main.rs").write_bytes(exact + modules + (HERE / "qualification.rs").read_bytes())
        save(output / "original-prefix-binding.json", {"prefix": identity(output / "original/reference.rs"),
            "declarations": {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest()} for name, raw in declarations.items()},
            "complete_observer": identity(project / "src/main.rs"), "suffix": identity(HERE / "qualification.rs"),
            "custody_parent": identity(parent), "automatic_mapper": identity(automatic_mapper), "manual_mapper": identity(manual_mapper),
            "catch_inside_rust": True, "unchanged_original_clock_called_directly": True,
            "existing_extern_c_oracle_called_through_panic": False})
        compiler, cargo = (Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo"))
        version, _ = command(output, "rust-version", [compiler, "-Vv"])
        require(("commit-hash: " + RUST_COMMIT + "\n").encode() in version and compiler.parent == cargo.parent,
                "Pinned Rust/Cargo family required")
        cc, cxx = (Path(shutil.which(name)).resolve(strict=True) for name in ("cc", "c++"))
        fixture = output / "libtrnm_manual_continuation_fixture.so"
        command(output, "clock-fixture-build", [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-fPIC", "-shared",
            ROOT / "hia/platform/worker_clock/qualification/clock_fixture.c",
            HERE.parent / "worker_private_automatic_continuation_v3/fault_fixture.c",
            "-Wl,-soname,libtrnm_manual_continuation_fixture.so", "-o", fixture])
        environment = dict(os.environ, CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true")
        target = output / "original/project/target"
        command(output, "observer-build", [cargo, "rustc", "--offline", "--locked", "--release",
            "--manifest-path", project / "Cargo.toml", "--target-dir", target, "--bin", "continuation_observer", "--", "-Dwarnings",
            "-L", "native=" + str(output), "-l", "dylib=trnm_manual_continuation_fixture",
            "-L", "native=" + str(library.parent), "-l", "dylib=trnm_worker_private_manual_continuation_v4",
            "-C", "link-arg=-Wl,-rpath," + str(output), "-C", "link-arg=-Wl,-rpath," + str(library.parent)],
            cwd=project, env=environment, timeout=120)
        executable = output / "continuation-observer"
        shutil.copy2(target / "release/continuation_observer", executable)
        base = {"seconds": 1_700_000_000, "nanoseconds": 123_456_789, "path": "initial.log", "errno_fault": 0,
                "followups": False, "shared_history": False}
        for name, task in zip(STEPS, (9000, 9001, 9002, 9003), strict=True):
            worker, result, salt = "continuation-worker", "11" * 32, "22" * 32
            base[name] = {"task": task, "worker": worker, "result": result, "salt": salt,
                "commitment": sha256(f"{task}|{result}|{salt}|{worker}".encode()).hexdigest(),
                "raw_line": '{"continuation_probe":"raw","task_id":9001}'}
        save(output / "inputs.json", base)
        artifacts = {str(path): identity(path) for path in (library, executable, fixture, compiler, cargo, cc, cxx)}
        save(output / "artifacts-before.json", artifacts)
        common = ("new", "existing", "empty-row", "non-utf8-history", "incomplete", "private-permissions", "readonly",
                  "parent-file", "path-nul", "symlink", "hardlink", "directory", "initial-capacity", "flock-error", "metadata-error")
        cases = [(role + "-" + kind, role, kind) for role in ("raw", "typed") for kind in common]
        cases += [("raw-" + kind, "raw", kind) for kind in ("empty", "line-lf", "line-cr", "nul-unicode", "exact-capacity")]
        cases += [("typed-" + kind, "typed", kind) for kind in ("empty", "nul-unicode", "wide-clock", "pre-epoch", "exact-capacity")]
        cases += [("typed-clock-error", "typed", "clock-error"), ("automatic-clock-error", "automatic", "clock-error"),
                  ("mixed-success", "automatic", "mixed-success")]
        histories, comparisons, seed = {}, {}, None
        for case, operation, kind in cases:
            config = json.loads(json.dumps(base))
            config.update(operation=operation, kind=kind)
            if kind == "parent-file": config["path"] = "bad/initial.log"
            if kind == "path-nul": config["path"] = "initial\0.log"
            if kind in ("line-lf", "line-cr"):
                config["initial"]["raw_line"] = "bad" + ("\n" if kind == "line-lf" else "\r")
                config["path"] = "absent/initial.log"
            if kind in ("empty", "exact-capacity") and operation == "raw": config["initial"]["raw_line"] = ""
            if kind == "empty" and operation == "typed":
                for key in ("worker", "result", "salt", "commitment"): config["initial"][key] = ""
                config["initial"]["task"] = 0
            if kind == "nul-unicode":
                config["initial"]["raw_line"] = "raw\0' 雪 🚀" * 16
                if operation == "typed":
                    for key in ("worker", "result", "salt", "commitment"):
                        config["initial"][key] = "' \\ \n\r\0雪 🚀" * 16
                    config["initial"]["task"] = (1 << 64) - 1
            if kind == "wide-clock": config["seconds"] = (1 << 63) - 1
            if kind == "pre-epoch": config.update(seconds=-1, nanoseconds=0)
            if kind == "flock-error": config["errno_fault"] = 1
            if kind == "metadata-error": config["errno_fault"] = 2
            if kind == "clock-error":
                config["followups"] = True
                if operation == "typed": config["path"] = "absent/initial.log"
            if kind == "mixed-success":
                require(seed is not None, "Mixed raw history lacks genuine original typed record")
                config.update(followups=True, shared_history=True)
                config["raw-followup"]["raw_line"] = seed[:-1].decode()
            pair = histories[case] = {}
            for role in ("original", "native-continuation"):
                pair[role] = history(output / "histories" / case / role, role, case, executable, fixture, config, seed)
                save(output / "completed-histories.json", histories)
            comparisons[case] = compare_pair(case, pair["original"], pair["native-continuation"], config)
            save(output / "completed-comparisons.json", comparisons)
            if case == "typed-new":
                seed = (output / "histories" / case / "original/filesystem/initial.log").read_bytes()
        ownership = ownership_controls(output, compiler, parent)
        abi = []
        for label, tool, standard in (("c11", cc, "c11"), ("cxx17", cxx, "c++17")):
            client = output / ("abi-" + label)
            command(output, label + "-build", [tool, "-std=" + standard, "-Wall", "-Wextra", "-Werror", "-O2",
                HERE / "abi_client.c", "-I", HERE, "-L", library.parent,
                "-ltrnm_worker_private_manual_continuation_v4", "-Wl,-rpath," + str(library.parent), "-o", client])
            files = output / (label + "-files")
            files.mkdir()
            raw, _ = command(output, label + "-run", [client, files / "prepared.log"])
            observed = json.loads(raw)
            require(observed == {"status": "PASS", "controls": 22, "rust_clock_called": False,
                                 "native_context_acquired": False}, "Public preparation/lifetime ABI controls differ")
            abi.append({"language": label, "artifact": identity(client), "result": observed})
        allocator = poison_allocator_control(output, project, modules, exact, compiler, cargo, target, environment, library, fixture)
        lint = output / "facade-lint"
        (lint / "src").mkdir(parents=True)
        (lint / "Cargo.toml").write_text(original.MANIFEST.replace('crate-type=["cdylib"]', 'crate-type=["rlib"]'))
        shutil.copyfile(output / "original/project/Cargo.lock", lint / "Cargo.lock")
        (lint / "src/lib.rs").write_bytes(modules)
        command(output, "facade-clippy", [cargo, "clippy", "--offline", "--locked", "--lib",
            "--manifest-path", lint / "Cargo.toml", "--target-dir", target, "--", "-D", "warnings"], env=environment, timeout=120)
        command(output, "new-rust-format", [compiler.parent / "rustfmt", "--edition", "2021", "--check",
            HERE / "rust_boundary.rs", HERE / "qualification.rs", HERE / "poison_observation.rs"])
        require(artifacts == {name: identity(name) for name in artifacts}, "Qualified artifacts changed")
        save(output / "artifacts-after.json", artifacts)
        require(original.fixture_source() == (exact, declarations), "Original functions changed")
        require(sources() == before, "Qualification source changed")
        state.update({"status": "PASS", "head": head.decode().strip(), "source_unchanged": True,
            "histories": histories, "comparisons": comparisons, "native": native["artifact"],
            "native_inspection": native["inspection"], "original": original_proof["artifact"],
            "fresh_processes": len(cases) * 2, "paired_histories": len(cases),
            "complete_original_function_pairs": sum(len(p["original"]) for p in histories.values()),
            "all_three_new_operations_share_actual_custodian": True,
            "complete_raw_typed_continuations": True, "typed_templates_precede_actual_clock": True,
            "typed_clock_precedes_parent_and_guard": True, "raw_typed_error_factories_precede_cleanup": True,
            "native_file_then_rust_guard_then_typed_outer_cleanup": True,
            "actual_poison_guard_factory_observation": allocator,
            "ownership_compile_fail_controls": ownership, "c_abi_controls": abi})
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


def projection(rows):
    keys = {"kind", "mode", "uid", "gid", "links", "bytes", "sha256", "target"}
    return {name: {key: value for key, value in row.items() if key in keys} for name, row in rows.items()}


def history(output, role, case, executable, fixture, config, seed=None, second=None):
    output.mkdir(parents=True, exist_ok=False)
    filesystem = output / "filesystem"
    filesystem.mkdir()
    journal = filesystem / "initial.log"
    kind=config["kind"]
    literals={"existing":b'{"unparsed":"old raw line"}\n',"incomplete":b"{}",
              "empty-row":b"\n","non-utf8-history":b"\xff\n"}
    if kind in literals:journal.write_bytes(literals[kind])
    if kind in ("private-permissions","readonly"):journal.touch()
    if kind=="parent-file":
        (filesystem/"bad").write_bytes(b"parent is a regular file")
        (filesystem/"bad").chmod(0o600)
    if kind=="symlink":
        (filesystem/"target").write_bytes(b"owned target remains unchanged")
        (filesystem/"target").chmod(0o600)
        journal.symlink_to("target")
    if kind=="hardlink":
        journal.write_bytes(b"")
        os.link(journal,filesystem/"hard-link")
    if kind=="directory":journal.mkdir()
    if kind in ("initial-capacity","exact-capacity"):
        extent=(64 << 20)+1
        if kind=="exact-capacity":
            append_bytes=1 if config["operation"]=="raw" else len(seed)
            extent=(64 << 20)-append_bytes
        with journal.open("wb") as stream:
            stream.truncate(extent)
            if kind=="exact-capacity":stream.seek(extent-1);stream.write(b"\n")
    if journal.exists() and not journal.is_symlink():
        journal.chmod(0o644 if kind=="private-permissions" else 0o400 if kind=="readonly" else 0o700 if kind=="directory" else 0o600)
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
                        raise TimeoutError("Manual continuation observation timed out")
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
