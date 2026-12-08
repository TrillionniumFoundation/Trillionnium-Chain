"""Ordered two-proposal replay with exact original committed SQLite event bytes."""
from contextlib import closing
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT
from hia.tests.test_settlement_generation_sqlite_owner_v4 import connection_reference
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_pair_semantic_gate_v2/gate.hepta"
WORK = 1328


def frame(prefix, first, second, config=CONFIG):
    return (b"GPG2" + config + struct.pack("<I", len(prefix)) +
            b"".join(struct.pack("<I", len(payload)) + payload
                     for payload in (*prefix, first, second)))


class GenerationSqlitePairSemanticGateTests(unittest.TestCase):
    def test_two_genuine_proposals_share_retained_state_and_refuse_reversal(self):
        with tempfile.TemporaryDirectory(prefix="m12-pair-semantic-gate-") as name:
            folder = Path(name).resolve()
            histories = original(folder)
            probe = cold_probe(folder)
            rust_owner = connection_reference(folder)
            vectors = []
            for i, (journal, rows, _, final) in enumerate(histories, 1):
                db = folder / f"events-{i}.sqlite"
                self.assertEqual(execute([probe, db]).stdout, final)
                prepare, intent, bind = (row[1] for row in rows)
                self.assertEqual([prepare[0], intent[0], bind[0]], [0, 1, 2])
                # A disposable prefix of the exact original committed history,
                # restored to its first genuine head using one test transaction.
                trimmed = folder / f"prepared-{i}.sqlite"
                with closing(sqlite3.connect(db)) as source, closing(sqlite3.connect(trimmed)) as dest:
                    source.backup(dest)
                    with dest:
                        dest.execute("DELETE FROM native_generation_events_v2 WHERE sequence > 1")
                        dest.execute("UPDATE native_generation_meta_v2 SET sequence=1,root=?", (rows[0][2],))
                before = execute([probe, trimmed]).stdout
                event = folder / f"bind-{i}.event"
                event.write_bytes(bind)
                denied = execute([rust_owner, trimmed, event])
                self.assertEqual((denied.stdout, denied.stderr),
                                 (b'\1Invalid("GENERATION_JOB_REPLAY")', b""))
                self.assertEqual(execute([probe, trimmed]).stdout, before)
                with closing(sqlite3.connect(trimmed.as_uri() + "?mode=ro", uri=True)) as con:
                    self.assertEqual(con.execute(
                        "SELECT journal,configuration,sequence,root FROM native_generation_meta_v2"
                    ).fetchone(), (journal, CONFIG, 1, rows[0][2]))
                    self.assertEqual(con.execute(
                        "SELECT sequence,payload,root FROM native_generation_events_v2"
                    ).fetchall(), rows[:1])
                baseline = frame((prepare,), intent, bind)
                vectors.extend(((baseline, 0),
                                (frame((), prepare, intent), 0),
                                (frame((prepare,), bind, intent), 101),
                                (frame((prepare,), intent, intent), 101),
                                (frame((), intent, bind), 101),
                                (frame((prepare, intent), bind, bind), 101),
                                (frame((prepare,), intent, b""), 101),
                                (frame((prepare,), intent, bind, CONFIG[:96] + bytes(4)), 101),
                                (baseline[:-1], 101), (baseline + b"x", 101),
                                (baseline[:104] + b"\xff"*4 + baseline[108:], 101)))
            for backend in ("direct", "selfhost"):
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as gate:
                    cases = [("f0", [raw, b"out"*14, b"w"*(WORK + 7)]) for raw, _ in vectors]
                    results = gate.call_many(cases, timeout=55)
                    for i, (result, (_, args), (_, want)) in enumerate(zip(results, cases, vectors, strict=True)):
                        with self.subTest(backend=backend, case=i):
                            got = result.require_returned()
                            self.assertEqual(got.value, want)
                            self.assertEqual(got.arguments[:2], args[:2])
                            self.assertEqual(got.arguments[2][WORK:], args[2][WORK:])
                    args = [vectors[0][0], b"unchanged", b"w"*(WORK - 1)]
                    short = gate.call("f0", args).require_returned()
                    self.assertEqual((short.value, short.arguments), (102, args))
