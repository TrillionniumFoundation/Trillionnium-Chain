#!/usr/bin/env python3
"""Replay pinned serial multi-block reads with an exact measured budget, on loopback only."""
import argparse
from collections import defaultdict
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import time


def require(ok, label):
    if not ok:
        raise ValueError(label)


def predict(probe, store, requests):
    args = [probe, store if os.path.lexists(store) else "-"]
    for item in requests:
        args.extend([item["manifest"], item["wire"]])
    p = subprocess.run(args, capture_output=True, timeout=300)
    require(p.returncode == 0, "cost probe")
    rows = [json.loads(line) for line in p.stdout.splitlines()]
    require([r["manifest"] for r in rows] == [x["manifest"] for x in requests], "probe order")
    return rows


def argv(cell, command, **opts):
    return [cell, command] + [x for k, v in opts.items() for x in ("--" + k.replace("_", "-"), str(v))]


def serve(cell, stack, source, calls, responses):
    args = argv(cell, "serve", store=source, bind="127.0.0.1:0", seconds=900, request_ms=15000,
                max_connections=calls, bounded_workers=2, max_served_bytes=responses, announce_ready="true")
    proc = stack.enter_context(subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE))

    def stop():
        if proc.poll() is None:
            proc.kill()

    stack.callback(stop)
    first = json.loads(proc.stdout.readline())
    ready = json.loads(proc.stdout.readline())
    peer = first["address"]
    require(first["schema"] == "trnm.cell.listen.v1" and peer.startswith("127.0.0.1:")
            and ready == dict(schema="trnm.cell.ready.v1", address=peer), "loopback readiness")
    return peer, proc


def finish(server, calls, responses):
    _, proc = server
    out, _ = proc.communicate(timeout=30)
    require(proc.returncode == 0, "donor process")
    doc = json.loads(out)
    require(doc["connections"] == doc["completed"] == calls and doc["overloaded"] == 0
            and doc["sent_response_bytes"] == responses, "donor totals")
    return dict(connections=calls, responses=responses, server_exit=proc.returncode)


def batch(cell, probe, store, cache, sources, requests, outputs, limits, retain=True):
    """Callers supply trusted local paths. Reuse is conditional on immutable input caches."""
    require(set(cache) == {"cache_max_bytes", "cache_max_chunks", "cache_max_manifests",
                          "cache_max_db_bytes"} and set(limits) == {"connections", "responses"},
            "exact budgets")
    require(1 <= len(requests) <= 64 and len(outputs) == len(requests)
            and len(set(outputs)) == len(outputs) and all(not os.path.lexists(o) for o in outputs),
            "new outputs")
    require(all(set(q) == {"manifest", "wire", "source"} and type(q["source"]) is int and
                0 <= q["source"] < len(sources) for q in requests), "finite local routes")
    start = time.perf_counter_ns()
    rows = predict(probe, store, requests)
    ready = time.perf_counter_ns()
    charges = defaultdict(lambda: [0, 0])
    for item, row in zip(requests, rows):
        if row["connection_attempts"]:
            balances = charges[item["source"]]
            balances[0] += row["connection_attempts"]
            balances[1] += row["received_response_bytes"]
    calls = sum(v[0] for v in charges.values())
    responses = sum(v[1] for v in charges.values())
    require(calls <= limits["connections"] and responses <= limits["responses"], "aggregate budget")
    reports = []
    with ExitStack() as stack:
        servers = {i: serve(cell, stack, sources[i], *v) for i, v in charges.items()}
        for q, row, path in zip(requests, rows, outputs):
            c = row["connection_attempts"]
            peer = servers[q["source"]][0] if c else ""
            cmd = argv(cell, "fetch", store=store, output=path, peers=peer, manifest=q["manifest"],
                       max_bytes=row["bytes"], max_response_bytes=row["received_response_bytes"],
                       max_connections=max(1, c), parallelism=1, request_ms=15000, overall_ms=300000,
                       transport="single-request-v1", scheduling="ordered", **cache)
            p = subprocess.run(cmd, capture_output=True, timeout=310)
            require(p.returncode == 0, "native member fetch")
            doc = json.loads(p.stdout)
            require(doc["rejected_responses"] == 0 and all(doc[k] == row[k] for k in (
                "manifest", "payload_sha256", "bytes", "cached_chunks", "downloaded_chunks",
                "connection_attempts", "received_response_bytes", "downloaded_bytes")), "actual cost")
            digest = sha256()
            with path.open("rb") as stream:
                while data := stream.read(1048576):
                    digest.update(data)
            require(digest.hexdigest() == row["payload_sha256"] and path.stat().st_size == row["bytes"],
                    "assembled bytes")
            if not retain:
                path.unlink()
            reports.append(dict(row, source=q["source"]))
        donors = {i: finish(servers[i], *v) for i, v in charges.items()}
    return dict(rows=reports, donors=donors, connections=calls, responses=responses,
                payload=sum(x["downloaded_bytes"] for x in rows),
                forecast_us=(ready-start)//1000, fetch_us=(time.perf_counter_ns()-ready)//1000,
                selection_authority=False, use_authority=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cell", type=Path, required=True)
    cli.add_argument("--probe", type=Path, required=True)
    cli.add_argument("--store", type=Path, required=True)
    cli.add_argument("--plan", type=Path, required=True)
    cli.add_argument("--output-directory", type=Path, required=True)
    args = cli.parse_args()
    require(args.plan.stat().st_size <= 1048576, "plan size")
    plan = json.loads(args.plan.read_bytes())
    require(set(plan) == {"sources", "requests", "cache", "limits"} and len(plan["requests"]) <= 64,
            "plan fields")
    files = [args.output_directory / f"member-{i}" for i in range(len(plan["requests"]))]
    print(json.dumps(batch(args.cell.resolve(), args.probe.resolve(), args.store, outputs=files, **plan)))
