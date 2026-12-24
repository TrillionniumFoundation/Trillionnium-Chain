"""Compute the interleaved Rust-parity prefix inside a held physical SQLite read."""
import hashlib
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
from hia.tests.test_settlement_generation_two_record_prefix_v2 import OUT, corpus, reference
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_two_record_prefix_v2/snapshot.hepta"


class SqliteTwoRecordPrefixTests(unittest.TestCase):
    def test_exact_interleaved_semantics_in_the_held_physical_read(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-two-record-") as name:
            fixture = Path(name).resolve()
            originals = original(fixture)
            all_cases = corpus(originals)
            cases = [all_cases[i] for i in (0, 1, 2, 4, 22)]
            witnesses = execute([reference(fixture)], input=b"".join(
                struct.pack("<I", len(raw)) + raw for raw, _ in cases)).stdout
            expected = []
            for _, code in cases:
                seen, = struct.unpack_from("<I", witnesses)
                self.assertEqual(seen, code)
                width = OUT if code == 0 else 0
                expected.append(witnesses[4:4 + width])
                witnesses = witnesses[4 + width:]
            self.assertEqual(witnesses, b"")
            self.assertTrue(any(body for body in expected))
            self.assertTrue(any(not body for body in expected))
            provider_out = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), provider_out).run()
            provenance = Reader()
            check_provider(provenance.read, provider_out, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            journal = originals[0][0]

            def persist(db, frame):
                # Physical fixture only. The independent unchanged State::apply
                # witness decides what these exact typed events mean.
                a, b = struct.unpack_from("<II", frame, 100)
                widths = [866, 866, 249, 249, a, b]
                self.assertEqual(108 + sum(widths), len(frame))
                entries, root, cursor = [], bytes(32), 108
                for seq, length in enumerate(widths, 1):
                    event = frame[cursor:cursor + length]
                    cursor += length
                    root = event_hash(raw_event(journal, root, seq, event))
                    entries.append((seq, event, root))
                shutil.copyfile(fixture / "events-1.sqlite", db)
                with sqlite3.connect(db) as writer:
                    writer.execute("DELETE FROM native_generation_events_v2")
                    writer.executemany("INSERT INTO native_generation_events_v2 VALUES(?,?,?)", entries)
                    writer.execute("UPDATE native_generation_meta_v2 SET configuration=?,sequence=6,root=?",
                                   (frame[:100], root))
                writer.close()

            def invoke(reader, db, rewind=False):
                request = {"reader": [str(reader.library), reader.artifact_sha256],
                           "provider": [str(provider), digest], "directory": str(fixture),
                           "database": str(db), "identity": journal.hex(),
                           "rewind_fixture": rewind, "confirm_terminal": True}
                child = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_two_record_prefix_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True, timeout=40)
                self.assertEqual((child.returncode, child.stderr), (0, ""))
                return json.loads(child.stdout)

            def accept(got, body, changed=False):
                self.assertEqual((got["status"], got["result"], got["released"], got["changed"]),
                                 (0, body.hex(), 0, changed))
                self.assertEqual(got["staged_extent"], OUT)
                self.assertEqual(got["inspected"], ["", "-journal", "-wal", "-shm"])
                self.assertEqual(got["transcript"][-6:-3], [
                    [18, 7, 24, sqlite3.SQLITE_DONE], [19, 9, 24, 0], [20, 5, 24, 0]])
                self.assertEqual(got["transcript"][-1], [23, 3, 24, 0])

            def refuse(got):
                self.assertEqual((got["status"], got["result"], got["staged_extent"]),
                                 (100, None, 0))
                self.assertGreater(got["released"], 0)
                self.assertEqual(got["transcript"][-1], [18, 7, 24, sqlite3.SQLITE_DONE])
                self.assertNotIn(19, [record[0] for record in got["transcript"]])

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader:
                    for i, ((frame, _), body) in enumerate(zip(cases, expected, strict=True)):
                        db = fixture / f"{backend}-{i}.sqlite"
                        persist(db, frame)
                        before = hashlib.sha256(db.read_bytes()).digest()
                        observed = invoke(reader, db)
                        accept(observed, body) if body else refuse(observed)
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)
                    held = fixture / f"{backend}-held.sqlite"
                    persist(held, cases[0][0])
                    accept(invoke(reader, held, rewind=True), expected[0], changed=True)
                    refuse(invoke(reader, held))
