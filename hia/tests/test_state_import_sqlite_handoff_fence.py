"""Real native M13 fence writes, exact original CAS, durable sync and cold readback."""
import errno
import hashlib
import json
from pathlib import Path
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_state_import_snapshot_shadow import CRATE, _build_original, _run
from hia.tests.test_state_import_sqlite_cold_read import OWNER, ROOT
from hia.tests.test_state_import_sqlite_handoff_read import (
    ADAPTER as READ_ADAPTER, actual_raw, alter, retained_fixture,
)

ADAPTER = ROOT / "hia/tests/rust_state_import_handoff_fence_reference.rs"


class StateImportSqliteHandoffFence(unittest.TestCase):
    def test_native_original_fence_transactions_crashes_sync_and_concurrent_writers(self):
        source = CRATE / "src/lib.rs"
        source_before = hashlib.sha256(source.read_bytes()).digest()
        with tempfile.TemporaryDirectory(prefix="m13-handoff-fence-") as tmp, NativeModule(
            OWNER / "handoff_fence.hepta", byte_exports=("f0",), backend="selfhost"
        ) as native:
            directory = Path(tmp).resolve()
            adapter = directory / "original-fence.rs"
            old = READ_ADAPTER.read_bytes()
            self.assertEqual(old.count(b"fn main()"), 1)
            adapter.write_bytes(retained_fixture(source.read_bytes())
                                + old.replace(b"fn main()", b"fn fixture_main()", 1)
                                + b"\n" + ADAPTER.read_bytes())
            original, dependency = _build_original(directory, adapter, ("sha2",))
            provider = ProviderBuild(dependency, directory / "provider").run()
            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            provider_digest = provenance.checked[str(provider)]["sha256"]
            owned = directory / "owned"
            owned.mkdir(mode=0o700)
            reason = bytes(range(32))
            peer_reason = bytes(range(32, 64))
            cases = []

            def initialize(name, phase):
                db = owned / (name + ".db")
                _run([original, "init-installed" if phase >= 3 else "init", db])
                if phase >= 2:
                    _run([original, "project-installed" if phase >= 3 else "project", db])
                for step, mode in ((3, "install-installed"), (4, "cas-installed"),
                                   (5, "cutover-installed"), (6, "ready-installed")):
                    if phase >= step:
                        _run([original, mode, db])
                self.assertEqual(actual_raw(db)[46], phase)
                return db

            def clone(db, name):
                copy = owned / (name + ".db")
                with sqlite3.connect(db) as old_connection, sqlite3.connect(copy) as new_connection:
                    old_connection.backup(new_connection)
                self.assertEqual(actual_raw(copy), actual_raw(db))
                return copy

            def cold(db):
                read = _run([original, "read", db]).stdout
                raw = actual_raw(db)
                self.assertEqual(read, raw[:40])
                self.assertEqual(raw[8:40], raw[-32:])
                return raw

            def reference(db, supplied=reason):
                _run([original, "fence-reason", db, supplied.hex()])
                return cold(db)

            def invoke(db, supplied=reason, **fault):
                message = {
                    "reader": [str(native.library), native.artifact_sha256],
                    "provider": [str(provider), provider_digest],
                    "directory": str(owned), "database": str(db), "reason": supplied.hex(),
                    "original": str(original), "peer_reason": peer_reason.hex(), **fault,
                }
                child = subprocess.run(
                    [sys.executable, "-I", "-S", "-B", str(OWNER / "handoff_fence_host.py")],
                    input=json.dumps(message), capture_output=True, text=True, check=False, timeout=60,
                )
                if fault.get("kill_after"):
                    self.assertEqual((child.returncode, child.stdout, child.stderr), (-signal.SIGKILL, "", ""))
                    cases.append({"name": db.name, "killed_after": fault["kill_after"]})
                    return None
                self.assertEqual((child.returncode, child.stderr), (0, ""), child.stdout)
                observation = json.loads(child.stdout)
                cases.append({"name": db.name, "status": observation["status"],
                              "updates": observation["updates"], "commits": observation["commits"],
                              "synchronized": observation["synchronized"],
                              "released": observation["released"],
                              "actual_commit_error": observation["actual_commit_error"],
                              "actual_fsync_error": observation["actual_fsync_error"]})
                return observation

            def accepted(observation, expected):
                self.assertEqual((observation["status"], observation["result"], observation["released"]),
                                 (0, expected.hex(), 0))
                self.assertEqual((observation["updates"], observation["commits"],
                                  observation["synchronized"], observation["sqlite_opens"]), (1, 1, 2, 2))
                self.assertIsNone(observation["actual_fsync_error"])
                # Both actual fsync operations precede fresh SQLite readback.
                ops = [(phase, op) for phase, _, _, op, _, _ in observation["transcript"]]
                self.assertLess(ops.index((32, 19)), ops.index((35, 19)))
                self.assertLess(ops.index((35, 19)), ops.index((36, 18)))
                self.assertLess(ops.index((36, 18)), ops.index((33, 18)))
                self.assertEqual(ops[-1], (30, 3))

            for phase in range(1, 7):
                with self.subTest(phase=phase):
                    baseline = initialize(f"source-{phase}", phase)
                    prior = cold(baseline)
                    original_db = clone(baseline, f"original-{phase}")
                    native_db = clone(baseline, f"native-{phase}")
                    expected = reference(original_db)
                    self.assertEqual((expected[46], int.from_bytes(expected[:8], "big")),
                                     (255, int.from_bytes(prior[:8], "big") + 1))
                    self.assertEqual(expected[40+343:-65], prior[40+343:-33])
                    accepted(invoke(native_db), expected)
                    self.assertEqual(cold(native_db), expected)

            # Re-fencing is another genuine original transition, including its
            # revision increment and replacement reason; it is not a no-op retry.
            expected = reference(original_db, peer_reason)
            accepted(invoke(native_db, peer_reason), expected)
            self.assertEqual(cold(native_db), expected)

            def pair(name):
                native_db = clone(baseline, name)
                original_db = clone(baseline, name + "-original")
                return native_db, reference(original_db), original_db

            zero_db = clone(baseline, "zero-reason")
            zero_prior = cold(zero_db)
            refusal = subprocess.run([original, "fence-reason", zero_db, bytes(32).hex()],
                                     capture_output=True, timeout=15)
            self.assertNotEqual(refusal.returncode, 0)
            denied = invoke(zero_db, bytes(32))
            self.assertEqual((denied["status"], denied["result"], denied["transcript"], denied["released"]),
                             (100, None, [], 0))
            self.assertEqual(cold(zero_db), zero_prior)

            for name, sql in (("bad-checksum", "UPDATE migration_handoff_record_v0 SET record_digest=zeroblob(32)"),
                              ("bad-application", "PRAGMA application_id=0")):
                bad = clone(baseline, name)
                alter(bad, sql)
                before = actual_raw(bad)
                denied = invoke(bad)
                self.assertEqual((denied["status"], denied["result"], denied["updates"], denied["commits"]),
                                 (100, None, 0, 0))
                self.assertEqual(actual_raw(bad), before)
                refused = subprocess.run([original, "fence-reason", bad, reason.hex()],
                                         capture_output=True, timeout=15)
                self.assertNotEqual(refused.returncode, 0)

            overflow = clone(baseline, "revision-overflow")
            body = bytearray(actual_raw(overflow)[40:-32])
            body[7:15] = struct.pack(">Q", (1 << 63) - 1)
            domain = b"trnm.migration.handoff-record.v0"
            digest = hashlib.sha256(struct.pack(">Q", len(domain)) + domain
                                    + struct.pack(">Q", len(body)) + body).digest()
            alter(overflow, "UPDATE migration_handoff_record_v0 SET revision=?,record_digest=?,record=?",
                  (1 << 63) - 1, digest, body + digest)
            overflow_prior = cold(overflow)
            original_overflow = clone(overflow, "revision-overflow-original")
            refused = subprocess.run([original, "fence-reason", original_overflow, reason.hex()],
                                     capture_output=True, timeout=15)
            self.assertNotEqual(refused.returncode, 0)
            self.assertEqual(cold(original_overflow), overflow_prior)
            denied = invoke(overflow)
            self.assertEqual((denied["status"], denied["result"], denied["updates"], denied["commits"]),
                             (100, None, 0, 0))
            self.assertEqual(cold(overflow), overflow_prior)

            contended, expected, _ = pair("concurrent-writer")
            observation = invoke(contended, contend_before_update=True)
            accepted(observation, expected)
            self.assertNotEqual(observation["blocked_writer"]["returncode"], 0)
            self.assertEqual(observation["blocked_writer"]["stdout"], "")
            self.assertIn("locked", observation["blocked_writer"]["stderr"].lower())
            self.assertEqual(cold(contended), expected)

            held, expected, _ = pair("held-reader")
            held_prior = cold(held)
            with sqlite3.connect(held) as held_connection:
                held_connection.execute("BEGIN DEFERRED")
                first = held_connection.execute("SELECT record FROM migration_handoff_record_v0").fetchone()[0]
                accepted(invoke(held), expected)
                second = held_connection.execute("SELECT record FROM migration_handoff_record_v0").fetchone()[0]
                self.assertEqual((first, second), (held_prior[40:], held_prior[40:]))
                held_connection.rollback()
            self.assertEqual(cold(held), expected)

            changed, expected, expected_db = pair("writer-after-commit")
            later = reference(expected_db, peer_reason)
            observation = invoke(changed, advance_after_commit=True)
            self.assertEqual((observation["status"], observation["result"], observation["advanced"],
                              observation["updates"], observation["commits"], observation["synchronized"]),
                             (100, None, True, 1, 1, 2))
            self.assertEqual(cold(changed), later)
            self.assertNotEqual(later, expected)

            failed_commit, _, _ = pair("commit-io-failure")
            commit_prior = cold(failed_commit)
            observation = invoke(failed_commit, fail_commit=True)
            self.assertEqual((observation["status"], observation["result"], observation["updates"],
                              observation["commits"], observation["synchronized"],
                              observation["actual_commit_error"]), (100, None, 1, 0, 0, sqlite3.SQLITE_IOERR))
            self.assertIsInstance(observation["closed_wal_descriptor"], int)
            self.assertGreater(observation["released"], 0)
            self.assertEqual(cold(failed_commit), commit_prior)

            for location in ("file", "parent"):
                failed_sync, expected, _ = pair(f"sync-failure-{location}")
                observation = invoke(failed_sync, fail_fsync=location)
                self.assertEqual((observation["status"], observation["result"], observation["commits"],
                                  observation["actual_fsync_error"]), (100, None, 1, errno.EBADF))
                self.assertEqual(observation["synchronized"], 0 if location == "file" else 1)
                self.assertEqual(cold(failed_sync), expected)

            for seam in ("update", "commit", "file-sync", "sync"):
                cut, expected, _ = pair("kill-" + seam)
                prior = cold(cut)
                invoke(cut, kill_after=seam)
                self.assertEqual(cold(cut), prior if seam == "update" else expected)

            for kind in ("missing", "linked"):
                refused_path = owned / (kind + ".db")
                if kind == "linked":
                    refused_path.symlink_to(baseline)
                observed = invoke(refused_path)
                self.assertEqual((observed["status"], observed["result"], observed["sqlite_opens"],
                                  observed["updates"], observed["commits"]), (100, None, 0, 0, 0))
            self.assertEqual(len(cases), 23)
            print(json.dumps({"handoff_fence_native_cases": len(cases),
                              "native_artifact_sha256": native.artifact_sha256,
                              "provider_artifact_sha256": provider_digest,
                              "cases": cases}, sort_keys=True))
        self.assertEqual(hashlib.sha256(source.read_bytes()).digest(), source_before)
