#!/usr/bin/env python3
"""Positive loopback test for a duplicate, a short last block and a repeat run."""
import argparse
import json
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from fetch_cell_batch import argv, batch, require

CAPS = dict(
    cache_max_bytes=1 << 20,
    cache_max_chunks=64,
    cache_max_manifests=16,
    cache_max_db_bytes=8 << 20,
)


def run(cell, tool, probe):
    def invoke(verb, **flags):
        return subprocess.check_output(argv(cell, verb, **flags), timeout=20)

    with TemporaryDirectory() as name:
        root = Path(name)
        origin = root / "source.sqlite"
        sample = root / "data"
        block = bytes(range(256)) * 64
        values = [block, block, b"partial final block"]
        sample.write_bytes(b"".join(values))
        ctx = {
            key: sha256(key.encode()).hexdigest()
            for key in ("base", "parent", "layout", "runtime", "tokenizer")
        }
        raw = invoke(
            "pack", store=origin, input=sample, chunk_bytes=16384,
            family="chunk-test", **ctx, **CAPS
        )
        parent = json.loads(raw)["manifest"]
        limits = [
            CAPS["cache_max_bytes"], CAPS["cache_max_chunks"],
            CAPS["cache_max_manifests"], CAPS["cache_max_db_bytes"],
        ]

        def index():
            cmd = [tool, origin, *map(str, limits), parent]
            lines = subprocess.check_output(cmd, timeout=20).decode().splitlines()
            keys = []
            for i, row in enumerate(lines[1:]):
                source, position, key = row.split()
                require(source == parent and int(position) == i, "source row")
                keys.append(key)
            return json.loads(lines[0]), keys

        a, first = index()
        b, second = index()
        require(
            first == second and len(first) == 3 and first[0] == first[1] != first[2],
            "deduplicated children",
        )
        require(
            a["new_manifests"] == 2 and b["new_manifests"] == b["logical_delta"] == 0
            and a["logical_bytes"] == b["logical_bytes"]
            and a["chunk_rows"] == b["chunk_rows"] == 2,
            "cache usage",
        )
        outputs = []
        jobs = []
        for k in (0, 2):
            wire = root / f"wire-{k}"
            invoke("manifest", store=origin, manifest=first[k], output=wire)
            jobs.append(dict(manifest=first[k], source=0, wire=wire))
            outputs.append(root / f"piece-{k}")
        report = batch(
            cell, probe, root / "sink.sqlite", CAPS, [origin], jobs, outputs,
            dict(connections=4, responses=32768),
        )
        require(
            report["connections"] == 4
            and [f.read_bytes() for f in outputs] == [values[0], values[2]],
            "partial read",
        )
        rebuilt = outputs[0].read_bytes() * 2 + outputs[1].read_bytes()
        require(rebuilt == sample.read_bytes(), "ordered parent")
        return dict(
            before_repeat=a, after_repeat=b, connections=report["connections"],
            responses=report["responses"], payload=report["payload"],
            reassembled_bytes=len(rebuilt),
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for field in ("cell", "tool", "probe"):
        cli.add_argument("--" + field, type=lambda s: Path(s).resolve(), required=True)
    print(json.dumps(run(**vars(cli.parse_args())), sort_keys=True, indent=2))
