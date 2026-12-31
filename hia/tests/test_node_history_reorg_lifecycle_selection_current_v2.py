"""Real bounded M05 SQLite lifecycle bindings and original readback verdicts."""
from hashlib import sha256
from io import BytesIO
from itertools import islice
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests import test_node_history_persistent_full_owner_current_v2 as owner

ROOT = owner.ROOT
SOURCE = ROOT / "hia/src/node/reorg_lifecycle_selection.hepta"
DRIVER = Path(__file__).with_name("rust_reorg_lifecycle_probe.rs")
PATH = Path("trillionnium/crates/trnm-pon-node/src/store/reorg_cancellation.rs")
BINDS = b"""        let row = self.last_reorg_lifecycle()?;
        ensure(
            Some(row.operation) == expected.operation"""
OBSERVATION = b"""        #[cfg(test)]
        observe_lifecycle_binding(&row, expected, outcome, cursor, reason);
"""
PIN = {
    PATH: "e728928074fc586ea32e5b7e8933fa5dd668de3c8031405db2c170ac91917b1b",
    PATH.with_suffix("") / "tests.rs":
        "2b914cba0efefed6368a5fc9a659380bfe9b2a4d15379df3cdc9ec72cd5db902",
}
TESTS = (
    "cancellation_terminates_only_staging_and_preserves_full_active_state",
    "late_staging_cancellation_and_postcommit_control_cannot_rewrite_active_facts",
    "foreign_sqlite_commit_cannot_use_a_stale_termination_reservation",
    "cancelled_lifecycle_survives_explicit_authenticated_migration_without_rewriting_source",
    "separate_history_snapshot_rechecks_the_cancelled_owner_lifecycle",
)


def overlay(directory):
    # Same known complete original owner workspace, locked compile graph, and
    # embedded policy inputs as the earlier Node full owner comparison.
    owner.retained.exact_sources()
    workspace = directory / "original"
    (workspace / "trillionnium").mkdir(parents=True)
    git = ["git", "-C", ROOT]
    for revision, target, paths in (
        (owner.retained.ORIGINAL, workspace / "trillionnium", []),
        ("HEAD", workspace, ["config/pon"]),
    ):
        raw = owner.retained.execute([*git, "archive", "--format=tar", revision, *paths], timeout=45).stdout
        with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
            archive.extractall(target, filter="data")
    for name in owner.BUILD_INPUTS:
        path = workspace / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(owner.retained.execute([*git, "show", "HEAD:" + name]).stdout)
    for file, digest in PIN.items():
        raw = (workspace / file).read_bytes()
        if raw != (ROOT / file).read_bytes() or sha256(raw).hexdigest() != digest:
            raise ValueError("Original lifecycle code or unchanged tests differ")
    original = (workspace / PATH).read_bytes()
    if original.count(BINDS) != 1:
        raise ValueError("Original unique readback predicate differs")
    right = original.index(BINDS) + len(BINDS)
    right = original.index(b',\n            "REORG_LIFECYCLE"', right)
    start = original.index(BINDS) + BINDS.index(b"Some(row.operation)")
    clause = original[start:right]
    token = b"__PINNED_ORIGINAL_PREDICATE__"
    helper = DRIVER.read_bytes()
    if helper.count(token) != 1:
        raise ValueError("Readback comparison probe changed")
    include = b'\n#[cfg(test)]\ninclude!("reorg_lifecycle_probe.rs");\n'
    cut = original.index(BINDS) + len(b"        let row = self.last_reorg_lifecycle()?;\n")
    patched = original[:cut] + OBSERVATION + original[cut:] + include
    if patched[:-len(include)].replace(OBSERVATION, b"", 1) != original:
        raise ValueError("Original owner was not preserved across test-only observation")
    wire = helper.replace(token, clause, 1)
    (workspace / PATH).write_bytes(patched)
    addon = (workspace / PATH).with_name("reorg_lifecycle_probe.rs")
    addon.write_bytes(wire)
    return workspace, ((workspace / PATH, patched), (addon, wire))


class NodeHistoryReorgLifecycleSelectionCurrentV2(unittest.TestCase):
    def test_actual_current_reorg_lifecycle_rows(self):
        observed = {}
        with tempfile.TemporaryDirectory(prefix="trnm-reorg-lifecycle-original-") as t:
            directory = Path(t)
            workspace, staged = overlay(directory)
            binary = owner.compile_owner(directory, workspace)
            for name in TESTS:
                checked = subprocess.run(
                    [binary, "--exact", f"store::reorg_cancellation::tests::{name}",
                     "--nocapture", "--test-threads=1"],
                    cwd=workspace, capture_output=True, timeout=90)
                self.assertEqual(checked.returncode, 0, (checked.stdout + checked.stderr).decode())
                self.assertIn(b"1 passed; 0 failed", checked.stdout)
                values = []
                for row in checked.stdout.splitlines():
                    marker = b"HIA_RCL1 "
                    if marker not in row:
                        continue
                    kind, status, payload = row.partition(marker)[2].split()
                    values.append((bytes.fromhex(payload.decode("ascii")), int(status), int(kind)))
                self.assertTrue(values, name)
                observed[name] = values
            for path, raw in staged:
                self.assertEqual(path.read_bytes(), raw)
            self.assertEqual((workspace / owner.CARGO).read_bytes(), (ROOT / owner.CARGO).read_bytes())
            for path, digest in PIN.items():
                self.assertEqual(sha256((ROOT / path).read_bytes()).hexdigest(), digest)
            owner.retained.exact_sources()

        probes = [case for values in observed.values() for case in values]
        real = [frame for frame, outcome, kind in probes if kind == 0 and outcome == 0]
        states = {int.from_bytes(frame[168:176], "little") for frame in real}
        self.assertEqual(states, {0, 1, 2})
        self.assertEqual({i for _, _, i in probes}, set(range(12)))
        self.assertTrue(all((i == 0) == (s == 0) for _, s, i in probes))
        good = real[0]
        trials = [(good[:-1], 100), (good+b"\x00", 100), (b"?" + good[1:], 100),
                  (good[:4]+b"\x02"+good[5:], 100),
                  (good[:7]+b"\x01"+good[8:], 100),
                  (good[:8]+b"\x61"+good[9:], 100)]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as module:
                self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
                data = iter([(f, s) for f, s, _ in probes] + trials)
                while batch := list(islice(data, 48)):
                    calls = [(frame, b"output sentinel", b"work sentinel") for frame, _ in batch]
                    for hit, args, (_, status) in zip(
                        module.call_many([("f0", case) for case in calls]), calls, batch, strict=True,
                    ):
                        hit.require_returned()
                        self.assertEqual((hit.value, hit.arguments), (status, list(args)))
                print(f"Live original reorg reservation {backend}: {len(real)} SQLite readbacks "
                      f"in five untouched tests, {len(probes)-len(real)} typed controls "
                      f"and {len(trials)} ABI refusals", flush=True)
