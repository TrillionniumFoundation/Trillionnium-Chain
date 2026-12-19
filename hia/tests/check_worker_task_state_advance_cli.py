"""Exercise native increment and durable CLI publication in isolated Worker builds."""
from concurrent.futures import ThreadPoolExecutor
import fcntl
from hashlib import sha1, sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

from hia.platform.auth_delta_candidate import verify_dual_source as frozen
from hia.platform.auth_delta_candidate.run_signed_h1 import toolchain
from hia.tests.check_worker_workflow_display_cli import (
    ENTRY_PINS, WORKFLOW, bound, compile_binary, run_scenarios,
)
from hia.tests.check_worker_workflow_pull_task_cli import scenarios
from hia.tests.test_worker_task_state_advance import SOURCE, encoded
from hia.tools.toolchain import build_native


OBJECTS = {
    "direct": "9ecc6ea3380b8076b1f9e0890c6ccee6dcb842862f21eaaa986dc383bc63a908",
    "selfhost": "637bd44ab83cb0282a91781e87c511b8c4e53ba61b0630dfb793288f97911579",
}
SOURCE_SHA = "c2d98be27ead133f92716cbab7ecb4cc00626e2cc4b3143e5d4423500b38fbd9"
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
JOURNAL = str(Path(WORKFLOW).with_name("worker_journal.rs"))
PARSE_BINDING = b"    let mut state = match open_regular(path, false, false) {"
CANDIDATE_BINDING = b"    let state = match open_regular(path, false, false) {"
ANCHOR = br"""    state.last_task_id = state
        .last_task_id
        .checked_add(1)
        .ok_or_else(|| anyhow!("worker task identity exhausted"))?;
    let mut bytes = serde_json::to_vec_pretty(&state)?;
    bytes.push(b'\n');
    atomic_write(path, &bytes)?;
    Ok(state.last_task_id)"""
REPLACEMENT = b"""    let (task_id, bytes, count) = private_advance_task_state(state.last_task_id)?;
    atomic_write(path, &bytes[8..count])?;
    Ok(task_id)"""
WRAPPER = br"""
unsafe extern "C" {
    #[link_name = "f0"]
    fn private_worker_state_abi(input: *const u8, input_len: usize,
                                output: *mut u8, output_len: usize,
                                scratch: *mut u8, scratch_len: usize) -> SCALAR;
}

fn private_advance_task_state(old: u64) -> Result<(u64, [u8; 51], usize)> {
    let frame = old.to_le_bytes();
    let mut output = [0xa5; 51];
    let mut scratch = [0x9c; 17];
    // SAFETY: the exact object is pinned by the build harness, the arrays are
    // live and disjoint for the duration of the call, and no pointer escapes.
    let count = unsafe {
        private_worker_state_abi(frame.as_ptr(), frame.len(), output.as_mut_ptr(),
                                 output.len(), scratch.as_mut_ptr(), scratch.len())
    } as usize;
    if count == 0xfffffffd {
        return Err(anyhow!("worker task identity exhausted"));
    }
    ensure!(
        (32..=51).contains(&count) && scratch == [0x9c; 17]
            && output[count..].iter().all(|&byte| byte == 0xa5),
        "invalid native worker task state output"
    );
    let task_id = u64::from_le_bytes(output[..8].try_into()?);
    Ok((task_id, output, count))
}
"""


def prepare(root, archive, inventory, mode):
    root.mkdir(mode=0o700)
    with tarfile.open(fileobj=BytesIO(archive), mode="r:") as tar:
        tar.extractall(root, filter="data")
    frozen.physical(root, inventory)
    bound(sha256((root / "trillionnium/Cargo.lock").read_bytes()).hexdigest() == frozen.LOCK,
          "Wrong frozen Cargo lock")
    journal = root / JOURNAL
    for name, digest in ENTRY_PINS.items():
        bound(sha256(journal.with_name(name).read_bytes()).hexdigest() == digest,
              "Wrong frozen Worker entry: " + name)
    if mode == "original":
        return inventory
    raw = journal.read_bytes()
    bound(raw.count(ANCHOR) == 1 and raw.count(PARSE_BINDING) == 1
          and REPLACEMENT not in raw and CANDIDATE_BINDING not in raw,
          "Wrong frozen task state advancement site")
    edited = raw.replace(PARSE_BINDING, CANDIDATE_BINDING).replace(ANCHOR, REPLACEMENT)
    bound(edited.replace(REPLACEMENT, ANCHOR).replace(CANDIDATE_BINDING, PARSE_BINDING) == raw,
          "Other Worker source would change")
    edited += WRAPPER.replace(b"SCALAR", b"u64" if mode == "direct" else b"u32")
    journal.write_bytes(edited)
    blob = sha1(f"blob {len(edited)}\0".encode() + edited, usedforsecurity=False).hexdigest()
    footprint = {**inventory, JOURNAL: (inventory[JOURNAL][0], blob)}
    frozen.physical(root, footprint)
    return footprint


def native_object(root, mode, env):
    if mode == "original":
        return None, None
    obj = root / "task-state-advance.o"
    opts = {} if mode == "direct" else {
        "compiler": env["HIA_NATIVE_COMPILER"], "compiler_sha256": COMPILER_SHA,
    }
    receipt, _ = build_native(SOURCE, obj, backend=mode, byte_exports=("f0",), kind="object", **opts)
    digest = sha256(obj.read_bytes()).hexdigest()
    bound(digest == OBJECTS[mode] and receipt["exports"] == ["f0"]
          and receipt["chain_migration"]["source_sha256"] == SOURCE_SHA,
          "Wrong task advancement source, ABI or pinned image")
    return obj, digest


def precedence_and_inode(binary, profile, env):
    fixtures = (
        ("exact-capacity", b'{"last_task_id": 999}' + b" " * (4096 - 21), 1000, b""),
        ("oversized-exhausted", b'{"last_task_id":18446744073709551615}' + b" " * 4096,
         None, b"worker task state byte capacity"),
        ("duplicate-exhausted", b'{"last_task_id":18446744073709551615,"last_task_id":1}',
         None, b"duplicate field"),
        ("exact-exhausted", b'{"last_task_id":18446744073709551615}',
         None, b"worker task identity exhausted"),
    )
    bound(len(fixtures[0][1]) == 4096, "Wrong fixture capacity")
    observations = []
    for name, initial, advanced, error in fixtures:
        folder = profile / name
        folder.mkdir(mode=0o700)
        state = folder / "state.json"
        lock = folder / ".state.json.snapshot.lock"
        state.write_bytes(initial)
        state.chmod(0o644)
        lock.touch(mode=0o600, exist_ok=False)
        saved_stat, lock_stat = state.stat(), lock.stat()
        result = subprocess.run([binary, "pull-task", "--state", state], cwd=folder,
                                env=env, capture_output=True, timeout=10)
        final = state.stat()
        held = lock.stat()
        bound((held.st_dev, held.st_ino) == (lock_stat.st_dev, lock_stat.st_ino)
              and lock.read_bytes() == b"" and set(folder.iterdir()) == {state, lock},
              "Lock inode or file roster changed")
        if advanced is None:
            bound(result.returncode == 1 and result.stdout == b"" and error in result.stderr
                  and (final.st_dev, final.st_ino) == (saved_stat.st_dev, saved_stat.st_ino)
                  and final.st_mode & 0o777 == 0o644 and state.read_bytes() == initial,
                  "Input/identity precedence or refusal changed the original file")
        else:
            bound(result.returncode == 0 and result.stderr == b""
                  and result.stdout == f"[agent] pulled task_id={advanced}\n".encode()
                  and (final.st_dev, final.st_ino) != (saved_stat.st_dev, saved_stat.st_ino)
                  and final.st_mode & 0o777 == 0o600 and state.read_bytes() == encoded(advanced)[8:],
                  "Exact capacity or durable atomic replacement changed")
        observations.append((name, result.returncode, result.stdout.hex(), result.stderr.hex(),
                             final.st_mode & 0o777, sha256(state.read_bytes()).hexdigest()))
    return observations


def concurrency_and_cold(binary, directory, env):
    directory.mkdir(mode=0o700)
    state = directory / "state.json"
    lock = directory / ".state.json.snapshot.lock"
    lock.touch(mode=0o600, exist_ok=False)
    lock_initial = lock.stat()

    def pull():
        result = subprocess.run([binary, "pull-task", "--state", state],
                                cwd=directory, env=env, capture_output=True, timeout=10, check=True)
        bound(not result.stderr, "Unexpected Worker stderr")
        return result.stdout

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = sorted(pool.map(lambda _: pull(), range(8)))
    expected = [f"[agent] pulled task_id={i}\n".encode() for i in range(1001, 1009)]
    bound(results == expected and state.read_bytes() == encoded(1008)[8:],
          "Worker lost or duplicated a task ID")
    cold = pull()
    durable = state.read_bytes()
    bound(cold == b"[agent] pulled task_id=1009\n" and durable == encoded(1009)[8:],
          "Fresh Worker process disagrees with durable ID")
    lock_final = lock.stat()
    bound(set(directory.iterdir()) == {state, lock} and lock.read_bytes() == b""
          and (lock_final.st_dev, lock_final.st_ino) == (lock_initial.st_dev, lock_initial.st_ino)
          and state.stat().st_mode & 0o777 == 0o600, "Unexpected durable Worker effects")
    return [line.hex() for line in results], cold.hex(), durable.hex()


def held_lock_refusal(binary, directory, env):
    directory.mkdir(mode=0o700)
    state = directory / "state.json"
    lock = directory / ".state.json.snapshot.lock"
    prior = b'{"last_task_id":18446744073709551615}'
    state.write_bytes(prior)
    before = state.stat()
    with lock.open("xb") as guard:
        held = lock.stat()
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = subprocess.run([binary, "pull-task", "--state", state], cwd=directory,
                                env=env, capture_output=True, timeout=10)
        after = state.stat()
        named = lock.stat()
        bound(result.returncode == 1 and result.stdout == b""
              and b"worker journal lock deadline" in result.stderr
              and (after.st_dev, after.st_ino) == (before.st_dev, before.st_ino)
              and state.read_bytes() == prior and (named.st_dev, named.st_ino) == (held.st_dev, held.st_ino)
              and set(directory.iterdir()) == {state, lock} and lock.read_bytes() == b"",
              "Held sidecar did not forbid the transition before state advancement")
    return result.returncode, result.stdout.hex(), result.stderr.hex(), prior.hex()


def main():
    bound(frozen.git_oid(frozen.ORACLE + ":trillionnium") == frozen.RUST
          and frozen.git_oid(frozen.ORACLE + ":config/pon") == frozen.PON, "Wrong oracle anchors")
    inventory = frozen.expected(frozen.ORACLE)
    archive = frozen.git("archive", "--format=tar", frozen.ORACLE, *frozen.ROOTS)
    cargo, compile_env, runtime = toolchain()
    run_env = {key: value for key, value in runtime.items() if not key.startswith("TRNM_")}
    run_env["PATH"] = ""
    with tempfile.TemporaryDirectory(prefix="trnm-worker-task-state-") as td:
        root = Path(td)
        results, expected = {}, None
        for mode in ("original", "direct", "selfhost"):
            profile = root / mode
            profile.mkdir(mode=0o700)
            source = profile / "source"
            footprint = prepare(source, archive, inventory, mode)
            obj, obj_sha = native_object(profile, mode, compile_env)
            binary = compile_binary(cargo, compile_env, source, root / "target", obj)
            binary_sha = sha256(binary.read_bytes()).hexdigest()
            rows = (scenarios(binary, profile, run_env),
                    run_scenarios(binary, profile / "run-once", run_env),
                    concurrency_and_cold(binary, profile / "parallel", run_env),
                    precedence_and_inode(binary, profile, run_env),
                    held_lock_refusal(binary, profile / "held-lock", run_env))
            frozen.physical(source, footprint)
            bound(sha256(binary.read_bytes()).hexdigest() == binary_sha
                  and (obj is None or sha256(obj.read_bytes()).hexdigest() == obj_sha), "Image drift")
            if expected is None:
                expected = rows
            bound(rows == expected, "Original and HIA Worker task-state transcripts differ")
            results[mode] = {"sha256": binary_sha, "native_object_sha256": obj_sha,
                             "pull_task": 8, "run_once": 3, "parallel_and_cold": 9,
                             "precedence_and_inode": 4, "held_lock_refusal": 1,
                             "journal_blob": footprint[JOURNAL][1],
                             "transcript_sha256": sha256(json.dumps(rows).encode()).hexdigest()}
        print(json.dumps({"oracle": frozen.ORACLE, "profiles": results,
                          "submission": False, "production": False,
                          "atomic_write_uses_native_json_bytes": True,
                          "locked_parsing_precedes_native": True,
                          "original_source_unchanged": True}, sort_keys=True))


if __name__ == "__main__":
    main()
