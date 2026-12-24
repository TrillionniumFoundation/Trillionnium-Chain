"""Native ordered pair inside one original SQLite retained transaction."""
from contextlib import closing
import hashlib
import json
import os
import signal
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unittest

from hia.platform.generation_sqlite_pair_owner_v2.build import LinkedOwner
from hia.platform.generation_sqlite_pair_owner_v2.fixture_host import frame
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_initialization_handoff import physical
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_owner_v2 import CANARY
from hia.tests.test_task_operation_binding_v2 import execute

TRACE = struct.Struct("<5Q")
RECONCILE = ROOT / "hia/platform/generation_sqlite_reconcile_history_v2/reconcile.hepta"
HELD_READ_END = (3, 19, 9, 24, 0)


class GenerationSqlitePairOwnerTests(unittest.TestCase):
    def test_ordered_pair_commits_together_and_reversed_pair_never_appends(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-batch-reopen-history-pair-") as name:
            folder = Path(name).resolve()
            backend_db = folder / "original"
            backend_db.mkdir(mode=0o700)
            histories = original(backend_db)
            probe = cold_probe(folder)
            provider = ProviderBuild(provider_dependencies(), folder / "provider").run()

            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            provider_id = [str(provider), provenance.checked[str(provider)]["sha256"]]
            owner_command = [sys.executable, "-B", "-m",
                             "hia.platform.generation_sqlite_pair_owner_v2.fixture_host"]

            def invoke(image, db, wire, cut=None, cut_second=False, prior=None):
                payload = {"image": [str(image.library), image.artifact_sha256],
                           "directory": str(folder), "database": str(db), "input": wire.hex()}
                with tempfile.TemporaryFile() as trace:
                    env = {k: v for k, v in os.environ.items() if not k.startswith("TRNM_GHO_")}
                    env["TRNM_GHO_TRACE_FD"] = str(trace.fileno())
                    if cut is not None:
                        env.update(TRNM_GHO_KILL_ACTION=str(cut[0]), TRNM_GHO_KILL_PHASE=str(cut[1]))
                    if cut_second:
                        return None, self.cut_second_held_scan(
                            owner_command, payload, trace, env, db, prior)
                    call = subprocess.run(
                        owner_command,
                        input=json.dumps(payload), text=True, capture_output=True, timeout=45,
                        env=env, cwd=ROOT, pass_fds=(trace.fileno(),))
                    trace.seek(0)
                    rows = list(TRACE.iter_unpack(trace.read()))
                    if cut is not None:
                        self.assertEqual((call.returncode, call.stdout, call.stderr),
                                         (-signal.SIGKILL, "", ""), rows)
                        return None, rows
                    self.assertEqual((call.returncode, call.stderr), (0, ""), call.stderr)
                    return json.loads(call.stdout), rows

            def reconcile(reader, db, journal, seq, root, expected):
                before = hashlib.sha256(db.read_bytes()).digest()
                pins = journal + CONFIG + struct.pack("<Q", seq) + root
                request = {"directory": str(folder), "database": str(db), "pins": pins.hex(),
                           "reader": [str(reader.library), reader.artifact_sha256],
                           "provider": provider_id}
                call = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_reconcile_history_v2.fixture_host"],
                    input=json.dumps(request), text=True, capture_output=True, timeout=45, cwd=ROOT)
                self.assertEqual((call.returncode, call.stderr), (0, ""), call.stderr)
                result = json.loads(call.stdout)
                trace = result["transcript"]
                self.assertEqual((result["status"], result["changed"], result["released"]),
                                 (expected, False, 0), trace)
                self.assertEqual((trace[0], trace[-1]), ([1, 2, 24, 0], [23, 3, 24, 0]))
                self.assertTrue(all(row[1] in (2, 3, 5, 7, 8, 9) for row in trace), trace)
                self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

            def prepare(source, db, rows):
                # Only fixture setup writes with Python. The tested pair
                # and its transaction are wholly native on db.
                with closing(sqlite3.connect(source)) as rust, closing(sqlite3.connect(db)) as local:
                    rust.backup(local)
                    with local:
                        local.execute("DELETE FROM native_generation_events_v2 WHERE sequence > 1")
                        local.execute("UPDATE native_generation_meta_v2 SET sequence=1,root=?", (rows[0][2],))

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), LinkedOwner(backend, provider.parent,
                                                              observed=True) as owner, NativeModule(
                        RECONCILE, byte_exports=("f0",), backend=backend) as reader:
                    for i, (journal, rows, _, original_point) in enumerate(histories, 1):
                        source = backend_db / f"events-{i}.sqlite"
                        db = folder / f"{backend}-{i}.sqlite"
                        prepare(source, db, rows)
                        before = physical(db)
                        point = execute([probe, db]).stdout
                        _, intent, bind_job = (row[1] for row in rows)
                        reverse = frame(journal, CONFIG, bind_job, intent, db)
                        nope, trace = invoke(owner, db, reverse)
                        self.assertEqual(nope, {"status": 101, "output": CANARY.hex()})
                        self.assertTrue(trace and all(event[0] == 1 for event in trace))
                        self.assertEqual(physical(db), before)
                        # A valid first proposal with an invalid second must
                        # refuse before the first append, not only roll it back.
                        duplicate = frame(journal, CONFIG, intent, intent, db)
                        denied, trace = invoke(owner, db, duplicate)
                        self.assertEqual(denied, nope)
                        self.assertTrue(trace and all(event[0] == 1 for event in trace))
                        self.assertEqual(execute([probe, db]).stdout, point)
                        pair = frame(journal, CONFIG, intent, bind_job, db)
                        unpublished, trace = invoke(owner, db, pair, cut=(3, 19))
                        self.assertIsNone(unpublished)
                        self.assertEqual(trace[-1], (3, 19, 9, 24, 0))
                        self.assertIn((2, 30, 10, 24, 0), trace)
                        self.assertFalse(any(row[0] >= 4 for row in trace))
                        self.assertEqual(physical(db), before)
                        self.assertEqual(execute([probe, db]).stdout, point)
                        _, trace = invoke(owner, db, pair, cut_second=True, prior=before)
                        self.assertEqual(trace[-1], HELD_READ_END)
                        self.assertEqual(trace.count(HELD_READ_END), 2)
                        self.assertEqual(trace.count((2, 30, 10, 24, 0)), 2)
                        self.assertFalse(any(row[0] >= 4 for row in trace))
                        self.assertEqual(physical(db), before)
                        self.assertEqual(execute([probe, db]).stdout, point)
                        for seq, _, root in rows:
                            reconcile(reader, db, journal, seq, root, 0 if seq == 1 else 1)
                        accepted, trace = invoke(owner, db, pair)
                        self.assertEqual(accepted, {"status": 0, "output":
                            (struct.pack("<Q", 3) + rows[-1][2] + CANARY[40:]).hex()}, trace)
                        self.assertEqual([r[0] for j, r in enumerate(trace)
                                          if j == 0 or r[0] != trace[j-1][0]],
                                         [1, 2, 3, 2, 3, 4, 5], trace)
                        self.assertEqual(sum(row[:3] == (1, 6, 7) for row in trace), 1, trace)
                        self.assertEqual(sum(row[:3] == (4, 32, 7) for row in trace), 1, trace)
                        self.assertEqual(physical(db), ("wal", (journal, CONFIG, 3, rows[-1][2]), rows))
                        self.assertEqual(execute([probe, db]).stdout, original_point)

                        for action, phase, expected_last in (
                                (4, 32, (4, 32, 7, 24, 101)),
                                (5, 23, (5, 23, 3, 24, 0))):
                            lost = folder / f"{backend}-{i}-lost-{action}.sqlite"
                            prepare(source, lost, rows)
                            reply, lost_trace = invoke(owner, lost,
                                frame(journal, CONFIG, intent, bind_job, lost), cut=(action, phase))
                            self.assertIsNone(reply)
                            self.assertEqual(lost_trace[-1], expected_last)
                            self.assertEqual(lost_trace.count((2, 30, 10, 24, 0)), 2)
                            self.assertEqual(lost_trace.count((4, 32, 7, 24, 101)), 1)
                            self.assertEqual(physical(lost), ("wal", (journal, CONFIG, 3, rows[-1][2]), rows))
                            self.assertEqual(execute([probe, lost]).stdout, original_point)
                            for seq, _, root in rows:
                                reconcile(reader, lost, journal, seq, root, 0 if seq == 3 else 2)

    def cut_second_held_scan(self, command, payload, trace, env, db, prior):
        # Reuse the original observer: both barriers are after actual
        # held SELECT finalization. Release only the first barrier.
        read_gate, write_gate = os.pipe()
        env.update(TRNM_GHO_GATE_FD=str(read_gate), TRNM_GHO_GATE_ACTION="3", TRNM_GHO_GATE_PHASE="19")
        proc = None
        try:
            proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, env=env, cwd=ROOT,
                                    pass_fds=(trace.fileno(), read_gate))
            os.close(read_gate)
            read_gate = None
            proc.stdin.write(json.dumps(payload).encode())
            proc.stdin.close()
            proc.stdin = None
            limit = time.monotonic() + 15
            for occurrence in (1, 2):
                while True:
                    raw = os.pread(trace.fileno(), 65536, 0)
                    trace_rows = list(TRACE.iter_unpack(raw[:len(raw)//TRACE.size*TRACE.size]))
                    if trace_rows.count(HELD_READ_END) == occurrence:
                        break
                    self.assertIsNone(proc.poll(), trace_rows)
                    self.assertLess(time.monotonic(), limit, trace_rows)
                    time.sleep(0.01)
                # Separate actual readers still see old rows at both cuts.
                self.assertEqual(physical(db), prior)
                with closing(sqlite3.connect(db, timeout=0)) as rival:
                    with self.assertRaises(sqlite3.OperationalError) as busy:
                        rival.execute("BEGIN IMMEDIATE")
                    self.assertEqual(busy.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
                if occurrence == 1:
                    os.write(write_gate, b"G")
            proc.kill()
            out, err = proc.communicate(timeout=15)
            self.assertEqual((proc.returncode, out, err), (-signal.SIGKILL, b"", b""), trace_rows)
            return trace_rows
        finally:
            if read_gate is not None:
                os.close(read_gate)
            os.close(write_gate)
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.communicate(timeout=5)
