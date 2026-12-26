"""Check all-cold member calls, cumulative budgets, complete readback and local F32 use."""
import argparse
import base64
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import zlib

from audit import MIB, NS, NATIVE
from oracle import BLOCK, EXTRA, PIECE, SIZE, cache, charges, fixture, framing, h
from study import HERE, FLAGS, helpers, require, sha, source
from whole import ORDERS, foundation


def groups(args):
    d = args.records
    meta = json.loads((d/"metadata.json").read_bytes())
    require(meta["source"] == NATIVE and meta["flags"] == FLAGS, "candidate and build")
    base = json.loads((HERE/"records/metadata.json").read_bytes())
    require(all(meta[key] == base[key] for key in ("scripts", "study", "rustc")), "shared harness")
    require(meta["study"] == sha((HERE/"study.py").read_bytes()) and
            meta["scripts"]["driver.rs"] == sha((HERE/"driver.rs").read_bytes()), "base scripts")
    if d.resolve() == (HERE/"cold").resolve():
        require(meta["rlibs"] == base["rlibs"], "same libraries in both recorded runs")
    require(meta["additional"] == {file: sha((HERE/file).read_bytes()) for file in ("whole.rs", "whole.py")}
            and meta["foundation"] == sha(foundation()), "additional sources")
    if args.candidate:
        require(source(args.candidate) == NATIVE and
                meta["scripts"] == {k: sha(v) for k, v in helpers(args.candidate).items()},
                "pinned example fragments")
    if args.deps:
        for name, digest in meta["rlibs"].items():
            require(Path(name).name == name and sha((args.deps/name).read_bytes()) == digest, name)
    if args.binary:
        require(sha(args.binary.read_bytes()) == meta["second_binary"], "whole binary")
    files = {f"whole-{k}.txt" for k in range(6)}
    require(set(meta["files"]) == files == {f.name for f in d.glob("whole-*.txt")}, "six rounds")
    for k, order in enumerate(ORDERS):
        name = f"whole-{k}.txt"
        raw = (d/name).read_bytes()
        require(sha(raw) == meta["files"][name], name)
        batch = json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))
        require([r["mode"] for r in batch] == list(order)*2 and
                [r["delay"] for r in batch] == ([20]*3+[0]*3 if k % 2 else [0]*3+[20]*3),
                "permutations")
        yield from batch


def add(a, b):
    return [x+y for x, y in zip(a, b, strict=True)]


def one(row, identity, reference):
    require(row["exit"] == 0 and row["rss_kib"] > 0, "native child")
    r = row["record"]
    mode, delay = row["mode"], row["delay"]
    stripe = mode == "stripe2"
    peers = 1 if mode == "parallel1" else 2
    files = identity["members"]
    require(r["removed"] and r["v3"] == identity["v3"] and
            (r["mode"], r["delay"]) == (mode, delay), "case identity")
    require(r["initial"] == [0, 0, 0] and
            r["final"] == cache(SIZE+EXTRA, 7, [m[5] for m in files]), "cold CAS")
    require(r["readback"] == [1, 1, SIZE+EXTRA, 7], "single final readback")
    require(all(r["compute"][k] == v for k, v in reference.items()), "snapshot use")
    require(len(r["sources"]) == peers and len(r["members"]) == 4, "all owners and members")
    transfers = [[0]*7 for _ in files]
    proxies, part = [], []
    work = [0]*4
    for i, (store, calls) in enumerate(r["sources"]):
        indices = [0]+[j for j in range(1, 4) if (j-1) % peers == i]
        owned = list(range(i, 4, 2)) if stripe else list(range(4))
        pieces = len(owned)+len(indices)-1
        payload = len(owned)*PIECE+sum(files[j][3] for j in indices[1:])
        require(store == cache(payload, pieces, [files[j][5] for j in indices]), "provider CAS")
        require([call[0] for call in calls] == indices, "source schedule")
        wire, budget, cpu = [0]*7, [0]*3, 0
        for k, (index, mask, actual, used) in enumerate(calls, start=1):
            size = files[index][3]
            if index == 0:
                info = bytes.fromhex(identity["info"])
                sent = (actual[1]-framing(info, 0, False)[1])//(17*(PIECE//BLOCK))
                require(1 <= sent <= len(owned) and mask == owned, "piece assignment")
                part.append(sent)
                delta = framing(info, sent, False)
                debit = charges(len(owned), sent, not stripe)
            else:
                # The entire sidecar is one leaf and its root is the payload digest.
                info = (b"d9:file treed8:cell.bind0:d6:lengthi%de11:pieces root32:" % size+
                        bytes.fromhex(files[index][4])+
                        b"eee12:meta versioni2e4:name8:cell.bin12:piece lengthi%dee" % PIECE)
                require(h(info).hex() == files[index][2] and mask == [0], "sidecar binding")
                delta = framing(info, 1, False, size)
                debit = [2, 4*PIECE, 4*PIECE+size*(4 if stripe else 5)]
            budget = add(budget, debit)
            wire = add(wire, delta)
            require(actual == wire and used[:3] == budget and cpu < used[3] <= 10*NS//peers
                    and used[4:] == [k, False, False], "cumulative source accounting")
            cpu = used[3]
            transfers[index] = add(transfers[index], delta)
            proxies.append(delta[1:3])
        require(wire[0] <= 6//peers and max(wire[1:3]) <= 64*MIB//peers and
                sum(wire[3:5]) <= 10000//peers and budget[0] <= 24//peers and
                budget[1] <= 192*MIB//peers and budget[2] <= 768*MIB//peers, "source limits")
        work = add(work, budget+[cpu])
    require(sum(part) == 4 and r["proxies"] == (proxies if delay else []), "proxy receipts")
    client = [0]*7
    declared, chunks = 0, 0
    for j, (m, transfer, orig) in enumerate(zip(r["members"], transfers, files, strict=True)):
        size = orig[3]
        declared += size
        n = 1 if j else 4
        chunks += n
        providers = 1 if j else peers
        require((m["index"], m["manifest"], m["payload"]) == (j, orig[0], orig[4]) and
                m["fetch"] == [size, 0, size, n, providers] and
                m["peak"] == [providers, min(size, providers*PIECE)], "member receipt")
        require(m["reservation"] == [j+1, j+1, 2*declared, 2*chunks], "member scans")
        a, tx, rx, inbound, outbound, _, _ = transfer
        spare = m["wire"][3]-client[3]-outbound
        require(0 <= spare <= providers-1, "pending receive credit")
        client = add(client, [a, rx, tx, outbound+spare, inbound-a, 0, 1])
        require(m["wire"] == client and m["ns"] > 0, "original client owner")
    require(client[0] <= 6 and max(client[1:3]) <= 64*MIB and sum(client[3:5]) <= 10000,
            "client limits")
    ns = [m["ns"] for m in r["members"]]
    t = r["compute"]["admission_and_compute_ns"]
    require(sum(ns) <= r["fetch_ns"] <= r["transfer_ns"] and
            0 < r["compute"]["admission_ns"] < t and 0 < r["read_ns"] and
            r["transfer_ns"]+r["read_ns"]+t <= r["complete_ns"] < 60*NS and
            0 < r["fixture_ns"] < r["setup_ns"] <= row["wall_ns"]-r["complete_ns"]
            and 0 < work[3] <= r["complete_cpu_ns"] <= row["cpu_us"]*1000, "timing")
    return [ns[0], sum(ns[1:]), r["fetch_ns"], r["complete_ns"], work[3],
            r["complete_cpu_ns"], row["wall_ns"], *work[:3], *client[:3], row["rss_kib"]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"cold")
    for n in ("candidate", "deps", "binary"):
        p.add_argument("--"+n, type=Path)
    args = p.parse_args()
    identity, reference = fixture()
    cases = defaultdict(list)
    for row in groups(args):
        cases[row["delay"], row["mode"]].append(one(row, identity, reference))
    print("delay mode n medians_ms(base extras fetch complete sourceCPU completeCPU process) "
          "loads reads hashes connects rx tx maxRSS_MiB aggregate_MiB/s(fetch complete) "
          "paired_median_vs_parallel1(fetch complete)")
    for delay in (0, 20):
        for mode in ORDERS[0]:
            rows = cases[delay, mode]
            cols = list(zip(*rows, strict=True))
            require(len(rows) == 6 and all(len(set(x)) == 1 for x in cols[7:13]), "stable counts")
            print(delay, mode, len(rows), *(f"{median(c)/1e6:.2f}" for c in cols[:7]),
                  *rows[0][7:13], f"{max(cols[13])/1024:.2f}",
                  *(f"{6*(SIZE+EXTRA)*NS/(MIB*sum(cols[j])):.2f}" for j in (2, 3)), end=" ")
            for j in (2, 3):
                ratios = [a[j]/b[j] for a, b in zip(cases[delay, "parallel1"], rows, strict=True)]
                print(f"{median(ratios):.3f}x({sum(v>1 for v in ratios)}/6)", end=" ")
            print("median extras share", f"{100*median(row[1]/row[2] for row in rows):.2f}%")
    totals = [sum(row[j] for rs in cases.values() for row in rs) for j in (10, 11, 12)]
    print("COLD totals connections, RX, TX, payload", *totals, 36*(SIZE+EXTRA))
    print("PASS 36 fresh all-cold children, four sequential member calls per V3 owner")


if __name__ == "__main__":
    main()
