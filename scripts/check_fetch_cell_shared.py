#!/usr/bin/env python3
"""Exercise two cold local donor caches, one upgrade and one offline reopen."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

from fetch_cell_batch import argv, require
from fetch_discovered_tensor import identity

CACHE = dict(cache_max_bytes=524288, cache_max_chunks=12, cache_max_manifests=8, cache_max_db_bytes=1048576)
PROGRAM = Path(__file__).with_name("fetch_cell_shared.py")


def native(cell, command, **options):
    p = subprocess.run(argv(cell, command, **options), check=True, capture_output=True, timeout=10)
    return json.loads(p.stdout) if p.stdout else None


def version(cell, root, sources, generation, parent):
    context = {k: sha256(k.encode()).hexdigest() for k in ("base", "parent", "tokenizer", "layout", "runtime")}
    context["family"] = "shared-local"
    if parent:
        context["parent"] = parent["pins"]["model_root"]
    profile = sha256(b"two local objects").digest()
    data = [bytes([generation])*16384 + bytes([7])*16384 + bytes([3])*123, b"frozen parameters"]
    records, requests = [], []
    with TemporaryDirectory(dir=root) as tmp:
        sender = Path(tmp) / "origin"
        for i, content in enumerate(data):
            path = Path(tmp) / f"member{i}"
            path.write_bytes(content)
            options = dict(input=path, chunk_bytes=16384, **context, **CACHE)
            row = native(cell, "pack", store=sender, **options)
            require(native(cell, "pack", store=sources[i], **options) == row, "local donor pin")
            records.append(row)
            wire = root / row["manifest"]
            native(cell, "manifest", store=sender, manifest=row["manifest"], output=wire)
            requests.append(dict(manifest=row["manifest"], wire=str(wire), source=i))
        release = Path(tmp) / "release"
        native(cell, "prepare-release", store=sender, manifests=",".join(x["manifest"] for x in records),
               output=release, overall_ms=5000, max_bytes=sum(map(len, data)), max_chunks=4, **CACHE)
        wire = b"TCD1" + pack(">Q32sI", generation, profile, release.stat().st_size) + release.read_bytes()
        wire += pack(">HHHH", 2, 0, 1, 2)
        for i, row in enumerate(records):
            name = f"lab/file-{i}.bin".encode()
            wire += pack(">H", len(name)) + name
            wire += pack(">B32s32sQH", [1, 6][i], bytes.fromhex(row["manifest"]),
                         bytes.fromhex(row["payload_sha256"]), row["bytes"], 0)
        closure = Path(tmp) / "closure"
        closure.write_bytes(wire)
        cid = identity("dependency-closure", wire)
        model = root / f"model-{generation}"
        first = native(cell, "prepare-model-root", closure_file=closure, closure=cid,
                       parent_root_files=parent["model"] if parent else "", output=model)
    pins = dict(context, loader_generation=generation, loader_profile=profile.hex(), closure=cid,
                model_root=first["model_root"], required_roles=["base", "configuration"])
    return dict(pins=pins, model=model, data=data, requests=requests)


def exercise(root, cell, probe, writer):
    store = root / "destination"
    sources = [str(root / f"sender-{i}") for i in range(2)]
    first = version(cell, root, sources, 1, None)
    second = version(cell, root, sources, 2, first)
    summary = []
    for run, v in enumerate((first, second, second)):
        offline = run == 2
        requests = [dict(q, source=None if offline else q["source"]) for q in v["requests"]]
        calls = [6, 3, 0][run]
        payload = [sum(map(len, v["data"])), 16384, 0][run]
        responses = payload + 9*calls + (0 if offline else sum(Path(q["wire"]).stat().st_size for q in requests))
        limits = dict(max_bytes=sum(map(len, v["data"])), max_chunks=4, overall_ms=15000,
                      connections=calls, responses=responses)
        plan = root / "plan"
        plan.write_text(json.dumps(dict(pins=v["pins"], sources=[] if offline else sources, cache=CACHE,
                                        limits=limits, requests=requests[::-1])))
        output = root / f"published-{run}"
        cmd = [sys.executable, "-B", PROGRAM, "--cell", cell, "--probe", probe, "--writer", writer,
               "--store", store, "--plan", plan, "--model-root-file", v["model"], "--output-directory", output]
        report = json.loads(subprocess.run(cmd, capture_output=True, check=True, timeout=20).stdout)
        require((output / "model.tmr").read_bytes() == v["model"].read_bytes()
                and [p.read_bytes() for p in sorted(output.glob("member-*"))] == v["data"],
                "all canonical members and marker")
        require(sum(m["connection_attempts"] for m in report["members"]) == calls
                and sum(m["downloaded_bytes"] for m in report["members"]) == payload
                and sum(m["received_response_bytes"] for m in report["members"]) == responses
                and report["final"]["cached_chunks"] == 4 and report["final"]["connection_attempts"] == 0,
                "independent read budget")
        summary.append(dict(connections=calls, payload=payload, responses=responses))
    return summary


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: check_fetch_cell_shared.py TRNM_CELL CELL_FETCH_COST CELL_SHARED_WRITER")
    with TemporaryDirectory() as temp:
        print(json.dumps(exercise(Path(temp), *(Path(x).resolve() for x in sys.argv[1:]))))
