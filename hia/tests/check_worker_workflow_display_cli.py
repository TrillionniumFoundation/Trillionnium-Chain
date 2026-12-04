"""Opt-in run-once display qualification; never submits or opens a network connection."""
from hashlib import sha1, sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

from hia.platform.auth_delta_candidate import verify_dual_source as frozen
from hia.platform.auth_delta_candidate.run_signed_h1 import check_cargo_context, toolchain
from hia.tools.toolchain import build_native
from hia.tests.test_worker_workflow_display_token import ORIGINAL, ROOT, SOURCE, TAG


WORKFLOW = ORIGINAL.relative_to(ROOT).as_posix()
MAIN = WORKFLOW.removesuffix("workflow_ops.rs") + "main.rs"
# Original f7dc archive contract, independent of the live formatter oracle.
FROZEN_WORKFLOW_OPS_SHA = "7ba87d4412526c859e49357875fe40e323c2ca20e9745cc3995d2a78d07dee20"
ENTRY_PINS = {
    "cli.rs": "e5d0b69f7396ae3786f514717f554d979e564f97c246737859c948a72a7a105e",
    "main.rs": "e698e5ab7dde37a52689025a6524e4fc8960640d887a7b74be36c9c2d6232a17",
    "dispatch.rs": "635fa3245e6efda081ecca44a899f66550c778455ad8fceabad478cc9d018f23",
    "workflow.rs": "44f9cd2c5ccbc3ba9fa55d1ae636dfb56bcacdd00e303ecd966e0523f639fb57",
    "workflow_ops.rs": FROZEN_WORKFLOW_OPS_SHA,
    "worker_journal.rs": "d545c963b508a89c1162bfbc335d004a9aad7f8bc329dd4fa156e606e42172f1",
}
OBJECTS = {
    "direct": "b3397273efccef70d0f07f9b5267416bd654724c1d37ef1d6cfeaa7c4163a828",
    "selfhost": "edcf101e26ed5dad85d250c2ce87fd3640b6e018622db436a67e548d4d4fca3f",
}
SITES = {
    b"template_commit: commit_template(task_id, worker, commit_hash, task_id),":
        b'template_commit: format!("trnm-node tx commit-result {} {} {} {}", task_id, '
        b'private_wdt(worker), private_wdt(commit_hash), task_id),',
    b"template_reveal: reveal_template(task_id, result_hash, salt_hex),":
        b'template_reveal: format!("trnm-node tx reveal-result {} {} {}", task_id, '
        b'private_wdt(result_hash), private_wdt(salt_hex)),',
}
# Appended only to the disposable fixture, never the production source tree.
WRAPPER = br"""
unsafe extern "C" {
    #[link_name = "f0"]
    fn private_wdt_abi(input: *const u8, input_len: usize,
                       output: *mut u8, output_len: usize,
                       scratch: *mut u8, scratch_len: usize) -> RESULT;
}

fn private_wdt(input: &str) -> String {
    assert!(input.len() <= 65536, "fixture input outside WDT ABI extent");
    let mut frame = b"WDT00001".to_vec();
    frame.extend_from_slice(input.as_bytes());
    let mut output = vec![0xa5u8; 10 + 4 * input.len()];
    let mut scratch = [0x5eu8; 16];
    // SAFETY: exact pinned linked object, disjoint live slices, no retention;
    // all byte lengths are checked by the pinned native borrowed-buffer entry.
    let result = unsafe {
        private_wdt_abi(frame.as_ptr(), frame.len(), output.as_mut_ptr(),
                        output.len(), scratch.as_mut_ptr(), scratch.len())
    };
    assert_eq!(result, 0, "pinned native display output failed");
    assert_eq!(scratch, [0x5e; 16]);
    let written = usize::try_from(u64::from_le_bytes(output[..8].try_into().unwrap())).unwrap();
    assert!(written <= output.len() - 8);
    assert!(output[8 + written..].iter().all(|&byte| byte == 0xa5));
    String::from_utf8(output[8..8 + written].to_vec()).unwrap()
}
"""


def bound(cond, message):
    if not cond:
        raise ValueError(message)


def prepare(directory, archived, inventory, backend):
    directory.mkdir(mode=0o700)
    with tarfile.open(fileobj=BytesIO(archived), mode="r:") as members:
        members.extractall(directory, filter="data")
    frozen.physical(directory, inventory)
    bound(sha256((directory / "trillionnium/Cargo.lock").read_bytes()).hexdigest()
          == frozen.LOCK, "wrong frozen Worker lock")
    for name, digest in ENTRY_PINS.items():
        path = (directory / WORKFLOW).with_name(name)
        bound(sha256(path.read_bytes()).hexdigest() == digest, "wrong real Worker entry source: " + name)
    if backend == "original":
        return inventory
    path = directory / WORKFLOW
    original = path.read_bytes()
    authored = original
    for anchor, replacement in SITES.items():
        bound(authored.count(anchor) == 1, "wrong exact display-only overlay target")
        authored = authored.replace(anchor, replacement, 1)
    reverse = authored
    for anchor, replacement in SITES.items():
        reverse = reverse.replace(replacement, anchor, 1)
    bound(reverse == original and TAG == b"WDT00001", "other Worker source would change")
    ret = {"direct": b"u64", "selfhost": b"u32"}[backend]
    authored += WRAPPER.replace(b"RESULT", ret)
    path.write_bytes(authored)
    blob = sha1(f"blob {len(authored)}\0".encode() + authored, usedforsecurity=False).hexdigest()
    checked = {**inventory, WORKFLOW: (inventory[WORKFLOW][0], blob)}
    frozen.physical(directory, checked)
    return checked


def compile_binary(cargo, env, directory, target, obj):
    cmd = [cargo, "rustc", "--offline", "--locked", "-p", "trnm-worker-agent",
           "--bin", "trnm-worker-agent", "--manifest-path", directory / "trillionnium/Cargo.toml",
           "--target-dir", target, "--message-format=json"]
    if obj is not None:
        cmd += ["--", "-C", f"link-arg={obj}"]
    cwd = directory / "trillionnium"
    check_cargo_context(cwd, env)
    run = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, timeout=240, check=False)
    check_cargo_context(cwd, env)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    if run.returncode:
        errors = "".join(e["message"].get("rendered", "") or "" for e in events
                         if e.get("reason") == "compiler-message")
        raise ValueError(run.stderr.decode(errors="replace")[-4000:] + errors[-8000:])
    [artifact] = [e for e in events if e.get("reason") == "compiler-artifact"
                  and e["target"]["name"] == "trnm-worker-agent" and e["target"]["kind"] == ["bin"]]
    binary = Path(artifact["executable"])
    bound(events[-1] == {"reason": "build-finished", "success": True} and not artifact["fresh"]
          and not artifact["profile"]["test"] and not artifact["features"]
          and artifact["manifest_path"] == str((directory / MAIN).parent.parent / "Cargo.toml")
          and artifact["target"]["src_path"] == str(directory / MAIN)
          and binary.resolve(strict=True).is_relative_to(target), "wrong ordinary Worker artifact")
    symbols = subprocess.check_output(["nm", "--defined-only", binary], timeout=10).splitlines()
    linked = [line for line in symbols if line.split()[-1:] == [b"f0"]]
    bound(len(linked) == (obj is not None), "missing or unexpected linked HIA f0")
    return binary


def token(value):
    if value and re.fullmatch(r"[a-zA-Z0-9_./:@+=-]+", value):
        return value
    return "'" + value.replace("'", "'\\''") + "'"


def run_scenarios(binary, side_effects, env):
    side_effects.mkdir(mode=0o700)
    state = side_effects / "state.json"
    lock = side_effects / ".state.json.snapshot.lock"
    submit = side_effects / "must-not-be-created.jsonl"
    rows = []
    for task, (worker, payload) in enumerate((("demo-worker", "plain fixture"),
                                               ("友 人's worker", "UTF-8 fixture"),
                                               ("", "empty label fixture")), 1001):
        # The preview strings are never run; this is the only process launched.
        args = [binary, "run-once", "--state", state, "--worker", worker,
                "--payload", payload, "--submit-log", submit]
        call = subprocess.run(args, cwd=side_effects, env=env, capture_output=True, timeout=10, check=True)
        observed = json.loads(call.stdout)
        salt = observed["salt_hex"]
        bound(re.fullmatch(r"[0-9a-f]{64}", salt) and not call.stderr, "unverified ordinary salt/output")
        result = sha256(payload.encode()).hexdigest()
        commitment = sha256(f"{task}|{result}|{salt}|{worker}".encode()).hexdigest()
        commit = f"trnm-node tx commit-result {task} {token(worker)} {commitment} {task}"
        reveal = f"trnm-node tx reveal-result {task} {result} {salt}"
        bound(observed == dict(task_id=task, worker=worker, result_hash=result,
                               salt_hex=salt, commit_hash=commitment,
                               template_commit=commit, template_reveal=reveal),
              "ordinary Worker JSON/commitment/preview mismatch")
        bound(set(side_effects.iterdir()) == {state, lock} and lock.read_bytes() == b"",
              "unexpected Worker effects or submission log")
        persisted = state.read_bytes()
        bound(persisted == f'{{\n  "last_task_id": {task}\n}}\n'.encode(), "wrong durable local state")
        # Entropy is intentionally not held fixed. Replace only verified derived
        # random fields after checking their full actual bytes for this run.
        rows.append((task, worker, result, commit.replace(commitment, "<commitment>"),
                     reveal.replace(salt, "<salt>"), persisted.hex()))
    return rows


def main():
    bound(frozen.git_oid(frozen.ORACLE + ":trillionnium") == frozen.RUST and
          frozen.git_oid(frozen.ORACLE + ":config/pon") == frozen.PON,
          "wrong frozen release source anchors")
    inventory = frozen.expected(frozen.ORACLE)
    archived = frozen.git("archive", "--format=tar", frozen.ORACLE, *frozen.ROOTS)
    cargo, compile_env, runtime = toolchain()
    run_env = {key: value for key, value in runtime.items() if not key.startswith("TRNM_")}
    run_env["PATH"] = ""
    with tempfile.TemporaryDirectory(prefix="trnm-worker-wdt-cli-", dir="/tmp") as td:
        root = Path(td)
        results = {}
        expected = None
        for mode in ("original", "direct", "selfhost"):
            directory = root / mode
            footprint = prepare(directory, archived, inventory, mode)
            obj, obj_sha = None, None
            if mode != "original":
                obj = root / f"workflow-display-{mode}.o"
                options = {} if mode == "direct" else {
                    "compiler": compile_env["HIA_NATIVE_COMPILER"],
                    "compiler_sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
                receipt, _ = build_native(SOURCE, obj, byte_exports=("f0",), backend=mode,
                                          kind="object", **options)
                obj_sha = sha256(obj.read_bytes()).hexdigest()
                bound(obj_sha == OBJECTS[mode] and receipt["exports"] == ["f0"]
                      and receipt["chain_migration"]["source_sha256"] ==
                      "170e40a76e31aad517186f5102a2a2013a6d2b48da33e26874a1daf22684eabc",
                      "wrong fixed WDT object/ABI")
            binary = compile_binary(cargo, compile_env, directory, root / f"{mode}-target", obj)
            binary_sha = sha256(binary.read_bytes()).hexdigest()
            rows = run_scenarios(binary, root / f"{mode}-effects", run_env)
            frozen.physical(directory, footprint)
            bound(sha256(binary.read_bytes()).hexdigest() == binary_sha and
                  (obj is None or sha256(obj.read_bytes()).hexdigest() == obj_sha),
                  "binary/object changed")
            if expected is None:
                expected = rows
            bound(rows == expected, "verified salt-normalized JSON/state mismatch")
            outcome = sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
            results[mode] = {"binary_sha256": binary_sha, "object_sha256": obj_sha,
                             "cases": len(rows), "normalized_display_and_state_sha256": outcome}
        print(json.dumps({"original": frozen.ORACLE, "profiles": results,
                          "submission": False, "production": False}, sort_keys=True))


if __name__ == "__main__":
    main()
