"""Positive HCT1 delivery, clean restart and retained-reader exercises."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from durable_readers import Coordinator, inventory
from member_stream import Source, stage_stream


def catalog_for(items):
    rows = b"".join(bytes([j])+len(b).to_bytes(2, "big")+sha256(b).digest()
                    for j, b in enumerate(items))
    wire = b"HCT1\x00\x0a" + rows
    return wire, sha256(wire).hexdigest()


def values(g=0):
    return [bytes([j])*n for j, n in enumerate((1, 2, 3, 4, 5, 6, 7, 8, 9))] + [bytes([20+g])*(17+g)]


class TestStream(unittest.TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)

    def db(self, chunk, name="db"):
        obj = Coordinator(self.home/name, capacity=655350, chunk=chunk, slots=1)
        return obj

    def transfer(self, db, data, pair, *, limit=None, g=0, serial=7):
        wire, pin = catalog_for(data)
        count = []

        def read(j, start, n):
            self.assertLessEqual(n, db.chunk+2)
            return data[j][start:start+n]

        peers = {d: Source(domain=d, release=g, pin=pin, wire=wire, read=read, chunk=db.chunk)
                 for d in pair}

        def exchange(queries):
            self.assertIn(len(queries), (1, 2))
            result = []
            for d, q in queries:
                a = peers[d].serve(q)
                self.assertEqual(46, len(q))
                count.append(len(q)+len(a))
                result.append(a)
            return result

        previous = db.active()
        r = stage_stream(db, wire=wire, pin=pin, pair=pair, release=g, serial=serial,
                         exchange=exchange, max_chunks=limit)
        self.assertEqual(db.active(), previous)
        self.assertEqual((r.binary, r.calls), (sum(count), len(count)))
        self.assertLessEqual(r.stripes, r.saved+r.chunks)
        self.assertEqual(db.state()["queued"], 0)
        return r, pin

    def verify(self, db, data, pin):
        self.assertIsNotNone(db.publish(pin))
        with db.acquire() as r:
            self.assertEqual(pin, r.pin)
            for j, b in enumerate(data):
                for a in range(0, len(b), db.chunk):
                    self.assertEqual(b[a:a+db.chunk], r.read(j, a, min(len(b)-a, db.chunk)))

    def test_all_pairs_across_odd_cuts(self):
        for chunk in (1, 2, 3, 7):
            for gap in range(3):
                pair = [d for d in range(3) if d != gap]
                db = self.db(chunk, f"piece-{chunk}-{gap}")
                r, pin = self.transfer(db, values(), pair)
                self.assertEqual((62, 0, 62), (r.saved, r.remaining, r.verified))
                if chunk % 2 == 0 or gap == 2:
                    self.assertEqual(r.stripes, r.saved)
                self.verify(db, values(), pin)
                db.close()

    def test_resume_new_pair(self):
        db = self.db(3)
        first, pin = self.transfer(db, values(), (1, 2), limit=4)
        self.assertEqual((9, 6, 53), (first.saved, first.verified, first.remaining))
        self.assertIsNone(db.active())
        db.close()
        db = self.db(3)
        last, _ = self.transfer(db, values(), (2, 0), serial=8)
        self.assertEqual((53, 56, 0), (last.saved, last.verified, last.remaining))
        self.verify(db, values(), pin)
        db.close()

    def test_reader_across_reopen_and_rollback(self):
        db = self.db(5)
        _, old = self.transfer(db, values(), (0, 1))
        self.verify(db, values(), old)
        with db.acquire() as live:
            self.assertEqual(values()[9][:3], live.read(9, 0, 3))
            part, _ = self.transfer(db, values(1), (1, 2), g=1, limit=1)
            self.assertEqual((5, 13), (part.saved, part.remaining))
            db.close()
            db = self.db(5)
            done, new = self.transfer(db, values(1), (0, 2), g=1)
            self.assertEqual((13, 18), (done.saved, done.verified))
            self.verify(db, values(1), new)
            for j, b in enumerate(values()):
                for a in range(3 if j == 9 else 0, len(b), 5):
                    self.assertEqual(b[a:a+5], live.read(j, a, min(5, len(b)-a)))
            self.assertEqual(62, live.copied)
            back, _ = self.transfer(db, values(), (1, 2))
            self.assertEqual((0, 0), (back.calls, back.saved))
            self.verify(db, values(), old)
            self.assertEqual([old, new, old], [p for _, p, _ in db.history()])
        db.close()
        self.assertEqual([], inventory(self.home/"db")["held"])

    def test_shared_occurrences_and_repeat(self):
        db = self.db(2)
        data = [b"abc"]*10
        transfer, pin = self.transfer(db, data, (0, 2))
        self.assertEqual((3, 2, 3), (transfer.saved, transfer.chunks, transfer.calls))
        self.verify(db, data, pin)
        reuse, _ = self.transfer(db, data, (1, 2))
        self.assertEqual((0, 0), (reuse.lines, reuse.chunks))
        db.close()

    def test_largest_member(self):
        db = self.db(65535)
        data = [bytes(range(255))*257]*10
        r, pin = self.transfer(db, data, (1, 2))
        self.assertEqual((65535, 1, 65535), (r.saved, r.chunks, r.stripes))
        self.verify(db, data, pin)
        db.close()


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))
