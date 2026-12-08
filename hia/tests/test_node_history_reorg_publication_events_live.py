"""Native publication readback as a veto in a disposable original transaction."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hia.tests import test_node_history_reorg_publication_events as prior
from hia.tests.native_support import NativeModule
from hia.tests.reorg_publication_events_worker import FENCE_SOURCE

DRIVER = Path(__file__).with_name("rust_reorg_publication_events_live.rs")
HOOK = (b"            #[cfg(test)]\n"
        b"            reorg_readback_tests::compare_live_publication_events(self, old, target, g, &expected)?;\n")
SELECTOR = ("store::reorg_readback_tests::"
            "native_reorg_publication_gate_preserves_cold_facts")
FIVE_SELECTOR = ("store::reorg_readback_tests::"
                 "native_reorg_publication_retries_exact_five_rows_after_veto")
COLD_SELECTOR = ("store::reorg_readback_tests::"
                 "native_reorg_publication_restart_after_interrupted_response")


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


def check_publication_fence_private_abi(backend):
    # Keep this typed byte fixture separate from the live owner evidence.
    # 64 is a private ABI capacity, not an original reorg consensus limit.
    def le(value):
        return value.to_bytes(8, "little")

    def metadata(old, target, generation, cursor):
        return (old + target + le(generation) + le(cursor)
                + target + le(generation) * 2
                + old + target + le(generation) + le(cursor) + le(1))

    def frame(n, m, data):
        def rows(count):
            return b"".join(le(i) + le(i % 2) + bytes([i]) * 32 for i in range(count))

        assert len(data) == 216
        return bytes([n, m]) + data + rows(n) + rows(m)

    def change(data, index):
        return data[:index] + bytes([data[index] ^ 0xff]) + data[index + 1:]

    data = metadata(bytes([11]) * 32, bytes([33]) * 32, 0x1020304050607080, 5)
    witness = frame(5, 5, data)
    offsets = (82, 113, 114, 121, 122, 129, 130, 161, 162, 193, 194, 201,
               202, 209, 210, 211, 212, 213, 214, 215, 216, 217)
    cases = [(witness, 0)] + [(change(witness, i), 2) for i in offsets]
    cases.extend([
        (change(witness, len(witness) - 1), 1),
        (change(change(witness, len(witness) - 1), 113), 2),
        (frame(5, 4, data), 1),
        (frame(5, 4, change(data, 120)), 2),
        (witness[:-1], 100), (witness + b"\0", 100), (b"", 100), (witness[:217], 100),
        (frame(64, 64, metadata(bytes(32), bytes(32), 2**64 - 1, 64)), 0),
        (frame(65, 65, metadata(bytes(32), bytes(32), 2**64 - 1, 65)), 100),
        (frame(0, 0, metadata(bytes(32), bytes(32), 1, 0)), 0),
    ])
    with NativeModule(FENCE_SOURCE, backend=backend, byte_exports=("f0",)) as native:
        if native.receipt["chain_migration"]["backend"] != backend:
            raise AssertionError("Publication fence backend changed")
        args = [(wire, b"output sentinel", b"scratch sentinel") for wire, _ in cases]
        hits = native.call_many([("f0", call) for call in args])
        for result, call, (_, status) in zip(hits, args, cases, strict=True):
            result.require_returned()
            if (result.value, result.arguments) != (status, list(call)):
                raise AssertionError((status, result))
    return len(cases)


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
                fence = run(FIVE_SELECTOR, dict(TRNM_TEST_PUB_BACKEND=backend,
                                                TRNM_TEST_PUB_ROOT=str(prior.ROOT),
                                                TRNM_TEST_PUB_PYTHON=sys.executable,
                                                TRNM_TEST_PUB_NATIVE_FENCE="1"))
                marks = [line.partition(b"HIA_LIVE_PUBLICATION_FIVE ")[2]
                         for line in fence.splitlines() if b"HIA_LIVE_PUBLICATION_FIVE " in line]
                self.assertEqual(marks, [b"2", b"1", b"0"])
                with tempfile.TemporaryDirectory(prefix="trnm-reorg-cold-inbox-") as inbox:
                    interrupted = run(FIVE_SELECTOR, dict(TRNM_TEST_PUB_BACKEND=backend,
                                                           TRNM_TEST_PUB_ROOT=str(prior.ROOT),
                                                           TRNM_TEST_PUB_PYTHON=sys.executable,
                                                           TRNM_TEST_PUB_NATIVE_FENCE="1",
                                                           TRNM_TEST_PUB_ACK="interrupt",
                                                           TMPDIR=inbox))
                    fence_marker = b"HIA_LIVE_PUBLICATION_FIVE "
                    self.assertEqual([line.partition(fence_marker)[2]
                                      for line in interrupted.splitlines() if fence_marker in line],
                                     [b"2", b"1", b"0"])
                    cold_marker = b"HIA_LIVE_PUBLICATION_COLD_REQUEST "
                    [record] = [line.partition(cold_marker)[2] for line in interrupted.splitlines()
                                if cold_marker in line]
                    self.assertLessEqual(len(record), 4096)
                    cold = json.loads(record)
                    self.assertEqual(set(cold), {"directory", "writer_pid", "old", "target",
                                                 "generation", "previous_events", "events", "facts_digest"})
                    folder = Path(cold["directory"])
                    self.assertEqual(folder.resolve(strict=True), folder)
                    self.assertEqual(folder.parent, Path(inbox).resolve(strict=True))
                    self.assertTrue((folder / "native.sqlite").is_file())
                    check = run(COLD_SELECTOR,
                                dict(TRNM_TEST_PUB_COLD_REQUEST=record.decode("ascii")))
                    reopened_marker = b"HIA_LIVE_PUBLICATION_REOPENED "
                    [reader] = [int(line.partition(reopened_marker)[2])
                                for line in check.splitlines() if reopened_marker in line]
                    self.assertNotEqual(reader, cold["writer_pid"])
                abi = check_publication_fence_private_abi(backend)
                print(f"Original Node publication {backend}: native status 0 commits; "
                      f"fence 2 and row 1 veto, held WAL reader stays pinned, "
                      f"interrupted response verified in separate original process, {abi} ABI controls",
                      flush=True)
            for path, raw in pinned:
                self.assertEqual(path.read_bytes(), raw)
            owner = prior.prior.owner
            self.assertEqual((workspace / owner.CARGO).read_bytes(), (prior.ROOT / owner.CARGO).read_bytes())
            owner.retained.exact_sources()
