"""Closed fixture for BEP 5 compact IPv4 get_peers / announce_peer exchanges.

All UDP sockets are created here, on loopback inside the driver's isolated
namespace. No entry point for a remote address, persisted state, or real data.
The fixture models a fixed routing table and a single node per announcement.
"""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import socket
import struct
import secrets


LOCAL = "127.0.0.1"


def _need(ok, msg):
    if not ok:
        raise ValueError(msg)


def _pack(obj):
    if type(obj) is bytes:
        return str(len(obj)).encode() + b":" + obj
    if type(obj) is int:
        return b"i%d" % obj + b"e"
    if type(obj) is list:
        return b"l" + b"".join(map(_pack, obj)) + b"e"
    _need(type(obj) is dict, "fixture dictionary")
    return b"d" + b"".join(_pack(k) + _pack(obj[k]) for k in sorted(obj)) + b"e"


def _unpack(raw):
    """Decode the small, locally generated fixture messages."""
    def take(i):
        tag = raw[i:i+1]
        if tag == b"i":
            stop = raw.index(b"e", i+1)
            return int(raw[i+1:stop]), stop+1
        if tag in (b"d", b"l"):
            i += 1
            items = []
            while raw[i:i+1] != b"e":
                item, i = take(i)
                items.append(item)
            if tag == b"d":
                return dict(zip(items[::2], items[1::2], strict=True)), i+1
            return items, i+1
        off = raw.index(b":", i)
        stop = off+1+int(raw[i:off])
        return raw[off+1:stop], stop
    obj, end = take(0)
    _need(end == len(raw) and _pack(obj) == raw, "fixture encoding")
    return obj


def _compact(port):
    return socket.inet_aton(LOCAL) + struct.pack("!H", port)


def _port(wire):
    _need(len(wire) == 6 and wire[:4] == socket.inet_aton(LOCAL), "local compact address")
    return struct.unpack("!H", wire[4:])[0]


def _key(binding):
    info = bytes.fromhex(binding["info_hash"])
    _need(len(info) == 32, "full v2 info hash")
    return info[:20]


class ContentSelector:
    """Select a port from one fixture directory view. No provider or version labels."""
    def __init__(self, entries):
        self.ports = {key: tuple(sorted(values)) for key, values in entries.items()}
        self.next = Counter()

    def select(self, binding):
        key = _key(binding)
        options = self.ports[key]
        at = self.next[key]
        self.next[key] += 1
        return options[at % len(options)]


def _coalesce(releases, inventory):
    """Publisher side, keep one listener per provider and exact shared content."""
    out, full = {}, {}
    for (g, i, peer), port in sorted(inventory.items()):
        binding = releases[g]["bindings"][i]
        key = _key(binding)
        identity = (binding["info_hash"], binding["manifest"])
        _need(full.setdefault(key, identity) == identity, "fixture content identity")
        out.setdefault((peer, key), ((g, i, peer), port))
    return dict(out.values())


def replay(releases, inventory, content=False):
    """Resolve all members of the fixed local release pair before the TCP transfers."""
    _need([name for _, name in socket.if_nameindex()] == ["lo"], "isolated interface")
    _need(len(releases) == 2 and all(len(r["bindings"]) == 4 for r in releases), "fixture pair")
    hashes = {(g, i): _key(b) for g, r in enumerate(releases) for i, b in enumerate(r["bindings"])}
    count = Counter()
    if content:
        count["original_listeners"] = len(inventory)
        inventory = _coalesce(releases, inventory)
    with ExitStack() as stack:
        def endpoint():
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind((LOCAL, 0))
            sock.settimeout(2)
            return sock

        routers = [endpoint() for _ in range(5)]
        ids = [sha256(b"directory fixture" + bytes([i])).digest()[:20] for i in range(5)]
        publishers = [endpoint() for _ in range(3)]
        consumer = endpoint()
        tokens = {}
        directory = [dict() for _ in routers]

        def nearest(key):
            keynum = int.from_bytes(key, "big")
            return min((2, 3, 4), key=lambda i: int.from_bytes(ids[i], "big") ^ keynum)

        def serve(index, src, query):
            args = query[b"a"]
            key = args[b"info_hash"]
            response = {b"id": ids[index]}
            if query[b"q"] == b"get_peers":
                token = secrets.token_bytes(12)
                tokens[index, src, key] = token
                response[b"token"] = token
                if index < 2:
                    other = nearest(key)
                    response[b"nodes"] = ids[other] + _compact(routers[other].getsockname()[1])
                elif key in directory[index]:
                    response[b"values"] = sorted(directory[index][key])
                else:
                    response[b"nodes"] = b""
            else:
                _need(query[b"q"] == b"announce_peer" and index == nearest(key), "fixture owner")
                _need(args[b"token"] == tokens.pop((index, src, key)), "matching local announcement")
                directory[index].setdefault(key, set()).add(_compact(args[b"port"]))
            return {b"r": response, b"t": query[b"t"], b"y": b"r"}

        def rpc(client, client_id, index, key, extra=None):
            # The destination is always one of our five bound test sockets.
            target = routers[index]
            method = b"get_peers" if extra is None else b"announce_peer"
            txn = struct.pack("!H", count["calls"])
            args = {b"id": client_id, b"info_hash": key, **(extra or {})}
            wire = _pack({b"a": args, b"q": method, b"t": txn, b"y": b"q"})
            client.sendto(wire, target.getsockname())
            data, sender = target.recvfrom(2048)
            _need(data == wire and sender == client.getsockname(), "local request")
            reply = _pack(serve(index, sender, _unpack(data)))
            target.sendto(reply, client.getsockname())
            got, source = client.recvfrom(2048)
            _need(got == reply and source == target.getsockname(), "local reply")
            answer = _unpack(got)
            _need(answer[b"t"] == txn and answer[b"y"] == b"r" and
                  answer[b"r"][b"id"] == ids[index], "transaction")
            count[method.decode()] += 1
            count["calls"] += 1
            count["tx"] += len(wire)
            count["rx"] += len(reply)
            return answer[b"r"]

        def find(client, node_id, key, start):
            hint = rpc(client, node_id, start, key)[b"nodes"]
            _need(len(hint) == 26, "compact node")
            pos = ids.index(hint[:20])
            _need(pos == nearest(key) and routers[pos].getsockname()[1] == _port(hint[20:]),
                  "fixed local contact")
            count["referrals"] += 1
            return pos, rpc(client, node_id, pos, key)

        for (g, i, peer), port in sorted(inventory.items()):
            key = hashes[g, i]
            node_id = bytes([peer+20])*20
            pos, response = find(publishers[peer], node_id, key, peer % 2)
            rpc(publishers[peer], node_id, pos, key, {b"token": response[b"token"], b"port": port})

        def directory_view(entry):
            out = {}
            for key in sorted(set(hashes.values())):
                _, ans = find(consumer, b"R"*20, key, entry)
                out[key] = set(map(_port, ans[b"values"]))
            return out

        found = directory_view(0)
        _need(found == directory_view(1), "independent entry point")
        count["lookup_keys"] = len(found)
        count["listed_ports"] = sum(map(len, found.values()))
        count["data_routers"] = sum(bool(x) for x in directory)
        # Reconcile the returned ports with the fixture's independently assigned roles.
        # A common info hash may name listeners for multiple fixture versions.
        assigned = {v: k for k, v in inventory.items()}
        routes = {}
        for key, endpoints in found.items():
            for port in endpoints:
                role = assigned[port]
                _need(hashes[role[:2]] == key, "content association")
                routes[role] = port
        _need(routes == inventory, "full inventory")
        if content:
            return ContentSelector(found), dict(count)
        return routes, dict(count)
