"""Bounded live original Node owner co-execution; no tracked legacy source changes."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest

from hia.tests import node_history_full_owner_current_reference_v2 as retained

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
    # Embedded by the distributed source inventory even without Node features.
    "hia/src/crypto/sha256_stream.hepta",
    "hia/src/worker_agent/execute_payload_digest.hepta",
    "hia/src/worker_agent/task_state_advance.hepta",
    "hia/toolchain.lock.json",
)
BUILD_INPUTS = (*BUILD_INPUTS, *retained.CURRENT_BUILD_INPUTS)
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
    git = ["git", "-C", ROOT]
    head = retained.execute([*git, "rev-parse", "HEAD^{commit}"]).stdout.decode().strip()
    retained.exact_sources()
    workspace = directory / "original"
    (workspace / "trillionnium").mkdir(parents=True)
    raw = retained.execute([*git, "archive", "--format=tar", retained.ORIGINAL], timeout=45).stdout
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        archive.extractall(workspace / "trillionnium", filter="data")
    # The full unit-test build embeds policy and native source inventory inputs.
    # Read both rosters from one commit, not from the mutable checkout.
    policy = retained.execute([*git, "archive", "--format=tar", head, "config/pon"], timeout=30).stdout
    with tarfile.open(fileobj=BytesIO(policy), mode="r:") as archive:
        archive.extractall(workspace, filter="data")
    for name in BUILD_INPUTS:
        path = workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(retained.execute([*git, "show", f"{head}:{name}"]).stdout)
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


class NodeHistoryPersistentFullOwnerCurrentV2(unittest.TestCase):
    def test_current_owner_commit_rollback_and_independent_membership(self):
        with tempfile.TemporaryDirectory(prefix="trnm-original-owner-observe-") as temp:
            directory = Path(temp)
            workspace, overlay = make_overlay(directory)
            binary = compile_owner(directory, workspace)
            clean_env={key: value for key, value in os.environ.items()
                       if not key.startswith("TRNM_TEST_OWNER_")}
            def run(name, env=clean_env):
                raw = subprocess.run([binary, "--exact", name, "--nocapture", "--test-threads=1"],
                                     cwd=workspace, env=env, timeout=90, capture_output=True)
                self.assertEqual(raw.returncode, 0, (raw.stdout + raw.stderr).decode(errors="replace"))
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
                pair = None
                calls = cases[1]["heads"] + 1 + cases[1]["rows"]
                for mode in ("ok", "wrong", "missing", "timeout"):
                    [live] = run(OBSERVED, {**clean_env, "TRNM_TEST_OWNER_MODE": mode,
                                            "TRNM_TEST_OWNER_BACKEND": backend,
                                            "TRNM_TEST_OWNER_ROOT": str(ROOT),
                                            "TRNM_TEST_OWNER_PYTHON": sys.executable})
                    [[selected, outcome, identity]] = live["live_receipts"]
                    self.assertEqual(selected, mode)
                    self.assertRegex(identity, "^[0-9a-f]{64}$")
                    if pair is not None:
                        self.assertEqual(identity, pair)
                    pair = identity
                    self.assertEqual(outcome, {"Ok": calls} if mode == "ok" else {"Err": mode})
                    self.assertEqual(live["cases"], [cases[1] if mode == "ok" else cases[0]])
                print(f"Live original owner {backend}: {calls} staged native receipts, "
                      f"mismatch/EOF/deadline each rolled back; pair SHA256={pair}", flush=True)
            authenticated_env = {**clean_env, "TRNM_TEST_OWNER_STORAGE": "authenticated-v1"}
            [authenticated] = run(OBSERVED, authenticated_env)
            rollback, commit = authenticated["cases"]
            self.assertEqual((rollback["status"], commit["status"]), ("rolled-back", "committed"))
            self.assertEqual(rollback["staged"], commit["staged"])
            self.assertEqual(rollback["before"], rollback["after_admission"])
            self.assertEqual(rollback["before"], rollback["reopened"])
            self.assertEqual(rollback["reopened_changed_tables"], [])
            self.assertEqual(commit["staged"], commit["after_admission"])
            self.assertEqual(commit["reopened_changed_tables"], ["active", "events", "kv"])
            self.assertEqual(commit["nonce_cold"], commit["nonce_online"] + 1)
            self.assertEqual(commit["cold_rows_sha256"], commit["expected_rows_sha256"])
            self.assertEqual(set(commit["staged"]), set(cases[1]["staged"])
                             | {"archive_nodes", "native_state_commitments"})
            for table in ("archive_nodes", "native_state_commitments"):
                self.assertGreater(commit["staged"][table][0], commit["before"][table][0])
                self.assertEqual(commit["reopened"][table], commit["staged"][table])
            for backend in ("direct", "selfhost"):
                calls = commit["heads"] + 1 + commit["rows"]
                receipt_pair = None
                for mode, expected in (("ok", commit), ("wrong", rollback)):
                    [live] = run(OBSERVED, {**authenticated_env, "TRNM_TEST_OWNER_MODE": mode,
                                            "TRNM_TEST_OWNER_BACKEND": backend,
                                            "TRNM_TEST_OWNER_ROOT": str(ROOT),
                                            "TRNM_TEST_OWNER_PYTHON": sys.executable})
                    [[selected, outcome, identity]] = live["live_receipts"]
                    self.assertEqual(selected, mode)
                    self.assertRegex(identity, "^[0-9a-f]{64}$")
                    if receipt_pair is not None:
                        self.assertEqual(identity, receipt_pair)
                    receipt_pair = identity
                    self.assertEqual(outcome, {"Ok": calls} if mode == "ok" else {"Err": mode})
                    self.assertEqual(live["cases"], [expected])
                print(f"Live AuthenticatedV1 {backend}: {calls} staged native receipts, "
                      f"12 typed tables and authenticated archive rollback/reopen; pair SHA256={receipt_pair}",
                      flush=True)
            self.assertEqual((workspace / CARGO).read_bytes(), (ROOT / CARGO).read_bytes())
            for path, raw in overlay:
                self.assertEqual(path.read_bytes(), raw)
            retained.exact_sources()
            print(f"Original official six-fence test and full owner original/paired commit+rollback; "
                  f"{len(cases[0]['before'])} typed SQL table images and cold Node reopen, "
                  f"common trace SHA256={evidence}", flush=True)
