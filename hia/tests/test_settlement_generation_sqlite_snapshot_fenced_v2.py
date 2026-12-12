"""Prove real same-path lstat → admitted SQLite execution on both native backends."""
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import expected as event_hash, raw_event
from hia.tests.test_settlement_generation_sqlite_snapshot_v2 import (
    ROOT, expected, original, provider_dependencies,
)

SOURCE = ROOT / "hia/platform/generation_sqlite_snapshot_fenced_v2/snapshot.hepta"
SUFFIXES = ["", "-journal", "-wal", "-shm"]


class FencedGenerationSnapshotTests(unittest.TestCase):
    def test_same_native_path_preflight_and_admitted_read(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-fenced-") as name:
            fixture = Path(name).resolve()
            originals = original(fixture)
            out = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), out).run()
            provenance = Reader()
            check_provider(provenance.read, out, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]

            def invoke(reader, db, journal, rewind=False):
                request = {"reader": [str(reader.library), reader.artifact_sha256],
                           "provider": [str(provider), digest], "directory": str(fixture),
                           "database": str(db), "identity": journal.hex(),
                           "rewind_fixture": rewind}
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_snapshot_fenced_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True,
                    timeout=40, check=True)
                self.assertEqual(result.stderr, "")
                return json.loads(result.stdout)

            def ok(reader, db, journal, rows, rewind=False):
                # A physical read-only WAL client can leave valid sidecars for the
                # subsequent observer; take the actual pre-call fixture state.
                observed = []
                for phase, suffix in enumerate(SUFFIXES, 30):
                    sibling = Path(str(db) + suffix)
                    observed.append([phase, 15, 24, 0 if sibling.is_file() else 2])
                got = invoke(reader, db, journal, rewind)
                self.assertEqual((got["status"], got["result"], got["released"], got["changed"]),
                                 (0, expected(journal, rows).hex(), 0, rewind))
                self.assertEqual(got["inspected"], SUFFIXES)
                self.assertEqual(got["transcript"][:5], observed + [[1, 2, 24, 0]])
                self.assertEqual(got["transcript"][-1], [23, 3, 24, 0])

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader:
                    for i, (journal, rows, _, _) in enumerate(originals, 1):
                        db = fixture / f"events-{i}.sqlite"
                        before = hashlib.sha256(db.read_bytes()).digest()
                        ok(reader, db, journal, rows)
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    journal, rows, _, _ = originals[0]
                    source = fixture / "events-1.sqlite"
                    held = fixture / f"{backend}-held.sqlite"
                    shutil.copyfile(source, held)
                    ok(reader, held, journal, rows, rewind=True)
                    ok(reader, held, journal, rows[:2])
                    live_db = fixture / f"{backend}-live.sqlite"
                    shutil.copyfile(source, live_db)
                    writer = sqlite3.connect(live_db)
                    try:
                        self.assertEqual(writer.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
                        writer.execute("BEGIN IMMEDIATE")
                        self.assertTrue(live_db.with_name(live_db.name + "-wal").is_file())
                        self.assertTrue(live_db.with_name(live_db.name + "-shm").is_file())
                        ok(reader, live_db, journal, rows)
                    finally:
                        writer.close()

                    for i, suffix in enumerate(SUFFIXES):
                        db = fixture / f"{backend}-link-{i}.sqlite"
                        side = Path(str(db) + suffix)
                        if suffix:
                            shutil.copyfile(source, db)
                        side.symlink_to(fixture / "dangling")
                        got = invoke(reader, db, journal)
                        self.assertEqual((got["status"], got["result"], got["released"]),
                                         (100, None, 0))
                        self.assertEqual(got["inspected"], SUFFIXES[:i+1])
                        self.assertEqual([event[1] for event in got["transcript"]], [15]*(i+1))
                        self.assertTrue(side.is_symlink())

                    db = fixture / f"{backend}-bad-borsh.sqlite"
                    shutil.copyfile(source, db)
                    sequence, original_payload, _ = rows[-1]
                    bad = b"\xff" + original_payload[1:]
                    root = event_hash(raw_event(journal, rows[-2][2], sequence, bad))
                    with sqlite3.connect(db) as writer:
                        writer.execute("UPDATE native_generation_events_v2 SET payload=?,root=? WHERE sequence=?",
                                       (bad, root, sequence))
                        writer.execute("UPDATE native_generation_meta_v2 SET root=?", (root,))
                    writer.close()
                    got = invoke(reader, db, journal)
                    self.assertEqual((got["status"], got["result"]), (100, None))
                    self.assertGreater(got["released"], 0)
                    self.assertEqual(got["inspected"], SUFFIXES)
                    self.assertEqual(got["transcript"][4], [1, 2, 24, 0])
                    self.assertEqual(got["transcript"][-1][:2], [17, 8])
                    self.assertNotIn(20, [r[0] for r in got["transcript"]])
