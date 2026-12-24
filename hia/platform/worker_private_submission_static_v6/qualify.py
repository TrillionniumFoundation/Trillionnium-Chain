"""Qualify the nineteen-object static owner through all three complete safe entries."""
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
import struct
import subprocess
import time
import traceback

from hia.platform.worker_private_manual_submission import original
from hia.platform.worker_private_submission_facade_v6 import compose
from . import build, derive

HERE, ROOT = compose.HERE, build.ROOT
PREFIX = b"TRNM_PRIVATE_FACADE_V6_OBSERVATION "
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


def command(root, name, argv, *, cwd=ROOT, env=None, timeout=30, expected=0):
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
            "exit_code": code, "expected_exit_code": expected, "timed_out": expired, "timeout_seconds": timeout,
            "seconds": time.monotonic() - started, "source_unchanged": before == after,
            "stdout": identity(out / "stdout.raw"), "stderr": identity(out / "stderr.raw")})
    require(before == after and not expired, "Command source changed or timed out: " + name)
    require(code == expected, "Retained command failed: " + name)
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


def manual_history(output, role, case, executable, fixture, config, seed=None, second=None):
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


def compare_pair(case, old, new, config):
    require(len(old) == len(new) == (4 if config["followups"] else 1),
            "Complete facade history roster differs")
    for left, right in zip(old, new, strict=True):
        require(left["outcome"] == right["outcome"], "Original owned result/error differs: " + case)
        require(right["outcome"]["kind"] != "boundary-refusal", "Qualified operation was refused by its facade")
        require(left["clock_calls"] == right["clock_calls"], "Original per-call clock count differs: " + case)
        require(left["filesystem_projection"] == right["filesystem_projection"],
                "Complete journal bytes/metadata differ: " + case)
        require(left["after"]["open_files"] == right["after"]["open_files"] == [],
                "Complete safe entry leaked its retained File")
        for key in ("lock", "poisoned", "initialized"):
            require(left["after"]["owner"][key] == right["after"]["owner"][key],
                    "Actual Rust custodian differs after complete safe entry")
        require(right["after"]["owner"]["native_context_state"] == 0,
                "Complete safe entry retained its native context")
        require(right["entry_scope"] == "complete-safe-facade-v6", "Observer bypassed the safe entry")
    operation = config["operation"]
    if case.endswith("clock-error"):
        for side in (old, new):
            first = side[0]
            require(first["outcome"]["kind"] == "panic" and first["outcome"]["payload_type"] == "String"
                    and first["clock_calls"] == 1 and len(first["hooks"]) == 1,
                    "Clock error did not reach the actual original Rust panic")
            hook = first["hooks"][0]["phase"]
            require(hook["panicking"] is True, "Hook did not observe actual Rust unwinding")
            if operation == "typed":
                require(hook["owner"]["lock"] == "Uninitialized" and hook["owner"]["poisoned"] is None
                        and hook["open_files"] == [] and first["filesystem_projection"] == {},
                        "Typed clock moved after parent/File/guard acquisition")
                require(all(row["outcome"]["kind"] == "ok" for row in side[1:]),
                        "Typed pre-lock panic changed later complete operations")
                expected_clocks = [0, 1, 1]
            else:
                require(hook["owner"]["lock"] == "Held" and hook["owner"]["poisoned"] is False
                        and len(hook["open_files"]) == 1 and "FLOCK" in hook["open_files"][0]["fdinfo"]
                        and first["after"]["owner"]["poisoned"] is True,
                        "Automatic clock panic lost its actual File/guard lifetime")
                require(all(row["outcome"]["downcasts"]["str"] == "submission owner lock poisoned"
                            for row in side[1:]), "Complete followups bypassed the same poisoned custodian")
                expected_clocks = [0, 1, 0]
            require([row["clock_calls"] for row in side[1:]] == expected_clocks,
                    "Complete followup clock order differs")
            identities = [row["after"]["owner"]["mutex_identity"] for row in side[1:]]
            require(len(set(identities)) == 1 and identities[0] is not None,
                    "The three complete safe entries did not share one actual mutex")
    elif case == "mixed-success":
        for side in (old, new):
            require(all(row["outcome"]["kind"] == "ok" for row in side)
                    and [row["clock_calls"] for row in side] == [1, 0, 1, 1],
                    "Mixed shared-journal complete operations differ")
            require(len({row["after"]["owner"]["mutex_identity"] for row in side}) == 1,
                    "Mixed operations did not use one real custodian")
            require(len(side[0]["filesystem_projection"]) == len(side[-1]["filesystem_projection"]) == 1,
                    "Mixed complete operations did not use the same journal")
    else:
        expected = (0 if operation == "raw" else 1 if operation == "typed" else
                    0 if case == "retained" or new[0]["outcome"]["kind"] == "error" else 1)
        require(old[0]["clock_calls"] == new[0]["clock_calls"] == expected,
                "Raw/typed/automatic clock contract differs")
    return {"status": "PASS", "complete_original_pairs": len(old),
            "actual_error_value_clock_filesystem_equal": True,
            "all_native_calls_use_public_safe_entries": True,
            "whole_allocator_equivalence": False}


def caller_controls(output, project, modules, cargo, target, environment):
    out = output / "caller-controls"
    (out / "project/src").mkdir(parents=True)
    crate = out / "project"
    marker = '[lib]\ncrate-type=["cdylib"]\n'
    (crate / "Cargo.toml").write_text(original.MANIFEST.replace(marker,
        '[[bin]]\nname="facade_caller_control"\npath="src/main.rs"\n', 1))
    shutil.copyfile(project / "Cargo.lock", crate / "Cargo.lock")
    cases = {
        "forge-refusal": ('fn bad(e: private_submission_facade::RefusedPrivateEntry) { '
                          'let _=private_submission_facade::RefusedPrivateEntry { ..e }; }', "E0451"),
        "captured-clock": ('fn bad(p: &std::path::Path, s: private_owner::TypedSubmission<\'_>, n:u128) { '
                           'let _=private_submission_facade::append_typed(p,s,||n); }', "E0308"),
        "discard-refusal-layer": ('fn bad(p:&std::path::Path) { let _:anyhow::Result<()>='
                                  'private_submission_facade::append_raw(p,"{}"); }', "E0308"),
    }
    results = []
    for name, (body, expected) in cases.items():
        source = modules + (body + '\nfn main() {}\n').encode()
        path = out / (name + '.rs')
        path.write_bytes(source)
        (crate / 'src/main.rs').write_bytes(source)
        _, stderr = command(out, name, [cargo, 'check', '--offline', '--locked',
            '--manifest-path', crate / 'Cargo.toml', '--target-dir', target,
            '--bin', 'facade_caller_control'], env=environment, timeout=120, expected=101)
        require(('error[' + expected + ']').encode() in stderr,
                "Caller rejection had another cause: " + name)
        results.append({'case': name, 'diagnostic': expected, 'rejected': True, 'source': identity(path)})
    return results



def static_link_args(output, archive):
    return ["-L", "native=" + str(output), "-l", "dylib=trnm_continuation_fixture",
            "-C", "link-arg=-Wl,--whole-archive," + str(archive) + ",--no-whole-archive",
            "-C", "link-arg=-Wl,--no-gc-sections",
            "-C", "link-arg=-Wl,-T," + str(archive.parent / "owner_sections.ld"),
            "-C", "link-arg=-Wl,-z,noexecstack,-z,relro,-z,now",
            "-C", "link-arg=-Wl,-rpath," + str(output)]


def validate_needed(needed):
    fixture = "libtrnm_continuation_fixture.so"
    runtime = {"libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2", "libm.so.6"}
    require(len(needed) == len(set(needed)) and needed.count(fixture) == 1
            and {"libc.so.6", "libgcc_s.so.1"} <= set(needed)
            and set(needed) <= runtime | {fixture},
            "Static observer has an undeclared dependency or no exact clock fixture")
    return tuple(needed)


def dynamic_names(path, tag):
    _, sections, _, string = build.elf(Path(path).read_bytes())
    return [string(sections[".dynstr"]["data"], value)
            for current, value in struct.iter_unpack("<QQ", sections[".dynamic"]["data"])
            if current == tag]


def inspect_static_observer(executable, archive, fixture):
    directory = archive.parent
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    require(manifest["status"] == "PASS" and len(manifest["members"]) == 19
            and len(manifest["member_order"]) == 19 and len(set(manifest["public"])) == 23
            and manifest["public"] == list(build.PUBLIC)
            and len(manifest["genuine_hia_objects"]) == 11,
            "Static qualification requires the complete 19/23/11 product")
    dynamic = directory / "native/libtrnm_worker_private_manual_continuation_v4.so"
    require(identity(dynamic) == manifest["dynamic_reference"], "Dynamic construction reference changed")
    require(fixture.name == "libtrnm_continuation_fixture.so"
            and dynamic_names(fixture, 14) == [fixture.name]
            and set(dynamic_names(fixture, 1)) <= {"libc.so.6", "ld-linux-x86-64.so.2"},
            "Qualification fixture has an unexpected SONAME or dependency")
    needed = validate_needed(dynamic_names(executable, 1))
    inspection = build.inspect_consumer(executable, directory, expected_needed=needed,
                                        expected_runpaths=(str(fixture.parent),))
    require(len(inspection["public"]) == 23 and len(inspection["genuine_hia_text"]) == 11
            and inspection["native_private_dso_loaded"] is False,
            "Complete static observer image was not inspected")
    return {**inspection, "static_manifest": identity(directory / "static-owner.json"),
            "archive": identity(archive), "archive_members": 19, "qualification_fixture": identity(fixture),
            "host_dependencies_independently_restricted": True,
            "dynamic_reference_linked": False}


def poison_allocator_control(output, project, modules, exact, compiler, cargo, target, environment, library, fixture):
    source = project / "src/poison.rs"
    source.write_bytes(exact + modules + (HERE / "poison_observation.rs").read_bytes())
    with (project / "Cargo.toml").open("a") as stream:
        stream.write('\n[[bin]]\nname="poison_guard_observer"\npath="src/poison.rs"\n')
    command(output, "poison-observer-build", [cargo, "rustc", "--offline", "--locked", "--release",
        "--manifest-path", project / "Cargo.toml", "--target-dir", target, "--bin", "poison_guard_observer", "--", "-Dwarnings",
        *static_link_args(output, library)],
        env=environment, timeout=120)
    executable = output / "poison-guard-observer"
    shutil.copy2(target / "release/poison_guard_observer", executable)
    inspection = inspect_static_observer(executable, library, fixture)
    save(output / "static-poison-observer-inspection.json", inspection)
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
    require(inspect_static_observer(executable, library, fixture) == inspection,
            "Static poison observer changed during the actual guard observation")
    result["static_inspection"] = inspection
    save(output / "poison-allocation-observation.json", result)
    return result


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(output / "source-before.json", before)
    state = {"schema": "trnm.worker-private-submission-static-qualification.v6", "status": "INCOMPLETE",
             "scope": "Three complete safe entries, one actual Rust custodian, and nineteen static native objects",
             "native_private_shared_object_linked": False, "static_native_objects": 19,
             "whole_worker_native": False, "production_activation": False, "legacy_entries_use_rust_custodian": False,
             "ptrace_used": False, "clock_replayed": False, "original_body_modified": False,
             "arbitrary_allocation_panic_equivalence": False, "complete_raw_typed_v4_operations": True, "legacy_v3_timing_observation_preserved": True}
    try:
        derivation = derive.verify()
        save(output / "qualifier-derivation.json", derivation)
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
        modules = compose.modules(parent)
        suffix = (HERE / "qualification.rs").read_bytes()
        (project / "src/main.rs").write_bytes(exact + modules + suffix)
        save(output / "original-prefix-binding.json", {"prefix": identity(output / "original/reference.rs"),
            "declarations": {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest()} for name, raw in declarations.items()},
            "complete_observer": identity(project / "src/main.rs"), "suffix": identity(HERE / "qualification.rs"),
            "custody_parent": identity(parent), "facade": identity(HERE / "entry.rs"),
            "public_safe_entry_only": True, "no_pending_or_factory_calls_in_observer": True,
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
            *static_link_args(output, library)],
            cwd=project, env=environment, timeout=120)
        executable = output / "continuation-observer"
        shutil.copy2(target / "release/continuation_observer", executable)
        inspection = inspect_static_observer(executable, library, fixture)
        save(output / "static-observer-inspection.json", inspection)
        base = {"seconds": 1_700_000_000, "nanoseconds": 123_456_789, "path": "initial.log", "errno_fault": 0,
                "operation": "automatic", "followups": False, "shared_history": False}
        for name, task in zip(STEPS, (9000, 9001, 9002, 9003), strict=True):
            worker, result, salt = "continuation-worker", "11" * 32, "22" * 32
            base[name] = {"task": task, "worker": worker, "result": result, "salt": salt,
                "commitment": sha256(f"{task}|{result}|{salt}|{worker}".encode()).hexdigest(),
                "raw_line": '{"continuation_probe":"raw","task_id":9001}'}
        save(output / "inputs.json", base)
        artifacts = {str(path): identity(path) for path in (library, executable, fixture, compiler, cargo, cc, cxx,
            library.parent / "static-owner.json", library.parent / "owner_sections.ld",
            library.parent / "native/libtrnm_worker_private_manual_continuation_v4.so",
            *(library.parent / "objects" / name for name in native["member_order"]))}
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
        common = ("new", "existing", "empty-row", "non-utf8-history", "incomplete", "private-permissions", "readonly",
                  "parent-file", "path-nul", "symlink", "hardlink", "directory", "initial-capacity", "flock-error", "metadata-error")
        manual_cases = [(role + "-" + kind, role, kind) for role in ("raw", "typed") for kind in common]
        manual_cases += [("raw-" + kind, "raw", kind) for kind in ("empty", "line-lf", "line-cr", "nul-unicode", "exact-capacity")]
        manual_cases += [("typed-" + kind, "typed", kind) for kind in ("empty", "nul-unicode", "wide-clock", "pre-epoch", "exact-capacity")]
        manual_seed = None
        for case, operation, kind in manual_cases:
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
            pair = histories[case] = {}
            for role in ("original", "native-continuation"):
                pair[role] = manual_history(output / "histories" / case / role, role, case, executable, fixture, config, manual_seed)
                save(output / "completed-histories.json", histories)
            comparisons[case] = compare_pair(case, pair["original"], pair["native-continuation"], config)
            save(output / "completed-comparisons.json", comparisons)
            if case == "typed-new":
                manual_seed = (output / "histories" / case / "original/filesystem/initial.log").read_bytes()
        ownership = caller_controls(output, project, modules, cargo, target, environment)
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
            HERE / "entry.rs", HERE / "qualification.rs", HERE / "poison_observation.rs"])
        require(artifacts == {name: identity(name) for name in artifacts}, "Qualified artifact/tool changed")
        save(output / "artifacts-after.json", artifacts)
        require(original.fixture_source() == (exact, declarations), "Original functions changed")
        require(sources() == before, "Qualification source changed")
        require(inspect_static_observer(executable, library, fixture) == inspection,
                "Static observer changed during the full original-function matrix")
        require(len(histories) == 68 and sum(len(pair["original"]) for pair in histories.values()) == 77
                and len(ownership) == 3, "Frozen complete qualification coverage changed")
        state.update({"status": "PASS", "head": head.decode().strip(), "source_unchanged": True,
            "histories": histories, "comparisons": comparisons, "native": native["archive"],
            "native_inspection": inspection, "original": original_proof["artifact"],
            "static_manifest": identity(library.parent / "static-owner.json"),
            "qualifier_derivation": derivation, "public_entries": 23, "genuine_hia_bodies": 11,
            "fresh_processes": len(histories) * 2, "paired_histories": len(histories),
            "complete_original_function_pairs": sum(len(pair["original"]) for pair in histories.values()),
            "all_three_new_operations_share_actual_custodian": True,
            "selected_automatic_poison_factory_timing_observed": True,
            "actual_poison_guard_factory_observation": allocator,
            "genuine_business_errors_returned_without_wrapper": True,
            "internal_factories_borrow_actual_live_pending": True,
            "genuine_hia_replay_hash_record_append_executed": True,
            "original_clock_u128_preserved": True, "retained_success_uses_zero_clock": True,
            "caller_compile_fail_controls": ownership, "native_protocol_changed": False})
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
