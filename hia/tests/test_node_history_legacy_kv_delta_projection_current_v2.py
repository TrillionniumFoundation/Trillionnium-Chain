"""Current V2 legacy attach/detach WAL comparison; complete historical cases preserved."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests import test_node_history_native_delta_row_current_v3 as retained
from hia.tests.node_history_legacy_kv_current_scope_v2 import admit as admit_current

ROOT, NODE = retained.ROOT, retained.NODE
SOURCE = ROOT / "hia/src/node/legacy_kv_delta_projection.hepta"
DRIVER = Path(__file__).with_name("rust_legacy_kv_delta_projection_reference.rs")
PAD, SCRATCH = b"\xac" * 4100, b"\x3f" * 9


def original_application():
    admit_current(ROOT)
    retained.exact_sources()
    ensure = retained.part("lib.rs", b"pub(crate) fn ensure(", b"pub fn digest(")
    types = retained.part("store.rs", b"fn canonical<T:", b"type ReorgRow")
    read = retained.part("store.rs", b"    fn delta_rows_with_progress(",
                         b"    pub fn state_at(")
    # This is the exact legacy SQL branch, not the AuthenticatedV1 route.
    other = b"""        if self.state_backend == StateBackend::AuthenticatedV1 {
            return native_authenticated::deltas_with_progress(&self.db, id, progress);
        }
"""
    if read.count(other) != 1:
        raise ValueError("Frozen legacy delta read dispatch differs")
    read = read.replace(other, b"", 1)
    apply = retained.part("store.rs", b"    fn apply_delta_with_progress(",
                          b"    /// The read-only prefix of activation")
    start = apply.index(b"            let (expected, new) = if detach {")
    raw_read = apply.index(b"            let actual: Option<Vec<u8>> = read", start)
    check = b"""            ensure(actual == expected, "UNDO_ROOT").map_err(Error::local_integrity)?;
"""
    end = apply.index(check, raw_read)
    changed = (apply[:start] + apply[raw_read:end]
               + b"            let new = native_kv_projection(detach,actual,before,after)?;\n"
               + apply[end + len(check):])
    changed = changed.replace(b"fn apply_delta_with_progress(", b"fn apply_candidate(", 1)
    return ensure + types + b"impl Node<'_> {\n" + read + apply + changed + b"}\n"


def frame(detach, actual, before, after):
    spans = (actual, before, after)
    return (struct.pack("<4sBHHH", b"KDA1", detach,
                        *(0xffff if v is None else len(v) for v in spans))
            + b"".join(v for v in spans if v is not None))


class NodeHistoryLegacyKvDeltaProjectionCurrentV2(unittest.TestCase):
    def test_current_attach_detach_commit_and_staged_refusal(self):
        with tempfile.TemporaryDirectory(prefix="trnm-legacy-kv-apply-") as temp:
            root = Path(temp)
            binary = retained.compile_original(root, extract_sources=original_application, driver_path=DRIVER)
            names = ("original", "direct", "selfhost")
            for name in names:
                self.seed(root / f"{name}.sqlite")
            scenarios = [
                (1, 1, False, None), (1, 1, True, None),   # Full commit and inverse.
                (2, 1, False, None), (3, 1, True, None),   # Real earlier write before mismatch, both directions.
                (1, 1, False, 5),                         # After first write, then caller cancelled.
                (4, 2, False, None), (5, 1, False, None), # Wrong KV type then wrong DELTA type.
                (6, 1, False, None),                      # Actual SQL affected-row check kept.
            ]
            request = json.dumps(scenarios).encode()
            def run(label, library=None):
                cmd = [binary, root / f"{label}.sqlite"]
                if library is not None:
                    cmd.append(library)
                observed = subprocess.run(cmd, input=request, capture_output=True, timeout=60)
                self.assertEqual(observed.returncode, 0, observed.stderr.decode(errors="replace"))
                self.assertFalse(observed.stderr)
                return json.loads(observed.stdout)
            original = run("original")
            self.assertEqual(len(original), len(scenarios))
            self.assertTrue(all(row.pop("native_calls") == 0 for row in original))
            self.assertEqual([case["status"]["commit"] for case in original[:2]], [True, True])
            self.assertEqual(original[1]["before"], original[0]["reopened"])
            self.assertEqual(original[1]["reopened"], original[0]["before"])
            self.assertIn(["a", ["blob", []]], original[0]["reopened"])
            self.assertNotIn("a", [row[0] for row in original[1]["reopened"]])
            for index in (2, 3, 4, 5):
                self.assertNotEqual(original[index]["before"], original[index]["staged"], index)
                self.assertEqual(original[index]["before"], original[index]["reopened"], index)
            self.assertEqual([row["status"]["message"] for row in original[2:5]],
                             ["UNDO_ROOT", "UNDO_ROOT", "PRIVATE_DELTA_FIXTURE_CANCELLED"])
            self.assertTrue(all(row["status"]["message"].startswith("STORAGE:")
                                for row in original[5:7]))
            self.assertEqual(original[6]["before"], original[6]["staged"])
            self.assertEqual(original[7]["status"]["message"], "STORAGE_WRITE")
            self.assertEqual(original[7]["before"], original[7]["reopened"])
            all_calls = 0
            for backend in names[1:]:
                with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                    self.assertEqual(native.exports, frozenset({"f0"}))
                    self.assertEqual(native.receipt["chain_migration"]["backend"], backend)
                    self.assertEqual(native.artifact_sha256, sha256(native.library.read_bytes()).hexdigest())
                    self.controls(native)
                    actual = run(backend, native.library)
                    calls = [row.pop("native_calls") for row in actual]
                    self.assertEqual(calls, [4, 4, 2, 2, 1, 1, 0, 1])
                    self.assertEqual(actual, original)
                    self.assertEqual(native.artifact_sha256, sha256(native.library.read_bytes()).hexdigest())
                    all_calls += sum(calls)
            trace = sha256(json.dumps(original, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            print(f"Legacy KV delta: {len(scenarios)} real WAL transactions per backend, "
                  f"{all_calls} linked HIA row projections, common trace SHA256={trace}", flush=True)
        original_application()

    def seed(self, db):
        with closing(sqlite3.connect(db)) as conn:
            self.assertEqual(conn.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
            schema = (NODE / "store.rs").read_text()
            for table in ("kv", "deltas"):
                begin = schema.index(f"CREATE TABLE {table}(")
                conn.execute(schema[begin:schema.index(";", begin) + 1])
            huge = bytes(range(256)) * 16
            conn.executemany("INSERT INTO kv VALUES(?,?,?)",
                             [(1,"b",b"old"),(1,"c",huge),(2,"b","wrong type")])
            cases = {
                1: [("a",None,b""),("b",b"old",b"replaced"),("c",huge,None),("d",None,huge)],
                2: [("a",None,b"first"),("b",b"BAD",b"x")],
                3: [("a",b"reverse first",None),("b",b"next",b"BAD")],
                4: [("a",None,b"first"),("b",b"expected",b"x")],
                5: [("a",None,b"first"),("b","wrong stored delta type",b"x")],
                6: [("a",None,None)],
            }
            for marker, rows in cases.items():
                conn.executemany("INSERT INTO deltas VALUES(?,?,?,?)",
                                 [(bytes([marker]) * 32, *row) for row in rows])
            conn.commit()

    def controls(self, native):
        cases = []
        samples = [None, b"", b"ab", b"ac", bytes(range(256)) * 16]
        for detach in (0, 1):
            for before in samples:
                for after in samples:
                    expected, new = (after, before) if detach else (before, after)
                    for actual in samples:
                        outcome = 65536 if actual != expected else (
                            0 if new is None else new
                        )
                        cases.append((frame(detach, actual, before, after), PAD, outcome))
        valid = frame(0, b"", b"", b"new")
        cases.extend((valid[:i], PAD, 65537) for i in range(len(valid)))
        cases.extend((valid, PAD[:i], 65538) for i in range(3))
        cases.extend(((frame(2, None, None, None), PAD, 65537),
                      (frame(0, None, None, b"x" * 4097), PAD, 65537),
                      (b"KDX1" + valid[4:], PAD, 65537),
                      (valid + b"x", PAD, 65537),
                      (frame(0, None, b"", b"new"), b"", 65536),
                      (frame(0, None, None, b""), b"", b""),
                      (frame(1, None, None, None), b"", 0)))
        for start in range(0, len(cases), 64):
            batch = cases[start:start + 64]
            seen = native.call_many([("f0", (inp, pad, SCRATCH)) for inp, pad, _ in batch])
            for row, (inp, pad, want) in zip(seen, batch, strict=True):
                row.require_returned()
                if isinstance(want, bytes):
                    code, output = len(want) + 1, want + pad[len(want):]
                else:
                    code, output = want, pad
                self.assertEqual((row.value, tuple(row.arguments)), (code, (inp, output, SCRATCH)))
        print(f"Legacy KV delta native frame controls: {len(cases)}", flush=True)
