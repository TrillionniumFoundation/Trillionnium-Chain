"""Positive direct-member reads and compatibility with existing stripe layouts."""
from base64 import b64encode
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from member_stream import Source, _receive_slice


class TestDirectLanes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sizes = (1, 2, 4, 9, 128, 16384, 49152, 65534, 65535, 1024)
        cls.values = tuple(bytes((31*i+7*j+j//251) % 256 for j in range(n))
                           for i, n in enumerate(sizes))
        rows = b"".join(bytes([i])+len(value).to_bytes(2, "big")+sha256(value).digest()
                        for i, value in enumerate(cls.values))
        wire = b"HCT1\0\x0a"+rows
        cls.pin = sha256(wire).hexdigest()

        def read(i, start, length):
            return cls.values[i][start:start+length]

        cls.sources = tuple(Source(domain=d, release=17, pin=cls.pin, wire=wire, read=read, chunk=65535)
                            for d in range(3))

    def check(self, pair, i, a, b):
        frames = []

        def exchange(queries):
            self.assertTrue(queries)
            self.assertEqual([d for d, _ in queries], [d for d in pair if any(q[0] == d for q in queries)])
            if set(pair) == {0, 1}:
                self.assertEqual(len(queries), min(2, b-a))
            replies = []
            for d, q in queries:
                reply = self.sources[d].serve(q)
                frames.append((q, reply))
                replies.append(reply)
            return replies

        item = self.values[i]
        result = _receive_slice(pair, 17, 29, self.pin, i, len(item), a, b-a, exchange)
        payload = sum(len(reply)-48 for _, reply in frames)
        binary = sum(len(v) for frame in frames for v in frame)
        lines = sum(len(b64encode(v))+1 for frame in frames for v in frame)
        self.assertEqual(result, (item[a:b], len(frames), payload, binary, lines))
        if set(pair) == {0, 1}:
            self.assertEqual(payload, b-a)

    def test_whole_even_in_both_orders(self):
        for i, item in enumerate(self.values):
            if len(item) % 2 == 0:
                for pair in ((0, 1), (1, 0)):
                    self.check(pair, i, 0, len(item))

    def test_whole_odd_in_both_orders(self):
        for i, item in enumerate(self.values):
            if len(item) % 2:
                for pair in ((0, 1), (1, 0)):
                    self.check(pair, i, 0, len(item))

    def test_partial_direct_ranges(self):
        for pair in ((0, 1), (1, 0)):
            for a, b in ((0, 2), (1, 3), (3, 8), (4, 7), (2, 1024), (1, 1024)):
                self.check(pair, 9, a, b)

    def test_every_short_interval(self):
        for pair in permutations(range(3), 2):
            for a in range(9):
                for b in range(a+1, 10):
                    self.check(pair, 3, a, b)

    def test_pairs_using_parity(self):
        for pair in ((0, 2), (2, 0), (1, 2), (2, 1)):
            for i in (4, 5, 6, 7, 8):
                self.check(pair, i, 0, len(self.values[i]))


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))
