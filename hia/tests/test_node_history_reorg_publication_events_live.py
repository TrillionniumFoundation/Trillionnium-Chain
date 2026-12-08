"""Native publication readback as a veto in a disposable original transaction."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hia.tests import test_node_history_reorg_publication_events as prior

DRIVER = Path(__file__).with_name("rust_reorg_publication_events_live.rs")
HOOK = (b"            #[cfg(test)]\n"
        b"            reorg_readback_tests::compare_live_publication_events(self, target, g, &expected)?;\n")
SELECTOR = ("store::reorg_readback_tests::"
            "native_reorg_publication_gate_preserves_cold_facts")
FIVE_SELECTOR = ("store::reorg_readback_tests::"
                 "native_reorg_publication_retries_exact_five_rows_after_veto")


def overlay(directory):
    workspace, old = prior.overlay(directory)
    (store, source), (tests, fixture), (probe, _) = old[:3]
    if source.count(prior.HOOK) != 1 or fixture.count(prior.INCLUDE) != 1:
        raise ValueError("Unexpected previous exact overlay")
    inserted = source.replace(prior.HOOK, HOOK, 1)
    if inserted.replace(HOOK, b"", 1) != (prior.ROOT / prior.STORE).read_bytes():
        raise ValueError("Original publication was altered outside the test-only fence")
    driver = probe.with_name("hia_reorg_publication_events_live.rs")
    include = f'\ninclude!("{driver.name}");\n'.encode()
    linked = fixture.replace(prior.INCLUDE, include, 1)
    if linked.replace(include, b"", 1) != (prior.ROOT / prior.TESTS).read_bytes():
        raise ValueError("Original public fixture was altered outside the test-only include")
    disposable = ((store, inserted), (tests, linked), (driver, DRIVER.read_bytes()), old[3])
    for path, raw in disposable:
        path.write_bytes(raw)
    probe.unlink()
    return workspace, disposable


class NodeHistoryReorgPublicationEventsLive(unittest.TestCase):
    def test_native_precommit_accept_and_refuse(self):
        plain = {k: v for k, v in os.environ.items() if not k.startswith("TRNM_TEST_PUB_")}
        with tempfile.TemporaryDirectory(prefix="trnm-reorg-publication-live-") as temp:
            workspace, pinned = overlay(Path(temp))
            binary = prior.prior.owner.compile_owner(Path(temp), workspace)

            def run(selector, options):
                result = subprocess.run(
                    [binary, "--exact", selector, "--nocapture", "--test-threads=1"],
                    cwd=workspace, env={**plain, **options}, capture_output=True, timeout=80)
                self.assertEqual(result.returncode, 0, (result.stdout+result.stderr).decode())
                self.assertIn(b"1 passed; 0 failed", result.stdout)
                self.assertEqual(result.stderr, b"")
                return result.stdout

            self.assertNotIn(b"HIA_LIVE_PUBLICATION", run(prior.SELECTOR, {}))
            for backend in ("direct", "selfhost"):
                for mode, code in (("ok", 0), ("reject", 1)):
                    report = run(SELECTOR, dict(TRNM_TEST_PUB_MODE=mode,
                                                TRNM_TEST_PUB_BACKEND=backend,
                                                TRNM_TEST_PUB_ROOT=str(prior.ROOT),
                                                TRNM_TEST_PUB_PYTHON=sys.executable))
                    self.assertEqual(report.count(f"HIA_LIVE_PUBLICATION {mode} {code}".encode()), 1)
                five = run(FIVE_SELECTOR, dict(TRNM_TEST_PUB_BACKEND=backend,
                                               TRNM_TEST_PUB_ROOT=str(prior.ROOT),
                                               TRNM_TEST_PUB_PYTHON=sys.executable))
                markers = [line.partition(b"HIA_LIVE_PUBLICATION_FIVE ")[2]
                           for line in five.splitlines() if b"HIA_LIVE_PUBLICATION_FIVE " in line]
                self.assertEqual(markers, [b"1", b"0"])
                print(f"Original Node publication {backend}: native status 0 commits; "
                      "status 1 preserves cold facts; five-row retry commits, held WAL reader stays pinned",
                      flush=True)
            for path, raw in pinned:
                self.assertEqual(path.read_bytes(), raw)
            owner = prior.prior.owner
            self.assertEqual((workspace / owner.CARGO).read_bytes(), (prior.ROOT / owner.CARGO).read_bytes())
            owner.retained.exact_sources()
