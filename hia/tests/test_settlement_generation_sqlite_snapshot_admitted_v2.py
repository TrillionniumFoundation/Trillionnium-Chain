"""Run the exact native Borsh validator on bounded physical SQLite loans."""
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
from hia.tests.test_settlement_generation_sqlite_snapshot_checked_v2 import SOURCE as HASH_CHECKED
from hia.tests.test_settlement_generation_sqlite_snapshot_v2 import (
    ROOT, expected, original, provider_dependencies,
)

SOURCE = ROOT / "hia/platform/generation_sqlite_snapshot_admitted_v2/snapshot.hepta"


class AdmittedGenerationSnapshotTests(unittest.TestCase):
    def test_borsh_in_physical_read_before_accepting_a_rehashed_payload(self):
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
                self.assertEqual(sum(row[:2] == [17, 8] for row in got["transcript"]), len(rows))
                self.assertEqual(got["transcript"][-1], [23, 3, 24, 0])

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader, NativeModule(
                        HASH_CHECKED, byte_exports=("f0",), backend=backend) as checked:
                    for i, (journal, rows, _, _) in enumerate(originals, 1):
                        db = fixture / f"events-{i}.sqlite"
                        before = hashlib.sha256(db.read_bytes()).digest()
                        ok(reader, db, journal, rows)
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    journal, rows, _, _ = originals[0]
                    seq, payload, _ = rows[-1]
                    self.assertEqual((seq, payload[0]), (3, 2))
                    for tag, body in (
                        ("enum-tag", b"\xff" + payload[1:]),
                        ("invalid-utf8", payload[:133] + b"\xff" + payload[134:]),
                        ("length-overrun", payload[:129] + b"\xff" * 4 + payload[133:]),
                        ("trailing", payload + b"\0"),
                    ):
                        with self.subTest(altered=tag):
                            db = fixture / f"{backend}-{tag}.sqlite"
                            shutil.copyfile(fixture / "events-1.sqlite", db)
                            root = event_hash(raw_event(journal, rows[-2][2], seq, body))
                            with sqlite3.connect(db) as writer:
                                writer.execute(
                                    "UPDATE native_generation_events_v2 SET payload=?,root=? WHERE sequence=?",
                                    (body, root, seq))
                                writer.execute("UPDATE native_generation_meta_v2 SET root=?", (root,))
                            writer.close()
                            before = hashlib.sha256(db.read_bytes()).digest()
                            ok(checked, db, journal, rows[:-1] + [(seq, body, root)])
                            got = invoke(reader, db, journal)
                            self.assertEqual((got["status"], got["result"]), (100, None))
                            self.assertGreater(got["released"], 0)
                            self.assertEqual(got["transcript"][-1][:2], [17, 8])
                            self.assertEqual(sum(row[:2] == [17, 8] for row in got["transcript"]), seq)
                            self.assertNotIn(20, [row[0] for row in got["transcript"]])
                            self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    held = fixture / f"{backend}-held.sqlite"
                    shutil.copyfile(fixture / "events-1.sqlite", held)
                    ok(reader, held, journal, rows, rewind=True)
                    ok(reader, held, journal, rows[:2])
