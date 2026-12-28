"""Independent first-hit oracle and a real Stage.switch fixture."""
from itertools import permutations, product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cell_transition import Chunk, Window, _project
from source_order import Order, plan_order
from staged_fetch import Limits, Stage
from test_cell_transition import SIZE, fixture


def oracle(keys, masks, n, limits):
    candidates = []
    for order in permutations(range(n)):
        ranks = [next(i for i, s in enumerate(order, 1) if masks[k] & (1 << s))
                 for k in keys]
        p = sum(ranks)
        b = sum((k.size + 1) * rank for k, rank in zip(keys, ranks))
        if p <= limits.probes and b <= limits.reserved:
            candidates.append((b, p, order))
    if candidates:
        b, p, o = min(candidates)
        return Order(o, p, b, sum(k.size for k in keys))


class SourceOrder(unittest.TestCase):
    def test_all_three_source_maps(self):
        keys = [Chunk(n, bytes([n]) * 32, bytes([n]) * 64) for n in (1, 4, 17)]
        for masks in product(range(1, 8), repeat=3):
            table = dict(zip(keys, masks))
            for limits in (Limits(9, 75, 22), Limits(4, 75, 22),
                           Limits(9, 30, 22), Limits(5, 38, 22)):
                expected = oracle(keys, table, 3, limits)
                if expected is None:
                    with self.assertRaisesRegex(ValueError, "no affordable order"):
                        plan_order(keys, table, 3, limits)
                else:
                    self.assertEqual(plan_order(keys, table, 3, limits), expected)

    def test_staged_delta(self):
        a, b = fixture(), fixture(84, 3)
        before, after = ({k for f in _project(*x[:2]) for k in f.chunks}
                         for x in (a, b))
        missing = after - before
        table = {k: (1 if k.size == 1 else 2) for k in missing}
        limits = Limits(4, 32774, 32769)
        order = plan_order(missing, table, 2, limits)
        self.assertEqual(order, Order((1, 0), 4, 32774, 32769))
        with TemporaryDirectory() as base:
            roots = [Path(base) / s for s in ('short', 'long')]
            for root in roots:
                root.mkdir()
            for k in missing:
                (roots[table[k]-1] / k.legacy.hex()).write_bytes(b[2](k))
            owner = Window(SIZE*5)
            owner.switch(0, *a)
            stage = Stage.create(Path(base)/'stage', *b[:2], limits)
            receipt = stage.switch(owner, 1, [roots[i] for i in order.indices])
            self.assertEqual(receipt.payload_readback_bytes, 4*SIZE)
            used = stage.usage()
            self.assertEqual((used.probes, used.reserved, used.retained), (4, 32774, 32769))
            with owner.read() as view:
                self.assertEqual(view.pin, b[1])
            # Independent unoptimized control, identical bytes and ample balances.
            other = Window(SIZE*5)
            other.switch(0, *a)
            stage2 = Stage.create(Path(base)/'control', *b[:2], Limits(5, 65542, 32769))
            stage2.switch(other, 1, roots)
            self.assertEqual((stage2.usage().probes, stage2.usage().reserved), (5, 65542))
            with other.read() as view:
                self.assertEqual(view.pin, b[1])

    def test_eight_and_ties(self):
        k = Chunk(10, b'L'*32, b'C'*64)
        self.assertEqual(plan_order([k], {k: 128}, 8, Limits(1,11,10)),
                         Order((7,0,1,2,3,4,5,6),1,11,10))
        self.assertEqual(plan_order([], {}, 2, Limits(1,1,1)), Order((0,1),0,0,0))

    def test_no_plan(self):
        k = Chunk(10, b'L'*32, b'C'*64)
        for keys, coverage, n, limit in (([k], {}, 2, 10), ([k], {k:4}, 2, 10),
                                        ([k,k], {k:1}, 2, 20), ([k], {k:1}, 1, 9),
                                        ([k], {k:1}, 9, 10), ([k], {k:True}, 2, 10)):
            with self.assertRaises(ValueError):
                plan_order(keys, coverage, n, Limits(10,200,limit))
