"""Positive parity checks for the point estimator."""
from fractions import Fraction
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from history_store import History
from history_transfer import plan
from test_cell_transition import fixture
from transfer_quote import quote
from transfer_selector import LEAF, select


class PointQuote(unittest.TestCase):
    def compare(self, data, fee, retain, p):
        expected = select(data, fee=fee, probability=p, retain=retain)
        expected.pop("bands")
        self.assertEqual(quote(data, p, fee, retain), expected)

    def test_all_endpoints_actions_and_ties(self):
        for cached, retain, fee in product((False, True), (False, True), (0, 109, LEAF)):
            for left, right in product((0, 1, 2), repeat=2):
                ranges = [[f, 0, count * LEAF] for f, count in enumerate((left, right)) if count]
                data = dict(width=2 * LEAF, sizes=[2 * LEAF + 1, 2 * LEAF],
                            ranges=ranges + ranges[:1], complete=[[0, 1]],
                            maps_cached=cached, held=[[0, 0, 0]] if cached else [])
                cuts = select(data, fee=fee, retain=retain)["bands"]
                for a, b, _ in cuts:
                    for p in {Fraction(a), Fraction(b), (Fraction(a) + Fraction(b)) / 2}:
                        self.compare(data, fee, retain, p)

    def test_held_bytes_and_uneven_tails(self):
        for width, fee in product((LEAF, 2 * LEAF, 4 * LEAF), (0, 8192)):
            data = dict(width=width, sizes=[5 * LEAF + 17, 8 * LEAF, 1],
                        ranges=[[0, 1, LEAF + 1], [0, 5 * LEAF, 5 * LEAF + 17],
                                [1, LEAF - 1, LEAF + 1], [2, 0, 1]],
                        maps_cached=True, held=[[0, 0, 0], [1, 1, 0]])
            for retain, p in product((True, False), (0, Fraction(2, 3), 1)):
                self.compare(data, fee, retain, p)

    def test_history_routing(self):
        with TemporaryDirectory() as directory:
            h = History.create(Path(directory) / "archive", 2 << 20, 3)
            wire, pin, fetch = fixture()
            h.append([], [(wire, pin)], fetch)
            target = fixture(67, 3)[:2]
            args = h, [(wire, pin)], target, []
            for p in (0, "3/5", 1):
                expected = plan(*args, probability=p)
                expected["transport"].pop("bands")
                self.assertEqual(plan(*args, probability=p, include_bands=False), expected)

    def test_many_pieces(self):
        n = 4096
        data = dict(width=LEAF, sizes=[LEAF * n], ranges=[[0, 0, 1]])
        result = quote(data, "1/2", fee=512)
        self.assertEqual(result["selected"], dict(now=[LEAF, 1],
                         add=[LEAF * (n - 1), n - 1],
                         actions=["block"] + ["later-block"] * (n - 1)))
        self.assertEqual(result["value"], str(Fraction((LEAF + 512) * (n + 1), 2)))


if __name__ == "__main__":
    unittest.main()
