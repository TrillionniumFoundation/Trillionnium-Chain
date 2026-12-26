"""Synthetic independent publisher, using the main TCV1 and TCV2 vector formats."""
import hashlib


def u16(n):
    return n.to_bytes(2, "big")


def u32(n):
    return n.to_bytes(4, "big")


def u64(n):
    return n.to_bytes(8, "big")


def frame(data):
    return u32(len(data)) + data


def h(data):
    return hashlib.sha256(data).digest()


def strong(scope, data):
    return hashlib.sha512(b"TRNM/Cell/" + scope + b"\0" + data).digest()


def context(runtime):
    family = b"local-cell-retrieval"
    return bytes([len(family)]) + family + b"".join(bytes([x])*32 for x in range(1, 5)) + runtime


def pieces(data):
    return [data[start:start+16384] for start in range(0, len(data), 16384)]


def member(ctx, data):
    chunks = pieces(data)
    leaves = [h(piece) for piece in chunks]
    tree = leaves + [bytes(32)] * ((1 << (len(leaves)-1).bit_length()) - len(leaves))
    while len(tree) > 1:
        tree = [h(left + right) for left, right in zip(tree[::2], tree[1::2])]
    info = (b"d9:file treed8:cell.bind0:d6:lengthi" + str(len(data)).encode()
            + b"e11:pieces root32:" + tree[0]
            + b"eee12:meta versioni2e4:name8:cell.bin12:piece lengthi16384ee")
    wire = b"TCM1" + ctx + u64(len(data)) + h(data) + u32(16384) + u32(len(chunks))
    wire += b"".join(u32(len(piece)) + leaf for piece, leaf in zip(chunks, leaves))
    key = h(b"trnm.cell-manifest.v1\0" + wire)
    record = key + strong(b"PayloadContent/v2", u64(len(data)) + data) + u32(len(chunks))
    record += b"".join(strong(b"ChunkContent/v2", frame(piece)) for piece in chunks)
    return dict(ctx=ctx, data=data, key=key, wire=wire, record=record,
                magnet="magnet:?xt=urn:btmh:1220" + h(info).hex())


def closure(file, generation, profile, path, role):
    release = b"TCR1" + file["ctx"] + u32(1) + file["key"]
    body = b"TCD1" + u64(generation) + bytes([profile])*32 + frame(release)
    body += u16(1) + u16(0) + u16(1) + u16(len(path)) + path + bytes([role])
    body += file["key"] + h(file["data"]) + u64(len(file["data"])) + u16(0)
    return body, h(b"trnm.cell-dependency-closure.v1\0" + body)


def fixture():
    # All bytes are generated here. Both versions share the environment and one model chunk.
    def payload(seed, size):
        return bytes((seed + i % 251) % 256 for i in range(size))

    env = member(context(bytes([5])*32), payload(11, 16401))
    environment, env_key = closure(env, 1, 6, b"runtime.bin", 6)
    files = {"env": env}
    versions = {}
    for name, generation in (("a", 2), ("b", 3)):
        base = member(context(env_key), payload(19, 16384) + payload(20+generation, 16385))
        files[name] = base
        body, model_key = closure(base, generation, 7, b"base.bin", 1)
        roster = h(b"trnm.cell-model-router-roster.v1\0" + u16(0))
        model = b"TMR1" + frame(body) + roster + bytes([0])
        members = sorted((env, base), key=lambda f: f["key"])
        metadata = b"TCV1" + frame(model) + frame(environment) + u16(2)
        metadata += b"".join(frame(f["wire"]) for f in members)
        content = b"TCV2" + frame(metadata) + u16(2) + b"".join(f["record"] for f in members)
        versions[name] = {
            "tcv1": strong(b"CompleteVersion/v1", metadata).hex(),
            "tcv2": strong(b"CompleteVersionContent/v2", content).hex(),
            "content": content.hex(), "environment": env_key.hex(), "model": model_key.hex(),
            "generation": generation,
            "roles": {f["key"].hex(): "env" if f is env else name for f in members},
            "magnets": {f["key"].hex(): f["magnet"] for f in members},
        }
    return files, versions
