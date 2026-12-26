"""Offline validation of both directions, command-line pins, accounting and typed outputs."""
import argparse
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import zlib

from cases import BASE, HERE, TYPES, TOTAL, cases
from study_cases import support
from audit import NATIVE, MIB, NS
from study import IDS, FLAGS, sha, require, source
from oracle import PIECE, N, SIZE, h, cache, charges, framing

STAGES = ["first", "second", "rollback", "replay"]
SHARE = [[2, 20, 3, 6], [1, 20, 3, 6], [1, 8, 2, 4], [1, 8, 1, 4], [1, 8, 1, 4]]
UNAVAILABLE = "cell: no configured peer supplied the pinned bytes"
PARTS = [[0, 2], [1, 3], [0], [0], [0]]


def rows(args):
    d = args.records
    m = json.loads((d/"metadata.json").read_bytes())
    require(m["source"] == NATIVE and m["flags"] == FLAGS and not m["smoke"]
            and m["rustc"].startswith("rustc 1.95.0 "), "original candidate")
    require(m["scripts"] == {n: sha((HERE/n).read_bytes()) for n in
            ["study_cases.py", "migrate.rs", "cases.py"]}, "study drivers")
    require(sha((BASE/"oracle.py").read_bytes()) ==
            "d4deef90a7f160a88af3e4c056330b10c19b77988eedca9059da4dea18a29710", "release primitives")
    if args.candidate:
        require(source(args.candidate) == NATIVE and
                {k: sha(b) for k, b in support(args.candidate).items()} == m["helpers"],
                "candidate, helper sources")
    require(len(m["libs"]) == len(IDS) and {n.split("-")[0] for n in m["libs"]} ==
            {"lib"+name for name in IDS}, "native dependencies")
    if d.resolve() == (HERE/"records").resolve():
        older = json.loads((BASE/"records/metadata.json").read_bytes())
        require(older["rlibs"] == m["libs"] and older["source"] == NATIVE, "same candidate rlibs")
    if args.deps:
        for n, v in m["libs"].items():
            require(Path(n).name == n and sha((args.deps/n).read_bytes()) == v, "library fingerprint")
    if args.work:
        require(sha((args.work/"migrate").read_bytes()) == m["binary"], "driver receipt")
        for n, v in m["helpers"].items():
            require(Path(n).name == n and sha((args.work/n).read_bytes()) == v, "compiled fragments")
    names = {f"round-{i}.txt" for i in range(4)}
    require(set(m["files"]) == names == {p.name for p in d.glob("round-*.txt")}, "four rounds")
    for i in range(4):
        path = d/f"round-{i}.txt"
        data = path.read_bytes()
        require(sha(data) == m["files"][path.name], "record digest")
        batch = json.loads(zlib.decompress(base64.b64decode(data.strip(), validate=True)))
        planned = [(name, bool((j+k) % 2)) for j, name in enumerate(TYPES[i:]+TYPES[:i]) for k in (0, 1)]
        require([(r["kind"], r["reverse"]) for r in batch] == planned, "case order")
        yield from batch


def pieces(v, index):
    f = v["pins"]["members"][index]
    return v["keys"] if f[3] == SIZE else [bytes.fromhex(f[4])]


def inventories(known, v):
    files, blobs = {}, {}
    for version in known:
        for i, f in enumerate(version["pins"]["members"]):
            files[f[0]] = f[5]
            for key in pieces(version, i):
                blobs[key] = min(f[3], PIECE)
    rows = [[f[0] in files, [j for j, key in enumerate(pieces(v, i)) if key in blobs]]
            for i, f in enumerate(v["pins"]["members"])]
    return {"files": rows, "cache": cache(sum(blobs.values()), len(blobs), list(files.values()))}


def init(x, v):
    expected = []
    for i, group in zip(v["peers"], PARTS, strict=True):
        f = v["pins"]["members"][i]
        n = min(f[3], len(group)*PIECE)
        expected.append([i, group, cache(n, len(group), [f[5]])])
    require(x == {"sources": expected, "pin": v["pins"]["v3"], "metadata": v["metadata"],
                  "full": inventories([v], v)["cache"]}, "publisher partition")


def provider(q, v, peer, sent):
    s = q["service"]
    require(q["pin"] == v["pins"]["v3"] and s["peer"] == peer and s["share"] == SHARE[peer],
            "provider owner")
    call, = s["calls"]
    i, group = v["peers"][peer], PARTS[peer]
    n = v["pins"]["members"][i][3]
    require(call["index"] == i and call["held"] == group and call["error"] is None
            and call["ns"] > 0 and 1 <= sent <= len(group), "successful provider call")
    info = v["info"][i]
    require(h(info).hex() == v["pins"]["members"][i][2], "CBM2 info binding")
    expected = framing(info, sent, False, None if peer < 2 else n)
    debit = charges(2, sent, False) if peer < 2 else [2, 4*PIECE, 4*PIECE+4*n]
    w = call["work"]
    cap, mib, units, loads = SHARE[peer]
    require(call["wire"] == expected and w[:3] == debit and w[4:] == [1, False, False]
            and 0 < w[3] <= units*NS and w[0] <= loads and w[1] <= 8*MIB*loads
            and w[2] <= 32*MIB*loads and expected[0] <= cap and max(expected[1:3]) <= mib*MIB
            and sum(expected[3:5]) <= units*1000, "framing, provider workload and limits")
    return expected, debit


def transfer(q, name, v, seen, phase, totals):
    r = q["client"]
    require(q["name"] == name and r["operation"] == 211+phase and r["pin"] == v["pins"]["v3"]
            and q["seeds_present"] == (phase < 2), "version and operation pins")
    require(0 < r["fetch_ns"] < r["ns"] < q["wall_ns"] and r["ns"] < 60*NS, "transfer clock")
    initial, post = inventories(seen, v), inventories(seen+[v], v)
    require(r["initial"] == initial and r["post"] == post, "CAS transition")
    files = v["pins"]["members"]
    live = []
    for p, i in enumerate(v["peers"]):
        changed = set(PARTS[p])-set(initial["files"][i][1])
        if changed:
            live.append((p, len(changed)))
    frames = [[] for _ in files]
    for qsrc, (p, amount) in zip(q["sources"], live, strict=True):
        frame, debit = provider(qsrc, v, p, amount)
        frames[v["peers"][p]].append(frame)
        totals.update(dict(zip(["loads", "reads", "hashes"], debit, strict=True)))
    wire = [0]*7
    nbytes = chunks = payload = hit = 0
    for i, (f, entry) in enumerate(zip(files, r["members"], strict=True)):
        report, current = entry
        count = len(pieces(v, i))
        cached = len(initial["files"][i][1])
        size = (count-cached)*min(PIECE, f[3])
        peers = len(frames[i])
        require(report["manifest"] == f[0] and report["digest"] == f[4] and
                report["pieces"] == [cached, count-cached, size, peers], "piece accounting")
        high, staged = report["peak"]
        require(int(peers > 0) <= high <= peers and
                min(PIECE, size) <= staged <= min(size, PIECE*high), "native staging bounds")
        for frame in frames[i]:
            wire[0] += 1
            wire[1] += frame[2]
            wire[2] += frame[1]
            wire[3] += frame[4]
            wire[4] += frame[3]-1
        spare = current["wire"][3]-wire[3]
        require(0 <= spare <= max(0, peers-1), "reserved pending input")
        wire[3] += spare
        wire[6] += 1
        payload += size
        hit += cached
        nbytes += 2*f[3]
        chunks += 2*count
        require(current == {"wire": wire, "scans": [i+1, i+1, nbytes, chunks], "readback": [0]*4},
                "cumulative receiver")
    require(r["final"] == {"wire": wire, "scans": [4, 4, 2*TOTAL, 14],
                           "readback": [1, 1, TOTAL, 7]}
            and wire[0] <= 6 and max(wire[1:3]) <= 64*MIB and sum(wire[3:5]) <= 10_000, "release screen")
    typed = r["typed"]
    require(all(typed[k] == val for k, val in v["typed"].items()) and
            0 < typed["admission_ns"] < typed["admission_and_compute_ns"] <= r["ns"]-r["fetch_ns"],
            "typed readback, complete digest and elapsed order")
    require(0 < post["cache"][0] < 48*MIB and q["files"] >= post["cache"][0], "logical capacity")
    totals.update(connections=wire[0], rx=wire[1], tx=wire[2], retrieved=payload, cached=hit,
                  metadata=sum(v["metadata"])*(1+wire[0]), processes=1+wire[0], typed=N)
    return (payload, hit, *wire[:3], *post["cache"])


def verify(row, table, totals):
    name, reverse = row["kind"], row["reverse"]
    parent, child = table["parent"], table[name]
    metadata = sum(parent["metadata"]+child["metadata"])
    for x, v in zip(row["init"], [parent, child], strict=True):
        init(x, v)
    totals.update(processes=4, metadata=2*metadata, provisioned=metadata)
    order = [name, "parent"] if reverse else ["parent", name]
    seen, metrics, wall = [], [], []
    for i, target in enumerate(order*2):
        q = row[STAGES[i]]
        v = table[target]
        metrics.append(transfer(q, target, v, seen, i, totals))
        wall.append(q["wall_ns"])
        if i < 2:
            seen.append(v)
    proof = child["proof"]
    archive = [7, 2*TOTAL-34, 13]
    for j, key in enumerate(("missing", "complete")):
        view = row[key]
        absent = 1-proof["child_slot"] if reverse else proof["child_slot"]
        scans = 2 if j else absent+1
        require(view["size"] == proof["size"] and view["pin"] == proof["commitment"]
                and view["retained"] == proof["retained"] and view["cas"] == list(metrics[j][-3:]),
                "closed history, owner pin and CAS")
        require(view["archive_charge"] == [1]+archive and view["archive"] == (archive if j else UNAVAILABLE)
                and view["content_charge"] == [scans, scans*TOTAL, scans*7]
                and view["lineage"] == (True if j else UNAVAILABLE) and 0 < view["elapsed_ns"] < 60*NS,
                "archive, expanded lineage and exact failure debits")
        totals.update(archive=archive[1], lineage=scans*TOTAL)
    require(sum(wall)+sum(row[k]["elapsed_ns"] for k in ("missing", "complete")) < row["elapsed_ns"],
            "process clock containment")
    return name, reverse, metrics, wall


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    for key in ("candidate", "deps", "work"):
        p.add_argument("--"+key, type=Path)
    table = cases()
    totals, result = Counter(), defaultdict(list)
    maxima = elapsed = 0
    for r in rows(p.parse_args()):
        name, reverse, metrics, wall = verify(r, table, totals)
        result[name, reverse].append((metrics, wall))
        elapsed += r["elapsed_ns"]
        maxima = max(maxima, *(r[k]["files"] for k in STAGES))
    require(len(result) == 8 and all(len(v) == 4 for v in result.values()), "matrix")
    print("second delivery (payload, hit pieces, connections, RX, TX, CAS bytes, pieces, manifests)")
    print("then medians in ms, first, second, first again, second again")
    for kind in TYPES:
        for reverse in (False, True):
            cohort = result[kind, reverse]
            costs, = set(tuple(m[1]) for m, _ in cohort)
            medians = [round(median(w[i] for _, w in cohort)/1e6, 2) for i in range(4)]
            print(kind, "reverse" if reverse else "forward", costs, medians)
    all_rows = [record for cohort in result.values() for record in cohort]
    print("phase, process seconds, logical MiB/s, new payload MiB/s")
    for i, phase in enumerate(STAGES):
        seconds = sum(w[i] for m, w in all_rows)/NS
        print(phase, round(seconds, 4), round(len(all_rows)*TOTAL/MIB/seconds, 3),
              round(sum(m[i][0] for m, w in all_rows)/MIB/seconds, 3))
    require(totals["retrieved"] == 32*TOTAL+8*9*PIECE and totals["connections"] == 200
            and totals["cached"] == 600 and totals["typed"] == 128*N, "matrix totals")
    print(dict(totals), "max phase file bytes", maxima, "cycle seconds", elapsed/NS)
    print("PASS 32 paired transitions, 128 typed deliveries, 32 incomplete and 32 complete retained histories")


if __name__ == "__main__":
    main()
