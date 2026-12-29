"""Positive synthetic tests; no endpoint or data-plane access."""
import runpy
import unittest
from pathlib import Path

lib = runpy.run_path(str(Path(__file__).with_name("piece_batches.py")))
plan, quote, replay = (lib[name] for name in ("fewest_sessions", "quote", "replay"))


class TestBatches(unittest.TestCase):
    def test_signed_off_tail(self):
        h = dict(sizes=[16384, 16384, 16384, 1], info_bytes=151)
        batches = plan(h, [1, 2])
        self.assertEqual(batches, ((0, 3),))
        receipt = dict(mode="P", mirror=False, verified=True, cached=[1, 2],
                       payload=49153, retained=32768, wire=[173, 16741, 14, 2],
                       sources=[[0, [0, 3], 173, 16741, 16385]])
        receipt["credit"] = dict(limit=32768, waits=0, peak=16385, granted=receipt["wire"],
                                 events=[
                                     [1, 0, 0, 1, 16384, 0, 32768, 156, 16727],
                                     [2, 3, 0, 1, 16385, 0, 32768, 173, 16741],
                                     [3, 0, 0, 2, 1, 16384, 32768, 173, 16741],
                                     [4, 3, 0, 2, 0, 16385, 32768, 173, 16741],
                                     [5, 0, 0, 3, 0, 1, 49152, 173, 16741],
                                     [6, 3, 0, 3, 0, 0, 49153, 173, 16741],
                                 ])
        self.assertEqual(replay(h, [1, 2], batches, receipt)["peak"], 16385)

    def test_odd_queues(self):
        h = dict(sizes=[16384] * 9, info_bytes=152)
        groups = plan(h, [])
        self.assertEqual(groups, ((0, 3), (1, 4), (2, 5), (6, 7), (8,)))
        self.assertEqual(len(quote(h, [], groups)["sources"]), 6)

    def test_dominant_source(self):
        h = dict(sizes=[16384]*11, info_bytes=152)
        remaining = [0, 2, 3, 5, 8]
        groups = lib["fewest_waves"](h, remaining)
        self.assertEqual(groups, ((1, 6), (4, 9), (7, 10)))
        self.assertEqual(len(quote(h, remaining, groups)["sources"]), 5)

    def test_warm(self):
        h = dict(sizes=[16384] * 3, info_bytes=151)
        row = dict(mode="P", mirror=False, verified=True, cached=[0, 1, 2],
                   retained=49152, payload=49152, credit=None, wire=[0]*4, sources=[])
        self.assertEqual(replay(h, range(3), (), row)["peak"], 0)


if __name__ == "__main__":
    unittest.main()
