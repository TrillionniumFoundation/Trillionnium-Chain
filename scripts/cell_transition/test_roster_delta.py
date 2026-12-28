"""Synthetic positive cases, no sockets or external files."""
from dataclasses import replace
import unittest

from roster_delta import Layout, Peer, Roster, request, reply, restore


def fixture(width=5):
    order = tuple(i.to_bytes(32, "big") for i in range(width))
    layout = Layout(b"a" * 64, b"b" * 64, b"c" * 32, order)
    peers = tuple(Peer(bytes([r]) * 32, bytes([127, 0, 0, 1]),
                       tuple(10000 + r * width + j for j in range(width))) for r in range(3))
    return Roster(layout, 1, peers)


def updated(base, version, changes):
    rows = []
    for role, peer in enumerate(base.peers):
        ports = tuple(changes.get((role, j), p) for j, p in enumerate(peer.ports))
        rows.append(replace(peer, ports=ports))
    return replace(base, version=version, peers=tuple(rows))


class RosterTest(unittest.TestCase):
    def exchange(self, current, kind, size, prior=None, keep=True):
        query = request(current.layout, current.version, prior)
        retained = {prior.version: prior} if keep and prior else {}
        wire = reply(current, query, retained)
        self.assertEqual((wire[:4], len(query) + len(wire)), (kind, size))
        got = restore(current.layout, current.version, wire, prior)
        self.assertEqual(got, current)
        self.assertEqual(got.stamp, current.stamp)

    def test_first_view(self):
        self.exchange(fixture(), b"RFL1", 214)

    def test_renewal(self):
        old = fixture()
        current = replace(old, version=2)
        self.exchange(current, b"RSN1", 112, old)
        self.assertNotEqual(current.stamp, old.stamp)

    def test_one_peer(self):
        old = fixture()
        current = updated(old, 2, {(1, j): 24000 + j for j in range(5)})
        self.exchange(current, b"RDP1", 124, old)

    def test_all_ports(self):
        old = fixture()
        changes = {(r, j): 20000 + r * 10 + j for r in range(3) for j in range(5)}
        self.exchange(updated(old, 2, changes), b"RDP1", 144, old)

    def test_retained_earlier_view(self):
        old = fixture()
        middle = updated(old, 2, {(1, 4): 0})
        latest = updated(middle, 5, {(0, 0): 23000, (2, 4): 23001})
        self.exchange(latest, b"RDP1", 120, old)
        self.exchange(latest, b"RDP1", 118, middle)

    def test_expired_view(self):
        old = fixture()
        current = updated(old, 5, {(1, 4): 23000})
        self.exchange(current, b"RFL1", 250, old, keep=False)

    def test_address_move(self):
        old = fixture()
        first = replace(old.peers[0], ipv4=bytes([127, 0, 0, 2]))
        new = Roster(old.layout, 2, (first,) + old.peers[1:])
        self.exchange(new, b"RFL1", 250, old)

    def test_full_is_smaller_for_dense_wide_change(self):
        old = fixture(512)
        changes = {(r, j): 30000 + 512 * r + j for r in range(3) for j in range(512)}
        self.exchange(updated(old, 2, changes), b"RFL1", 112 + 3 * (36 + 1024), old)

    def test_sparse_wide_change(self):
        old = fixture(512)
        current = updated(old, 2, {(0, 0): 23000, (2, 511): 24000})
        self.exchange(current, b"RDP1", 112 + 192 + 4, old)


if __name__ == "__main__":
    unittest.main()
