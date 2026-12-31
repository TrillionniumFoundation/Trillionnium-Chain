"""Live original SQLite reorganization cancellation with bounded HIA coexecution."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hia.tests import test_node_history_reorg_lifecycle_selection_current_v2 as prior

ROOT = prior.ROOT
DRIVER = Path(__file__).with_name("rust_reorg_lifecycle_live.rs")
TEST_SOURCE = prior.PATH.with_suffix("") / "tests.rs"
TEST_SELECTOR = ("store::reorg_cancellation::tests::"
                 "native_reorg_same_transaction_receipt_preserves_original_state")
EXACT_HOOK = b"""        #[cfg(test)]
        tests::compare_live_lifecycle(self, &row, expected, outcome, cursor, reason)?;
"""
INCLUDE = b'\ninclude!("hia_live_reorg_overlay.rs");\n'


def make_overlay(directory):
    workspace, unchanged = prior.overlay(directory)
    cancellation = workspace / prior.PATH
    test_source = workspace / TEST_SOURCE
    previous = cancellation.read_bytes()
    original_test = (ROOT / TEST_SOURCE).read_bytes()
    if previous.count(prior.OBSERVATION) != 1 or test_source.read_bytes() != original_test:
        raise ValueError("Original cancellation or source-pinned tests changed")
    candidate = previous.replace(prior.OBSERVATION, EXACT_HOOK, 1)
    if candidate.replace(EXACT_HOOK, prior.OBSERVATION, 1) != previous:
        raise ValueError("Unexpected original transaction change")
    cancellation.write_bytes(candidate)
    test_source.write_bytes(original_test + INCLUDE)
    driver = test_source.with_name("hia_live_reorg_overlay.rs")
    data = DRIVER.read_bytes()
    driver.write_bytes(data)
    return workspace, (unchanged[1], (cancellation, candidate),
                       (test_source, original_test+INCLUDE), (driver, data))


class NodeHistoryReorgLifecycleLiveCurrentV2(unittest.TestCase):
    def test_current_same_transaction_commit_and_refusals(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("TRNM_TEST_REORG_")}
        with tempfile.TemporaryDirectory(prefix="trnm-reorg-lifecycle-live-") as temp:
            directory = Path(temp)
            workspace, pinned = make_overlay(directory)
            binary = prior.owner.compile_owner(directory, workspace)

            def run(test, injected):
                result = subprocess.run(
                    [binary, "--exact", test, "--nocapture", "--test-threads=1"],
                    cwd=workspace, env={**env, **injected}, capture_output=True, timeout=45)
                self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
                self.assertIn(b"1 passed; 0 failed", result.stdout)
                self.assertEqual(result.stderr, b"")
                return result.stdout

            # Original cut assertions pass with the live observer unarmed.
            self.assertNotIn(b"HIA_LIVE_REORG", run(
                "store::reorg_cancellation::tests::" + prior.TESTS[0], {}))
            for backend in ("direct", "selfhost"):
                for store in ("legacy", "authenticated"):
                    for mode in ("ok", "wrong", "eof", "timeout"):
                        options = dict(TRNM_TEST_REORG_MODE=mode, TRNM_TEST_REORG_STORAGE=store,
                                       TRNM_TEST_REORG_BACKEND=backend,
                                       TRNM_TEST_REORG_PYTHON=sys.executable,
                                       TRNM_TEST_REORG_ROOT=str(ROOT))
                        result = run(TEST_SELECTOR, options)
                        receipt = f"HIA_LIVE_REORG {mode} {store} {2 if mode == 'ok' else 0}"
                        self.assertEqual(result.count(receipt.encode()), 1)
                print(f"Original live reorg {backend}: Legacy+AuthenticatedV1, "
                      "two commits and six injected refusals, cold read-only SQLite equality", flush=True)

            for path, raw in pinned:
                self.assertEqual(path.read_bytes(), raw)
            self.assertEqual((workspace / prior.owner.CARGO).read_bytes(),
                             (ROOT / prior.owner.CARGO).read_bytes())
            prior.owner.retained.exact_sources()
