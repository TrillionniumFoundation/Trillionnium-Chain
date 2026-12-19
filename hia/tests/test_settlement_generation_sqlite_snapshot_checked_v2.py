"""Verify original event hashes before accepting each physical SQLite row."""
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
from hia.tests.test_settlement_generation_sqlite_snapshot_v2 import (
    ROOT, expected, original, provider_dependencies,
)

SOURCE = ROOT / "hia/platform/generation_sqlite_snapshot_checked_v2/snapshot.hepta"


class CheckedGenerationSnapshotTests(unittest.TestCase):
    def test_original_chain_checked_before_commit_in_both_emitters(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-snapshot-") as name:
            fixture = Path(name).resolve()
            originals = original(fixture)
            output = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), output).run()
            provenance = Reader()
            check_provider(provenance.read, output, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]

            def invoke(reader, db, journal, rewind=False):
                request = {"reader": [str(reader.library), reader.artifact_sha256],
                           "provider": [str(provider), digest], "directory": str(fixture),
                           "database": str(db), "identity": journal.hex(),
                           "rewind_fixture": rewind}
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_snapshot_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True,
                    timeout=40, check=True)
                self.assertEqual(result.stderr, "")
                return json.loads(result.stdout)

            def ok(reader, db, journal, rows, *, rewind=False):
                got = invoke(reader, db, journal, rewind)
                self.assertEqual((got["status"], got["result"], got["released"], got["changed"]),
                                 (0, expected(journal, rows).hex(), 0, rewind))
                self.assertEqual(got["transcript"][0], [1, 2, 24, 0])
                self.assertEqual(got["transcript"][-1], [23, 3, 24, 0])
                self.assertEqual(sum(row[:2] == [17, 8] for row in got["transcript"]), len(rows))

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader:
                    for i, (journal, rows, _, _) in enumerate(originals, 1):
                        db = fixture / f"events-{i}.sqlite"
                        before = hashlib.sha256(db.read_bytes()).digest()
                        ok(reader, db, journal, rows)
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    journal, rows, _, _ = originals[0]
                    for tag, sql, value, ordinal in (
                        ("payload", "UPDATE native_generation_events_v2 SET payload=? WHERE sequence=2",
                         bytes([rows[1][1][0] ^ 1]) + rows[1][1][1:], 2),
                        ("root", "UPDATE native_generation_events_v2 SET root=? WHERE sequence=2",
                         bytes([rows[1][2][0] ^ 1]) + rows[1][2][1:], 2),
                        ("head", "UPDATE native_generation_events_v2 SET payload=? WHERE sequence=3",
                         bytes([rows[2][1][0] ^ 1]) + rows[2][1][1:], 3),
                    ):
                        with self.subTest(altered=tag):
                            db = fixture / f"{backend}-{tag}.sqlite"
                            shutil.copyfile(fixture / "events-1.sqlite", db)
                            with sqlite3.connect(db) as writer:
                                writer.execute(sql, (value,))
                            writer.close()
                            before = hashlib.sha256(db.read_bytes()).digest()
                            got = invoke(reader, db, journal)
                            self.assertEqual((got["status"], got["result"]), (100, None))
                            self.assertGreater(got["released"], 0)
                            self.assertEqual(got["transcript"][-1][:2], [17, 8])
                            self.assertEqual(sum(row[:2] == [17, 8] for row in got["transcript"]),
                                             ordinal)
                            self.assertNotIn(20, [row[0] for row in got["transcript"]])
                            self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    held = fixture / f"{backend}-held.sqlite"
                    shutil.copyfile(fixture / "events-1.sqlite", held)
                    ok(reader, held, journal, rows, rewind=True)
                    ok(reader, held, journal, rows[:2])
