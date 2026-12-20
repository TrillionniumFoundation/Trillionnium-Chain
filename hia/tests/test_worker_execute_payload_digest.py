"""Worker payload digest ABI and frozen ordinary offline CLI proof."""
import errno
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import unittest

from hia.tests.worker_retry_main_original import read_original_main, original_main_binding
from hia.platform.auth_delta_candidate.run_signed_h1 import toolchain
from hia.tests.check_worker_task_state_advance_cli import frozen, prepare
from hia.tests.check_worker_workflow_display_cli import MAIN, bound, compile_binary, token
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import build_native

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/execute_payload_digest.hepta"
SOURCE_SHA = "529a982e04523f334c3c05e28af11738b26a0bec3238cc02f2e6f9f7b4a30a66"
COMPOSED_SHA = "1727cef8a0cd1bcbadcfb582f32ce46521a85e260b8bd8421c19a9b62145d55a"
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
MAIN_SHA = "e698e5ab7dde37a52689025a6524e4fc8960640d887a7b74be36c9c2d6232a17"
LIVE_MAIN_SHA = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
OBJECTS = {
    "direct": "574a0b5793cd6995a5148ca58351213d415a3616162d00ccb938a56dcf609f1f",
    "selfhost": "3f206ab4e4e490b854541aec48b405d012b74f4cb0b69750c9a431fd01e66f7e",
}
EXPORTS = {
    "direct": frozenset({"f0", "tr_sha_rotr", "worker_hex_digit"}),
    "selfhost": frozenset({"f0"}),
}
IMPORTS = {"direct": frozenset({"abort", "memset"}), "selfhost": frozenset()}
ANCHOR = b"""    let mut h = Sha256::new();
    h.update(payload.as_bytes());
    let result_hash = hex::encode(h.finalize());"""
REPLACEMENT = b"    let result_hash = private_hia_execute_payload_digest(payload)?;"
WRAPPER = br"""
unsafe extern "C" {
    #[link_name = "f0"]
    fn private_hia_payload_abi(input: *const u8, input_len: usize, output: *mut u8,
                               output_len: usize, scratch: *mut u8, scratch_len: usize) -> SCALAR;
}

fn private_hia_execute_payload_digest(payload: &str) -> Result<String> {
    let mut output = [0xa5; 64];
    let mut scratch = [0x9c; 1225];
    // SAFETY: fixed exact artifact and ABI; slices live and disjoint for this
    // synchronous function, which does not retain any pointer.
    let status = unsafe {
        private_hia_payload_abi(payload.as_ptr(), payload.len(), output.as_mut_ptr(),
                                 output.len(), scratch.as_mut_ptr(), scratch.len())
    };
    anyhow::ensure!(status == 0 && scratch[1208..] == [0x9c; 17], "native payload digest failed");
    anyhow::ensure!(output.iter().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b)),
                    "noncanonical native payload digest");
    Ok(String::from(std::str::from_utf8(&output)?))
}
"""
SIZES = (0, 1, 54, 55, 56, 57, 63, 64, 65, 119, 120, 121, 127, 128, 129, 4096)


def digest(raw):
    return sha256(raw).hexdigest()


class WorkerExecutePayloadDigest(unittest.TestCase):
    def test_edge_and_refusal_bytes(self):
        rng = random.Random(131270)
        payloads = [rng.randbytes(n) for n in SIZES]
        payloads += [rng.randbytes(rng.randrange(513)) for _ in range(64)]
        payloads += [b"\0" * 64, bytes(range(256)), "工 🚀\n".encode()]
        cases = [(x, out, work, 0) for x in payloads
                 for out, work in ((64, 1208), (81, 1225))]
        for x in payloads[:8]:
            cases += [(x, 64, 1207, 100), (x, 63, 1208, 101), (x, 0, 0, 100)]
        for backend in OBJECTS:
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as mod:
                self.assertEqual(mod.exports, EXPORTS[backend])
                for start in range(0, len(cases), 32):
                    batch = cases[start:start + 32]
                    calls = [("f0", [data, b"\xa5" * out, b"\x9c" * work])
                             for data, out, work, _ in batch]
                    for got, (data, out, work, code) in zip(mod.call_many(calls), batch, strict=True):
                        self.assertEqual(got.require_returned().value, code)
                        self.assertEqual(got.arguments[0], data)
                        if code:
                            self.assertEqual(got.arguments[1:], [b"\xa5" * out, b"\x9c" * work])
                        else:
                            self.assertEqual(got.arguments[1], digest(data).encode() + b"\xa5" * (out - 64))
                            self.assertEqual(got.arguments[2][1208:], b"\x9c" * (work - 1208))


def frozen_profile(root, archive, inv, mode, env):
    checked = prepare(root / "source", archive, inv, "original")
    file = root / "source" / MAIN
    old = file.read_bytes()
    bound(digest(old) == MAIN_SHA and old.count(ANCHOR) == 1, "Original digest seam changed")
    if mode == "original":
        return checked, None, None
    authored = old.replace(ANCHOR, REPLACEMENT)
    bound(authored.replace(REPLACEMENT, ANCHOR) == old, "Unexpected Rust change")
    authored += WRAPPER.replace(b"SCALAR", b"u64" if mode == "direct" else b"u32")
    file.write_bytes(authored)
    oid = sha1(f"blob {len(authored)}\0".encode() + authored, usedforsecurity=False).hexdigest()
    checked = {**checked, MAIN: (checked[MAIN][0], oid)}
    frozen.physical(root / "source", checked)
    obj = root / "payload.o"
    opts = {} if mode == "direct" else {
        "compiler": env["HIA_NATIVE_COMPILER"], "compiler_sha256": COMPILER_SHA,
    }
    build, _ = build_native(SOURCE, obj, backend=mode, byte_exports=("f0",), kind="object", **opts)
    from hepta.object_symbols import inspect_object_symbols
    native = obj.read_bytes()
    native_sha = digest(native)
    symbols = inspect_object_symbols(native, "ELF64", 62)
    bound(symbols == {"defined": EXPORTS[mode], "undefined": IMPORTS[mode]},
          "Pinned fixture object export/import inventory differs")
    bound(native_sha == OBJECTS[mode] and frozenset(build["exports"]) == EXPORTS[mode]
          and build["chain_migration"]["source_sha256"] == SOURCE_SHA
          and build["chain_migration"]["composed_source_sha256"] == COMPOSED_SHA, "Wrong pinned object")
    return checked, obj, native_sha


def validate_salt(value, task, observed):
    bound(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
          and value != f"{task:064x}" and value not in observed,
          "Worker output is not a fresh lowercase OS salt of the expected size")
    observed.add(value)


def normal_flow(binary, effects, env, observed):
    effects.mkdir()
    maximum = os.sysconf("SC_PAGESIZE") * 32 - 1
    bound(maximum == 131071, "Expected Linux 4 KiB pages for this exact CLI bound")
    inputs = [("Az0+-" * (n // 5 + 1))[:n] for n in (*SIZES, maximum)]
    inputs += ["工 🚀\nnot a command", "", "identical", "identical"]
    execute, workflow = effects / "execute", effects / "run-once"
    execute.mkdir()
    workflow.mkdir()
    state = workflow / "state.json"
    lock = workflow / ".state.json.snapshot.lock"
    high = (1 << 64) - 1
    output, rows = [], []
    for index, payload in enumerate(inputs, 1001):
        payload_bytes = payload.encode()
        want = digest(payload_bytes)
        result = subprocess.run([binary, "execute", "--task-id", str(high), "--worker", "isolated",
                                 "--payload", payload], cwd=execute, env=env, capture_output=True, timeout=30)
        fields = result.stdout.splitlines(keepends=True)
        bound(result.returncode == 0 and not result.stderr and len(fields) == 3
              and fields[0] == f"[agent] executed task_id={high} worker=isolated\n".encode()
              and fields[1] == f"result_hash={want}\n".encode()
              and re.fullmatch(rb"salt_hex=[0-9a-f]{64}\n", fields[2]), "Execute receipt differs")
        validate_salt(fields[2][9:-1].decode(), high, observed)
        output.append((len(payload_bytes), want, fields[0].hex(), fields[1].hex()))
        worker = ("worker/path", "友 人's worker", "")[index % 3]
        result = subprocess.run([binary, "run-once", "--state", "state.json", "--worker", worker,
                                 "--payload", payload, "--submit-log", "must-not-submit.jsonl"],
                                cwd=workflow, env=env, capture_output=True, timeout=30)
        bound(result.returncode == 0 and not result.stderr, "No-submit RunOnce failed")
        receipt = json.loads(result.stdout)
        salt = receipt.get("salt_hex")
        validate_salt(salt, index, observed)
        commit = digest(f"{index}|{want}|{salt}|{worker}".encode())
        ct = f"trnm-node tx commit-result {index} {token(worker)} {commit} {index}"
        rt = f"trnm-node tx reveal-result {index} {want} {salt}"
        bound(receipt == dict(task_id=index, worker=worker, result_hash=want, salt_hex=salt,
                              commit_hash=commit, template_commit=ct, template_reveal=rt),
              "Actual no-submit commitment or preview differs")
        persisted = state.read_bytes()
        bound(persisted == f'{{\n  "last_task_id": {index}\n}}\n'.encode()
              and set(workflow.iterdir()) == {state, lock} and not lock.read_bytes(),
              "Unexpected Worker filesystem side effect")
        rows.append((len(payload_bytes), index, worker, want, persisted.hex(),
                     ct.replace(commit, "<verified-commitment>"), rt.replace(salt, "<verified-new-salt>")))
    bound(not list(execute.iterdir()), "Execute created unexpected files")
    before = state.read_bytes(), lock.stat().st_ino, set(workflow.iterdir())
    try:
        subprocess.run([binary, "run-once", "--state", "state.json", "--worker", "isolated",
                        "--payload", "z" * (maximum + 1), "--submit-log", "must-not-submit.jsonl"],
                       cwd=workflow, env=env, capture_output=True, timeout=10)
    except OSError as error:
        bound(error.errno == errno.E2BIG, "Expected kernel CLI argument refusal")
    else:
        raise ValueError("Maximum plus one unexpectedly reached Worker")
    bound(before == (state.read_bytes(), lock.stat().st_ino, set(workflow.iterdir())),
          "Argument refusal changed state")
    return output, rows, maximum


def ordinary_cli():
    main_binding = original_main_binding(ROOT)
    bound(sys.platform == "linux" and digest(read_original_main(ROOT / MAIN)) == LIVE_MAIN_SHA,
          "Current reviewed Worker source or Linux CLI differs")
    bound(frozen.git_oid(frozen.ORACLE + ":trillionnium") == frozen.RUST
          and frozen.git_oid(frozen.ORACLE + ":config/pon") == frozen.PON, "Wrong oracle anchors")
    inv = frozen.expected(frozen.ORACLE)
    archive = frozen.git("archive", "--format=tar", frozen.ORACLE, *frozen.ROOTS)
    cargo, env, runtime = toolchain()
    runtime = {k: v for k, v in runtime.items() if not k.startswith("TRNM_")}
    runtime["PATH"] = ""
    profiles, expected, observed = {}, None, set()
    with tempfile.TemporaryDirectory(prefix="trnm-worker-payload-cli-") as td:
        root = Path(td)
        for mode in ("original", *OBJECTS):
            directory = root / mode
            directory.mkdir()
            checked, obj, native_sha = frozen_profile(directory, archive, inv, mode, env)
            binary = compile_binary(cargo, env, directory / "source", root / "target", obj)
            before = digest(binary.read_bytes())
            out, rows, maximum = normal_flow(binary, directory / "effects", runtime, observed)
            transcript = (out, rows, maximum)
            if expected is None:
                expected = transcript
            bound(transcript == expected, "Frozen Rust/Direct/Selfhost ordinary transcripts differ")
            frozen.physical(directory / "source", checked)
            bound(digest(binary.read_bytes()) == before
                  and (obj is None or digest(obj.read_bytes()) == native_sha), "Profile image drift")
            profiles[mode] = {"binary_sha256": before, "object_sha256": native_sha,
                              "actual_execute": len(out), "actual_run_once": len(rows),
                              "max_cli_payload_bytes": maximum, "max_plus_one_exec_e2big": True,
                              "main_blob": checked[MAIN][1],
                              "transcript_sha256": digest(json.dumps(transcript).encode())}
    bound(original_main_binding(ROOT) == main_binding, "Original main input changed during CLI qualification")
    print(json.dumps({"original_main_binding": main_binding, "original": frozen.ORACLE, "profiles": profiles, "distinct_observed_os_salts": len(observed),
                      "production": False, "submission": False, "templates_executed": False}, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1:] == ["--ordinary-cli"]:
        ordinary_cli()
    else:
        unittest.main()
