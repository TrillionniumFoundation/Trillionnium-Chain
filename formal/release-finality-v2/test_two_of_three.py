"""Positive, offline exercises using synthetic bytes and release-only test identities."""
from contextlib import closing
from hashlib import sha256
from itertools import combinations, permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from read_archive import ReadArchive
from test_sequence import run_sequence
from two_of_three import encode, rebuild


def digest(b):
    return sha256(b).hexdigest()


class StripeTests(unittest.TestCase):
    def test_all_one_byte_values(self):
        for value in range(256):
            body = bytes([value])
            pieces = encode(body)
            self.assertEqual(pieces, (body, bytes(1), body))
            for i, j in combinations(range(3), 2):
                self.assertEqual(rebuild([(i, pieces[i]), (j, pieces[j])],
                                         1, digest(body)), body)

    def test_known_pair(self):
        self.assertEqual(encode(bytes([16, 33, 4, 1])),
                         (bytes([16, 33]), bytes([4, 1]), bytes([20, 32])))

    def test_index_order_and_repairs(self):
        for n in [*range(2, 34), 511, 512, 513, 4095, 4096, 4097, 16383, 16384, 16385]:
            body = bytes((v * 13 + v // 11) % 256 for v in range(n))
            shares = encode(body)
            self.assertEqual(sum(map(len, shares)), 3 * ((n+1)//2))
            for left, right, missing in permutations(range(3)):
                recovered = rebuild(((s, shares[s]) for s in (left, right)), n, digest(body))
                self.assertEqual(recovered, body)
                self.assertEqual(encode(recovered)[missing], shares[missing])

    def test_release_readback_after_each_omission(self):
        common = b"shared prefix"
        heads = [bytes([epoch, version, 5]) for epoch in range(3) for version in (0, 1, 0)]
        bodies = [common + suffix for suffix in heads]
        start, entries, _ = run_sequence(bodies)
        dictionary = list(dict.fromkeys([common, *heads]))
        expected = [(len(b), digest(b)) for b in dictionary]
        placement = [[encode(b)[(device+part) % 3] for part, b in enumerate(dictionary)]
                     for device in range(3)]
        for absent in range(3):
            with self.subTest(absent=absent), TemporaryDirectory() as tmp:
                parts = {}
                for part, (length, pin) in enumerate(expected):
                    available = [((i+part) % 3, row[part]) for i, row in enumerate(placement)
                                 if i != absent]
                    parts[pin] = rebuild(available, length, pin)
                db = Path(tmp) / "archive.db"
                with closing(ReadArchive(db, *start, create=True)) as archive:
                    for h, (raw, head) in enumerate(zip(entries, heads, strict=True), 1):
                        self.assertTrue(archive.append(h, raw, [parts[digest(common)], parts[digest(head)]]))
                with closing(ReadArchive(db, *start)) as archive:
                    self.assertEqual([archive.read(h)[0] for h in range(1, 10)], bodies)
                    result = archive.verify(9)
                    self.assertEqual(result["changes"], 2)
                    self.assertFalse(result["production_activation"])


if __name__ == "__main__":
    unittest.main()
