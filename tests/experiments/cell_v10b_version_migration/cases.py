"""Independent byte generator for the five synthetic releases and retained-owner pins."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"cell_v10b_three_modes"
sys.path.insert(0, str(BASE))
from oracle import (N, SIZE, PIECE, EXTRA, RULES, TOKENIZER, RUNTIME, field,
                    floats, fixture, describe, closure, h, num, g)
from study import require

TYPES = ["identity", "packed", "spread", "dense"]
TOTAL = SIZE+EXTRA


def body(kind, output):
    start = 512 if kind == "dense" else 0
    vals = (range(2*start+1, 2*(start+N)+1, 2) if output else range(start, start+N))
    a = bytearray(floats(vals))
    positions = {"packed": range(100, 104), "spread": [200+j*(PIECE//4) for j in range(4)]}
    for i in positions.get(kind, ()):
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
            "info": [m[4] for m in ordered],
            "peers": [ordered.index(m) for m in (files[0], files[0], runtime, files[2], files[1])]}


def cases():
    origin = create("parent", None)
    known, typed = fixture()
    require(all(origin["pins"][k] == v for k, v in known.items() if k != "info")
            and origin["typed"] == typed, "original fixture identity")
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
