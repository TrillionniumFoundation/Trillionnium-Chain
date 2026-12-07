"""Verify same-transaction native semantic replay on a genuine SQLite owner."""
import json
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import expected as event_hash, raw_event
from hia.tests.test_settlement_generation_sqlite_snapshot_v2 import ROOT, original, provider_dependencies

SOURCE = ROOT / "hia/platform/generation_sqlite_semantic_prefix_v2/snapshot.hepta"


class SemanticGenerationSnapshotTests(unittest.TestCase):
    def test_native_semantics_require_one_held_read_snapshot_and_actual_close(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-fenced-semantic-") as d:
            fixture = Path(d).resolve()
            originals = original(fixture)
            out = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), out).run()
            provenance = Reader()
            check_provider(provenance.read, out, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]

            def invoke(reader, database, journal, rewind=False):
                req = {"reader": [str(reader.library), reader.artifact_sha256],
                       "provider": [str(provider), digest], "directory": str(fixture),
                       "database": str(database), "identity": journal.hex(),
                       "rewind_fixture": rewind, "confirm_terminal": True}
                got = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_snapshot_fenced_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(req), text=True, capture_output=True, timeout=40)
                self.assertEqual((got.returncode, got.stderr), (0, ""))
                return json.loads(got.stdout)

            def accept(got, rows, changed=False):
                prepare, intent, bind = [payload for _, payload, _ in rows]
                job = bind[33:]
                candidate = struct.pack("<QB", len(job), 7) + intent[1:33] + prepare[218:250] + intent[33:209] + job
                self.assertEqual((got["status"], got["result"], got["released"], got["changed"]),
                                 (0, candidate.hex(), 0, changed))
                self.assertEqual(got["transcript"][-1], [23, 3, 24, 0])
                self.assertEqual(got["transcript"][-6:-3], [[18, 7, 24, sqlite3.SQLITE_DONE], [19, 9, 24, 0], [20, 5, 24, 0]])

            with sqlite3.connect(fixture / "events-1.sqlite") as reader_conn:
                self.assertEqual(reader_conn.execute("PRAGMA journal_mode").fetchone(), ("wal",))
            reader_conn.close()
            journal, rows, _, _ = originals[0]
            source = fixture / "events-1.sqlite"
            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as reader:
                    for i, (j, original_rows, _, _) in enumerate(originals, 1):
                        accept(invoke(reader, fixture / f"events-{i}.sqlite", j), original_rows)
                    rewound = fixture / f"{backend}-held.sqlite"
                    shutil.copyfile(source, rewound)
                    accept(invoke(reader, rewound, journal, rewind=True), rows, changed=True)
                    short = invoke(reader, rewound, journal)
                    self.assertEqual((short["status"], short["result"]), (100, None))
                    self.assertGreater(short["released"], 0)
                    self.assertEqual(short["transcript"][-1], [18, 7, 24, sqlite3.SQLITE_DONE])

                    bad = fixture / f"{backend}-invalid-record.sqlite"
                    shutil.copyfile(source, bad)
                    sequence, raw, _ = rows[-1]
                    invalid = raw[:1] + bytes(32) + raw[33:]
                    root = event_hash(raw_event(journal, rows[-2][2], sequence, invalid))
                    with sqlite3.connect(bad) as writer:
                        writer.execute("UPDATE native_generation_events_v2 SET payload=?,root=? WHERE sequence=?",
                                       (invalid, root, sequence))
                        writer.execute("UPDATE native_generation_meta_v2 SET root=?", (root,))
                    writer.close()
                    failure = invoke(reader, bad, journal)
                    self.assertEqual((failure["status"], failure["result"]), (100, None))
                    self.assertGreater(failure["released"], 0)
                    self.assertEqual(failure["transcript"][-1], [18, 7, 24, sqlite3.SQLITE_DONE])
                    self.assertTrue(all(x[0] != 19 for x in failure["transcript"]))
