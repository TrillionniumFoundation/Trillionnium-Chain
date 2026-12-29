#!/usr/bin/env python3
"""Stage a small local Cell release with one cache writer and a separate offline TMR1 check."""
import argparse
from collections import defaultdict
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from fetch_cell_batch import argv, finish, predict, serve
from fetch_discovered_tensor import (CACHE, CONTEXT, MAX_TMA, ROLES, Reader, bounded,
                                     identity, parse_members, require, unique_fields)


def positive(number):
    return type(number) is int and number > 0


def prepare(plan, raw):
    require(set(plan) == {"pins", "sources", "requests", "cache", "limits"}, "plan fields")
    pins, cache, limits = plan["pins"], plan["cache"], plan["limits"]
    require(set(pins) == set(CONTEXT) | {"model_root", "closure", "loader_profile",
                                         "loader_generation", "required_roles"}, "operator pins")
    roles = pins["required_roles"]
    require(isinstance(roles, list) and 1 <= len(roles) == len(set(roles)) and set(roles) <= set(ROLES)
            and positive(pins["loader_generation"]), "roles and generation")
    require(set(cache) == set(CACHE) and all(positive(v) for v in cache.values()), "cache limits")
    require(set(limits) == {"max_bytes", "max_chunks", "connections", "responses", "overall_ms"}
            and all(type(v) is int and v >= 0 for v in limits.values())
            and min(limits["max_bytes"], limits["max_chunks"]) > 0
            and 10 <= limits["overall_ms"] <= 900000, "batch limits")
    sources, requests = plan["sources"], plan["requests"]
    require(isinstance(sources, list) and len(sources) <= 64 and isinstance(requests, list)
            and 1 <= len(requests) <= 64, "small local batch")
    routes = {}
    for q in requests:
        require(set(q) == {"manifest", "wire", "source"} and q["manifest"] not in routes
                and (q["source"] is None or
                     (type(q["source"]) is int and 0 <= q["source"] < len(sources))), "member route")
        routes[q["manifest"]] = q
    require(identity("model-release-root", raw) == pins["model_root"], "TMR1 pin")
    r = Reader(raw)
    require(r.take(4) == b"TMR1", "TMR1 wire")
    closure = r.take(r.number(4))
    require(identity("dependency-closure", closure) == pins["closure"], "TCD1 pin")
    members = parse_members(closure, dict(pins, members=list(routes)))
    # Native decoding in the writer checks the entire TMR1 before reading payloads.
    return members, [routes[k] for k in members]


def costs(requests, rows, limits, members):
    charges = defaultdict(lambda: [0, 0])
    payload = positions = 0
    for q, row in zip(requests, rows, strict=True):
        require(members[q["manifest"]] == (row["payload_sha256"], row["bytes"]), "TCM1 file binding")
        payload += row["bytes"]
        positions += row["cached_chunks"] + row["downloaded_chunks"]
        if row["connection_attempts"]:
            require(q["source"] is not None, "member unavailable offline")
            balance = charges[q["source"]]
            balance[0] += row["connection_attempts"]
            balance[1] += row["received_response_bytes"]
    require(payload <= limits["max_bytes"] and positions <= limits["max_chunks"], "release budget")
    require(sum(v[0] for v in charges.values()) <= limits["connections"]
            and sum(v[1] for v in charges.values()) <= limits["responses"]
            and all(v[0] <= 100000 for v in charges.values()), "network budget")
    return charges, payload, positions


def run(args):
    start = time.monotonic_ns()
    plan = json.loads(bounded(args.plan, 1048576), object_pairs_hook=unique_fields)
    raw = bounded(args.model_root_file, MAX_TMA)
    members, requests = prepare(plan, raw)
    limits, cache, pins = plan["limits"], plan["cache"], plan["pins"]

    def remaining():
        ms = limits["overall_ms"] - (time.monotonic_ns() - start) // 1000000
        require(ms >= 10, "batch deadline")
        return ms

    require(not os.path.lexists(args.output_directory), "new output directory required")
    rows = predict(args.probe, args.store, requests)
    charges, payload, positions = costs(requests, rows, limits, members)
    measured = time.monotonic_ns()
    remaining()
    with TemporaryDirectory(dir=args.output_directory.parent) as temp:
        work = Path(temp)
        root, stage = work / "root", work / "files"
        root.write_bytes(raw)
        stage.mkdir()
        with ExitStack() as stack:
            servers = {i: serve(args.cell, stack, plan["sources"][i], *bill) for i, bill in charges.items()}
            cmd = [args.writer, args.store, stage, root, pins["model_root"], pins["closure"], pins["loader_profile"],
                   str(pins["loader_generation"]), ",".join(pins["required_roles"]), str(limits["max_bytes"]),
                   str(limits["max_chunks"]), *(str(cache[k]) for k in CACHE), str(remaining())]
            for q, row in zip(requests, rows, strict=True):
                c = row["connection_attempts"]
                peer = servers[q["source"]][0] if c else "-"
                cmd.extend([q["wire"], peer, str(c), str(row["received_response_bytes"])])
            proc = subprocess.run(cmd, capture_output=True, timeout=remaining()/1000)
            require(proc.returncode == 0, "private writer failed")
            written = [json.loads(line, object_pairs_hook=unique_fields) for line in proc.stdout.splitlines()]
            donors = {i: finish(servers[i], *bill) for i, bill in charges.items()}
        keys = ("manifest", "bytes", "payload_sha256", "cached_chunks", "downloaded_chunks",
                "downloaded_bytes", "connection_attempts", "received_response_bytes")
        for i, (report, row) in enumerate(zip(written, rows, strict=True)):
            require(report == {k: row[k] for k in keys}, "writer accounting")
            member = stage / f"member-{i}"
            digest = sha256()
            with member.open("rb") as stream:
                while block := stream.read(1048576):
                    remaining()
                    digest.update(block)
            require(member.stat().st_size == row["bytes"] and digest.hexdigest() == row["payload_sha256"],
                    "complete materialization")
        verified = time.monotonic_ns()
        # Provider processes and the writer have exited. Use the unmodified native CLI.
        marker = stage / "model.tmr"
        fields = dict(pins, required_roles=",".join(pins["required_roles"]))
        left = remaining()
        cmd = argv(args.cell, "fetch-model-root", store=args.store, peers="", model_root_file=root,
                   output=marker, max_response_bytes=0, max_connections=1, parallelism=1,
                   max_bytes=limits["max_bytes"], max_chunks=limits["max_chunks"],
                   request_ms=min(15000, left), overall_ms=left, authentication_profile="content-cache-v1",
                   **fields, **cache)
        proc = subprocess.run(cmd, capture_output=True, timeout=remaining()/1000)
        require(proc.returncode == 0 and marker.read_bytes() == raw, "offline TMR1 marker")
        final = json.loads(proc.stdout, object_pairs_hook=unique_fields)
        require(final["model_root"] == pins["model_root"] and final["closure"] == pins["closure"]
                and final["cells"] == len(members) and final["payload_bytes"] == payload
                and final["cached_chunks"] == positions and final["selection_authority"] is False
                and final["use_authority"] is False and final["downloaded_bytes"] == final["downloaded_chunks"]
                == final["connection_attempts"] == final["received_response_bytes"] == final["request_attempts"] == 0,
                "offline model receipt")
        remaining()
        require(not os.path.lexists(args.output_directory), "occupied output")
        stage.rename(args.output_directory)
        end = time.monotonic_ns()
    return dict(members=written, donors=donors, final=final, forecast_us=(measured-start)//1000,
                stage_us=(verified-measured)//1000, root_us=(end-verified)//1000, total_us=(end-start)//1000)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("cell", "probe", "writer", "store", "plan", "model-root-file", "output-directory"):
        cli.add_argument("--" + name, type=Path, required=True)
    params = cli.parse_args()
    for field in ("cell", "probe", "writer"):
        setattr(params, field, getattr(params, field).resolve(strict=True))
    print(json.dumps(run(params), sort_keys=True))
