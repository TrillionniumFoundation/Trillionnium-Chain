"""Independent wire encoder for two small CTS1 snapshots and their actual files."""
from pathlib import Path
import struct
import sys

BASE = Path(__file__).resolve().parent.parent / "cell_dht_pinned_retrieval"
sys.path.insert(0, str(BASE))
from fixture import closure, context, frame, h, member, pieces, strong, u16, u32, u64

RULES = b'{"format":"exact-dense-fixture-v1","weights":"base.safetensors"}'


def material(name):
    generation = 2 if name == "a" else 3
    # The first full tensor block and the rules are identical between versions.
    # Runtime bytes and the second half of the tensor are version-specific.
    tag = 2.0 if generation == 2 else -3.0
    header = b'{"weight":{"dtype":"F32","shape":[8192],"data_offsets":[0,32768]}}'
    raw_tensor = struct.pack("<8192f", *([0.25]*4096 + [tag]*4096))
    dense = struct.pack("<Q", len(header)) + header + raw_tensor
    runtime = bytes((generation*29 + i % 251) % 256 for i in range(16401))
    env = member(context(bytes([5])*32), runtime)
    environment, env_key = closure(env, generation+10, 6, b"runtime.bin", 6)
    ctx = context(env_key)
    base, rules = member(ctx, dense), member(ctx, RULES)
    release = b"TCR1" + ctx + u32(2) + b"".join(sorted([base["key"],rules["key"]]))
    body = b"TCD1" + u64(generation) + bytes([7])*32 + frame(release)
    body += u16(1) + u16(0) + u16(2)
    for f, path, role, deps in [(base,b"base.safetensors",1,[1]),(rules,b"rules.json",6,[])]:
        body += u16(len(path)) + path + bytes([role]) + f["key"] + h(f["data"]) + u64(len(f["data"]))
        body += u16(len(deps)) + b"".join(u16(i) for i in deps)
    model_key = h(b"trnm.cell-dependency-closure.v1\0" + body)
    root = b"TMR1" + frame(body) + h(b"trnm.cell-model-router-roster.v1\0" + u16(0)) + bytes(1)
    root_id = h(b"trnm.cell-model-release-root.v1\0" + root)
    members = sorted((env,base,rules),key=lambda f:f["key"])
    metadata = b"TCV1" + frame(root) + frame(environment) + u16(3)
    metadata += b"".join(frame(f["wire"]) for f in members)
    content = b"TCV2" + frame(metadata) + u16(3) + b"".join(f["record"] for f in members)
    contract = b"TMT1\x01\x01" + root_id + u16(1) + u16(0) + u16(1)
    contract += u16(6) + b"weight\x01\x01" + u64(8192)
    tensors = b"TMA1" + frame(root) + frame(contract)
    snapshot = b"CTS1" + frame(metadata) + frame(tensors) + u16(1) + bytes([8])*32
    owner = dict(tcv1=strong(b"CompleteVersion/v1",metadata).hex(),
                 tcv2=strong(b"CompleteVersionContent/v2",content).hex(),
                 cts1=strong(b"TensorReleaseSnapshot/v1",snapshot).hex(),
                 snapshot=snapshot.hex(),content=content.hex(),generation=generation,
                 environment=env_key.hex(),model=model_key.hex(),
                 magnets={f["key"].hex():f["magnet"] for f in members})
    return dict(env=env,model=base,rules=rules), owner


def union(files):
    # Calculate a union by exact bytes, independently of native digests.
    all_parts = [part for f in files for part in pieces(f["data"])]
    return (sum(map(len,set(all_parts))),len(set(all_parts)),len(all_parts))
