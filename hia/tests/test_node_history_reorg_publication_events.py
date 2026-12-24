"""Real original Node ordered reorg event publication readback."""
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.tests import test_node_history_reorg_lifecycle_selection as prior
from hia.tests.native_support import NativeModule

ROOT = prior.ROOT
SOURCE = ROOT / "hia/src/node/reorg_publication_events.hepta"
DRIVER = Path(__file__).with_name("rust_reorg_publication_events_probe.rs")
STORE = Path("trillionnium/crates/trnm-pon-node/src/store.rs")
TESTS = STORE.parent / "store/reorg_readback_tests.rs"
PINS = {
    STORE: "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820",
    TESTS: "78b8541e0d1da0d04239b72137cd99543a0f0882d552e545f3e9fea01bc931d8",
}
CALL = b"            self.check_events_with_progress(g, &expected, progress)?;\n"
HOOK = (b"            #[cfg(test)]\n"
        b"            reorg_readback_tests::observe_native_publication_events(self, g, &expected)?;\n")
INCLUDE = b'\ninclude!("hia_reorg_publication_events_probe.rs");\n'
SELECTOR = ("store::reorg_readback_tests::"
            "non_genesis_common_ancestor_keeps_every_cut_and_publication_on_cold_reopen")


def overlay(directory):
    # Reuse the existing locked disposable archive construction, but undo all
    # unrelated test-only instrumentation before inserting this unique observer.
    workspace, previous = prior.overlay(directory)
    old_path, changed = previous[0]
    addon_path, addon = previous[1]
    ending = b'\n#[cfg(test)]\ninclude!("reorg_lifecycle_probe.rs");\n'
    if not changed.endswith(ending) or changed.count(prior.OBSERVATION) != 1:
        raise ValueError("Unexpected lifecycle test-only overlay")
    restored = changed[:-len(ending)].replace(prior.OBSERVATION, b"", 1)
    if restored != (ROOT / prior.PATH).read_bytes() or addon_path.read_bytes() != addon:
        raise ValueError("Could not restore exact original lifecycle owner")
    old_path.write_bytes(restored)
    addon_path.unlink()
    store, tests = ((workspace / p).read_bytes() for p in PINS)
    for file, raw in ((STORE, store), (TESTS, tests)):
        if raw != (ROOT / file).read_bytes() or sha256(raw).hexdigest() != PINS[file]:
            raise ValueError(f"Original publication provenance changed: {file}")
    if store.count(CALL) != 1:
        raise ValueError("Original publication event check was not unique")
    observed = store.replace(CALL, CALL + HOOK, 1)
    assert observed.replace(HOOK, b"", 1) == store
    driver = (workspace / TESTS).with_name("hia_reorg_publication_events_probe.rs")
    pinned = ((workspace / STORE, observed), (workspace / TESTS, tests + INCLUDE),
              (driver, DRIVER.read_bytes()), (old_path, restored))
    for file, raw in pinned:
        file.write_bytes(raw)
    return workspace, pinned


class NodeHistoryReorgPublicationEvents(unittest.TestCase):
    def test_same_transaction_original_and_reopen(self):
        with tempfile.TemporaryDirectory(prefix="trnm-reorg-publication-events-") as tmp:
            directory = Path(tmp)
            workspace, pinned = overlay(directory)
            binary = prior.owner.compile_owner(directory, workspace)
            run = subprocess.run([binary, "--exact", SELECTOR, "--nocapture", "--test-threads=1"],
                                 cwd=workspace, capture_output=True, timeout=120)
            self.assertEqual(run.returncode, 0, (run.stdout + run.stderr).decode())
            self.assertIn(b"1 passed; 0 failed", run.stdout)
            self.assertEqual(run.stderr, b"")
            observed = []
            for line in run.stdout.splitlines():
                _, marker, item = line.partition(b"HIA_REORG_EVENTS ")
                if marker:
                    label, status, frame = item.split()
                    observed.append((label, int(status), bytes.fromhex(frame.decode())))
            for file, raw in pinned:
                self.assertEqual(file.read_bytes(), raw)
            self.assertEqual((workspace / prior.owner.CARGO).read_bytes(),
                             (ROOT / prior.owner.CARGO).read_bytes())
            prior.owner.retained.exact_sources()

        self.assertEqual({label for label, _, _ in observed},
                         {b"real", b"missing", b"extra", b"ordinal", b"kind", b"block"})
        self.assertTrue(all((label == b"real") == (status == 0)
                            for label, status, _ in observed))
        real = [frame for label, _, frame in observed if label == b"real" and frame[:2] == b"\3\3"]
        self.assertTrue(real)
        self.assertEqual([int.from_bytes(real[0][10+i*48:18+i*48], "little") for i in range(3)],
                         [0, 1, 1])
        cap, too_many = bytes(48*64), bytes(48*65)
        abi = [(b"", 100), (real[0][:-1], 100), (real[0]+b"\0", 100),
               (b"\0\0", 0), (b"\x40\x40"+cap*2, 0),
               (b"\x41\x41"+too_many*2, 100)]
        # Original transaction fixture repeats the same logical vectors over cuts.
        rows = list(dict.fromkeys((frame, status) for _, status, frame in observed)) + abi
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                self.assertEqual(native.receipt["chain_migration"]["backend"], backend)
                args = [(frame, b"output sentinel", b"scratch sentinel") for frame, _ in rows]
                hits = native.call_many([("f0", call) for call in args])
                for result, call, (_, status) in zip(hits, args, rows, strict=True):
                    result.require_returned()
                    self.assertEqual((result.value, result.arguments), (status, list(call)))
                print(f"Node reorg publication {backend}: {len(observed)} original SQL reads, "
                      f"{len(rows) - len(abi)} distinct original frames, {len(abi)} ABI cases",
                      flush=True)
