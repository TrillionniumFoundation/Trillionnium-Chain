"""Offline correctness tests. Run inside scripts/cell_transition in Chain."""
import json
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256, sha512
from pathlib import Path
from threading import Event
from unittest.mock import Mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import cell_complete_version_vector as v1
from cell_transition import Window

VECTOR = HERE.parents[1] / "formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json"
SIZE = 32769


def fixture(seed=21, generation=2, *, bad_payload=False):
    """Build alternate TCV2 inputs from the existing TCV1 vector producer."""
    env_ctx = v1.ctx(bytes([5]) * 32)
    library, runtime = v1.cell(env_ctx, 11), v1.cell(env_ctx, 12)
    env = v1.closure(env_ctx, 1, 6, [1], [
        ("libraries.bin", 6, library, []), ("runtime.bin", 6, runtime, [0])])
    model_ctx = v1.ctx(v1.h(b"trnm.cell-dependency-closure.v1\0" + env))
    base, tokenizer = v1.cell(model_ctx, seed), v1.cell(model_ctx, 22)
    closure = v1.closure(model_ctx, generation, 7, [0], [
        ("base.bin", 1, base, [1]), ("tokenizer.json", 2, tokenizer, [])])
    router = v1.h(b"trnm.cell-model-router-roster.v1\0" + v1.u16(0))
    model = b"TMR1" + v1.framed(closure) + router + b"\0"
    ordered = sorted([(library, 11), (runtime, 12), (base, seed), (tokenizer, 22)],
                     key=lambda pair: pair[0]["id"])
    meta = b"TCV1" + v1.framed(model) + v1.framed(env) + v1.u16(4)
    meta += b"".join(v1.framed(m["wire"]) for m, _ in ordered)
    wire = b"TCV2" + v1.framed(meta) + v1.u16(4)
    source = {}
    for manifest, value in ordered:
        data = bytes((value + i % 251) % 256 for i in range(SIZE))
        full = sha512(b"TRNM/Cell/PayloadContent/v2\0" + v1.u64(SIZE) + data).digest()
        if bad_payload and value == seed:
            full = b"!" * 64
        wire += manifest["id"] + full + v1.u32(3)
        for i in range(0, SIZE, 16384):
            part = data[i:i + 16384]
            source[sha256(part).digest()] = part
            wire += sha512(b"TRNM/Cell/ChunkContent/v2\0" + v1.u32(len(part)) + part).digest()
    pin = sha512(b"TRNM/Cell/CompleteVersionContent/v2\0" + wire).digest()
    return wire, pin, lambda key: source[key.legacy]


class Transition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = fixture()
        cls.b = fixture(84, 3)
        cls.c = fixture(101, 4)

    def test_repository_wire_and_pin(self):
        vector = json.loads(VECTOR.read_text(encoding="utf-8"))
        self.assertEqual(self.a[0].hex(), vector["wire_hex"])
        self.assertEqual(self.a[1].hex(), vector["commitment_sha512"])
        receipt = Window(4 * SIZE).switch(0, *self.a)
        self.assertEqual((receipt.fetched_chunks, receipt.fetched_bytes), (12, 4 * SIZE))

    def test_reuse_and_full_readback(self):
        w = Window(5 * SIZE)
        w.switch(0, *self.a)
        seen = []
        r = w.switch(1, *self.b[:2], lambda k: seen.append(k) or self.b[2](k))
        self.assertEqual((len(seen), len(set(seen)), r.fetched_chunks), (3, 3, 3))
        self.assertEqual((r.fetched_bytes, r.payload_readback_bytes, r.reserved_union_bytes),
                         (SIZE, 4 * SIZE, 5 * SIZE))
        with w.read() as view:
            self.assertEqual((view.revision, view.pin), (2, self.b[1]))
            self.assertEqual(len(view.files), 4)
            self.assertEqual({b"".join(parts)[0] for parts in view.files.values()}, {11, 12, 84, 22})

    def test_only_metadata_changed(self):
        w = Window(4 * SIZE)
        w.switch(0, *self.a)
        same = fixture(21, 3)
        r = w.switch(1, *same[:2], self.fail)
        self.assertNotEqual(r.pin, self.a[1])
        self.assertEqual((r.fetched_bytes, r.payload_readback_bytes), (0, 4 * SIZE))

    def test_metadata_slots_bound_and_release(self):
        w = Window(4 * SIZE, max_versions=2)
        w.switch(0, *self.a)
        same = fixture(21, 3)
        with w.read():
            w.switch(1, *same[:2], self.fail)
            with self.assertRaisesRegex(ValueError, "version budget"):
                w.switch(2, *self.a[:2], self.fail)
        self.assertEqual(w.switch(2, *self.a[:2], self.fail).fetched_bytes, 0)

    def test_old_lease_budget_and_rollback(self):
        w = Window(5 * SIZE)
        w.switch(0, *self.a)
        with w.read() as old:
            w.switch(1, *self.b)
            with self.assertRaisesRegex(ValueError, "budget"):
                w.switch(2, *self.c[:2], self.fail)
            self.assertEqual(old.pin, self.a[1])
            self.assertEqual({p[0][0] for p in old.files.values()}, {11, 12, 21, 22})
        w.switch(2, *self.c)
        self.assertEqual(w.switch(3, *self.a).revision, 4)
        with self.assertRaisesRegex(ValueError, "stale"):
            w.switch(1, *self.b[:2], self.fail)

    def test_incomplete_candidate_does_not_publish(self):
        w = Window(5 * SIZE)
        w.switch(0, *self.a)
        with self.assertRaisesRegex(ValueError, "pin"):
            w.switch(1, self.b[0], self.a[1], self.fail)
        with self.assertRaisesRegex(ValueError, "chunk readback"):
            w.switch(1, *self.b[:2], lambda k: bytes(k.size))
        with self.assertRaisesRegex(ValueError, "payload readback"):
            w.switch(1, *fixture(84, 3, bad_payload=True))
        with self.assertRaises(OSError):
            w.switch(1, *self.b[:2], Mock(side_effect=OSError("offline")))
        with w.read() as view:
            self.assertEqual((view.revision, view.pin), (1, self.a[1]))
        self.assertEqual(w.switch(1, *self.b).fetched_chunks, 3)

    def test_reader_during_staging_and_single_writer(self):
        w = Window(5 * SIZE)
        w.switch(0, *self.a)
        reached, resume = Event(), Event()

        def fetch(key):
            reached.set()
            if not resume.wait(5):
                raise TimeoutError("test did not release writer")
            return self.b[2](key)

        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(w.switch, 1, *self.b[:2], fetch)
            try:
                self.assertTrue(reached.wait(5))
                with self.assertRaisesRegex(RuntimeError, "busy"):
                    w.switch(1, *self.c[:2], self.fail)
                with w.read() as old:
                    self.assertEqual(old.pin, self.a[1])
                    resume.set()
                    self.assertEqual(task.result(timeout=5).revision, 2)
                    with w.read() as new:
                        self.assertEqual((old.pin, new.pin), (self.a[1], self.b[1]))
            finally:
                resume.set()


if __name__ == "__main__":
    unittest.main()
