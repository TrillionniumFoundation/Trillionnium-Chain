"""Main-file custody sampled on the real retained writer at commit boundaries."""
from contextlib import closing
import json
import os
from pathlib import Path
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_pair_owner_v2.build import LinkedOwner
from hia.platform.generation_sqlite_pair_owner_v2.fixture_host import frame
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_initialization_handoff import physical
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_task_operation_binding_v2 import execute

GATE = ROOT / "hia/platform/generation_sqlite_custody_v2/custody.hepta"
OBS = struct.Struct("<12Q")
PROVIDER = struct.Struct("<5Q")
BEFORE = [(2, 16, 5, 0), (2, 16, 5, 0), (4, 31, 5, 0)]
AFTER = (4, 32, 7, 101)


class GenerationSqliteTransactionCustodyTests(unittest.TestCase):
    def test_real_writer_keeps_sampled_main_identity_before_and_after_commit(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-owner-transaction-custody-") as name:
            fixture = Path(name).resolve()
            controls = fixture / "rust-original"
            controls.mkdir(mode=0o700)
            snapshots = original(controls)
            probe = cold_probe(fixture)
            provider = ProviderBuild(provider_dependencies(), fixture / "provider").run()

            def run(owner, db, pair, cut):
                message = {"image": [str(owner.library), owner.artifact_sha256],
                           "directory": str(fixture), "database": str(db),
                           "input": pair.hex(), "observe_custody": True}
                env = {k: v for k, v in os.environ.items() if not k.startswith("TRNM_GHO_")}
                with tempfile.TemporaryFile() as custody, tempfile.TemporaryFile() as physical_trace:
                    env.update(TRNM_GHO_CUSTODY_TRACE_FD=str(custody.fileno()),
                               TRNM_GHO_TRACE_FD=str(physical_trace.fileno()))
                    if cut:
                        env.update(TRNM_GHO_KILL_ACTION="4", TRNM_GHO_KILL_PHASE=str(cut))
                    proc = subprocess.run(
                        [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_pair_owner_v2.fixture_host"],
                        input=json.dumps(message), text=True, capture_output=True, timeout=40,
                        cwd=ROOT, env=env, pass_fds=(custody.fileno(), physical_trace.fileno()))
                    custody.seek(0)
                    physical_trace.seek(0)
                    return proc, list(OBS.iter_unpack(custody.read())), list(PROVIDER.iter_unpack(physical_trace.read()))

            for backend in ("direct", "selfhost"):
                with LinkedOwner(backend, provider.parent, observed=True, custody_fixture=True) as owner, NativeModule(
                        GATE, byte_exports=("f0",), backend=backend) as gate:
                    for i, (journal, rows, _, rust_final) in enumerate(snapshots, 1):
                        source = controls / f"events-{i}.sqlite"
                        for cut in (31, 32, None):
                            with self.subTest(backend=backend, journal=i, cut=cut):
                                db = fixture / f"{backend}-{i}-{cut}.sqlite"
                                with closing(sqlite3.connect(source)) as rust, closing(sqlite3.connect(db)) as local:
                                    rust.backup(local)
                                    with local:
                                        local.execute("DELETE FROM native_generation_events_v2 WHERE sequence > 1")
                                        local.execute("UPDATE native_generation_meta_v2 SET sequence=1,root=?", (rows[0][2],))
                                prior = execute([probe, db]).stdout
                                st = db.stat(follow_symlinks=False)
                                kernel = (st.st_dev, st.st_ino)
                                _, intent, bind_job = (row[1] for row in rows)
                                proc, captured, trace = run(
                                    owner, db, frame(journal, CONFIG, intent, bind_job, db), cut)
                                expected = BEFORE if cut == 31 else BEFORE + [AFTER]
                                self.assertEqual([row[:4] for row in captured], expected, (captured, proc.stderr))
                                self.assertNotEqual(captured[0][4], 0)
                                self.assertTrue(all(row[4] == captured[0][4] for row in captured))
                                self.assertEqual([row[5:] for row in captured], [(1,) + kernel * 3] * len(expected))
                                cases = [("f0", [struct.pack("<6Q", *row[6:]), b"out", b"work"])
                                         for row in captured]
                                for got, (_, args) in zip(gate.call_many(cases), cases, strict=True):
                                    got.require_returned()
                                    self.assertEqual((got.value, got.arguments), (0, args))
                                self.assertEqual(trace.count((2, 30, 10, 24, 0)), 2)
                                self.assertEqual(trace.count((4, 32, 7, 24, 101)), int(cut != 31))
                                if cut:
                                    self.assertEqual((proc.returncode, proc.stdout, proc.stderr),
                                                     (-signal.SIGKILL, "", ""))
                                    self.assertEqual(trace[-1][:3], (4, cut, 5 if cut == 31 else 7))
                                else:
                                    self.assertEqual((proc.returncode, proc.stderr), (0, ""))
                                    result = json.loads(proc.stdout)
                                    self.assertEqual(result["status"], 0)
                                    self.assertEqual(bytes.fromhex(result["output"])[:40],
                                                     struct.pack("<Q", 3) + rows[-1][2])
                                    self.assertEqual(trace[-1], (5, 23, 3, 24, 0))
                                committed = cut != 31
                                count = 3 if committed else 1
                                self.assertEqual(physical(db), ("wal", (journal, CONFIG, count, rows[count-1][2]),
                                                                rows[:count]))
                                self.assertEqual(execute([probe, db]).stdout, rust_final if committed else prior)
