"""Local, bounded application envelope for the fixed two-version dev fixture."""
from hashlib import sha256
import io
import zlib

MODES = ("raw", "project", "reuse", "zraw", "zreuse")
SLOTS = (0, 2, 4, 5)
WINDOW = 4096*16
PROFILE = 1 << 14
MAGIC = b"APP1"


def need(condition, tag):
    if not condition:
        raise ValueError(tag)


def h(data):
    return sha256(data).digest()


def num(x, width=4):
    return x.to_bytes(width, "big")


def field(x):
    return num(len(x))+x


def take(reader, size):
    need(0 <= size <= WINDOW, "field size")
    data = reader.read(size)
    need(len(data) == size, "exact field")
    return data


def integer(reader, width=4):
    return int.from_bytes(take(reader, width), "big")


def pop(reader):
    return take(reader, integer(reader))


def jobs(parent):
    return range(7, 8) if parent else range(7)


def paths(parent):
    prefix = "meta/parent/" if parent else "meta/packed/"
    return [prefix+k for k in ["content", "snapshot", "map-0", "map-1", "map-2", "map-3"]]+[
        f"descriptors/{j}-{s}.csp" for j in jobs(parent) for s in SLOTS]


def split(content):
    need(content[:4] == b"TCV2", "version")
    version = pop(io.BytesIO(content[4:]))
    r = io.BytesIO(version)
    need(take(r, 4) == b"TCV1", "inner version")
    pop(r)  # root
    pop(r)  # environment closure
    need(integer(r, 2) == 4, "release size")
    ctx = {}
    maps = []
    for _ in range(4):
        raw = pop(r)
        m = io.BytesIO(raw)
        need(take(m, 4) == b"TCM1", "source manifest")
        family = integer(m, 1)
        context = num(family, 1)+take(m, family+160)
        size = take(m, 8)
        take(m, 32)
        need(integer(m) == PROFILE, "one BEP52 block per piece")
        n = integer(m)
        need(1 <= n <= 4, "fixture piece count")
        digests = []
        for _ in range(n):
            need(0 < integer(m) <= PROFILE, "piece size")
            digests.append(take(m, 32))
        need(not m.read(), "manifest complete")
        mid = h(b"trnm.cell-manifest.v1\0"+raw)
        ctx[mid] = context
        maps.append(b"CBM2"+mid+size+num(PROFILE)+num(n)+b"".join(digests))
    need(not r.read() and len(ctx) == 4, "version layout")
    return version, ctx, maps


def common(descriptors):
    first = descriptors[0]
    return first[401:1553]+b"".join(d[68:76] for d in descriptors[:4])+first[108:124]


def encode(mode, parent, files):
    need(mode in MODES and len(files) == len(paths(parent)), "mode and file count")
    if mode in ("raw", "zraw"):
        body = b"".join(field(f) for f in files)
    else:
        content, snapshot = files[:2]
        version, _, _ = split(content)
        need(snapshot.startswith(b"CTS1"+field(version)), "matching release")
        body = field(content)+field(snapshot[8+len(version):])
        values = files[6:]
        if mode == "project" or not parent:
            body += common(values)
        for index in range(0, len(values), 4):
            group = values[index:index+4]
            body += group[0][4:36]
            for d in group:
                need(len(d) == 1832 and d[:4] == b"CSP1", "physical contract")
                body += d[76:108]+d[124:132]+d[-32:]
    need(len(body) <= WINDOW, "journal size")
    return MAGIC+bytes((MODES.index(mode), int(parent)))+(zlib.compress(body, 9) if mode[0] == "z" else body)


def decode(packet, catalog, prior):
    need(6 <= len(packet) <= WINDOW and packet[:4] == MAGIC and
         packet[4] < len(MODES) and packet[5] <= 1, "application envelope")
    mode, parent = MODES[packet[4]], bool(packet[5])
    data = packet[6:]
    if mode[0] == "z":
        decoder = zlib.decompressobj()
        data = decoder.decompress(data, WINDOW+1)
        need(len(data) <= WINDOW and decoder.eof and not decoder.unused_data, "bounded decode")
    r = io.BytesIO(data)
    if mode in ("raw", "zraw"):
        files = [pop(r) for _ in paths(parent)]
    else:
        content = pop(r)
        version, ctx, mappings = split(content)
        files = [content, b"CTS1"+field(version)+pop(r), *mappings]
        if parent and mode in ("reuse", "zreuse"):
            block = common(prior)
        else:
            block = take(r, 1200)
        roster, generations, heights = block[:1152], block[1152:1184], block[-16:]
        for job in jobs(parent):
            original = take(r, 32)
            crc = bytes.fromhex(catalog[job]["crc"])
            need(len(crc) == 268 and crc[:4] == b"CRC1", "codeword")
            n = 81+(int.from_bytes(crc[40:44], "big")+3)//4
            for k, slot in enumerate(SLOTS):
                generation = generations[k*8:k*8+8]
                store = h(b"trnm.cell-rs46-provider-store.v1\0"+generation+
                          roster[slot*192:slot*192+192])
                funding, limit, digest = take(r, 32), take(r, 8), take(r, 32)
                m = (b"TCM1"+ctx[crc[4:36]]+num(n, 8)+digest+num(1 << 22)
                     + num(1)+num(n)+digest)
                d = (b"CSP1"+original+store+generation+funding+heights+limit+bytes([slot])
                     + crc+roster+field(m))
                files.append(d)
    need(not r.read() and len(files) == len(paths(parent)), "whole packet")
    for pos, d in enumerate(files[6:]):
        job, slot = jobs(parent)[pos//4], SLOTS[pos%4]
        need(h(b"trnm.cell-rs46-provider-slot.v1\0"+d).hex() == catalog[job]["ops"][slot],
             "operation pin")
    return files
