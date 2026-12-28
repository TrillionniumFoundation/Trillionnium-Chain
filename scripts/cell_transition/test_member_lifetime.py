"""Positive lifetime, explicit approval and real staged transfers."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from durable_readers import Coordinator
from member_stream import FrozenSources, stage_stream


def release(values):
    wire = b"HCT1\x00\x0a" + b"".join(bytes([i])+len(b).to_bytes(2, "big")+sha256(b).digest()
                                     for i, b in enumerate(values))
    return wire, sha256(wire).hexdigest()


class TestLifetime(unittest.TestCase):
    def setUp(self):
        self.common = tuple(bytes([j])*17 for j in range(9))
        self.a = self.common + (bytes([30])*19,)
        self.b = self.common + (bytes([90])*20,)
        self.releases = [release(self.a), release(self.b)]
        self.checks = []

    def approve(self, d, g, pin):
        self.assertEqual(self.releases[g][1], pin)
        self.checks.append((d, g, pin))
        return True

    def pool(self, d=0):
        p = FrozenSources(domain=d, chunk=7, capacity=400, handles=3, authorize=self.approve)
        self.addCleanup(p.close)
        return p

    def bind(self, p, g, values):
        wire, pin = self.releases[g]
        return p.open(release=g, wire=wire, pin=pin, members=values)

    def test_identity_overlap_and_final_release(self):
        p = self.pool()
        first = self.bind(p, 0, self.a)
        second = self.bind(p, 1, self.b)
        self.assertEqual((192, 153, 192), (p.checked, p.reused, p.retained))
        first.close()
        self.assertEqual(173, p.retained)
        second.close()
        self.assertEqual(0, p.retained)
        with self.bind(p, 0, self.a):
            self.assertEqual(364, p.checked)
        self.assertEqual(3, len(self.checks))

    def test_distinct_equal_bytes_are_checked_separately(self):
        copy = tuple(bytes(bytearray(x)) for x in self.a)
        self.assertTrue(all(x == y and x is not y for x, y in zip(copy, self.a)))
        p = self.pool()
        with self.bind(p, 0, self.a), self.bind(p, 0, copy):
            self.assertEqual((344, 0, 344), (p.checked, p.reused, p.retained))

    def test_independent_domains_and_scopes(self):
        pools = [self.pool(d) for d in (0, 1, 0)]
        for p in pools:
            self.bind(p, 0, self.a)
            self.assertEqual((172, 0), (p.checked, p.reused))
        self.assertEqual(3, len(self.checks))

    def test_reordered_occurrences(self):
        value = self.a[0]
        same = (value,)*10
        self.releases.append(release(same))
        self.releases.append(release(self.a[::-1]))
        p = self.pool()
        with self.bind(p, 2, same), self.bind(p, 0, self.a), self.bind(p, 3, self.a[::-1]):
            self.assertEqual((172, 342, 172), (p.checked, p.reused, p.retained))

    def test_approved_transfer_reopen_and_rollback(self):
        pair = (2, 0)
        sources = {d: self.pool(d) for d in pair}
        handles = {}
        for g, data in enumerate((self.a, self.b)):
            handles[g] = {d: self.bind(sources[d], g, data) for d in pair}

        def stage(db, g, limit=None):
            wire, pin = self.releases[g]
            before = len(self.checks)
            answer = stage_stream(db, wire=wire, pin=pin, pair=pair, release=g, serial=g,
                                  exchange=lambda qs: [handles[g][d].serve(q) for d, q in qs],
                                  max_chunks=limit)
            self.assertEqual(len(self.checks)-before, answer.calls)
            return answer

        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"trial"
            db = Coordinator(path, capacity=192, chunk=7, slots=1)
            self.assertEqual(0, stage(db, 0).remaining)
            self.assertIsNone(db.active())
            self.assertEqual(1, db.publish(self.releases[0][1]))
            with db.acquire() as r:
                self.assertEqual(13, stage(db, 1, 1).remaining)
                db.close()
                db = Coordinator(path, capacity=192, chunk=7, slots=1)
                self.assertEqual(20, stage(db, 1).verified)
                self.assertEqual(2, db.publish(self.releases[1][1]))
                self.assertEqual(self.a[9][:7], r.read(9, 0, 7))
                self.assertEqual(0, stage(db, 0).calls)
                self.assertEqual(3, db.publish(self.releases[0][1]))
            db.close()
        for p in sources.values():
            self.assertEqual((192, 153), (p.checked, p.reused))
            self.assertGreater(p.served, 0)
            p.close()
            self.assertEqual(0, p.retained)


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))
