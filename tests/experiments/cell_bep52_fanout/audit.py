"""Reconstruct both versions and every delivered, retained and interrupted member."""
import argparse
import base64
from collections import Counter, defaultdict
from hashlib import sha256
import json
import sys
from math import ceil
from pathlib import Path
from statistics import mean
import zlib

from runner import (HERE, ARMS, ROUNDS, LIBS, SNAP, check, compact, libraries,
                    helpers, scripts, sha, source_id, order)
sys.path.insert(0, str(HERE.parent/"cell_piece_scale"))
from verify import files, identity, peer, MIB, N, K

MODES = ["serial", "unprimed", "primed"]
WIDTH = 16*MIB
BYTES = WIDTH+228


def inventory(chunks, manifests):
    return [sum(chunks.values())+sum(manifests.values())+32*(len(chunks)+len(manifests)),
            len(chunks), len(manifests)]


def fixture():
    gens = {k[-1]: v for k, v in files() if k[:2] == (MIB, True)}
    parent = None
    found, sources = {}, [({}, {}) for _ in range(3)]
    for change in range(3):
        members, logical, rules = gens[change]
        root, ordered, sizes = identity(members, rules, MIB, parent)
        if not change:
            parent = root
            continue
        for mid, wire, (_, _, length, _, pieces) in ordered:
            chunks, manifests = sources[change-1 if length > MIB else 2]
            manifests[mid] = len(wire)
            chunks.update(pieces)
        found[change] = (root[0].hex(), logical, ordered, sizes)
    check(found[1][1] != found[2][1] and found[1][0] != found[2][0], "distinct identities")
    check(len(sources[0][0].keys() & sources[1][0].keys()) == 1 and
          not ((sources[0][0].keys() | sources[1][0].keys()) & sources[2][0].keys()), "one common tail")
    return found, [inventory(*db) for db in sources]


def peak(spans):
    events = sorted((t, sign) for a, b in spans for t, sign in ((a, 1), (b, -1)))
    active = high = 0
    for _, step in events:
        active += step
        high = max(high, active)
    check(active == 0, "interval balance")
    return high


def preload(arm, flip, slot, members):
    profiles = {"cold": [0]*4, "even": [8]*4, "paired": [0, 16]*2,
                "tail": [0, 16]*2, "grouped": [0, 0, 16, 16], "warm": [16]*4}
    n = profiles[arm][3-slot if flip else slot]
    tail = arm != "cold" and (arm != "tail" or n == 0)
    hot = arm == "warm"
    out = {}
    for _, _, (_, _, size, _, pieces) in members:
        if size > MIB:
            out.update(pieces[:n])
            if tail:
                out.update(pieces[16:])
        elif hot:
            out.update(pieces)
    return [n, tail, hot], out


def client(row, slot, label, staged, generated, spans, total):
    arm, mode, flip = label
    change = 1+slot//2
    _, logical, members, sizes = generated[change]
    prefix, chunks = preload(arm, flip, slot, members)
    initial = sum(chunks.values())
    check(row["slot"] == slot and row["change"] == change and
          staged == [prefix, initial, inventory(chunks, {})], "initial CAS")
    manifests, counters = {}, [0]*5
    total.update(retained=initial, requested=BYTES-initial, clients=1)
    first, ready, *rest = row["clock"]
    check(0 <= first < ready < rest[-1] < 30*10**9, "receiver clock")
    prev = ready
    payload_sum = 0
    for member, record in zip(members[:len(row["rows"])], row["rows"], strict=True):
        mid, wire, (_, _, length, digest, pieces) = member
        manifests[mid] = len(wire)
        missing = [(k, n) for k, n in pieces if k not in chunks]
        chunks.update(missing)
        payload = sum(n for _, n in missing)
        payload_sum += payload
        blocks = sum((n+K-1)//K for _, n in missing)
        sv = peer(MIB, length, len(pieces), payload, blocks)
        check(record[:5] == [digest.hex(), len(pieces)-len(missing), len(missing), payload, sv],
              "server ledger")
        mark, trace, end = record[5:]
        check(prev <= mark < end < rest[-1], "ordered members")
        prev = end
        a, tx, rx, sent, received = sv
        check(max(tx, rx) <= 18*MIB and sent+received <= 2200, "provider reservation")
        for j, amount in enumerate([a, rx, tx, received, sent-a]):
            counters[j] += amount
        if trace:
            owner, arrived, admitted, begin, finish = trace
            check(a == 1 and owner == (slot//2 if length > MIB else 2)
                  and mark <= arrived <= admitted < begin < finish <= end, "native serving interval")
            spans[owner].append((begin, finish))
            total.update(serve_bytes=length, queue_ns=admitted-arrived, blocks=blocks,
                         seed_rx=tx, seed_tx=rx)
        else:
            check(a == 0 and not missing, "local member")
    if "failed" in row:
        j, mark, trace, closed = row["failed"]
        owner, arrived, admitted, begin, stop, code = trace
        check(begin is None and code & 255 == 5 and closed == 1 and len(rest) == 1
              and prev <= mark <= arrived <= admitted < stop <= rest[0], "busy event")
        check(j == len(row["rows"]) and not any(k in row for k in ("logical", "scan", "complete")),
              "no release on refusal")
        mid, wire, (_, _, length, _, parts) = members[j]
        check(owner == (slot//2 if length > MIB else 2) and any(k not in chunks for k, _ in parts),
              "failed source")
        manifests[mid] = len(wire)
        counters[0] += 1
        handshake = row["client"][2]-counters[2]
        check(0 <= handshake <= 68, "at most the initial client handshake")
        counters[2] += handshake
        total.update(busy=1, incomplete_payload=payload_sum, unsatisfied=BYTES-initial-payload_sum,
                     partial_tx=handshake)
        total["busy_"+str(code)] += 1
        total["at_provider_"+str(owner)] += 1
    else:
        fetch, complete, allowed, end = rest
        check(len(row["rows"]) == 4 and prev < fetch < complete < allowed < end
              and row["logical"] == logical and payload_sum+initial == BYTES
              and row["complete"] == [1, 1, *sizes[:2]] and row["scan"] == [1, *sizes[:2]], "entire delivery")
        total.update(ok=1, typed=N, readback=BYTES, authorized=BYTES)
    check(row["cache"] == inventory(chunks, manifests) and row["client"] == counters, "receiver ledger")
    tcp, rx, tx, reading, writing = counters
    check(tcp <= 4 and max(rx, tx) <= 18*MIB and reading+writing <= 2200, "consumer reservation")
    total.update(tcp=tcp, rx=rx, tx=tx, payload=payload_sum)
    return first, rest[-1]


def validate(row, label, generated, stores, ids, docs):
    arm, mode, flip = label
    check([row["arm"], row["mode"], row["flip"]] == list(label) and row["stores"] == stores, "topology")
    t = Counter()
    for change, v in zip((1, 2), row["versions"], strict=True):
        root, _, _, sizes = generated[change]
        check(v["root"] == root and v["sizes"] == sizes and sizes[:2] == [BYTES, 20] and
              len(bytes.fromhex(v["content"])) == 64 and ids.setdefault(change, v["content"]) == v["content"],
              "release and declaration widths")
        for tag in v["documents"]:
            check(tag not in docs and len(bytes.fromhex(tag)) == 32, "distinct public receipts")
            docs.add(tag)
        t.update(local_unique=sum(sizes[i] for i in (3, 4, 6, 7, 8, 9))+34)
    spans = [[], [], []]
    intervals, good = [], []
    for k, sample, preload in zip(range(4), row["clients"], row["staged"], strict=True):
        interval = client(sample, k, label, preload, generated, spans, t)
        intervals.append(interval)
        if "failed" not in sample:
            good.append(interval[1])
    check(t["clients"] == t["ok"]+t["busy"] == 4 and t["rx"] == t["seed_tx"]
          and t["tx"] == t["seed_rx"]+t["partial_tx"] and t["payload"]+t["unsatisfied"] == t["requested"],
          "conservation")
    occupied = [peak(s) for s in spans]
    high = peak(sum(spans, []))
    check(max(occupied) <= (1 if mode == "serial" else 4) and high <= 4, "service cap")
    wall = max(y for _, y in intervals)
    pub, placed, staged, prepared, launch, stop = row["setup"]
    check(0 < pub < placed < staged <= prepared < launch < launch+wall < stop < row["elapsed"]
          and min(*row["files"], row["cpu_us"], row["rss_kib"]) > 0, "setup and completion")
    t.update(processes=1, wall=wall, process_ns=row["elapsed"], cpu_us=row["cpu_us"], pub_ns=pub,
             distribution_ns=placed-pub, preload_ns=staged-placed, priming_ns=prepared-staged,
             launch_ns=launch, all_four=int(t["ok"] == 4))
    starts = [begin for source in spans for begin, _ in source]
    distinct = max([sum(any(a <= x < b for a, b in s) for s in spans) for x in starts], default=0)
    metrics = dict(peak=high, provider=max(occupied), distinct=distinct, receivers=peak(intervals),
                   rss=row["rss_kib"], storage=row["files"], complete_ns=good)
    return t, metrics


def report(rows):
    t = Counter(ok=0, all_four=0, busy=0, serve_bytes=0, unsatisfied=0, blocks=0, partial_tx=0,
                incomplete_payload=0)
    for counts, _ in rows:
        t.update(counts)
    m = [r[1] for r in rows]
    times = sorted(sum((d["complete_ns"] for d in m), []))
    vals = [mean(times), times[ceil(.95*len(times))-1], max(times)] if times else []
    n = len(rows)
    return dict(counts=dict(t), active_stores=max(d["distinct"] for d in m),
                triple_batches=sum(d["distinct"] == 3 for d in m), success_ms=[round(x/1e6, 2) for x in vals],
                rates=[round(16*t["ok"]*1e9/t[k], 2) for k in ("wall", "process_ns")],
                mean_ms=[round(t[k]/n/1e6, 3) for k in ("pub_ns", "distribution_ns", "preload_ns",
                                                       "priming_ns", "wall", "process_ns")],
                peak=[max(d[k] for d in m) for k in ("receivers", "peak", "provider", "rss")],
                concurrent_batches=sum(d["peak"] > 1 for d in m),
                same_store_batches=sum(d["provider"] > 1 for d in m),
                storage=[max(d["storage"][i] for d in m) for i in (0, 1)])


def audit(folder, work, cached):
    meta = json.loads((folder/"metadata.json").read_bytes())
    check(meta["snap"] == SNAP and meta["build"] == source_id() and meta["scripts"] == scripts()
          and meta["rust"].startswith("rustc 1.95.0 ") and meta["nice"] == 10 and meta["jobs"] == 1
          and meta["fixture"] == sha256(helpers()).hexdigest() and set(meta["libs"]) == set(LIBS),
          "pinned build")
    if work:
        check(meta["binary"] == sha(work/"fanout") and meta["fixture"] == sha(work/"fixture.rs")
              and meta["scripts"]["fanout.rs"] == sha(work/"fanout.rs") and
              meta["libs"] == {k: sha(p) for k, p in libraries((cached or work).resolve()).items()},
              "compiled inputs")
    check(meta["records"] == {f"round-{i}.txt": sha(folder/f"round-{i}.txt") for i in range(ROUNDS)},
          "all round digests")
    generated, stores = fixture()
    groups, bymode, every = defaultdict(list), defaultdict(list), []
    ids, docs = {}, set()
    for k in range(ROUNDS):
        path = folder/f"round-{k}.txt"
        batch = json.loads(zlib.decompress(base64.b64decode(path.read_bytes().strip(), validate=True)))
        for row, label in zip(batch, order(k), strict=True):
            arm, mode, _ = label
            rec = validate(row, label, generated, stores, ids, docs)
            groups[arm+"/"+mode].append(rec)
            if arm != "warm":
                bymode[mode].append(rec)
            every.append(rec)
    check(len(docs) == 4*len(every) == 384 and len(set(ids.values())) == 2 and
          len(groups) == 16 and all(len(v) == 6 for v in groups.values()), "design coverage")
    def quicker(first, second):
        left, right = groups[first], groups[second]
        return [sum(t[0][field] < v[0][field] for t, v in zip(left, right, strict=True))
                for field in ("wall", "process_ns")] if all(
                    entry[0]["ok"] == 4 for entry in left+right) else None

    paired = {arm: quicker(arm+"/primed", arm+"/serial") for arm in ARMS[:-1]}
    vs_tail = {mode: quicker("paired/"+mode, "tail/"+mode) for mode in ("primed", "serial")}
    for samples in groups.values():
        complete = {(r["requested"], r["serve_bytes"], r["tcp"], r["rx"]+r["tx"])
                    for r, _ in samples if r["ok"] == 4}
        check(len(complete) <= 1, "complete batch byte invariance")
    return dict(status="PASS", build_checked=bool(work), all=report(every),
                primed_faster_than_serial=paired, paired_faster_than_tail=vs_tail,
                network={mode: report(bymode[mode]) for mode in MODES},
                groups={label: report(v) for label, v in groups.items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    p.add_argument("--work", type=Path)
    p.add_argument("--cached", type=Path)
    p.add_argument("--brief", action="store_true")
    args = p.parse_args()
    output = audit(args.records, args.work, args.cached)
    if args.brief:
        for key, obj in sorted(output.pop("groups").items()):
            counts = obj["counts"]
            print(key, counts.get("ok", 0), counts.get("all_four", 0), counts["payload"], counts["rx"]+counts["tx"],
                  obj["peak"][:3], obj["success_ms"], obj["rates"], obj["mean_ms"])
    print(compact(output).decode())
