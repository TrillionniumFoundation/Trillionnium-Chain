"""Qualify the HIA pull-task display at the real Worker CLI entry point.

Opt-in locked builds use three independent physical copies of the immutable
Rust oracle. Only the candidate copies' stdout formatter is switched. The
retained Worker owns the lock, checked increment, persistence and errors.
No submission or production route is enabled.
"""
from hashlib import sha1, sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

from hia.platform.auth_delta_candidate import verify_dual_source as frozen
from hia.platform.auth_delta_candidate.run_signed_h1 import toolchain
from hia.tests.check_worker_workflow_display_cli import ENTRY_PINS, bound, compile_binary
from hia.tests.test_worker_workflow_pull_task_line import SOURCE, WORKFLOW
from hia.tools.toolchain import build_native

SOURCE_SHA256 = "a211f1762159fd4d87e72b2a4a3db9de8a0821460b28360328c82a0fe2e0ccd7"
OBJECTS = {
    "direct": "3eeb296f76eff95ab9fc05f7e170509bb5e4301e36de400eccdf6139f0855738",
    "selfhost": "be1e693de48cbc7888b8000333c0084da3cc7680e0a793d9b9cb78125fe865a0",
}
ANCHOR = b'    println!("[agent] pulled task_id={}", task_id);'
REPLACEMENT = b'    print!("{}", private_pull_task_line(task_id));'
WRAPPER = br"""
unsafe extern "C" {
    #[link_name = "f0"]
    fn private_pull_line_abi(input: *const u8, input_len: usize,
                             output: *mut u8, output_len: usize,
                             scratch: *mut u8, scratch_len: usize) -> SCALAR;
}

fn private_pull_task_line(task_id: u64) -> String {
    let frame = task_id.to_le_bytes();
    let mut output = [0xa5u8; 55];
    let mut scratch = [0x9cu8; 17];
    // SAFETY: the linked object has the reviewed ABI, takes disjoint live
    // slices, retains no pointer, and admits exactly this eight-byte frame.
    let count = unsafe {
        private_pull_line_abi(frame.as_ptr(), frame.len(), output.as_mut_ptr(),
                               output.len(), scratch.as_mut_ptr(), scratch.len())
    } as usize;
    assert!((25..=44).contains(&count));
    assert!(output[count..].iter().all(|&byte| byte == 0xa5));
    assert_eq!(scratch, [0x9c; 17]);
    String::from_utf8(output[..count].to_vec()).unwrap()
}
"""


def prepare(root, archive, inventory, mode):
    root.mkdir(mode=0o700)
    with tarfile.open(fileobj=BytesIO(archive), mode="r:") as tar:
        tar.extractall(root, filter="data")
    frozen.physical(root, inventory)
    bound(sha256((root / "trillionnium/Cargo.lock").read_bytes()).hexdigest() == frozen.LOCK,
          "Wrong frozen Cargo lock")
    target = root / WORKFLOW
    for name, digest in ENTRY_PINS.items():
        bound(sha256(target.with_name(name).read_bytes()).hexdigest() == digest,
              "Wrong frozen Worker entry: " + name)
    if mode == "original":
        return inventory
    raw = target.read_bytes()
    bound(raw.count(ANCHOR) == 1 and REPLACEMENT not in raw and b"private_pull_task_line" not in raw,
          "Wrong frozen pull-task display site")
    edited = raw.replace(ANCHOR, REPLACEMENT, 1)
    bound(edited.replace(REPLACEMENT, ANCHOR, 1) == raw, "Non-display source difference")
    edited += WRAPPER.replace(b"SCALAR", b"u64" if mode == "direct" else b"u32")
    target.write_bytes(edited)
    blob = sha1(f"blob {len(edited)}\0".encode() + edited, usedforsecurity=False).hexdigest()
    physical = {**inventory, WORKFLOW: (inventory[WORKFLOW][0], blob)}
    frozen.physical(root, physical)
    return physical


def native_object(root, mode, env):
    if mode == "original":
        return None, None
    obj = root / "pull-task.o"
    options = {} if mode == "direct" else {
        "compiler": env["HIA_NATIVE_COMPILER"],
        "compiler_sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54",
    }
    receipt, _ = build_native(SOURCE, obj, byte_exports=("f0",), backend=mode,
                              kind="object", **options)
    digest = sha256(obj.read_bytes()).hexdigest()
    bound(digest == OBJECTS[mode] and receipt["exports"] == ["f0"] and
          receipt["chain_migration"]["source_sha256"] == SOURCE_SHA256,
          "Wrong fixed pull-line object or ABI")
    return obj, digest


def scenarios(binary, root, env):
    top = 2**64 - 1
    cases = [
        ("fresh", None, 1001, None),
        ("one", b'{"last_task_id": 0}', 1, None),
        ("carry", b'{"last_task_id": 9999}', 10000, None),
        ("high-bit", b'{"last_task_id": 9223372036854775807}', 2**63, None),
        ("max", b'{"last_task_id": 18446744073709551614}', top, None),
        ("exhausted", b'{"last_task_id": 18446744073709551615}', None,
         b"worker task identity exhausted"),
        ("oversized", b" " * 4097, None, b"worker task state byte capacity"),
        ("invalid-json", b'{"last_task_id": ]}', None, b"expected value"),
    ]
    rows = []
    for name, initial, task, error in cases:
        folder = root / name
        folder.mkdir(mode=0o700)
        state = folder / "state.json"
        lock = folder / ".state.json.snapshot.lock"
        if initial is not None:
            state.write_bytes(initial)
        result = subprocess.run([binary, "pull-task", "--state", "state.json"], cwd=folder,
                                env=env, capture_output=True, timeout=10)
        after = state.read_bytes()
        bound(set(folder.iterdir()) == {state, lock} and lock.read_bytes() == b"",
              "Unexpected pull-task filesystem effects")
        if task is None:
            bound(result.returncode == 1 and not result.stdout and error in result.stderr and
                  after == initial, "Original state error/result contract changed")
        else:
            expected_state = ('{\n  "last_task_id": %d\n}\n' % task).encode()
            bound(result.returncode == 0 and not result.stderr and after == expected_state and
                  result.stdout == f"[agent] pulled task_id={task}\n".encode(),
                  "Original pull-task stdout/state contract changed")
        rows.append((name, result.returncode, result.stdout.hex(), result.stderr.hex(), after.hex()))
    return rows


def main():
    bound(frozen.git_oid(frozen.ORACLE + ":trillionnium") == frozen.RUST and
          frozen.git_oid(frozen.ORACLE + ":config/pon") == frozen.PON, "Wrong frozen source anchors")
    inventory = frozen.expected(frozen.ORACLE)
    archive = frozen.git("archive", "--format=tar", frozen.ORACLE, *frozen.ROOTS)
    cargo, compile_env, run_env = toolchain()
    run_env = {key: value for key, value in run_env.items() if not key.startswith("TRNM_")}
    run_env["PATH"] = ""
    with tempfile.TemporaryDirectory(prefix="trnm-worker-pull-cli-") as td:
        root = Path(td)
        results, expected = {}, None
        for mode in ("original", "direct", "selfhost"):
            profile = root / mode
            profile.mkdir(mode=0o700)
            source_root = profile / "source"
            footprint = prepare(source_root, archive, inventory, mode)
            obj, obj_sha = native_object(profile, mode, compile_env)
            binary = compile_binary(cargo, compile_env, source_root, root / "target", obj)
            binary_sha = sha256(binary.read_bytes()).hexdigest()
            rows = scenarios(binary, profile, run_env)
            frozen.physical(source_root, footprint)
            bound(sha256(binary.read_bytes()).hexdigest() == binary_sha and
                  (obj is None or sha256(obj.read_bytes()).hexdigest() == obj_sha), "Profile image drift")
            if expected is None:
                expected = rows
            bound(rows == expected, "Pull-task ordinary CLI output/state differs from frozen original")
            results[mode] = {"binary_sha256": binary_sha, "object_sha256": obj_sha,
                             "successes": 5, "refusals": 3, "transcript_sha256":
                             sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()}
        print(json.dumps({"original": frozen.ORACLE, "profiles": results,
                          "submission": False, "production": False}, sort_keys=True))


if __name__ == "__main__":
    main()
