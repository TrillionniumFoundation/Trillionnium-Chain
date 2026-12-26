"""Two deterministic large releases, using the public vector framing helpers."""
import json
from pathlib import Path
import struct
import sys

BASE = Path(__file__).resolve().parent.parent / "cell_dht_pinned_retrieval"
sys.path.insert(0, str(BASE))
from fixture import closure, context, frame, h, member, pieces, strong, u16, u32, u64

PATHS = ("base.safetensors", "left.safetensors", "right.safetensors", "rules.json")
ROWS, COLS = 128, 1024


def compact(data):
    return json.dumps(data, separators=(",", ":")).encode("ascii")


def check(ok, name):
    if not ok:
        raise ValueError(name)


def tensor(slot, version):
    header = compact(dict(weight=dict(dtype="F32", shape=[ROWS, COLS], data_offsets=[0, 4*ROWS*COLS])))
    prefix = struct.pack("<Q", 80) + header.ljust(80, b" ")
    check(len(prefix) == 88, "fixed aligned tensor header")
    # Keep each chunk distinct, including the 88-byte tail. Change exactly pieces 8 through 23.
    payload = bytearray(prefix)
    for piece in range(33):
        start = len(prefix) if piece == 0 else 0
        end = len(prefix) if piece == 32 else 16384
        change = 500 if version == 3 and slot in (1, 2) and 8 <= piece < 24 else 0
        coordinate = 100*(1+slot) + piece + change
        values = [coordinate + ((j//4) % 17)/32 for j in range(start, end, 4)]
        payload.extend(struct.pack(f"<{len(values)}f", *values))
    check(len(payload) == 88+ROWS*COLS*4, "tensor size")
    return bytes(payload)


def release(version, parent=None):
    check((version == 2 and parent is None) or (version == 3 and len(parent) == 32), "lineage")
    rules = compact(dict(profile="three-matrices", files=[0, 1, 2]))
    runtime = compact(dict(generation=version, dtype="F32"))
    env = member(context(bytes([5])*32), runtime)
    environment, env_key = closure(env, version, 6, b"runtime.bin", 6)
    ctx = context(env_key)
    model = [member(ctx, tensor(i, version)) for i in range(3)] + [member(ctx, rules)]
    all_files = model + [env]
    root_set = b"TCR1" + ctx + u32(4) + b"".join(sorted(f["key"] for f in model))
    body = b"TCD1" + u64(version) + bytes([7])*32 + frame(root_set) + u16(1)+u16(0)+u16(4)
    for i, (path, f) in enumerate(zip(PATHS, model, strict=True)):
        deps = [1, 2, 3] if i == 0 else []
        body += u16(len(path))+path.encode()+bytes([1 if i < 3 else 6])
        body += f["key"]+h(f["data"])+u64(len(f["data"]))
        body += u16(len(deps))+b"".join(u16(j) for j in deps)
    model_key = h(b"trnm.cell-dependency-closure.v1\0"+body)
    root = b"TMR1"+frame(body)+h(b"trnm.cell-model-router-roster.v1\0"+u16(0))
    root += b"\x00" if parent is None else b"\x01"+parent
    root_id = h(b"trnm.cell-model-release-root.v1\0"+root)
    members = sorted(all_files, key=lambda f: f["key"])
    metadata = b"TCV1"+frame(root)+frame(environment)+u16(5)+b"".join(frame(f["wire"]) for f in members)
    content = b"TCV2"+frame(metadata)+u16(5)+b"".join(f["record"] for f in members)
    contract = b"TMT1\x01\x01"+root_id+u16(3)
    for i in range(3):
        contract += u16(i)+u16(1)+u16(6)+b"weight\x01\x02"+u64(ROWS)+u64(COLS)
    tensors = b"TMA1"+frame(root)+frame(contract)
    snapshot = b"CTS1"+frame(metadata)+frame(tensors)+u16(3)+bytes([8])*32
    owner = dict(generation=version, model=model_key.hex(), environment=env_key.hex(),
                 tcv1=strong(b"CompleteVersion/v1", metadata).hex(),
                 tcv2=strong(b"CompleteVersionContent/v2", content).hex(),
                 cts1=strong(b"TensorReleaseSnapshot/v1", snapshot).hex(),
                 content=content.hex(), snapshot=snapshot.hex(), root=root_id.hex(),
                 keys=[f["key"].hex() for f in all_files], magnets=[f["magnet"] for f in all_files])
    return all_files, owner
