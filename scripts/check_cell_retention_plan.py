#!/usr/bin/env python3
"""Exercise two tiny releases and all single-slot replacements on loopback."""
from hashlib import sha256, sha512
import json
from pathlib import Path
import shutil
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

from cell_retention_plan import plan, require
from repair_cell_domains import cache, command, restore, run


POLICY = dict(domains=3, losses=1, logical=65536, chunks=6, manifests=7, source_connections=13,
              source_responses=65536, total_connections=13, total_responses=65536)


def prepare(cell, base, publisher):
    entries, versions = {}, []
    ctx = {key: sha256(key.encode()).hexdigest()
           for key in ("base", "parent", "tokenizer", "layout", "runtime")}
    profile = sha256(b"local-data-only").digest()

    def closure(role, generation, runtime, values):
        members = []
        for value in values:
            path = base / "payload"
            path.write_bytes(value)
            packed = run(cell, "pack", input=path, store=publisher, chunk_bytes=16384, family="lab",
                         **dict(ctx, runtime=runtime), **cache(POLICY))
            path.unlink()
            key = packed["manifest"]
            subprocess.run(command(cell, "manifest", store=publisher, manifest=key, output=path),
                           check=True, capture_output=True, timeout=5)
            entries[key] = path.read_bytes().hex()
            path.unlink()
            members.append(key)
        release = base / "release"
        run(cell, "prepare-release", store=publisher, manifests=",".join(members), output=release,
            overall_ms=5000, max_bytes=sum(map(len, values)), max_chunks=2, **cache(POLICY))
        wire = b"TCD1" + pack(">Q32sI", generation, profile, release.stat().st_size) + release.read_bytes()
        release.unlink()
        wire += pack(">HHHH", 2, 0, 1, 2)
        for i, (h, data) in enumerate(zip(members, values)):
            name = f"lab/part-{i}.bin".encode()
            wire += pack(">H", len(name)) + name
            wire += pack(">B32s32sQH", role, bytes.fromhex(h), sha256(data).digest(), len(data), 0)
        return wire

    previous = ""
    for gen in (1, 2):
        env = closure(6, gen, ctx["runtime"], [b"e" * 4096, bytes([gen]) * 17])
        pin = sha256(b"trnm.cell-dependency-closure.v1\0" + env).hexdigest()
        model = closure(1, gen, pin, [b"m" * 300, bytes([gen]) * 512])
        path, tmr = base / "plan", base / f"root-{gen}"
        path.write_bytes(model)
        root = run(cell, "prepare-model-root", closure_file=path, parent_root_files=previous,
                   closure=sha256(b"trnm.cell-dependency-closure.v1\0" + model).hexdigest(), output=tmr)
        # Merely an opaque local case label. No TCV1 or selection claim.
        label = sha512(b"lab-case:" + bytes([gen])).hexdigest()
        versions.append(dict(version=label, environment=pin, model_root=root["model_root"],
                             tmr1=tmr.read_bytes().hex(), tcd1=env.hex()))
        previous = tmr
    return dict(versions=versions, manifests=entries)


def exercise(cell, base):
    root = base / "slots"
    root.mkdir()
    with TemporaryDirectory(dir=base) as origin:
        publisher = Path(origin) / "publisher.db"
        data = prepare(cell, base, publisher)
        selected = plan(data, POLICY)
        layout = selected["layout"]
        require(len(data["manifests"]) == 7 and len(selected["groups"]) == 6, "two releases")
        require(layout and not plan(data, dict(POLICY, logical=max(layout["logical"]) - 1))["layout"],
                "minimal peak logical capacity")
        require(not plan(data, dict(POLICY, source_responses=4096))["layout"], "response constraint")
        seed = restore(cell, selected, root, publisher)
        require(seed["receipts"][0]["cache_hits"] == 2, "same bytes under distinct contexts")
    require(not publisher.exists(), "publisher offline")
    checks = []
    for event in layout["repairs"]:
        i, = event["lost"]
        shutil.rmtree(root / f"slot-{i}")
        repaired = restore(cell, selected, root)
        require(repaired["absent"] == [i], "detected missing slot")
        for key in ("connections", "responses"):
            require(sum(x[key] for x in repaired["receipts"]) == event[key], "repair " + key)
        checks.append(event["responses"])
    require(not restore(cell, selected, root)["receipts"], "stable reopen")
    return dict(groups=len(selected["groups"]), manifests=len(data["manifests"]),
                logical=layout["logical"], responses=checks, stable_connections=0)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: check_cell_retention_plan.py TRNM_CELL")
    with TemporaryDirectory() as scratch:
        print(json.dumps(exercise(Path(sys.argv[1]).resolve(), Path(scratch))))
