"""Independent fixture, canonical release identities and accounting for this case."""
import array
from hashlib import sha256, sha512
import json
import sys

SIZE = 1 << 24
N = (SIZE-4104)//4
PIECE = 1 << 22
BLOCK = 1 << 14
RULES = b'{"format":"dense-observer-v1","weights":"base.safetensors"}'
RUNTIME = b"explicit-loopback-observer-runtime"
TOKENIZER = b'{"vocabulary":["yes","no"]}'
EXTRA = len(RULES)+len(RUNTIME)+len(TOKENIZER)


def num(value, width):
    return value.to_bytes(width, "big")


def field(raw, width=4):
    return num(len(raw), width)+raw


def h(raw):
    return sha256(raw).digest()


def g(tag, *parts):
    digest = sha512(b"TRNM/Cell/"+tag+b"\0")
    for data in parts:
        digest.update(data)
    return digest.digest()


def floats(values):
    a = array.array("f", values)
    if a.itemsize != 4:
        raise ValueError("F32 required")
    if sys.byteorder != "little":
        a.byteswap()
    return a.tobytes()


def tree(values):
    # Here every subtree has a power-of-two leaf count. No padding required.
    while len(values) > 1:
        if len(values) % 2:
            raise ValueError("unexpected tree geometry")
        values = [h(a+b) for a, b in zip(values[::2], values[1::2], strict=True)]
    return values[0]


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


def closure(ctx, generation, profile, files):
    release = b"TCR1"+ctx+num(len(files), 4)+b"".join(sorted(f[0] for f in files))
    out = b"TCD1"+num(generation, 8)+bytes([profile])*32+field(release)
    out += num(1, 2)+num(0, 2)+num(len(files), 2)
    for i, f in enumerate(files):
        dependencies = [1, 2] if i == 0 and generation == 2 else []
        out += f[2]+num(len(dependencies), 2)+b"".join(num(j, 2) for j in dependencies)
    return out


def fixture():
    body = floats(range(N))
    header = {"weight": {"data_offsets": [0, 4*N], "dtype": "F32", "shape": [N]}}
    data = (4096).to_bytes(8, "little")+json.dumps(header, separators=(",", ":")).encode().ljust(4096)+body
    prefix = field(b"bep52-parallel-observer-v1", 1)+b"".join(bytes([i])*32 for i in range(1, 5))
    ec = prefix+bytes([5])*32
    runtime = describe(ec, b"runtime.bin", 6, RUNTIME)
    env = closure(ec, 1, 6, [runtime])
    mc = prefix+h(b"trnm.cell-dependency-closure.v1\0"+env)
    files = [describe(mc, b"base.safetensors", 1, data),
             describe(mc, b"rules.json", 6, RULES),
             describe(mc, b"tokenizer.json", 2, TOKENIZER)]
    root = (b"TMR1"+field(closure(mc, 2, 7, files))+
            h(b"trnm.cell-model-router-roster.v1\0"+num(0, 2))+b"\0")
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
    result = h(floats(range(1, 2*N, 2))).hex()
    identity = {
        "version": version.hex(), "v2": transport.hex(), "tcv2": content.hex(), "v3": v3.hex(),
        "members": [[m[0].hex(), m[5].hex(), h(m[4]).hex(), m[7], m[6].hex(), len(m[1])]
                    for m in ordered],
        "info": files[0][4].hex(), "index": ordered.index(files[0]),
    }
    compute = {
        "input_sha256": h(body).hex(), "output_sha256": result, "reference_sha256": result,
        "environment_sha256": h(RUNTIME).hex(), "composition_sha256": h(RULES).hex(),
        "tensor_contract": h(b"trnm.cell-tensor-contract.v1\0"+contract).hex(),
        "typed_manifest": h(b"trnm.cell-tensor-model-manifest.v1\0"+tensors).hex(),
        "snapshot_sha512": g(b"TensorReleaseSnapshot/v1", snapshot).hex(),
        "resident_bytes": SIZE+EXTRA, "resident_closures": 2, "all_elements_checked": N,
        "output_elements": N, "complete_snapshot_with_local": True,
    }
    return identity, compute


def framing(info, count, window, payload=None):
    """One successful endpoint carrying count whole pieces."""
    size = count*PIECE if payload is None else payload
    blocks = (size+BLOCK-1)//BLOCK
    ext = b"\x14\0d1:md11:ut_metadatai1ee"
    meta = b"\x14\x01d8:msg_typei%de5:piecei0e"
    client = 68+len(field(ext+b"e"))+len(field(meta % 0+b"e"))+5+5*window+17*blocks
    source = 68+len(field(ext+b"13:metadata_sizei%dee" % len(info)))
    source += len(field(meta % 1+b"10:total_sizei%dee" % len(info)+info))
    source += (5+1)+5+size+13*blocks
    # Handshakes do not use framed-message credit. Source reserves a final read at EOF.
    return [1, client, source, blocks+4+window, blocks+4, 0, 0]


def charges(held, sent, full):
    width = PIECE//BLOCK
    loads = held+sent
    reads = loads*2*PIECE
    hashes = reads+loads*(2*PIECE+(width-1)*64)
    if full:
        hashes += held*PIECE+(held-1+width.bit_length()-1)*64
    return [loads, reads, hashes]


def cache(data, pieces, manifests):
    return [data+sum(manifests)+32*(pieces+len(manifests)), pieces, len(manifests)]
