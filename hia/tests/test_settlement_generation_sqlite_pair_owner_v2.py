"""Native ordered pair inside one original SQLite retained transaction."""
from contextlib import closing
import json
import os
import signal
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_pair_owner_v2.build import LinkedOwner
from hia.platform.generation_sqlite_pair_owner_v2.fixture_host import frame
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_initialization_handoff import physical
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_owner_v2 import CANARY
from hia.tests.test_task_operation_binding_v2 import execute

TRACE = struct.Struct("<5Q")


class GenerationSqlitePairOwnerTests(unittest.TestCase):
    def test_ordered_pair_commits_together_and_reversed_pair_never_appends(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-owner-ordered-pair-") as name:
            folder = Path(name).resolve()
            backend_db = folder / "original"
            backend_db.mkdir(mode=0o700)
            histories = original(backend_db)
            probe = cold_probe(folder)
            provider = ProviderBuild(provider_dependencies(), folder / "provider").run()

            def invoke(image, db, wire, cut=None):
                payload = {"image": [str(image.library), image.artifact_sha256],
                           "directory": str(folder), "database": str(db), "input": wire.hex()}
                with tempfile.TemporaryFile() as trace:
                    env = {k: v for k, v in os.environ.items() if not k.startswith("TRNM_GHO_")}
                    env["TRNM_GHO_TRACE_FD"] = str(trace.fileno())
                    if cut is not None:
                        env.update(TRNM_GHO_KILL_ACTION=str(cut[0]), TRNM_GHO_KILL_PHASE=str(cut[1]))
                    call = subprocess.run(
                        [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_pair_owner_v2.fixture_host"],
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

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), LinkedOwner(backend, provider.parent,
                                                              observed=True) as owner:
                    for i, (journal, rows, _, original_point) in enumerate(histories, 1):
                        source = backend_db / f"events-{i}.sqlite"
                        db = folder / f"{backend}-{i}.sqlite"
                        # Only the fixture setup writes with Python. The tested
                        # pair and its transaction are wholly native on db.
                        with closing(sqlite3.connect(source)) as rust, closing(sqlite3.connect(db)) as local:
                            rust.backup(local)
                            with local:
                                local.execute("DELETE FROM native_generation_events_v2 WHERE sequence > 1")
                                local.execute("UPDATE native_generation_meta_v2 SET sequence=1,root=?", (rows[0][2],))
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
