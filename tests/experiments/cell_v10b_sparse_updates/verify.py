"""Offline comparison with unchanged M09 controls, sparse carrier costs and full readback."""
import argparse
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import zlib

from basis import HERE, MIG, ARMS, TOTAL, cases, fragments, carrier, target
from cases import BASE
from check import PARTS, inventories, init, pieces, provider
from audit import NATIVE, MIB, NS
from study import IDS, FLAGS, sha, require, source, short
from oracle import PIECE, N, cache, framing

STAGES = ["parent", "delivery", "offline"]


def rows(args):
    d = args.records
    m = json.loads((d/"metadata.json").read_bytes())
    require(m["source"] == NATIVE and m["flags"] == FLAGS and not m["smoke"]
            and m["rustc"].startswith("rustc 1.95.0 "), "original candidate")
    require(m["scripts"] == {n: sha((HERE/n).read_bytes()) for n in
            ["run.py", "delta.rs", "basis.py"]}, "study drivers")
    require(sha((BASE/"oracle.py").read_bytes()) ==
            "d4deef90a7f160a88af3e4c056330b10c19b77988eedca9059da4dea18a29710", "release primitives")
    require(sha((MIG/"check.py").read_bytes()) ==
            "706ed8eba79f1ddd65c7b7bba7af7dec7ca7e48365350c727744afb21262b897"
            and sha((MIG/"cases.py").read_bytes()) ==
            "d6a328808e59d3f00ad98a047ed44aba04160177c6fa9e2e6b78a321f87d61f5", "sibling controls")
    if args.candidate:
        require(source(args.candidate) == NATIVE and
                {k: sha(b) for k, b in fragments(args.candidate).items()} == m["helpers"],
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
        require(sha((args.work/"delta").read_bytes()) == m["binary"], "driver receipt")
        for n, v in m["helpers"].items():
            require(Path(n).name == n and sha((args.work/n).read_bytes()) == v, "compiled fragments")
    names = {f"round-{i}.txt" for i in range(4)}
    require(set(m["files"]) == names == {p.name for p in d.glob("round-*.txt")}, "four rounds")
    for i in range(4):
        path = d/f"round-{i}.txt"
        data = path.read_bytes()
        require(sha(data) == m["files"][path.name], "record digest")
        batch = json.loads(zlib.decompress(base64.b64decode(data.strip(), validate=True)))
        planned = [(name, bool((j+k) % 2)) for j, name in enumerate(ARMS[i:]+ARMS[:i]) for k in (0, 1)]
        require([(r["name"], r["adaptive"]) for r in batch] == planned, "case order")
        yield from batch


def transfer(q, name, v, seen, phase, totals, staged=0):
    r = q["client"]
    require(q["name"] == name and r["operation"] == 211+phase and r["pin"] == v["pins"]["v3"]
            and q["seeds_present"] == (phase < 2), "version and operation pins")
    require(0 < r["fetch_ns"] < r["ns"] < q["wall_ns"] and r["ns"] < 60*NS, "transfer clock")
    initial, post = inventories(seen, v), inventories(seen+[v], v)
    if staged:
        require(phase == 1 and len(seen) == 1, "parent history present")
        initial["cache"][0] += staged*(PIECE+32)
        initial["cache"][1] += staged
        initial["files"][v["pins"]["index"]][1] = [0, 1, 2, 3]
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


def controls(r, table, packet):
    """Count compact JSON arguments, excluding OS framing and command names."""
    kind, branch = target(r["name"]), r["branch"]
    parent, pins = table["parent"]["pins"], table[kind]["pins"]
    aux = packet["pins"] if packet else []
    sequence = []

    def add(role, **args):
        if role != "offer":
            args["pins"] = pins
        sequence.append([role, len(short(args).encode())])

    if branch in ("side", "dense", "missing"):
        add("pack", parent=parent, aux=aux)
    if branch == "checked":
        add("present", parent=parent)
    if branch in ("side", "missing"):
        add("present", parent=parent, aux=aux)
    if branch == "side":
        add("offer", aux=aux)
        add("rebuild", parent=parent, aux=aux, port=65535)
    peers = [s["service"]["peer"] for s in r["delivery"]["sources"]]
    for p in peers:
        add("provider", peer=p)
    add("get", ports=[65535 if p in peers else None for p in range(5)], op=212)
    for (role, size), (expected, maximum) in zip(r["controls"], sequence, strict=True):
        ports = 1 if role == "rebuild" else len(peers) if role == "get" else 0
        require(role == expected and maximum-4*ports <= size <= maximum, "argument lengths")


def adjustment(r, table, packet, totals):
    arm, branch, a = r["name"], r["branch"], r["aux"]
    chosen = {"packed": "side", "spread": "side", "dense": "dense",
              "missing": "missing", "checked": "checked"}
    require(branch == (chosen[arm] if r["adaptive"] else "direct"), "declared treatment")
    count = Counter()
    overhead = 0
    metadata = sum(table["parent"]["metadata"]+table[target(arm)]["metadata"])
    if branch == "direct":
        require(not a, "unmodified request")
        return count
    if branch != "dense":
        condition = a["condition"]
        require(condition["parent_manifest"] == (branch == "side") and condition["ns"] > 0,
                "real local parent manifest")
        overhead += condition["ns"]
        totals.update(processes=1, metadata=metadata)
    if branch != "checked":
        q = a["packet"]
        require(0 < q["ns"] <= a["build_ns"], "packet build")
        overhead += a["build_ns"]
        totals.update(processes=1, metadata=metadata)
        count["build"] = a["build_ns"]
        if branch == "dense":
            require(q["visited"] == [0] and q["decision"] == "dense" and
                    q["bounded_bytes"] == 16384 and q["observed_differences"] == 2032,
                    "full carrier rejected at next record")
        else:
            changed = [0] if arm == "packed" else [0, 1, 2, 3]
            expected_cache = cache(packet["size"], 1, [packet["manifest_len"]])
            require(q["visited"] == changed and q["decision"] == "available"
                    and q["bounded_bytes"] == packet["size"] and q["observed_differences"] == 4
                    and q["digest"] == packet["pins"][3] and q["cache"] == expected_cache
                    and q["metadata"] == [packet["manifest_len"], 84], "real sparse file")
            count["packet_metadata"] = sum(q["metadata"])
    if branch == "side":
        worker, receiver = a["provider"], a["receiver"]
        size = packet["size"]
        frame = framing(packet["info"], 1, False, size)
        debit = [2, 4*PIECE, 4*PIECE+5*size]
        w = worker["work"]
        require(worker["wire"] == frame and w[:3] == debit and 0 < w[3] <= NS
                and w[4:] == [1, False, False] and max(frame[1:3]) <= 65536
                and sum(frame[3:5]) <= 32, "side source ledger")
        require(receiver["wire"] == [1, frame[2], frame[1], frame[4], frame[3]-1, 0, 1]
                and receiver["receipt"] == {"manifest": packet["pins"][0],
                "digest": packet["pins"][3], "pieces": [0, 1, size, 1], "peak": [1, size]}
                and receiver["side"] == expected_cache, "side receive ledger")
        require(receiver["initial"] == r["parent"]["client"]["post"]["cache"]
                and receiver["after"] == r["delivery"]["client"]["initial"]["cache"]
                and receiver["replaced"] == changed, "real piece reconstruction")
        require(0 < receiver["through_carrier_ns"] < receiver["ns"] <= a["side_ns"]
                and 0 < receiver["reconstruction_ns"] <= receiver["ns"]-receiver["through_carrier_ns"]
                and 0 < worker["ns"] <= a["side_ns"], "carrier and rebuild clocks")
        overhead += a["side_ns"]
        totals.update(processes=2, metadata=metadata+2*sum(q["metadata"]), connections=1,
                      rx=frame[2], tx=frame[1], loads=debit[0], reads=debit[1], hashes=debit[2],
                      retrieved=size)
        count.update(payload=size, rx=frame[2], tx=frame[1], connections=1, pieces=len(changed),
                     rebuild=receiver["reconstruction_ns"], held=debit[1])
    else:
        require(not ({"receiver", "provider", "side_ns"} & a.keys()), "no unused carrier download")
    require(overhead+r["delivery"]["wall_ns"] <= r["update_ns"], "all carrier costs inside update")
    return count


def verify(r, table, extras, totals):
    arm = r["name"]
    name = target(arm)
    warm = arm not in ("missing", "checked")
    v, p = table[name], table["parent"]
    controls(r, table, extras[name])
    require(0 < r["delivery"]["wall_ns"] <= r["update_ns"] < 60*NS
            and 0 < r["cpu_us"] and r["update_ns"]+r["offline"]["wall_ns"] < r["elapsed_ns"],
            "elapsed and child usage")
    for item, expected in zip(r["init"], [p, v], strict=True):
        init(item, expected)
    totals.update(processes=2)
    if warm:
        transfer(r["parent"], "parent", p, [], 0, totals)
    else:
        require(r["parent"] is None, "cold control")
    results = adjustment(r, table, extras[name], totals)
    before = [p] if warm else []
    delivery = transfer(r["delivery"], name, v, before, 1, totals, results["pieces"])
    offline = transfer(r["offline"], name, v, before+[v], 2, totals)
    require(offline[:5] == (0, 7, 0, 0, 0) and delivery[5:] == offline[5:], "offline selection")
    results.update(payload=delivery[0], hits=delivery[1], connections=delivery[2],
                   rx=delivery[3], tx=delivery[4], ms=r["update_ns"]/1e6, cycle=r["elapsed_ns"]/1e6,
                   cpu=r["cpu_us"]/1000, control=sum(n for _, n in r["controls"]),
                   held=sum(s["service"]["calls"][0]["work"][1] for s in r["delivery"]["sources"]))
    require(results["connections"] <= 6 and max(results["rx"], results["tx"]) <= 64*MIB,
            "aggregate transport")
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    for key in ("candidate", "deps", "work"):
        p.add_argument("--"+key, type=Path)
    args = p.parse_args()
    table = cases()
    aux = {k: carrier(table, k) for k in ("packed", "spread", "dense")}
    groups, totals = defaultdict(list), Counter()
    maxima = 0
    for r in rows(args):
        data = verify(r, table, aux, totals)
        groups[r["name"], r["adaptive"]].append(data)
        maxima = max(maxima, *(r[key]["files"] for key in STAGES if r[key]))
    print("case, adaptive, payload, connections, RX, TX, held read bytes, median JSON argument bytes,"
          " median update and children CPU ms, median build, reconstruction and full cycle ms")
    for name in ARMS:
        for mode in (False, True):
            observations = groups[name, mode]
            require(len(observations) == 4, "all matched repetitions")
            costs, = {tuple(d[k] for k in ("payload", "connections", "rx", "tx", "held"))
                      for d in observations}
            print(name, mode, *costs, *(round(median(d[k] for d in observations)/
                  (1e6 if k in ("build", "rebuild") else 1), 3)
                  for k in ("control", "ms", "cpu", "build", "rebuild", "cycle")))
        pairs = list(zip(groups[name, False], groups[name, True], strict=True))
        delta = median(b["ms"]-a["ms"] for a, b in pairs)
        saved = {a["rx"]+a["tx"]-b["rx"]-b["tx"] for a, b in pairs}
        byte_gain, = saved
        print("paired median additional ms, wins, byte saving, residual ms after build",
              round(delta, 3), sum(a["ms"] > b["ms"] for a, b in pairs), byte_gain,
              round(median(b["ms"]-b["build"]/1e6-a["ms"] for a, b in pairs), 3))
        if byte_gain > 0 and delta > 0:
            print("illustrative additional serial bottleneck crossover MiB/s",
                  round((byte_gain-356-128)*1000/(MIB*delta), 3))
    require(totals["typed"] == 104*N and len(groups) == 10, "complete matrix")
    print(dict(totals), "maximum observed trial file bytes", maxima)
    print("PASS 20 paired updates, 8 small carriers, 12 full-path fallbacks, 40 offline typed reads")


if __name__ == "__main__":
    main()
