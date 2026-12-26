"""Measured local host policy and bounded public metadata delivery, exclusively synthetic."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha512
import json
import socket
from time import perf_counter_ns as ticks
import zlib

LOOP = "127.0.0.1"
MODES = ("json", "binary", "zlib", "cache", "miss")
REQUEST = dict(zip(MODES, b"JBZDD", strict=True))
PINS = (("model", 32), ("environment", 32), ("tcv1", 64),
        ("tcv2", 64), ("cts1", 64), ("root", 32))
PREFIX = "magnet:?xt=urn:btmh:1220"
MAX_FRAME = 24576
MAX_WIRE = 8192
ROSTER = 2047
GRANT = 3573


def check(ok, why):
    if not ok:
        raise ValueError(why)


def compact(x):
    return json.dumps(x, separators=(",", ":")).encode("ascii")


def block(x):
    return len(x).to_bytes(4, "big") + x


def endpoint(port):
    return socket.inet_aton(LOOP) + port.to_bytes(2, "big")


class Reader:
    def __init__(self, wire):
        self.wire = wire
        self.i = 0

    def take(self, n):
        start = self.i
        self.i += n
        check(n >= 0 and self.i <= len(self.wire), "short message")
        return self.wire[start:self.i]

    def number(self, width):
        return int.from_bytes(self.take(width), "big")

    def frame(self):
        return self.take(self.number(4))

    def port(self):
        check(socket.inet_ntoa(self.take(4)) == LOOP, "non-local endpoint")
        value = self.number(2)
        check(value > 0, "unassigned endpoint")
        return value

    def end(self):
        check(self.i == len(self.wire), "trailing data")


def public(owner):
    # Exact upstream TCV2 and CTS1 plus five complete manifest-to-BTMH bindings.
    out = block(bytes.fromhex(owner["content"])) + block(bytes.fromhex(owner["snapshot"]))
    magnets = list(owner["magnets"].items())
    check(len(magnets) == 5 and magnets == sorted(magnets), "canonical manifest order")
    out += len(magnets).to_bytes(2, "big")
    for name, magnet in magnets:
        check(magnet.startswith(PREFIX) and len(magnet) == len(PREFIX) + 64, "fixed BEP52 magnet")
        out += bytes.fromhex(name) + bytes.fromhex(magnet[len(PREFIX):])
    check(len(out) <= MAX_WIRE, "synthetic release bound")
    return out


def expand(wire, pins):
    r = Reader(wire)
    attrs = dict(pins)
    root = attrs.pop("root")
    attrs["content"] = r.frame().hex()
    attrs["snapshot"] = r.frame().hex()
    check(r.number(2) == 5, "binding count")
    table = {}
    for _ in range(5):
        name = r.take(32).hex()
        table[name] = PREFIX + r.take(32).hex()
    r.end()
    attrs["magnets"] = table
    attrs["root"] = root
    check(public(attrs) == wire, "byte-exact public object")
    return attrs


def policy(owner, cpk, scope, bootstrap, server):
    n = owner["generation"]
    check(len(cpk) == ROSTER and cpk[:4] == b"CPK2", "host roster")
    p = b"POL1" + bytes([n]) + bytes([8])*32 + bytes([9])*32
    p += (1).to_bytes(8, "big") + (120 if n == 2 else 122).to_bytes(8, "big")
    p += b"".join(bytes.fromhex(owner[name]) for name, _ in PINS)
    p += sha512(compact(owner)).digest() + block(cpk)
    p += bytes([len(scope)]) + b"".join(map(endpoint, scope))
    return p + endpoint(bootstrap) + endpoint(server)


def read_policy(packet, n):
    r = Reader(packet)
    check(r.take(5) == b"POL1" + bytes([n]), "expected generation")
    check(r.take(64) == bytes([8])*32 + bytes([9])*32, "native profile")
    check(r.number(8) == 1 and r.number(8) == (120 if n == 2 else 122), "current grant")
    pins = dict(generation=n)
    for name, size in PINS:
        pins[name] = r.take(size).hex()
    digest, roster = r.take(64), r.frame()
    check(len(roster) == ROSTER and roster[:4] == b"CPK2", "local pins")
    scope = [r.port() for _ in range(r.number(1))]
    boot, server = r.port(), r.port()
    r.end()
    check(scope == sorted(set(scope)) and boot in scope and server not in scope, "endpoint scope")
    return pins, digest, roster, scope, boot, server


def deflate(wire, prior):
    opts = {"zdict": prior} if prior is not None else {}
    stream = zlib.compressobj(level=6, **opts)
    return stream.compress(wire) + stream.flush()


def inflate(data, prior):
    opts = {"zdict": prior} if prior is not None else {}
    stream = zlib.decompressobj(**opts)
    wire = stream.decompress(data, MAX_WIRE + 1)
    check(len(wire) <= MAX_WIRE and stream.eof and not stream.unconsumed_tail
          and not stream.unused_data, "complete bounded DEFLATE stream")
    return wire


def request(mode, pins, prior):
    packet = b"GET1" + bytes([REQUEST[mode]]) + bytes.fromhex(pins["tcv2"])
    if mode in ("cache", "miss") and prior is not None:
        packet += sha512(prior).digest()
    return packet


def response(packet, owner, cpv, index):
    check(packet[:4] == b"GET1" and packet[5:69] == bytes.fromhex(owner["tcv2"]), "version request")
    method, ref = packet[4:5], packet[69:]
    check(len(ref) == 0 or (method == b"D" and len(ref) == 64), "advertised dictionary ID")
    if method == b"J":
        body = compact(owner)
    elif method == b"B":
        body = public(owner)
    else:
        check(method in (b"Z", b"D"), "encoding method")
        previous = None
        if method == b"D":
            if not ref:
                method = b"N"  # no client dictionary
            else:
                try:
                    previous = (index / ref.hex()).read_bytes()
                except FileNotFoundError:
                    method = b"M"  # publisher evicted the advertised object
                if previous is not None:
                    check(sha512(previous).digest() == ref, "exact dictionary hit")
        body = deflate(public(owner), previous)
    check(len(cpv) == GRANT and cpv[:4] == b"CPV4", "new grant")
    return b"MET1" + method + block(body) + block(cpv)


def unpack(packet, mode, pins, digest, prior):
    r = Reader(packet)
    check(r.take(4) == b"MET1", "metadata version")
    method, body, grant = r.take(1), r.frame(), r.frame()
    r.end()
    expected = bytes([REQUEST[mode]])
    if expected == b"D":
        expected = b"N" if prior is None else (b"D" if mode == "cache" else b"M")
    check(method == expected, "explicit cache status")
    check(len(grant) == GRANT and grant[:4] == b"CPV4", "fresh grant wire")
    if method == b"J":
        owner = json.loads(body)
        check(compact(owner) == body, "canonical JSON")
        wire = public(owner)
    else:
        wire = body if method == b"B" else inflate(body, prior if method == b"D" else None)
        owner = expand(wire, pins)
    check(all(owner[k] == v for k, v in pins.items()), "all host expectations")
    check(sha512(compact(owner)).digest() == digest, "exact reconstructed owner identity")
    return owner, grant, wire, method.decode("ascii"), body


def read_n(sock, n):
    data = bytearray()
    while len(data) < n:
        got = sock.recv(n - len(data))
        if not got:
            raise EOFError("incomplete packet")
        data.extend(got)
    return bytes(data)


def send(sock, data):
    check(0 < len(data) <= MAX_FRAME, "outgoing frame")
    msg = block(data)
    sock.sendall(msg)
    sock.shutdown(socket.SHUT_WR)
    return len(msg)


def receive(sock):
    n = int.from_bytes(read_n(sock, 4), "big")
    check(0 < n <= MAX_FRAME, "incoming frame")
    data = read_n(sock, n)
    check(sock.recv(1) == b"", "one message only")
    return data, 4+n


def exchange(client, server, query, make_reply):
    def handle():
        incoming, rx = receive(server)
        check(incoming == query, "server request bytes")
        start = ticks()
        payload = make_reply(incoming)
        encoded = ticks() - start
        tx = send(server, payload)
        return payload, rx, tx, encoded

    with client, server, ThreadPoolExecutor(max_workers=1) as executor:
        client.settimeout(4)
        server.settimeout(4)
        job = executor.submit(handle)
        sent = send(client, query)
        answer, got = receive(client)
        payload, rx, tx, encoded = job.result(timeout=5)
    check([got, sent] == [tx, rx] and payload == answer, "both directions")
    return answer, [got, sent, rx, tx], encoded


def fetch_control(mode, owner, cpk, cpv, scope, bootstrap, cache):
    # Local policy and remote metadata are deliberately separate authorities.
    start = ticks()
    n = owner["generation"]
    with ExitStack() as stack:
        for _ in range(16):
            listener = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_STREAM))
            listener.settimeout(4)
            listener.bind((LOOP, 0))
            port = listener.getsockname()[1]
            if port not in scope:
                break
        else:
            raise RuntimeError("no distinct loopback port")
        listener.listen(1)
        host, host_bytes, host_ns = exchange(
            *socket.socketpair(), b"OWN1" + bytes([n]),
            lambda _: policy(owner, cpk, scope, bootstrap, port))
        pins, digest, roster, allowed, boot, addr = read_policy(host, n)
        query_start = ticks()
        prior = (cache / 'consumer').read_bytes() if cache else None
        query = request(mode, pins, prior)
        query_ns = ticks() - query_start
        with socket.create_connection((LOOP, addr), timeout=4) as client:
            server, remote = listener.accept()
            check(remote[0] == LOOP, "local client")
            index = cache / "publisher" if cache else None
            packet, tcp_bytes, encode_ns = exchange(
                client, server, query, lambda q: response(q, owner, cpv, index))
    reconstruct = ticks()
    result, grant, wire, method, body = unpack(packet, mode, pins, digest, prior)
    decode_ns = ticks() - reconstruct
    elapsed = ticks() - start
    # Check against the issuer's original bytes only after the receiver has reconstructed them.
    check(compact(result) == compact(owner) and wire == public(owner)
          and (roster, grant) == (cpk, cpv), "bytewise publisher comparison")
    check(allowed == scope and boot == bootstrap, "host policy match")
    report = dict(host=host_bytes, tcp=tcp_bytes, status=method, endpoint=port,
                  owner_bytes=len(compact(result)), wire_bytes=len(wire), body_bytes=len(body),
                  dictionary_bytes=0 if prior is None else len(prior),
                  dictionary_id=query[69:].hex(), body_digest=sha512(body).hexdigest(),
                  owner_digest=digest.hex(), cpk_digest=sha512(roster).hexdigest(),
                  cpv_digest=sha512(grant).hexdigest(), cpk=len(roster), cpv=len(grant),
                  ns=dict(host=host_ns, query=query_ns, encode=encode_ns, decode=decode_ns,
                          exchange=elapsed))
    return result, roster, grant, wire, allowed, boot, report
