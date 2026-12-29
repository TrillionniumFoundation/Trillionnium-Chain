#!/usr/bin/env python3
"""Local, bounded whole-slot replication drill using a trusted trnm-cell binary."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from cell_retention_plan import plan, read, require, unique


def command(binary, verb, **opts):
    result = [binary, verb]
    for k, v in opts.items():
        result.extend(["--" + k.replace("_", "-"), str(v)])
    return result


def run(binary, verb, **opts):
    proc = subprocess.run(command(binary, verb, **opts), capture_output=True, timeout=10)
    require(proc.returncode == 0, "trnm-cell " + verb + " failed")
    return json.loads(proc.stdout, object_pairs_hook=unique)


def cache(policy):
    return dict(cache_max_bytes=policy["logical"], cache_max_chunks=policy["chunks"],
                cache_max_manifests=policy["manifests"], cache_max_db_bytes=8388608)


def check_member(info, key, h, n):
    require((info["manifest"], info["payload_sha256"], info["bytes"]) == (key, h, n),
            "unexpected member identity")


def verify(binary, db, groups, hashes, config):
    count = 0
    for h in hashes:
        for key in groups[h]["manifests"]:
            result = run(binary, "verify", store=db, manifest=key, **config)
            check_member(result, key, h, groups[h]["payload"])
            count += 1
    return count


def move(binary, groups, actions, srcs, dsts, config, work):
    """One bounded local server per donor. All destinations are fresh caches."""
    reports = []
    for src in sorted({a[0] for a in actions}):
        jobs = [(dst, h) for donor, dst, h in actions if donor == src]
        calls = sum(groups[h]["connections"] for _, h in jobs)
        limit = sum(groups[h]["responses"] for _, h in jobs)
        argv = command(binary, "serve", store=srcs[src], bind="127.0.0.1:0",
                       seconds=12, request_ms=1500, max_connections=calls,
                       bounded_workers=1, max_served_bytes=limit, announce_ready="true")
        payload = received = connections = hits = 0
        with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            try:
                first = json.loads(proc.stdout.readline())
                ready = json.loads(proc.stdout.readline())
                peer = first["address"]
                require(first["schema"] == "trnm.cell.listen.v1" and peer.startswith("127.0.0.1:")
                        and ready == dict(schema="trnm.cell.ready.v1", address=peer), "loopback")
                for dst, h in jobs:
                    g = groups[h]
                    for index, (key, length) in enumerate(g["manifests"].items()):
                        out = work / "member"
                        size = g["payload"]
                        c = 1 if index else 2
                        b = 9 + length + (0 if index else size + 9)
                        info = run(binary, "fetch", store=dsts[dst], manifest=key, output=out,
                                   peers=peer, max_bytes=size, max_connections=c, max_response_bytes=b,
                                   request_ms=1500, overall_ms=5000, parallelism=1, **config)
                        check_member(info, key, h, size)
                        require(out.stat().st_size == size and sha256(out.read_bytes()).hexdigest() == h,
                                "materialized content")
                        out.unlink()
                        require(info["received_response_bytes"] == b and info["connection_attempts"] == c
                                and info["rejected_responses"] == 0 and info["cached_chunks"] == int(index > 0)
                                and info["downloaded_bytes"] == (0 if index else size), "request accounting")
                        payload += info["downloaded_bytes"]
                        received += info["received_response_bytes"]
                        connections += info["connection_attempts"]
                        hits += info["cached_chunks"]
                tail, _ = proc.communicate(timeout=14)
                require(proc.returncode == 0, "server failed")
            finally:
                if proc.poll() is None:
                    proc.kill()
        log = json.loads(tail)
        require(log["overloaded"] == 0 and log["connections"] == log["completed"] == connections == calls
                and log["sent_response_bytes"] == received == limit, "donor accounting")
        reports.append(dict(source=src, connections=connections, payload=payload, responses=received,
                            cache_hits=hits, server_exit=proc.returncode))
    return reports


def restore(binary, decision, root, publisher=None):
    """Recompute a deterministic plan before calling. No partial slot repair or retry."""
    groups, policy, layout = decision["groups"], decision["policy"], decision["layout"]
    require(layout is not None, "no feasible placement")
    config = cache(policy)
    dirs = {i: root / f"slot-{i}" for i in range(policy["domains"])}
    missing = [i for i, path in dirs.items() if not os.path.lexists(path)]
    expected = {i: [h for h, hosts in layout["holders"].items() if i in hosts] for i in dirs}
    existing = {i: path / "store.db" for i, path in dirs.items() if i not in missing}
    if publisher is not None:
        require(not existing and publisher.is_file(), "seed requires publisher and empty slots")
        actions = [[-1, i, h] for i in dirs for h in expected[i]]
        srcs = {-1: publisher}
    else:
        require(len(missing) <= policy["losses"], "outside loss policy")
        for i, path in existing.items():
            require(path.is_file(), "partial slot")
            verify(binary, path, groups, expected[i], config)
        srcs = existing
        actions = next(x["actions"] for x in layout["repairs"] if x["lost"] == missing) if missing else []
    # All staged slots must verify before publication. Renames are per slot.
    with TemporaryDirectory(dir=root) as temp:
        work = Path(temp)
        dsts = {i: work / dirs[i].name / "store.db" for i in missing}
        for path in dsts.values():
            path.parent.mkdir()
        reports = move(binary, groups, actions, srcs, dsts, config, work)
        for i, path in dsts.items():
            verify(binary, path, groups, expected[i], config)
        for i, path in dsts.items():
            require(not os.path.lexists(dirs[i]), "occupied destination")
            path.parent.rename(dirs[i])
    counts = [verify(binary, dirs[i] / "store.db", groups, expected[i], config) for i in dirs]
    require(counts == layout["manifests"], "slot reopening")
    return dict(operation="seed" if publisher else "repair", absent=missing, verified=counts,
                receipts=reports, execution_authority=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("catalog")
    cli.add_argument("policy")
    cli.add_argument("--root", required=True, type=Path)
    cli.add_argument("--cell", required=True, type=Path)
    cli.add_argument("--seed-from", type=Path)
    params = cli.parse_args()
    require(params.root.is_dir() and params.cell.is_file(), "trusted root and binary")
    selected = plan(read(params.catalog), read(params.policy))
    print(json.dumps(restore(params.cell.resolve(), selected, params.root, params.seed_from), sort_keys=True))
