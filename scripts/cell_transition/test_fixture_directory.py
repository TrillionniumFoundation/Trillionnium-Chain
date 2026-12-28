"""Positive, in-memory cases. Does not open any sockets."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture_directory import ContentSelector, _coalesce, _compact, _key, _pack, _port, _unpack


def item(n):
    return {"info_hash": bytes([n] * 32).hex(), "manifest": str(n)}


class DirectoryInputs(unittest.TestCase):
    def test_ipv4(self):
        self.assertEqual(_compact(6881), b"\x7f\x00\x00\x01\x1a\xe1")
        for port in (1, 80, 6881, 12345, 65535):
            self.assertEqual(_port(_compact(port)), port)

    def test_messages(self):
        self.assertEqual(_pack({b"v": [b"xyz", 4]}), b"d1:vl3:xyzi4eee")
        for data in [{b"values": [_compact(6881)]}, {b"nodes": b"x"*20 + _compact(65535)},
                     {b"r": {b"token": bytes(range(12))}, b"t": b"aa", b"y": b"r"}]:
            self.assertEqual(_unpack(_pack(data)), data)

    def test_by_content(self):
        releases = [{"bindings": list(map(item, xs))} for xs in [(1, 2, 3, 4), (1, 5, 2, 4)]]
        entries = {(g, i, k): 10000 + 100*g + 10*i + k
                   for g in range(2) for i in range(4) for k in (1, 2)}
        unique = _coalesce(releases, entries)
        self.assertEqual(len(unique), 10)
        self.assertEqual(set(unique), {role for role in entries if role[0] == 0 or role[1] == 1})

    def test_next_endpoint_depends_only_on_content(self):
        self.assertEqual(_key(item(1)), bytes([1])*20)
        table = {_key(item(1)): {3333, 1111}, _key(item(2)): {2222}}
        selector = ContentSelector(table)
        keys = (1, 1, 2, 1, 2, 2, 1)
        self.assertEqual([selector.select(item(i)) for i in keys],
                         [1111, 3333, 2222, 1111, 2222, 2222, 3333])


if __name__ == "__main__":
    unittest.main()
