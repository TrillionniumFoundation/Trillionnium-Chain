"""Qualify real resource custody and clock unwind; never claim a full submission."""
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
from . import build

HERE, ROOT = build.HERE, build.ROOT
PREFIX = b"TRNM_RESOURCE_CUSTODY_OBSERVATION "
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
    names = set(build.sources()) | set(original.PINS)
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
        else:
            raise ValueError("Unexpected resource-observation file: " + str(path))
        rows[name] = row
    save(output / "filesystem.json", rows)
    return rows


def projection(rows):
    keys = {"kind", "mode", "uid", "gid", "links", "bytes", "sha256"}
    return {name: {key: value for key, value in row.items() if key in keys} for name, row in rows.items()}


def history(output, role, kind, executable, fixture, config):
    output.mkdir(parents=True, exist_ok=False)
    filesystem = output / "filesystem"
    filesystem.mkdir()
    argv = [str(executable), role, kind, str(filesystem), str(config)]
    environment = {key: value for key, value in os.environ.items()
                   if key not in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")}
    environment.update(LD_PRELOAD=str(fixture), LC_ALL="C", RUST_BACKTRACE="0")
    save(output / "launch.json", {"argv": argv, "fresh_process": True, "timeout_seconds": 30,
        "fixture": identity(fixture), "LD_PRELOAD": str(fixture), "role": role, "history": kind})
    before = sources()
    save(output / "source-before.json", before)
    snapshot(filesystem, output / "before")
    start = time.monotonic()
    deadline = start + 30
    rows, process, code, expired = [], None, None, False
    with (output / "stdout.raw").open("wb") as stdout, (output / "stderr.raw").open("wb") as stderr:
        try:
            process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=stderr, env=environment, start_new_session=True)
            with selectors.DefaultSelector() as ready:
                ready.register(process.stdout, selectors.EVENT_READ)
                for index, step in enumerate(STEPS):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not ready.select(remaining):
                        expired = True
                        raise TimeoutError("Resource observation history timed out")
                    line = process.stdout.readline()
                    stdout.write(line); stdout.flush()
                    require(line.startswith(PREFIX) and line.endswith(b"\n"), "Missing resource observation frame")
                    row = json.loads(line[len(PREFIX):])
                    require(row["role"] == role and row["step"] == step, "Resource observation order differs")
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
                require(code == 0 and not tail, "Resource observer exit/trailing output differs")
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
            save(output / "process.json", {"role": role, "history": kind, "exit_code": code,
                "pid": process.pid if process else None, "timed_out": expired, "timeout_seconds": 30,
                "seconds": time.monotonic() - start, "source_unchanged": before == after,
                "completed_observations": len(rows)})
    require(before == after, "Resource history source changed")
    return rows


def release_assertion(row, unwind):
    got = row["release"]
    require(got is not None and got["during_unwind"] is unwind and got["native_status"] == 0,
            "Actual native release missing or failed")
    require(got["rust_lock_before_native_release"] == got["rust_lock_after_native_release"] == "Held"
            and got["rust_poison_before_native_release"] is False
            and got["rust_poison_after_native_release"] is False,
            "Real Rust guard was not retained throughout native cleanup")
    native = got["native"]
    require(native == {"magic": int.from_bytes(b"WPCREL03", "little"), "version": 3,
                       "file_close_return": 0, "context_before_close": 1, "context_after_close": 1,
                       "fd_after_close": -9, "context_after_release": 0, "mapping_release_return": 0},
            "Native File/context cleanup order or actual results differ")


def assert_healthy(row, expected_millis=1_700_000_000_123):
    require(row["outcome"]["kind"] == "resources-acquired", "Resource acquisition failed")
    require(row["after"]["owner"]["lock"] == "Available"
            and row["after"]["owner"]["poisoned"] is False
            and row["after"]["owner"]["native_context_state"] == 0
            and row["after"]["open_files"] == [], "Ordinary cleanup leaked resources or poisoned owner")
    held = row["outcome"]["held"]
    require(len(held["phase"]["open_files"]) == 1
            and held["phase"]["open_files"][0]["fd"] == held["borrowed_fd"]
            and "FLOCK" in held["phase"]["open_files"][0]["fdinfo"]
            and held["phase"]["owner"]["lock"] == "Held"
            and held["phase"]["owner"]["poisoned"] is False
            and held["phase"]["owner"]["native_context_state"] == 1
            and len(bytes.fromhex(held["normalized_metadata_hex"])) == 144,
            "Actual File/flock/context is not retained by the borrow")
    if row["operation"] != "raw":
        require(row["outcome"]["millis_decimal"] == str(expected_millis), "Original full-width clock conversion differs")
    release_assertion(row, False)


def qualify_histories(histories):
    comparisons = {}
    for kind in ("automatic", "typed"):
        old, new = histories[kind]["original"], histories[kind]["native-prerequisite"]
        require(old[0]["outcome"] == new[0]["outcome"] and old[0]["outcome"]["kind"] == "panic"
                and old[0]["outcome"]["payload_type"] == "String"
                and old[0]["clock_calls"] == new[0]["clock_calls"] == 1,
                "Single genuine original clock panic/payload differs")
        for row in (old[0], new[0]):
            require(len(row["hooks"]) == 1 and row["hooks"][0]["payload"] == row["outcome"],
                    "Actual panic hook payload differs")
            phase = row["hooks"][0]["phase"]
            require(phase["clock_calls"] == 1 and phase["panicking"] and row["after"]["open_files"] == [],
                    "Hook did not observe the actual clock failure/File lifetime")
            if kind == "automatic":
                require(phase["owner"]["initialized"] and phase["owner"]["poisoned"] is False
                        and phase["owner"]["lock"] == "Held" and len(phase["open_files"]) == 1
                        and "FLOCK" in phase["open_files"][0]["fdinfo"]
                        and "WRITE" in phase["open_files"][0]["fdinfo"]
                        and row["after"]["owner"]["poisoned"] is True
                        and row["after"]["owner"]["lock"] == "Poisoned",
                        "Automatic hook/real mutex poisoning order differs")
            else:
                require(not phase["owner"]["initialized"] and phase["owner"]["poisoned"] is None
                        and phase["owner"]["lock"] == "Uninitialized" and phase["open_files"] == []
                        and not row["after"]["owner"]["initialized"],
                        "Typed clock sampled after owner/File acquisition")
        if kind == "automatic":
            release_assertion(new[0], True)
            require(new[0]["before_clock"]["owner"]["native_context_state"] == 1
                    and new[0]["before_clock"]["owner"]["lock"] == "Held"
                    and new[0]["hooks"][0]["phase"]["owner"]["native_context_state"] == 1,
                    "Native custody ended before the real clock/hook")
            require([row["clock_calls"] for row in old[1:]] == [0, 1, 0]
                    == [row["clock_calls"] for row in new[1:]], "Poisoned followup clock ordering differs")
            for original_row, resource_row in zip(old[1:], new[1:], strict=True):
                require(original_row["outcome"]["kind"] == "error"
                        and original_row["outcome"]["downcasts"]["str"] == "submission owner lock poisoned"
                        and resource_row["outcome"] == {"kind": "resource-error", "error": "Poisoned"}
                        and resource_row["after"]["owner"]["poisoned"] is True
                        and resource_row["release"] is None,
                        "A followup bypassed the same real poisoned custodian")
            require(all(a["filesystem_projection"] == b["filesystem_projection"]
                        for a, b in zip(old, new, strict=True)), "Poisoned history filesystem differs")
        else:
            require(new[0]["release"] is None and new[0]["filesystem"] == {},
                    "Typed pre-owner clock failure acquired native resources")
            require([row["clock_calls"] for row in old[1:]] == [0, 1, 1]
                    == [row["clock_calls"] for row in new[1:]], "Typed recovery clock calls differ")
            for row in new[1:]:
                assert_healthy(row)
            require(all(row["outcome"]["kind"] == "ok" for row in old[1:]),
                    "Unchanged original typed recovery did not complete")
        comparisons[kind] = [{"step": a["step"], "original_outcome": a["outcome"],
            "resource_outcome": b["outcome"], "clock_calls_equal": a["clock_calls"] == b["clock_calls"],
            "complete_filesystem_equal": a["filesystem_projection"] == b["filesystem_projection"],
            "full_submission_compatibility_claim": False} for a, b in zip(old, new, strict=True)]
    ordinary = histories["ordinary"]["native-prerequisite"]
    require([row["clock_calls"] for row in ordinary] == [1, 0, 1, 1], "Ordinary clocks were replayed")
    for row in ordinary:
        assert_healthy(row)
        require(not row["hooks"], "Ordinary resource operation panicked")
        if row["operation"] == "typed":
            require(row["before_clock"]["owner"]["lock"] == "Available"
                    and row["before_clock"]["owner"]["native_context_state"] == 0
                    and row["before_clock"]["open_files"] == [], "Typed valid clock ordering differs")
        elif row["operation"] == "automatic":
            require(row["before_clock"]["owner"]["lock"] == "Held"
                    and row["before_clock"]["owner"]["native_context_state"] == 1
                    and len(row["before_clock"]["open_files"]) == 1, "Automatic valid clock ordering differs")
    failed = histories["open-error"]["native-prerequisite"]
    require(failed[0]["outcome"] == {"kind": "resource-error", "error": "Native(8589934594)"}
            and failed[0]["clock_calls"] == 0 and failed[0]["before_clock"] is None
            and failed[0]["after"]["owner"]["lock"] == "Available"
            and failed[0]["after"]["owner"]["poisoned"] is False
            and failed[0]["after"]["owner"]["native_context_state"] == 0
            and failed[0]["after"]["open_files"] == [] and failed[0]["filesystem"] == {},
            "Actual open error leaked native custody or poisoned the Rust guard")
    for row in failed[1:]:
        assert_healthy(row)
    wide = histories["wide-clock"]["native-prerequisite"]
    require([row["clock_calls"] for row in wide] == [1, 0, 1, 1], "Wide original clock was replayed")
    for row in wide:
        assert_healthy(row, ((1 << 63) - 1) * 1000 + 123)
        require(not row["hooks"], "Valid wide original clock panicked")
    for roles in histories.values():
        for role, rows in roles.items():
            identities = {row["after"]["owner"]["mutex_identity"] for row in rows
                          if row["after"]["owner"]["mutex_identity"] is not None}
            require(len(identities) == 1 and all(row["panic_strategy_unwind"] for row in rows),
                    "History changed its one real Rust mutex/unwind strategy")
            if role == "native-prerequisite":
                require(len({row["after"]["owner"]["native_context"] for row in rows}) == 1,
                        "Resource roles changed the one native context")
    return comparisons


def ownership_controls(output, rustc):
    out = output / "ownership-controls"
    out.mkdir()
    prefix = f'#[path={json.dumps(str(HERE / "rust_boundary.rs"))}] pub mod boundary;\n'
    start = 'let owner=boundary::Owner::global(); let path=std::ffi::CString::new("unused").unwrap(); let pending=owner.raw(&path,None).unwrap(); '
    cases = {
        "clone": (start + "let _copy=pending.clone();", "E0599"),
        "send": (start + "std::thread::scope(|scope| { scope.spawn(move || drop(pending)); });", "E0277"),
        "borrowed_release": (start + "let borrowed=pending.file(); drop(pending); let _=std::os::fd::AsRawFd::as_raw_fd(&borrowed);", "E0505"),
        "forge_owner": ('let _=boundary::Owner { lock:std::sync::OnceLock::new() };', "E0451"),
        "forge_token": ('let lock=std::sync::Mutex::new(()); let _=boundary::Pending { token:std::ptr::NonNull::dangling(), owner:boundary::Owner::global(), release:None, _guard:lock.lock().unwrap(), _thread_affine:std::marker::PhantomData };', "E0451"),
    }
    results = []
    for name, (body, code) in cases.items():
        source = out / (name + ".rs")
        source.write_text(prefix + "pub fn ownership_control(){" + body + "}\n")
        _, stderr = command(out, name, [rustc, "--edition=2021", "--crate-type=lib", "--emit=metadata",
                                     source, "-o", out / (name + ".rmeta")], failed=True)
        require(("error[" + code + "]").encode() in stderr, "Ownership control failed for another reason: " + name)
        results.append({"case": name, "diagnostic": code, "source": identity(source), "rejected": True})
    return results


def qualify(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Evidence belongs outside the source")
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    state = {"schema": "trnm.worker-private-resource-custody-qualification.v3", "status": "INCOMPLETE",
             "scope": "Resource custody, real Rust clock and mutex poisoning prerequisites only",
             "full_submission_compatibility": False, "legacy_entries_use_rust_custodian": False,
             "automatic_replay_append_continuation_implemented": False, "ptrace_used": False,
             "whole_worker_native": False, "production_activation": False,
             "original_body_modified": False, "poison_bit_set_or_cleared": False, "clock_replayed": False}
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
            '[[bin]]\nname="custody_observer"\npath="src/main.rs"\n', 1))
        shutil.copyfile(output / "original/project/Cargo.lock", project / "Cargo.lock")
        suffix = (HERE / "qualification.rs").read_bytes()
        module = ('\n#[path=' + json.dumps(str(HERE / "rust_boundary.rs")) + ']\nmod custody_boundary;\n').encode()
        (project / "src/main.rs").write_bytes(exact + module + suffix)
        save(output / "original-prefix-binding.json", {"prefix": identity(output / "original/reference.rs"),
            "original_declarations": {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
                                      for name, raw in declarations.items()},
            "complete_observer": identity(project / "src/main.rs"), "suffix": identity(HERE / "qualification.rs"),
            "rust_facade": identity(HERE / "rust_boundary.rs"), "catch_inside_rust": True,
            "unchanged_original_clock_called_directly": True, "existing_extern_c_oracle_called_through_panic": False})
        compiler, cargo = (Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo"))
        version, _ = command(output, "rust-version", [compiler, "-Vv"])
        require(("commit-hash: " + RUST_COMMIT + "\n").encode() in version and compiler.parent == cargo.parent,
                "Pinned Rust/Cargo family required")
        cc, cxx = (Path(shutil.which(name)).resolve(strict=True) for name in ("cc", "c++"))
        fixture = output / "libtrnm_clock_fixture.so"
        command(output, "clock-fixture-build", [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
            "-fPIC", "-shared", ROOT / "hia/platform/worker_clock/qualification/clock_fixture.c",
            "-Wl,-soname,libtrnm_clock_fixture.so", "-o", fixture])
        environment = dict(os.environ, CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true")
        target = output / "original/project/target"
        command(output, "observer-build", [cargo, "rustc", "--offline", "--locked", "--release",
            "--manifest-path", project / "Cargo.toml", "--target-dir", target, "--bin", "custody_observer",
            "--", "-Dwarnings", "-L", "native=" + str(output), "-l", "dylib=trnm_clock_fixture",
            "-L", "native=" + str(library.parent), "-l", "dylib=trnm_worker_private_resource_custody_v3",
            "-C", "link-arg=-Wl,-rpath," + str(output), "-C", "link-arg=-Wl,-rpath," + str(library.parent)],
            cwd=project, env=environment, timeout=120)
        executable = output / "custody-observer"
        shutil.copy2(target / "release/custody_observer", executable)
        config = {"seconds": 1_700_000_000, "nanoseconds": 123_456_789}
        for name, task in zip(("initial", *STEPS[1:]), (9000, 9001, 9002, 9003), strict=True):
            worker, result, salt = "clock-worker", "11" * 32, "22" * 32
            config[name] = {"task": task, "worker": worker, "result": result, "salt": salt,
                            "commitment": sha256(f"{task}|{result}|{salt}|{worker}".encode()).hexdigest(),
                            "raw_line": '{"clock_probe":"raw","task_id":9001}'}
        config_path = output / "inputs.json"
        save(config_path, config)
        wide_config = output / "wide-inputs.json"
        save(wide_config, {**config, "seconds": (1 << 63) - 1})
        artifacts = {str(path): identity(path) for path in
                     (library, executable, fixture, config_path, wide_config, compiler, cargo, cc, cxx)}
        save(output / "artifacts-before.json", artifacts)
        histories = {}
        for kind in ("automatic", "typed", "ordinary", "open-error", "wide-clock"):
            histories[kind] = {}
            roles = ("original", "native-prerequisite") if kind in ("automatic", "typed") else ("native-prerequisite",)
            for role in roles:
                histories[kind][role] = history(output / "histories" / kind / role, role, kind,
                                                 executable, fixture, wide_config if kind == "wide-clock" else config_path)
                save(output / "completed-histories.json", histories)
        comparisons = qualify_histories(histories)
        ownership = ownership_controls(output, compiler)
        abi = []
        for label, tool, standard in (("c11", cc, "c11"), ("cxx17", cxx, "c++17")):
            client = output / ("abi-" + label)
            command(output, label + "-build", [tool, "-std=" + standard, "-Wall", "-Wextra", "-Werror", "-O2",
                HERE / "abi_client.c", "-I", HERE, "-L", library.parent, "-ltrnm_worker_private_resource_custody_v3",
                "-Wl,-rpath," + str(library.parent), "-o", client])
            raw, _ = command(output, label + "-run", [client])
            observed = json.loads(raw)
            require(observed == {"status": "PASS", "controls": 7, "resources_acquired": False}, "Native ABI controls differ")
            abi.append({"language": label, "artifact": identity(client), "result": observed})
        release_client = output / "release-consumption-client"
        command(output, "release-consumption-build", [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
            HERE / "release_consumption.c", "-I", HERE, "-L", library.parent, "-ltrnm_worker_private_resource_custody_v3",
            "-Wl,-rpath," + str(library.parent), "-o", release_client])
        release_files = output / "release-consumption-files"
        release_files.mkdir()
        release_raw, _ = command(output, "release-consumption-run", [release_client,
            release_files / "journal", release_files / "replacement"])
        release_control = json.loads(release_raw)
        require(release_control["status"] == "PASS" and release_control["munmap_status"] == ((1 << 32) | 5)
                and release_control["mapping_release_return"] == -5
                and release_control["inactive_release_status"] == ((4 << 32) | 3)
                and release_control["replacement_preserved"] and release_control["native_context_released"]
                and release_control["consumed_mapping_still_present"] and release_control["no_new_privs"]
                and not release_control["ptrace_used"] and not release_control["rust_clock_boundary_executed"],
                "Release consumption control did not observe its exact failure")
        release_control["artifact"] = identity(release_client)
        release_control["filesystem"] = snapshot(release_files, output / "release-consumption-snapshot")
        lint = output / "rust-facade-lint"
        (lint / "src").mkdir(parents=True)
        (lint / "Cargo.toml").write_text('[package]\nname="trnm-private-custody-v3-lint"\nversion="0.0.0"\nedition="2021"\n[workspace]\n')
        (lint / "src/lib.rs").write_text('#[path=' + json.dumps(str(HERE / "rust_boundary.rs")) + ']\npub mod boundary;\n')
        command(output, "facade-lock", [cargo, "generate-lockfile", "--offline", "--manifest-path", lint / "Cargo.toml"], env=environment)
        command(output, "facade-clippy", [cargo, "clippy", "--offline", "--locked", "--all-targets",
            "--manifest-path", lint / "Cargo.toml", "--", "-D", "warnings"], env=environment, timeout=120)
        rustfmt = compiler.parent / "rustfmt"
        command(output, "new-rust-format", [rustfmt, "--edition", "2021", "--check",
            HERE / "rust_boundary.rs", HERE / "qualification.rs"])
        require(artifacts == {name: identity(name) for name in artifacts}, "Qualified artifact/tool changed")
        save(output / "artifacts-after.json", artifacts)
        require(original.fixture_source() == (exact, declarations), "Original functions changed")
        require(sources() == before, "Qualification source changed")
        state.update({"status": "PASS", "head": head.decode().strip(), "source_unchanged": True,
            "histories": histories, "comparisons": comparisons, "ownership_compile_fail_controls": ownership,
            "c_abi_controls": abi, "native": native["artifact"], "native_inspection": native["inspection"],
            "release_consumption_control": release_control,
            "original": original_proof["artifact"], "fresh_processes": 7,
            "real_panic_hook_File_and_guard_observed": True, "native_File_closed_before_rust_guard_drop": True,
            "real_Rust_guard_poisoned_during_actual_unwind": True,
            "same_Rust_custodian_for_three_resource_roles": True,
            "all_clock_calls_match_observed_original_phase_counts": True,
            "original_clock_u128_preserved": True,
            "resource_only_success_does_not_append": True})
    except Exception as error:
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
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("histories", "comparisons", "native_inspection")}, sort_keys=True))
