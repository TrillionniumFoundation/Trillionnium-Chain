"""Read every exact original SQLite event in one real transaction on each backend."""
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
from hia.tests.test_settlement_generation_journal_row_v2 import (
    CODEC, SOURCE as ROW_GATE, WORK, frame as row_frame,
)
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, original, provider_dependencies

SOURCE = ROOT / "hia/platform/generation_sqlite_snapshot_v2/snapshot.hepta"


def expected(journal, rows):
    return (journal + CONFIG + struct.pack("<Q", len(rows)) + (rows[-1][2] if rows else bytes(32))
            + b"".join(struct.pack("<Q", seq) + root + struct.pack("<Q", len(payload)) + payload
                       for seq, payload, root in rows))


class GenerationSqliteSnapshotTests(unittest.TestCase):
    def test_native_sqlite_full_order_held_wal_and_atomic_refusals(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-snapshot-") as name:
            fixture = Path(name).resolve()
            original_rows = original(fixture)
            output = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), output).run()
            provenance = Reader()
            check_provider(provenance.read, output, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            self.assertEqual(hashlib.sha256(provider.read_bytes()).hexdigest(), digest)

            def invoke(reader, db, pin, rewind=False):
                request = {"reader": [str(reader.library), reader.artifact_sha256],
                           "provider": [str(provider), digest], "directory": str(fixture),
                           "database": str(db), "identity": pin.hex(), "rewind_fixture": rewind}
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_snapshot_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True,
                    timeout=40, check=True)
                self.assertEqual(result.stderr, "")
                return json.loads(result.stdout)

            def mutate(backend, tag, edit):
                db = fixture / f"{backend}-{tag}.sqlite"
                shutil.copyfile(fixture / "events-1.sqlite", db)
                with sqlite3.connect(db) as writer:
                    writer.execute("PRAGMA ignore_check_constraints=ON")
                    edit(writer)
                writer.close()
                return db

            def ok(reader, db, journal, rows, rewind=False):
                observed = invoke(reader, db, journal, rewind)
                self.assertEqual((observed["status"], observed["result"], observed["released"]),
                                 (0, expected(journal, rows).hex(), 0))
                self.assertEqual(observed["transcript"][0], [1, 2, 24, 0])
                self.assertEqual(observed["transcript"][-1], [23, 3, 24, 0])
                self.assertEqual(sum(e[:2] == [17, 8] for e in observed["transcript"]), len(rows))
                self.assertEqual(observed["changed"], rewind)
                return bytes.fromhex(observed["result"])

            def admit_snapshot(gate, codec, raw, *, expected_refusal=None):
                journal = raw[:32]
                count = struct.unpack_from("<Q", raw, 132)[0]
                prior_seq, prior_root = 0, bytes(32)
                cursor = 172
                while cursor < len(raw):
                    seq = struct.unpack_from("<Q", raw, cursor)[0]
                    root = raw[cursor + 8:cursor + 40]
                    size = struct.unpack_from("<Q", raw, cursor + 40)[0]
                    payload = raw[cursor + 48:cursor + 48 + size]
                    request = row_frame(journal, prior_root, seq, prior_seq, count, root, payload)
                    result = gate.call("f0", [request, b"q"*40, bytes(WORK)]).require_returned()
                    if seq == expected_refusal:
                        self.assertEqual((result.value, result.arguments[1]), (2, b"q"*40))
                        return
                    self.assertEqual(result.value, 0)
                    prior_seq, = struct.unpack_from("<Q", result.arguments[1])
                    prior_root = result.arguments[1][8:]
                    decoded = codec.call("f0", [result.arguments[0][120:], bytes(49), bytes(1264)])
                    self.assertEqual(decoded.require_returned().value, 0)
                    cursor += 48 + size
                self.assertIsNone(expected_refusal)
                self.assertEqual((prior_seq, prior_root, cursor), (count, raw[140:172], len(raw)))

            def refusal(reader, db, journal, status=100):
                before = hashlib.sha256(db.read_bytes()).digest()
                got = invoke(reader, db, journal)
                self.assertEqual((got["status"], got["result"]), (status, None))
                self.assertGreater(got["released"], 0)
                self.assertNotIn(20, [row[0] for row in got["transcript"]])
                self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader, NativeModule(
                        ROW_GATE, byte_exports=("f0",), backend=backend) as gate, NativeModule(
                        CODEC, byte_exports=("f0",), backend=backend) as codec:
                    for i, (journal, rows, _, _) in enumerate(original_rows, 1):
                        db = fixture / f"events-{i}.sqlite"
                        before = hashlib.sha256(db.read_bytes()).digest()
                        admit_snapshot(gate, codec, ok(reader, db, journal, rows))
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    journal, rows, _, _ = original_rows[0]
                    refusal(reader, fixture / "events-1.sqlite", bytes(32))
                    broken = bytes([rows[1][1][0] ^ 1]) + rows[1][1][1:]
                    tampered = mutate(backend, "tampered-payload", lambda writer: writer.execute(
                        "UPDATE native_generation_events_v2 SET payload=? WHERE sequence=2", (broken,)))
                    tampered_rows = [rows[0], (2, broken, rows[1][2]), rows[2]]
                    raw_candidate = ok(reader, tampered, journal, tampered_rows)
                    admit_snapshot(gate, codec, raw_candidate, expected_refusal=2)
                    for i, sql in enumerate((
                            "PRAGMA application_id=0", "PRAGMA user_version=3",
                            "CREATE TABLE extra (junk INTEGER)",
                            "UPDATE native_generation_events_v2 SET sequence=7 WHERE sequence=2",
                            "UPDATE native_generation_events_v2 SET root=zeroblob(31) WHERE sequence=2",
                            "UPDATE native_generation_events_v2 SET payload=X'' WHERE sequence=2",
                            "UPDATE native_generation_events_v2 SET payload=zeroblob(16385) WHERE sequence=2",
                            "UPDATE native_generation_meta_v2 SET sequence=2",
                            "UPDATE native_generation_meta_v2 SET sequence=4",
                            "UPDATE native_generation_meta_v2 SET sequence=49153",
                            "UPDATE native_generation_meta_v2 SET root=zeroblob(32)",
                            "UPDATE native_generation_meta_v2 SET sequence=0,root=zeroblob(32)",
                    )):
                        with self.subTest(sql=sql):
                            db = mutate(backend, f"bad-{i}", lambda writer: writer.execute(sql))
                            refusal(reader, db, journal)

                    def make_empty(writer):
                        writer.execute("DELETE FROM native_generation_events_v2")
                        writer.execute("UPDATE native_generation_meta_v2 SET sequence=0,root=zeroblob(32)")

                    empty = mutate(backend, "empty", make_empty)
                    ok(reader, empty, journal, ())

                    def large(writer):
                        writer.execute("DELETE FROM native_generation_events_v2")
                        writer.executemany(
                            "INSERT INTO native_generation_events_v2 VALUES(?,zeroblob(16384),zeroblob(32))",
                            [(n,) for n in range(1, 71)])
                        writer.execute(
                            "UPDATE native_generation_meta_v2 SET sequence=70,root=zeroblob(32)")

                    too_large = mutate(backend, "large", large)
                    refusal(reader, too_large, journal, 102)
                    held = fixture / f"{backend}-held.sqlite"
                    shutil.copyfile(fixture / "events-1.sqlite", held)
                    ok(reader, held, journal, rows, rewind=True)
                    ok(reader, held, journal, rows[:2])
