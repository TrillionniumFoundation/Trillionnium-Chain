"""Offline reconstruction of server overlap, budgets, terminal states and separate requests."""
import argparse
import base64
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import sys
import zlib

from launcher import (HERE, LIBS, MODES, ROUNDS, SNAP, check, compact, libraries,
                      order, sha, source_id, subset)

sys.path.insert(0, str(HERE.parent/"cell_piece_scale"))
from verify import files, identity, peer, MIB, N, K

ZERO = [0]*5
WIDTH = 16*MIB
LOGICAL = WIDTH//MIB


def fixture():
    v = {k[-1]: a for k, a in files() if k[:2] == (MIB, True) and k[-1] < 2}
    parent = identity(v[0][0], v[0][2], MIB, None)[0]
    rid, members, sizes = identity(v[1][0], v[1][2], MIB, parent)
    b, n, _, content, tensor, _, maps, roster, statement, old = sizes
    check(b == WIDTH+228 and n == 20 and members[0][2][2] == WIDTH+16, "fixture")
    def hx(length):
        return "0"*(length*2)
    obj = dict(metadata=hx(content), content=hx(64), tensor=hx(tensor), parent=hx(old),
               position=2, profile=hx(32), snapshot=hx(64), plan=hx(64),
               maps=[hx(52+32*len(f[2][4])) for f in members],
               map_ids=[hx(32)]*4, roster=hx(roster), statement=hx(statement))
    check(sum(len(x)//2 for x in obj["maps"]) == maps, "CBM2 sizes")
    return rid[0].hex(), members, sizes, v[1][1], len(compact(obj))


def cache(chunks, manifests):
    return [sum(size+32 for _, size in chunks)+sum(len(m[1])+32 for m in manifests),
            len(chunks), len(manifests)]


def loads(costs, tally):
    for cpu, rss in costs:
        check(cpu > 0 and rss > 0, "wait4")
        tally.update(workers=1, cpu_us=cpu)
        tally["max_kib"] = max(tally["max_kib"], rss)


def wave(row, phase, mode, ids, prefix, model, tally, previous):
    _, members, sizes, logical, packet = model
    b, n = sizes[:2]
    check(row["phase"] == phase and row["mode"] == mode and [v["slot"] for v in row["results"]] == ids,
          "explicit requests")
    offline = phase == 2
    base = members[0][2][4]
    seed = cache(base, members[:1])
    check(row["anchor"] == (seed if mode == "anchor" else None), "held unrelated process")
    setup, accepted, joined, finish, elapsed = row["ns"]
    check(min(setup, accepted, joined, finish) > 0 and sum(row["ns"][:4]) == elapsed
          and abs(row["wall"]-joined) < 10**7 and len(row["costs"]) ==
          len(ids)*(1 if offline else 2)+int(mode == "anchor"), "timing and worker count")
    loads(row["costs"], tally)
    tally.update(owner_imports=packet*len(ids)*(1 if offline else 2))
    spans, missed, ports = [], [], set()
    times = []
    aux = [f for _, _, item in members[1:] for f in item[4]]
    for entry in row["results"]:
        j = entry["slot"]
        check(entry["initial"] == previous[j], "retained destination on process entry")
        status = entry["result"]
        client = status["usage"]
        c, rx, tx, rc, sent = client
        check(status["owner_ns"] > 0 and max(rx, tx) <= 18*MIB and rc+sent <= 2200
              and c == int(not offline), "consumer reservation")
        tally.update(tcp=c, rx=rx, tx=tx)
        if offline:
            check("service" not in entry and entry["seed"] is None and client == ZERO, "no supplier")
        else:
            local = entry["seed"]
            check(0 < local["port"] < 65536 and local["port"] not in ports and local["prepared"] > 0,
                  "ready provider")
            ports.add(local["port"])
            service = entry["service"]
            begin, active, end = service["clock"]
            check(service["owner_ns"] > 0 and 0 <= begin < end <= row["wall"]
                  and abs(end-begin-service["phase_ns"]) < 10**7, "shared clock consistency")
            if "busy" in service:
                check(phase == 0 and active is None and service["usage"] == ZERO and
                      service["busy"] & 255 == 5 and status["status"] == "unavailable"
                      and status["refused"] == 1 and [c, rx, rc, sent] == [1, 0, 0, 0]
                      and 0 <= tx <= 68 and len(status["ns"]) == 1
                      and not any(k in status for k in ("logical", "scan", "complete")), "busy stop")
                previous[j] = cache(base[:prefix]+aux, members[:1])
                check(status["cache"] == previous[j], "one pinned manifest with unchanged payload")
                missed.append(j)
                tally.update(busy=1, failed_tx=tx, deferred_bytes=WIDTH+16-prefix*MIB)
                tally["sqlite_"+str(service["busy"])] += 1
                continue
            check(begin <= active < end and service["store"] == seed, "native service")
            spans.append((active, end))
        cached = 17 if offline else prefix
        missing = base[cached:]
        payload = sum(size for _, size in missing)
        requests = sum(ceil(size/K) for _, size in missing)
        server = peer(MIB, WIDTH+16, 17, payload, requests)
        a, uplink, downlink, got, wrote = server
        check(client == [a, downlink, uplink, wrote, got-a] and
              (offline or service["usage"] == server), "application bytes and frames")
        check(max(uplink, downlink) <= 18*MIB and got+wrote <= 2200, "server reservation")
        check(status["rows"] == [[cached, 17-cached, payload]]+[[1, 0, 0]]*3 and
              status["logical"] == logical and status["status"] == "complete" and
              status["complete"] == [1, 1, b, n] and status["scan"] == [1, b, n], "native use")
        previous[j] = cache(base+aux, members)
        check(status["cache"] == previous[j], "final cache")
        fetch, full, allowed, end = status["ns"]
        check(0 < fetch < full < allowed < end < 30*10**9 and end < elapsed, "receiver clock")
        times.append(end)
        tally.update(payload=payload, blocks=requests, readback=b, verified=b, typed=N)
        if phase == 1:
            tally.update(recovered=1, recovery_rx=rx, recovery_tx=tx, recovery_payload=payload)
        elif offline:
            tally.update(offline=1)
        else:
            tally.update(initial=1)
    active = max([sum(a <= x < b for a, b in spans) for x, _ in spans], default=0)
    if phase == 0:
        tally.update(first_ns=elapsed, all_four=int(not missed), overlap4=int(active == 4),
                     overlap3=int(active >= 3), startup_ns=setup, service_ns=elapsed-setup)
    elif phase == 1:
        tally.update(recovery_ns=elapsed)
    else:
        tally.update(offline_ns=elapsed)
    return missed, times


def audit_batch(row, scheme, prefix, model, seen, commits):
    root, members, sizes, _, packet = model
    pub = row["published"]
    capture = pub["receipt"]
    check(row["mode"] == scheme and row["prefix"] == prefix and pub["packet"] == packet
          and capture["sizes"] == sizes and capture["root"] == root, "published role")
    check(len(bytes.fromhex(capture["content"])) == 64 and len(capture["documents"]) == 2, "content")
    commits.add(capture["content"])
    for digest in [pub["digest"], *capture["documents"]]:
        check(len(bytes.fromhex(digest)) == 32 and digest not in seen, "fresh public packet")
        seen.add(digest)
    base = members[0][2][4]
    aux = [f for _, _, item in members[1:] for f in item[4]]
    initial = base[:prefix]+aux
    expected = cache(initial, [])
    check(pub["source"] == cache(base, members[:1]) and
          pub["initial"] == [[[prefix, False, True], prefix*MIB+212, expected]]*4, "store preparation")
    prep, first, available, done = row["ns"]
    build, serve, ready = pub["ns"]
    check(0 < build < serve < ready < prep < first <= available < done and
          len(row["storage"]) == 4 and min(row["storage"]) > 0, "controller clock")
    totals = Counter(batches=1, publisher_ns=prep, available_ns=available, total_ns=done,
                     retained=(prefix*MIB+212)*4, packet=packet, requested=4*(WIDTH+16-prefix*MIB))
    loads([row["publisher_cost"]], totals)
    before = [expected]*4
    waves = row["waves"]
    deferred, latencies = wave(waves[0], 0, scheme, list(range(4)), prefix, model, totals, before)
    check(len(waves) == 2+int(bool(deferred)) and totals["first_ns"] <= first-prep, "wave count")
    if deferred:
        empty, _ = wave(waves[1], 1, "pool", deferred, prefix, model, totals, before)
        check(not empty and totals["recovery_ns"] <= available-first, "new bounded request")
    empty, _ = wave(waves[-1], 2, "offline", list(range(4)), prefix, model, totals, before)
    check(not empty and totals["offline_ns"] <= done-available and totals["initial"]+totals["recovered"] == 4
          and totals["offline"] == 4 and totals["payload"] == totals["requested"] and
          totals["recovery_payload"] == totals["deferred_bytes"], "terminal accounting")
    return totals, latencies, max(row["storage"])


def summarize(samples):
    overall = Counter()
    values = []
    for t, ts, _ in samples:
        overall.update(t)
        values.extend(ts)
    overall["max_kib"] = max(v[0]["max_kib"] for v in samples)
    overall["max_storage"] = max(v[2] for v in samples)
    k = overall["batches"]
    timings = [round(overall[key]/k/1e6, 2) for key in ("publisher_ns", "startup_ns", "first_ns",
                                                         "available_ns", "offline_ns", "total_ns")]
    rates = [round(LOGICAL*overall[key]*1e9/overall[time], 2)
             for key, time in (("initial", "first_ns"), ("offline", "available_ns"), ("offline", "offline_ns"))]
    return dict(counters=overall, mean_ms=timings, logical_mib_s=rates,
                first_p95_ms=round(sorted(values)[ceil(.95*len(values))-1]/1e6, 2) if values else None)


def audit(ext, ram, work, cached):
    meta = json.loads((ext/"metadata.json").read_bytes())
    mirror = json.loads((ram/"metadata.json").read_bytes())
    helpers = subset()
    check(meta["fs"] == "ext4" and mirror["fs"] == "tmpfs" and mirror["binary"] == meta["binary"]
          and mirror["linked"] == sha(ext/"metadata.json") and mirror["helper"] == sha(HERE/"ram.py")
          and meta["scripts"] == {k: sha(HERE/k) for k in ("worker.rs", "launcher.py")} and
          meta["source"] == source_id() and meta["snapshot"] == SNAP and meta["nice"] == 10
          and meta["jobs"] == 1 and meta["rust"].startswith("rustc 1.95.0 ") and
          meta["include"] == {k: sha256(v).hexdigest() for k, v in helpers.items()}
          and set(meta["libs"]) == set(LIBS), "source, fixtures and binary receipts")
    if work:
        check(meta["binary"] == sha(work/"worker") and sha(work/"worker.rs") == sha(HERE/"worker.rs")
              and all(raw == (work/k).read_bytes() for k, raw in helpers.items())
              and meta["libs"] == {k: sha(p) for k, p in libraries((cached or work).resolve()).items()},
              "compiled files")
    model = fixture()
    groups, cache, every, retries = defaultdict(list), defaultdict(list), [], []
    seen, commits = set(), set()
    for path, receipt in [(ext, meta), (ram, mirror)]:
        fs = receipt["fs"]
        check(receipt["records"] == {f"round-{i}.txt": sha(path/f"round-{i}.txt") for i in range(ROUNDS)},
              "all round receipts")
        for k in range(ROUNDS):
            group = json.loads(zlib.decompress(base64.b64decode((path/f"round-{k}.txt").read_bytes().strip(),
                                                                 validate=True)))
            for mode, row in zip(order(k), group, strict=True):
                prefix = 8*(k % 2)
                result = audit_batch(row, mode, prefix, model, seen, commits)
                every.append(result)
                groups[f"{fs}/{mode}"].append(result)
                cache[f"{fs}/{prefix}"].append(result)
                t = result[0]
                if t["busy"]:
                    retries.append([fs, k, mode, prefix, t["busy"], t["failed_tx"], t["recovery_payload"],
                                    t["recovery_rx"]+t["recovery_tx"], round(t["recovery_ns"]/1e6, 2)])
    check(len(seen) == 3*len(every) == 108 and len(commits) == 1 and
          all(len(v) == ROUNDS for v in groups.values()), "independent batches, one version")
    return dict(status="PASS", compiled_checked=bool(work), total=summarize(every), recoveries=retries,
                by_mode={k: summarize(v) for k, v in sorted(groups.items())},
                by_prefix={k: summarize(v) for k, v in sorted(cache.items())})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ext", type=Path, default=HERE/"ext4")
    p.add_argument("--ram", type=Path, default=HERE/"tmpfs")
    p.add_argument("--work", type=Path)
    p.add_argument("--cached", type=Path)
    p.add_argument("--brief", action="store_true")
    args = p.parse_args()
    output = audit(args.ext, args.ram, args.work, args.cached)
    if args.brief:
        for groups in ("by_mode", "by_prefix"):
            for name, item in output.pop(groups).items():
                c = item["counters"]
                print(name, [c[k] for k in ("batches", "initial", "all_four", "overlap4")],
                      item["mean_ms"], item["first_p95_ms"], item["logical_mib_s"])
    print(compact(output).decode())
