"""Positive transfers over approved synthetic releases, with explicit publication."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from durable_readers import Coordinator, inventory
from member_select import choose, quotes, serve, stage
from snapshots import catalog


def fixture(version):
    members = [bytes([i+1])*(i+1) for i in range(9)] + [bytes([version+20])*(16+version)]
    wire = b"HCT1\x00\x0a" + b"".join(bytes([i])+len(b).to_bytes(2, "big")+sha256(b).digest()
                                     for i, b in enumerate(members))
    return members, wire, sha256(wire).hexdigest()


class TestSelection(unittest.TestCase):
    def setUp(self):
        self.home = TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name)/"demo.db"
        self.db = Coordinator(self.path, capacity=256, chunk=8, slots=1)
        self.addCleanup(self.db.close)
        self.reads = []
        self.frames = []

    def delivery(self, g, pair, **options):
        items, wire, pin = fixture(g)

        def read(i):
            self.reads.append(i)
            return items[i]

        def exchange(queries):
            replies = [serve(q, domain=d, release=g, pin=pin, wire=wire, read=read)
                       for d, q in queries]
            self.frames.append([(len(q), len(reply)) for (_, q), reply in zip(queries, replies)])
            return replies

        self.reads.clear()
        self.frames.clear()
        old = self.db.active()
        c = stage(self.db, pin=pin, pair=pair, release=g, serial=g, exchange=exchange, **options)
        self.assertEqual(old, self.db.active())
        self.assertEqual(c.stages, len(self.frames))
        self.assertEqual(c.calls, sum(map(len, self.frames)))
        self.assertEqual(c.binary, sum(q+r for f in self.frames for q, r in f))
        self.assertIsNotNone(self.db.publish(pin))
        with self.db.acquire() as current:
            self.assertEqual(pin, current.pin)
            for i, b in enumerate(items):
                for start in range(0, len(b), 8):
                    self.assertEqual(b[start:start+8], current.read(i, start, min(8, len(b)-start)))
        return c

    def test_two_stage_then_catalog_hit(self):
        for g, pair in enumerate(((0, 2), (1, 2), (0, 1))):
            c = self.delivery(g, pair)
            self.assertEqual((c.route, c.stages, c.calls, c.mask), ("probe", 2, 3, 512 if g else 1023))
            if g:
                self.assertEqual([9, 9], self.reads)
            hit = self.delivery(g, pair, wire=fixture(g)[1])
            self.assertEqual((hit.lines, hit.mask, self.reads), (0, 0, []))

    def test_pin_only_direct(self):
        for g, pair in enumerate(((0, 1), (1, 2), (2, 0))):
            c = self.delivery(g, pair, cold="full")
            self.assertEqual((c.stages, c.calls, c.catalogs), (1, 2, 712))
            self.assertEqual(self.reads, list(range(10))*2)

    def test_price_crossing(self):
        _, wire, pin = fixture(1)
        have = catalog(wire, pin)[:-1]
        full, probe, cached = quotes(wire, pin, 1, have)
        for encoded in (False, True):
            saving = full.score(encoded=encoded)-probe.score(encoded=encoded)
            self.assertGreater(saving, 1)
            for per_call in (0, saving-1):
                prices = dict(encoded=encoded, per_call=per_call, per_stage=saving-per_call)
                self.assertEqual(full, choose(wire, pin, 1, have, refresh=True, **prices))
                prices["per_stage"] -= 1
                self.assertEqual(probe, choose(wire, pin, 1, have, refresh=True, **prices))
                self.assertEqual(cached, choose(wire, pin, 1, have, **prices))

    def test_known_wire_and_fresh_selection(self):
        pair = (0, 2)
        self.assertEqual("full", self.delivery(0, pair, wire=fixture(0)[1],
                                              refresh=True, per_stage=2000).route)
        self.assertEqual("probe", self.delivery(1, pair, wire=fixture(1)[1], refresh=True).route)
        self.assertEqual("cached", self.delivery(2, pair, wire=fixture(2)[1]).route)
        self.assertEqual([9, 9], self.reads)

    def test_release_before_selective_body(self):
        with TemporaryDirectory() as folder:
            database = Coordinator(Path(folder)/"bounded.db", capacity=80, chunk=8, slots=1)
            original, self.db = self.db, database
            try:
                self.delivery(0, (1, 2))
                with database.acquire() as former:
                    self.delivery(1, (1, 2))
                    calls = []

                    def make_room():
                        calls.append(len(self.frames))
                        self.assertEqual([], self.reads)
                        former.close()

                    self.delivery(2, (1, 2), on_wait=make_room)
                    self.assertEqual([1], calls)
                    self.assertEqual([9, 9], self.reads)
            finally:
                self.db = original
                database.close()

    def test_shared_member_occurrences(self):
        item = b"a"
        row = b"\x00\x01" + sha256(item).digest()
        wire = b"HCT1\x00\x0a" + b"".join(bytes([i])+row for i in range(10))
        pin = sha256(wire).hexdigest()

        def exchange(queries):
            return [serve(q, domain=d, release=1, pin=pin, wire=wire, read=lambda i: item)
                    for d, q in queries]

        c = stage(self.db, release=1, pin=pin, wire=wire, pair=(1, 2), serial=3, exchange=exchange)
        self.assertEqual((1, 1), (c.mask, c.stripes))
        self.db.publish(pin)
        with self.db.acquire() as current:
            self.assertEqual([item]*10, [current.read(i, 0, 1) for i in range(10)])

    def test_held_member_reused_after_switch(self):
        pair = (1, 2)
        self.delivery(0, pair)
        with self.db.acquire() as former:
            self.delivery(1, pair)
            self.assertEqual(fixture(0)[0][9][:8], former.read(9, 0, 8))
            c = self.delivery(0, pair, wire=self.db.history()[0][2])
            self.assertEqual((0, 0), (c.calls, c.stripes))
        self.assertEqual([], inventory(self.path)["held"])


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))
