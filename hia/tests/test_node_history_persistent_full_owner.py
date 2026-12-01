"""Test-only original Node owner observation; no tracked legacy source changes."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule
from hia.tests import test_node_history_native_delta_row as retained
from hia.tests import test_node_history_persistent_state_merge_head as writer

ROOT = retained.ROOT
PROBE = Path(__file__).with_name("rust_persistent_full_owner_probe.rs")
STORE = Path("trillionnium/crates/trnm-pon-node/src/store.rs")
CARGO = Path("trillionnium/Cargo.lock")
MODULE = "store::native_ancestry_tests::"
ORIGINAL = MODULE + "local_state_cancellation_rolls_back_all_packet_rows_and_reopens_original_state"
OBSERVED = MODULE + "private_hia_full_owner_observes_commit_and_original_rollback"
BUILD_INPUTS = (
    "config/pon/ledger-v1.json", "config/pon/work-profile-v1.json",
    "config/systemd/trnmponpublic.slice",
    "config/consensus-mainline.json", "config/finality-profile-v1.json",
    "config/hia-migration-v1.json", "config/pon-nakamoto-v1.json",
    "config/portability-inventory-v1.json", "config/release-finality-v2.json",
    "config/repository-policy-v1.json",
    "formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json",
    "formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json",
)
HOOK_ANCHOR = b"""            // Re-read after every write/trigger, while rollback can still remove the
            // whole block. A snapshot cannot conceal an omitted canonical delta.
"""
TEST_ANCHOR = b"""    #[test]
    fn local_state_cancellation_rolls_back_all_packet_rows_and_reopens_original_state() {
"""
OBSERVATION = b"""            #[cfg(test)]
            native_ancestry_tests::observe_private_hia_full_owner(&tx,id,&prior,&output.state);
"""
INCLUDE = b"""    include!("persistent_hia_owner_overlay.rs");
"""


def make_overlay(directory):
    retained.exact_sources()
    workspace = directory / "original"
    (workspace / "trillionnium").mkdir(parents=True)
    git = ["git", "-C", ROOT]
    raw = retained.execute([*git, "archive", "--format=tar", retained.ORIGINAL], timeout=45).stdout
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        archive.extractall(workspace / "trillionnium", filter="data")
    # This full unit-test build also compiles the ordinary executor's complete
    # embedded policy roster; these are pristine paths from the exact Git tree.
    policy = retained.execute([*git, "archive", "--format=tar", "HEAD", "config/pon"], timeout=30).stdout
    with tarfile.open(fileobj=BytesIO(policy), mode="r:") as archive:
        archive.extractall(workspace, filter="data")
    for name in BUILD_INPUTS:
        path = workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(retained.execute([*git, "show", "HEAD:" + name]).stdout)
    store_path = workspace / STORE
    original = store_path.read_bytes()
    if original != (ROOT / STORE).read_bytes():
        raise ValueError("Archived store is not exact original")
    if original.count(HOOK_ANCHOR) != 1 or original.count(TEST_ANCHOR) != 1:
        raise ValueError("Original owner fence or official test anchor changed")
    candidate = original.replace(HOOK_ANCHOR, OBSERVATION + HOOK_ANCHOR, 1)
    candidate = candidate.replace(TEST_ANCHOR, INCLUDE + TEST_ANCHOR, 1)
    if candidate.replace(OBSERVATION, b"", 1).replace(INCLUDE, b"", 1) != original:
        raise ValueError("Overlay changed more than two test-only insertions")
    store_path.write_bytes(candidate)
    probe = PROBE.read_bytes()
    probe_path = store_path.with_name("persistent_hia_owner_overlay.rs")
    probe_path.write_bytes(probe)
    if (workspace / CARGO).read_bytes() != (ROOT / CARGO).read_bytes():
        raise ValueError("Original locked Cargo graph differs")
    return workspace, ((store_path, candidate), (probe_path, probe))


def compile_owner(directory, workspace):
    requested = os.environ.get("TRNM_HIA_RUSTC", os.environ.get("RUSTC", "rustc"))
    version = retained.execute([requested, "--version"]).stdout
    expected = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    sysroot = Path(retained.execute([requested, "--print", "sysroot"]).stdout.decode().strip()).resolve()
    rustc, cargo = sysroot / "bin/rustc", sysroot / "bin/cargo"
    if (version.decode().split()[:2] != ["rustc", expected]
            or retained.execute([rustc, "--version"]).stdout != version
            or retained.execute([cargo, "--version"]).stdout.decode().split()[:2] != ["cargo", expected]):
        raise ValueError("Original full owner requires the pinned Rust/Cargo pair")
    target = directory / "target"
    manifest = workspace / "trillionnium/Cargo.toml"
    env = {**os.environ, "RUSTC": str(rustc), "CARGO_BUILD_JOBS": "2",
           "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0",
           "LD_LIBRARY_PATH": str(sysroot / "lib")}
    args = [cargo, "test", "--profile", "dev", "--locked", "--offline", "--no-run", "--lib",
            "--no-default-features", "-p", "trnm-pon-node", "--manifest-path", manifest,
            "--target-dir", target, "--message-format=json"]
    result = subprocess.run(args, env=env, cwd=workspace, capture_output=True, timeout=420)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    if result.returncode:
        diagnostics = "\n".join(row["message"].get("rendered") or row["message"]["message"]
                                 for row in events if row.get("reason") == "compiler-message")
        raise ValueError(result.stderr.decode(errors="replace") + "\n" + diagnostics)
    if events[-1] != {"reason": "build-finished", "success": True}:
        raise ValueError("No successful full original owner build")
    [artifact] = [a for a in events if a.get("reason") == "compiler-artifact"
                  and a["target"]["name"] == "trnm_pon_node" and a["profile"]["test"]]
    binary = Path(artifact["executable"])
    node = workspace / STORE.parent
    if (artifact["fresh"] or artifact["features"] or Path(artifact["target"]["src_path"]) != node / "lib.rs"
            or not binary.resolve(strict=True).is_relative_to(target)):
        raise ValueError("Unexpected full owner test artifact provenance")
    return binary


class NodeHistoryPersistentFullOwner(unittest.TestCase):
    def test_actual_owner_commit_rollback_and_independent_membership(self):
        with tempfile.TemporaryDirectory(prefix="trnm-original-owner-observe-") as temp:
            directory = Path(temp)
            workspace, overlay = make_overlay(directory)
            binary = compile_owner(directory, workspace)
            def run(name):
                raw = retained.execute([binary, "--exact", name, "--nocapture", "--test-threads=1"],
                                       cwd=workspace, timeout=90)
                self.assertIn(b"1 passed; 0 failed", raw.stdout)
                self.assertFalse(raw.stderr)
                # The libtest harness may prefix a no-capture line with the
                # running test name; only the exact structured marker is data.
                marker = b"HIA_FULL_OWNER "
                return [json.loads(line.partition(marker)[2]) for line in raw.stdout.splitlines()
                        if marker in line]

            self.assertEqual(run(ORIGINAL), [])  # Original six cancellation fences, unarmed observer.
            [baseline] = run(OBSERVED)
            cases = baseline["cases"]
            self.assertEqual([case["status"] for case in cases], ["rolled-back", "committed"])
            self.assertEqual(cases[0]["packet"], cases[1]["packet"])
            self.assertEqual(cases[0]["before"], cases[0]["reopened"])
            self.assertEqual(cases[0]["staged"], cases[1]["staged"])
            self.assertEqual(cases[1]["staged"], cases[1]["after_admission"])
            self.assertEqual(cases[0]["reopened_changed_tables"], [])
            self.assertEqual(cases[1]["reopened_changed_tables"], ["active", "events", "kv"])
            self.assertEqual(cases[1]["nonce_cold"], cases[1]["nonce_online"] + 1)
            self.assertNotEqual(cases[0]["cold_rows_sha256"], cases[0]["expected_rows_sha256"])
            self.assertEqual(cases[1]["cold_rows_sha256"], cases[1]["expected_rows_sha256"])
            evidence = sha256(json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

            for backend in ("direct", "selfhost"):
                with (NativeModule(writer.SOURCE, backend=backend, byte_exports=("f0",)) as w,
                      NativeModule(retained.SOURCE, backend=backend, byte_exports=("f0",)) as r):
                    for m in (w, r):
                        self.assertEqual(m.exports, frozenset({"f0"}))
                        self.assertEqual(m.receipt["chain_migration"]["backend"], backend)
                        self.assertEqual(m.artifact_sha256, sha256(m.library.read_bytes()).hexdigest())
                    [observed] = run(OBSERVED)
                    self.assertEqual(observed["cases"], cases)
                    head_calls, row_calls = self.replay_observation(w, r, observed["cases"])
                    self.assertEqual(head_calls, sum(case["heads"] + 1 for case in cases))
                    self.assertEqual(row_calls, sum(case["rows"] for case in cases)
                                     + cases[1]["rows"])
                    for m in (w, r):
                        self.assertEqual(m.artifact_sha256, sha256(m.library.read_bytes()).hexdigest())
                    bound = sha256(bytes.fromhex(w.artifact_sha256)
                                   + bytes.fromhex(r.artifact_sha256)
                                   + bytes.fromhex(evidence)).hexdigest()
                    print(f"Original owner {backend}: {head_calls} HIA writer choices, "
                          f"{row_calls} HIA read rows, pair/trace SHA256={bound}", flush=True)
            self.assertEqual((workspace / CARGO).read_bytes(), (ROOT / CARGO).read_bytes())
            for path, raw in overlay:
                self.assertEqual(path.read_bytes(), raw)
            retained.exact_sources()
            print(f"Original official six-fence test and full owner original/paired commit+rollback; "
                  f"{len(cases[0]['before'])} typed SQL table images and cold Node reopen, "
                  f"common trace SHA256={evidence}", flush=True)


    def replay_observation(self, w, r, cases):
        # Never weaken the original Node crate's forbid(unsafe_code). These
        # actual owner observations are consumed by separate borrowed-byte
        # HIA runner processes, not by a loader or write hook inside Node.
        writer_cases, reader_cases = [], []
        for case in cases:
            for a, b, code in case["head_trace"]:
                typed = lambda value: None if value is None else value.encode()
                writer_cases.append((writer.head_frame(typed(a), typed(b)), code))
            for rows in (case["staged_rows"], case["cold_rows"]):
                previous = None
                for ordinal, (key, before, after) in enumerate(rows):
                    payload = lambda value: None if value is None else bytes(value)
                    reader_cases.append((retained.frame(previous, key.encode(),
                                                        payload(before), payload(after), ordinal), 0))
                    previous = key.encode()
        for module, probes in ((w, writer_cases), (r, reader_cases)):
            calls = module.call_many([("f0", (value, writer.PAD, writer.SCRATCH)) for value, _ in probes])
            for result, (value, code) in zip(calls, probes, strict=True):
                result.require_returned()
                self.assertEqual((result.value, tuple(result.arguments)),
                                 (code, (value, writer.PAD, writer.SCRATCH)))
        return len(writer_cases), len(reader_cases)
