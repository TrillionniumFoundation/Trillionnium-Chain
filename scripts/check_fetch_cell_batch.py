#!/usr/bin/env python3
"""Local drill for missing pieces, repeated positions and a new context."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from fetch_cell_batch import argv, batch, finish, require, serve


def exercise(cell, probe, root):
    cache = dict(cache_max_bytes=262144, cache_max_chunks=4, cache_max_manifests=2,
                 cache_max_db_bytes=1048576)
    source, client = root / "origin", root / "client"
    ctx = {k: sha256(k.encode()).hexdigest() for k in ("base", "tokenizer", "layout", "runtime")}
    old, new = [bytes([i]) * 16384 for i in (1, 2)]
    common = bytes([3]) * 16384 + bytes([4]) * 16384 + old
    requests = []
    for i, data in enumerate((old + common, new + common)):
        raw, wire = root / "input", root / f"wire{i}"
        raw.write_bytes(data)
        cmd = argv(cell, "pack", input=raw, store=source, family="local-test", chunk_bytes=16384,
                   parent=sha256(bytes([i])).hexdigest(), **ctx, **cache)
        record = json.loads(subprocess.run(cmd, capture_output=True, timeout=10, check=True).stdout)
        key = record["manifest"]
        subprocess.run(argv(cell, "manifest", store=source, manifest=key, output=wire),
                       check=True, capture_output=True, timeout=10)
        requests.append(dict(manifest=key, wire=wire, source=0))
        raw.unlink()
    first = requests[0]
    allowance = first["wire"].stat().st_size + 16384 + 18
    partial = root / "partial"
    with ExitStack() as stack:
        server = serve(cell, stack, source, 2, allowance)
        cmd = argv(cell, "fetch", store=client, manifest=first["manifest"], peers=server[0],
                   max_bytes=65536, max_connections=2, max_response_bytes=allowance, output=partial,
                   parallelism=1, overall_ms=5000, request_ms=1000, **cache)
        early = subprocess.run(cmd, capture_output=True, timeout=10)
        require(early.returncode == 1 and not partial.exists(), "incomplete transfer has no marker")
        finish(server, 2, allowance)
    remaining = requests[1]["wire"].stat().st_size + 3 * 16384 + 4 * 9
    options = (cell, probe, client, cache, [source], requests)
    outputs = [root / "one", root / "two"]
    result = batch(*options, outputs, dict(connections=4, responses=remaining))
    require([o.read_bytes() for o in outputs] == [old + common, new + common], "materialized outputs")
    require(result["connections"] == 4 and result["responses"] == remaining
            and [row["cached_chunks"] for row in result["rows"]] == [2, 3]
            and [row["manifest_cached"] for row in result["rows"]] == [True, False],
            "reuse and position accounting")
    offline = batch(*options, [root / "three", root / "four"], dict(connections=0, responses=0))
    require(not offline["donors"] and offline["connections"] == offline["responses"] == 0, "reopen")
    return dict(prefix_connections=2, prefix_bytes=allowance, remaining_connections=result["connections"],
                remaining_bytes=result["responses"], downloaded_payload=result["payload"],
                old_hits=2, new_hits=3, reopen_connections=0)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: check_fetch_cell_batch.py TRNM_CELL CELL_FETCH_COST")
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(exercise(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(temp))))
