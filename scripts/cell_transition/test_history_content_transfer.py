"""Ordinary synthetic transfers through the real TCH1 append and readback paths."""
from fractions import Fraction
from hashlib import sha512
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cell_transition import _project
from history_content_transfer import plan
from history_store import History
from history_transfer import plan as by_position
from test_cell_transition import fixture, v1

L = 16384
W = 8 * L
MAPPING = 4 * 84 + 9 * 32
TOTAL = 3 * W + L + 2


def repeated(generation=2):
    """Canonical framing using public vector helpers, with X and Y reused."""
    x, y, z = (bytes([i]) * W for i in range(1, 4))
    r = x if generation == 2 else x[:-1] + b"R"
    tail = b"T" * (L + 1)
    files = [x + y, z + b"U", r + r + tail, y + tail]
    source = {}

    def cell(context, data):
        pieces = [data[i:i + W] for i in range(0, len(data), W)]
        m = (b"TCM1" + context + v1.u64(len(data)) + v1.h(data) + v1.u32(W)
             + v1.u32(len(pieces)))
        m += b"".join(v1.u32(len(b)) + v1.h(b) for b in pieces)
        key = v1.h(b"trnm.cell-manifest.v1\0" + m)
        extra = sha512(b"TRNM/Cell/PayloadContent/v2\0" + v1.u64(len(data)) + data).digest()
        extra += v1.u32(len(pieces))
        for piece in pieces:
            source[v1.h(piece)] = piece
            extra += sha512(b"TRNM/Cell/ChunkContent/v2\0" + v1.framed(piece)).digest()
        return dict(wire=m, id=key, payload=v1.h(data), size=len(data), extra=key + extra)

    context = v1.ctx(bytes([5]) * 32)
    lib, runtime = [cell(context, b) for b in files[:2]]
    env = v1.closure(context, 1, 6, [1], [
        ("libraries.bin", 6, lib, []), ("runtime.bin", 6, runtime, [0])])
    context = v1.ctx(v1.h(b"trnm.cell-dependency-closure.v1\0" + env))
    base, tokenizer = [cell(context, b) for b in files[2:]]
    model = v1.closure(context, generation, 7, [0], [
        ("base.bin", 1, base, [1]), ("tokenizer.json", 2, tokenizer, [])])
    router = v1.h(b"trnm.cell-model-router-roster.v1\0" + v1.u16(0))
    root = b"TMR1" + v1.framed(model) + router + bytes(1)
    members = (lib, runtime, base, tokenizer)
    ordered = sorted(members, key=lambda m: m["id"])
    old = b"TCV1" + v1.framed(root) + v1.framed(env) + v1.u16(4)
    old += b"".join(v1.framed(m["wire"]) for m in ordered)
    wire = b"TCV2" + v1.framed(old) + v1.u16(4) + b"".join(m["extra"] for m in ordered)
    pin = sha512(b"TRNM/Cell/CompleteVersionContent/v2\0" + wire).digest()
    return (wire, pin), [m["id"] for m in members], lambda k: source[k.legacy]


class ContentPricing(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.sqlite"
        self.history = History.create(self.path, 4 << 20, 10)
        self.target, self.ids, self.fetch = repeated()
        self.lib, _, self.base, self.tok = self.ids
        self.hot = [(self.lib, 1, 4), (self.base, 1, 7), (self.base, 2, 9),
                    (self.base, W + 1, W + 7)]

    def price(self, queries, **kwargs):
        return plan(self.history, [], self.target, queries, **kwargs)["transport"]

    def test_location_costs_and_complete_fill(self):
        result = self.price(self.hot * 2, probability=0)
        chosen = result["selected"]
        self.assertEqual(chosen["now"], [3 * L + 237 + 2 * 269 + MAPPING, 4])
        self.assertEqual(chosen["add"], [7 * (L + 237) + TOTAL - W, 11])
        n = chosen["actions"].index("leaves-rest")
        group = result["content_groups"][n]
        self.assertEqual(len(group["positions"]), 3)
        self.assertEqual(len(group["leaves"]), 3)
        self.assertEqual(group["remaining"], list(range(1, 8)))
        order = [m.locator for m in _project(*self.target)]
        self.assertEqual(group["fill_from"], (order.index(self.lib), 0))

    def test_one_paid_chunk_covers_all_locations(self):
        chosen = self.price(self.hot, probability=1)["selected"]
        self.assertEqual(chosen["now"], [W, 1])
        self.assertEqual(chosen["add"], [TOTAL - W, 4])
        self.assertEqual(chosen["actions"].count("block"), 1)

    def test_tail_and_boundary(self):
        tail = [(self.base, 2 * W + L, 2 * W + L + 1), (self.tok, W + L, W + L + 1)]
        self.assertEqual(self.price(tail, probability=0)["selected"]["now"],
                         [2 + 269 + 237 + MAPPING, 3])
        crossing = [(self.base, W - 1, W + 1)]
        selected = self.price(crossing, probability=0)["selected"]
        self.assertEqual(selected["now"], [2 * (L + 269) + MAPPING, 3])
        self.assertEqual(selected["add"], [6 * (L + 237) + TOTAL - W, 10])

    def test_append_reopen_and_old_prefix(self):
        later, ids, fetch = repeated(3)
        prior = []
        for target, get, expected in [(self.target, self.fetch, TOTAL),
                                      (later, fetch, W), (self.target, self.fetch, 0)]:
            before = self.path.read_bytes()
            info = plan(self.history, prior, target, [], probability=1)
            self.assertEqual(self.path.read_bytes(), before)
            got = []

            def counted(key):
                got.append(key)
                return get(key)

            added = self.history.append([pin for _, pin in prior], [target], counted)
            self.assertEqual((info["full_new_parts"], info["full_new_bytes"],
                              info["full_new_wire_bytes"]),
                             (added.new_parts, added.new_bytes, added.new_wire_bytes))
            self.assertEqual(added.new_bytes, expected)
            self.assertEqual(len(got), len(set(got)))
            self.assertEqual(int(info["transport"]["value"]), expected)
            prior.append(target)
            self.history = History(self.path, 4 << 20, 10)
            self.assertEqual(self.history.read(added.last, target[1]).pin, target[1])
        spans = [(ids[2], 0, 1), (ids[2], W, W + 1)]
        old = plan(self.history, prior[:1], later, spans, probability=0)
        self.assertEqual(old["retained_positions"], 7)
        self.assertEqual(old["transport"]["selected"]["now"], [2 * (L + 269) + MAPPING, 3])
        self.assertEqual(plan(self.history, prior, later, spans),
                         by_position(self.history, prior, later, spans))

    def test_distinct_unpaid_report_is_preserved(self):
        target = fixture()[:2]
        f = _project(*target)[0].locator
        for p in (None, 0, Fraction(2, 3), 1):
            args = self.history, [], target, [(f, 0, 12)]
            expected = by_position(*args, probability=p, fee=512)
            self.assertEqual(plan(*args, probability=p, fee=512), expected)
            if p is not None:
                del expected["transport"]["bands"]
                self.assertEqual(plan(*args, probability=p, fee=512, include_bands=False),
                                 expected)

    def test_small_exhaustive_regret_and_probabilities(self):
        # X occupies three requested slots. Y occupies two. Each touches offset 0.
        spans = self.hot + [(self.lib, W, W + 2), (self.tok, 0, 2)]
        for fee in (0, 512, 32768):
            points = []
            for sx, sy in product((False, True), repeat=2):
                now = (MAPPING + fee) if sx or sy else 0
                later = TOTAL - 2 * W + 3 * fee
                for sparse, count, proofs in ((sx, 3, 237 + 2 * 269), (sy, 2, 2 * 237)):
                    if sparse:
                        now += count * (L + fee) + proofs
                        later += min(W + fee, 7 * (L + 237 + fee))
                    else:
                        now += W + fee
                points.append((now, later))

            def best(p):
                return min(a + p * b for a, b in points)

            for p in (0, Fraction(1, 5), Fraction(1, 2), 1):
                full = self.price(spans, fee=fee, probability=p)
                self.assertEqual(Fraction(full["value"]), best(p))
                self.assertTrue(full.pop("bands"))
                self.assertEqual(full, self.price(spans, fee=fee, probability=p,
                                                  include_bands=False))
            for ends in ((0, 1), (Fraction(1, 3), Fraction(5, 7))):
                expected = min(max(a + p * b - best(p) for p in ends) for a, b in points)
                report = self.price(spans, fee=fee, interval=ends)
                self.assertEqual(Fraction(report["value"]), expected)


if __name__ == "__main__":
    unittest.main()
