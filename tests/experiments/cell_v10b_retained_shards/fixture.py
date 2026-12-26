"""Independent byte generator for the two miniature releases and retained-owner pins."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"cell_v10b_three_modes"
sys.path.insert(0, str(BASE))
from oracle import (BLOCK, tree, EXTRA, RULES, TOKENIZER, RUNTIME, field,
                    floats, closure, h, num, g)
from study import require

TYPES = ["packed"]
PIECE = BLOCK
SIZE = 4*PIECE
N = (SIZE-4104)//4
TOTAL = SIZE+EXTRA


def describe(ctx, name, role, payload):
    data = memoryview(payload)
    pieces = [data[i:i+PIECE] for i in range(0, len(data), PIECE)]
    n = num(len(pieces), 4)
    size = num(len(data), 8)
    raw = (b"TCM1"+ctx+size+h(data)+num(PIECE, 4)+n+
           b"".join(num(len(chunk), 4)+h(chunk) for chunk in pieces))
    manifest = h(b"trnm.cell-manifest.v1\0"+raw)
    roots = [tree([h(p[j:j+BLOCK]) for j in range(0, len(p), BLOCK)]) for p in pieces]
    mapping = b"CBM2"+manifest+size+num(PIECE, 4)+n+b"".join(roots)
    key = h(b"trnm.cell-bep52-storage-mapping.v2\0"+mapping)
    info = (b"d9:file treed8:cell.bind0:d6:lengthi%de11:pieces root32:" % len(data)
            + tree(roots)+b"eee12:meta versioni2e4:name8:cell.bin12:piece lengthi%dee" % PIECE)
    descriptor = field(name, 2)+bytes([role])+manifest+h(data)+size
    tag = manifest+g(b"PayloadContent/v2", size, data)+n
    tag += b"".join(g(b"ChunkContent/v2", num(len(p), 4), p) for p in pieces)
    return (manifest, raw, descriptor, tag, info, key, h(data), len(data))


def body(kind, output):
    a = bytearray(floats(range(1, 2*N+1, 2) if output else range(N)))
    if kind == "packed":
        for i in range(100, 104):
            a[4*i:4*i+4] = floats([2*(i+1)+1 if output else i+1])
    return bytes(a)


def create(kind, parent):
    payload = body(kind, False)
    raw = (b'{"weight":{"data_offsets":[0,%d],"dtype":"F32","shape":[%d]}}' % (len(payload), N))
    data = (4096).to_bytes(8, "little")+raw.ljust(4096)+payload
    base_ctx = field(b"bep52-parallel-observer-v1", 1)+bytes([1])*32
    suffix = bytes([3])*32+bytes([4])*32
    old = bytes([2])*32
    ec = base_ctx+old+suffix+bytes([5])*32
    runtime = describe(ec, b"runtime.bin", 6, RUNTIME)
    env = closure(ec, 1, 6, [runtime])
    mc = base_ctx+(parent or old)+suffix+h(b"trnm.cell-dependency-closure.v1\0"+env)
    files = [describe(mc, b"base.safetensors", 1, data),
             describe(mc, b"rules.json", 6, RULES),
             describe(mc, b"tokenizer.json", 2, TOKENIZER)]
    # The previous helper emits all three descriptor fields for generation 2.
    # The child changes only the generation prefix of this TCD1 serialization.
    model = closure(mc, 2, 7, files)
    if parent:
        model = model[:4]+num(3, 8)+model[12:]
    lineage = b"\x01"+parent if parent else b"\0"
    root = b"TMR1"+field(model)+h(b"trnm.cell-model-router-roster.v1\0"+num(0, 2))+lineage
    rid = h(b"trnm.cell-model-release-root.v1\0"+root)
    ordered = sorted(files+[runtime])
    tcv1 = b"TCV1"+field(root)+field(env)+num(4, 2)+b"".join(field(m[1]) for m in ordered)
    version = g(b"CompleteVersion/v1", tcv1)
    tcv2 = b"TCV2"+field(tcv1)+num(4, 2)+b"".join(m[3] for m in ordered)
    content = g(b"CompleteVersionContent/v2", tcv2)
    mapping = b"".join(m[0]+m[5]+h(m[4]) for m in ordered)
    transport = g(b"Bep52CompleteRelease/v2", version, num(4, 4), mapping)
    v3 = g(b"Bep52CompleteReleaseContent/v3", transport, content)
    contract = (b"TMT1\x01\x01"+rid+num(1, 2)+num(0, 2)+num(1, 2)+
                field(b"weight", 2)+b"\x01\x01"+num(N, 8))
    tensors = b"TMA1"+field(root)+field(contract)
    snapshot = b"CTS1"+field(tcv1)+field(tensors)+num(1, 2)+bytes([19])*32
    snap = g(b"TensorReleaseSnapshot/v1", snapshot)
    out = h(body(kind, True)).hex()
    pins = {"version": version.hex(), "tcv2": content.hex(), "v2": transport.hex(), "v3": v3.hex(),
            "model": rid.hex(), "index": ordered.index(files[0]), "snapshot": snap.hex(),
            "members": [[m[0].hex(), m[5].hex(), h(m[4]).hex(), m[7], m[6].hex(), len(m[1])]
                        for m in ordered]}
    typed = {"input_sha256": h(payload).hex(), "output_sha256": out, "reference_sha256": out,
             "environment_sha256": h(RUNTIME).hex(), "composition_sha256": h(RULES).hex(),
             "tensor_contract": h(b"trnm.cell-tensor-contract.v1\0"+contract).hex(),
             "typed_manifest": h(b"trnm.cell-tensor-model-manifest.v1\0"+tensors).hex(),
             "snapshot_sha512": snap.hex(), "resident_bytes": TOTAL, "resident_closures": 2,
             "all_elements_checked": N, "output_elements": N, "complete_snapshot_with_local": True}
    keys = [h(data[i:i+PIECE]) for i in range(0, SIZE, PIECE)]
    require(len(set(keys)) == 4, "distinct storage pieces")
    return {"pins": pins, "typed": typed, "keys": keys, "tcv2": tcv2,
            "metadata": [len(tcv2), len(snapshot)]+[180 if m[7] == SIZE else 84 for m in ordered],
            "jobs": [(files[0][0], j, data[j*PIECE:(j+1)*PIECE]) for j in range(4)]
                    + [(runtime[0], 0, RUNTIME), (files[2][0], 0, TOKENIZER), (files[1][0], 0, RULES)]}


def cases():
    origin = create("parent", None)
    table = {"parent": origin}
    for name in TYPES:
        child = create(name, bytes.fromhex(origin["pins"]["model"]))
        both = sorted((origin, child), key=lambda record: record["pins"]["tcv2"])
        versions = sorted(bytes.fromhex(u["pins"]["version"]) for u in both)
        canonical = (b"TCV3"+num(2, 2)+num(1, 2)+num(both.index(child), 2)
                     + b"".join(field(u["tcv2"]) for u in both))
        retained = g(b"RetainedVersions/v1", num(7, 8), num(2, 2),
                     b"".join(v+num(20, 8)+num(100, 8) for v in versions))
        child["proof"] = {"commitment": g(b"ContentLineageClosure/v3", canonical).hex(),
                          "retained": retained.hex(), "root": child["pins"]["tcv2"],
                          "size": len(canonical), "child_slot": both.index(child)}
        table[name] = child
    return table



def multiply(x, y):
    result = 0
    while y:
        if y & 1:
            result ^= x
        x = (x << 1) ^ (0x11d if x & 128 else 0)
        y >>= 1
    return result


def coded(job):
    manifest, position, raw = job
    tag = manifest+num(position, 4)+num(len(raw), 4)+h(raw)
    k = (len(raw)+3)//4
    parts = [raw[j*k:(j+1)*k].ljust(k, b"\0") for j in range(4)]
    for a, b, c, d in ((27, 28, 18, 20), (28, 27, 20, 18)):
        parts.append(bytes(multiply(a, v)^multiply(b, w)^multiply(c, x)^multiply(d, y)
                           for v, w, x, y in zip(*parts[:4], strict=True)))
    wires = [b"CRS1"+tag+num(i, 1)+num(k, 4)+part for i, part in enumerate(parts)]
    ids = [h(b"trnm.cell-rs46-shard.v1\0"+wire) for wire in wires]
    descriptor = b"CRC1"+tag+b"".join(ids)
    codeword = h(b"trnm.cell-rs46-codeword.v1\0"+descriptor)
    return codeword.hex(), [s.hex() for s in ids], len(wires[0])


def arguments(table):
    p, q = table["parent"], table["packed"]
    jobs = q["jobs"] + p["jobs"][:1]
    require([j[2] for j in p["jobs"][1:]] == [j[2] for j in q["jobs"][1:]], "shared jobs")
    require(len(set(j[2] for j in jobs)) == 8, "unique source jobs")
    return dict(parent=p["pins"], child=q["pins"], proof=q["proof"], codes=[coded(j) for j in jobs])
