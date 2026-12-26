"""Read-only consistency checks. No launcher, Cargo or network access."""
import argparse
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import zlib

from oracle import BLOCK, EXTRA, N, PIECE, SIZE, cache, charges, fixture, framing
from study import HERE, FLAGS, IDS, PIN, TREE, helpers, require, sha, source

MODES = ("window", "parallel1", "parallel2", "stripe2")
MIB = 1 << 20
NS = 10**9
NATIVE = {
    "sha": PIN, "tree": TREE,
    "listing": "8bbc7a665ebeaa7d57ae0776fbbadb71d111b329b301e058a9a1e5641e19d0a1",
    "files": 322,
    "lock": "b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc",
}


def receipts(args):
    d = args.records
    data = json.loads((d/"metadata.json").read_bytes())
    require(data["source"] == NATIVE, "M09 and Cargo source tree")
    require(data["flags"] == FLAGS and data["rustc"].startswith("rustc 1.95.0 "), "compiler")
    require(data["study"] == sha((HERE/"study.py").read_bytes()), "runner source")
    require(data["scripts"]["driver.rs"] == sha((HERE/"driver.rs").read_bytes()), "driver")
    require(data["scripts"]["fixture.rs"] ==
            "9c235f2a6d47f078a2aa3e5851948db551a050fb7362962193b7a9b7265976a6"
            and data["scripts"]["helpers.rs"] ==
            "52b35ed6e5dee374774afa10864fb9507efa96e1c2bc2badc5c0669380ce9816",
            "native helpers")
    require(data["rounds"] == 8 and data["smoke"] is False, "full experiment")
    names = {f"round-{k}.txt" for k in range(8)}
    require(set(data["files"]) == names == {p.name for p in d.glob("round-*.txt")}, "rounds")
    require(len(data["rlibs"]) == len(IDS) and
            {name.split("-")[0] for name in data["rlibs"]} == {"lib"+k for k in IDS}, "rlibs")
    if args.candidate:
        require(source(args.candidate) == NATIVE, "checked-out source")
        require(data["scripts"] == {k: sha(v) for k, v in helpers(args.candidate).items()},
                "regenerated fragments")
    if args.deps:
        for name, digest in data["rlibs"].items():
            require(Path(name).name == name and sha((args.deps/name).read_bytes()) == digest, name)
    if args.binary:
        require(sha(args.binary.read_bytes()) == data["binary"], "executable receipt")
    ranks, orders = Counter(), []
    for k in range(8):
        name = f"round-{k}.txt"
        raw = (d/name).read_bytes()
        require(sha(raw) == data["files"][name], name)
        batch = json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))
        modes = [row["mode"] for row in batch]
        delays = [row["delay"] for row in batch]
        require(len(batch) == 8 and sorted(modes[:4]) == sorted(MODES) and modes[:4] == modes[4:],
                "paired modes")
        require(delays in ([0]*4+[20]*4, [20]*4+[0]*4), "paired delays")
        orders.append(delays[0])
        for i, row in enumerate(batch):
            ranks[row["mode"], row["delay"], i % 4] += 1
            yield row
    require(orders.count(0) == 4 and len(ranks) == 32 and set(ranks.values()) == {2},
            "balanced design")


def verify(row, identity, reference):
    mode, delay = row["mode"], row["delay"]
    require(row["exit"] == 0, "child exit")
    r = row["record"]
    require((r["mode"], r["delay"]) == (mode, delay) and "error" not in r, "trial")
    require(r["identity"] == identity and r["removed"] is True, "release inputs")
    members = identity["members"]
    base = members[identity["index"]]
    window, stripe = mode == "window", mode == "stripe2"
    count = 1 if mode in ("window", "parallel1") else 2
    require(r["fetch"] == [SIZE, SIZE, 4, 0, count, base[4]], "verified cold Base")
    require(r["initial"] == cache(EXTRA, 3, [m[5] for m in members if m[3] != SIZE]) and
            r["final"] == cache(SIZE+EXTRA, 7, [m[5] for m in members]), "receiver CAS")
    require(r["readback"] == [1, 1, SIZE+EXTRA, 7, 0, 0], "one independent readback")
    require(r["peak"] == (None if window else [count, count*PIECE]), "staging")
    view = r["compute"]
    require(all(view[k] == v for k, v in reference.items()), "typed read")
    require(0 < view["admission_ns"] < view["admission_and_compute_ns"], "compute timing")
    require(0 < r["fixture_ns"] < r["setup_ns"] and 0 < r["fetch_ns"] <= r["transfer_ns"]
            and 0 < r["read_ns"] and r["transfer_ns"]+r["read_ns"]+view["admission_and_compute_ns"]
            <= r["complete_ns"] and r["setup_ns"]+r["complete_ns"] <= row["wall_ns"]
            and r["complete_ns"] < 60*NS, "elapsed stages")
    require(0 < row["rss_kib"] and
            0 < r["fetch_cpu_ns"] <= r["complete_cpu_ns"] <= row["cpu_us"]*1000, "process totals")
    require(len(r["sources"]) == count, "all source receipts")
    up = down = sent = received = cpu = reads = hashed = 0
    proxies = []
    for peer, s in enumerate(r["sources"]):
        indices = list(range(peer, 4, 2)) if stripe else list(range(4))
        require(s["error"] is None and 0 < s["service_ns"] <= r["transfer_ns"], "server")
        require(s["pieces"] == indices and
                s["cache"] == cache(len(indices)*PIECE, len(indices), [base[5]]), "coverage")
        w = s["wire"]
        require((w[1]-framing(bytes.fromhex(identity["info"]), 0, window)[1]) % (17*(PIECE//BLOCK)) == 0,
                "whole requests")
        delivered = (w[1]-framing(bytes.fromhex(identity["info"]), 0, window)[1])//(17*(PIECE//BLOCK))
        require(1 <= delivered <= len(indices) and
                w == framing(bytes.fromhex(identity["info"]), delivered, window), "BEP52 frames")
        a = s["work"]
        require(a[:3] == charges(len(indices), delivered, not stripe) and
                a[4:] == [1, False, False], "source work")
        require(a[0] <= 16//count and a[1] <= 128*MIB//count and
                a[2] <= 514*MIB//count and 0 < a[3] <= 10*NS//count and
                max(w[1:3]) <= 64*MIB//count and sum(w[3:5]) <= 10000//count, "source caps")
        up += w[1]
        down += w[2]
        sent += w[3]-1
        received += w[4]
        proxies.append(w[1:3])
        cpu += a[3]
        reads += a[1]
        hashed += a[2]
    require(r["proxies"] == (proxies if delay else []), "proxy byte conservation")
    # IncomingFrame::step admits a read before data are available. The other peer can
    # have at most one such unused reservation when the last chunk completes.
    c = r["client"]
    spare = c[3]-received
    require(c == [count, down, up, received+spare, sent, 0, 1] and
            0 <= spare <= count-1 and max(c[1:3]) <= 64*MIB and sum(c[3:5]) <= 10000,
            "client counters")
    require(sent == SIZE//BLOCK+count*(3+window) and cpu <= r["complete_cpu_ns"], "scope")
    return {
        "fetch_ms": r["fetch_ns"]/1e6, "complete_ms": r["complete_ns"]/1e6,
        "transfer_ms": r["transfer_ns"]/1e6, "read_ms": r["read_ns"]/1e6,
        "typed_ms": view["admission_and_compute_ns"]/1e6, "wall_ms": row["wall_ns"]/1e6,
        "source_cpu_ms": cpu/1e6, "fetch_cpu_ms": r["fetch_cpu_ns"]/1e6,
        "complete_cpu_ms": r["complete_cpu_ns"]/1e6, "rss_mib": row["rss_kib"]/1024,
        "reserved_reads": reads, "reserved_hashes": hashed, "up": up, "down": down,
        "pending": spare, "pieces": [s["work"][0]-len(s["pieces"]) for s in r["sources"]],
    }


def summarize(cases):
    print("delay mode n fetch_med [min,max] complete_med [min,max] transfer_med read_med "
          "typed_med process_wall_med fetch_cpu_med complete_cpu_med source_cpu_med "
          "max_rss_MiB aggregate_MiB/s(fetch,complete) pending_reads")
    for delay in (0, 20):
        for mode in MODES:
            rows = cases[delay, mode]
            cols = {key: [row[key] for row in rows] for key in rows[0]}
            print(delay, mode, len(rows), end=" ")
            for key in ("fetch_ms", "complete_ms"):
                nums = cols[key]
                print(f"{median(nums):.2f} [{min(nums):.2f},{max(nums):.2f}]", end=" ")
            for key in ("transfer_ms", "read_ms", "typed_ms", "wall_ms", "fetch_cpu_ms",
                        "complete_cpu_ms", "source_cpu_ms"):
                print(f"{median(cols[key]):.2f}", end=" ")
            print(f"{max(cols['rss_mib']):.2f}", end=" ")
            for key in ("fetch_ms", "complete_ms"):
                print(f"{len(rows)*SIZE*1000/(MIB*sum(cols[key])):.2f}", end=" ")
            print(sum(cols["pending"]))
            for key in ("reserved_reads", "reserved_hashes", "up", "down"):
                require(len(set(cols[key])) == 1, "cost stability")
            print("  reservations and wire", *(cols[k][0] for k in
                  ("reserved_reads", "reserved_hashes", "up", "down")),
                  "piece splits", dict(Counter(map(tuple, cols["pieces"]))))
            if mode != "window":
                for ref in ("window", "parallel1", "parallel2")[:MODES.index(mode)]:
                    ratios = []
                    for key in ("fetch_ms", "complete_ms"):
                        z = [a[key]/b[key] for a, b in zip(cases[delay, ref], rows, strict=True)]
                        ratios.append(f"{median(z):.3f}x {sum(v > 1 for v in z)}/{len(z)}")
                    print("  paired median speedup and wins vs", ref, *ratios)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    for name in ("candidate", "deps", "binary"):
        p.add_argument("--"+name, type=Path)
    args = p.parse_args()
    identity, reference = fixture()
    cases = defaultdict(list)
    for row in receipts(args):
        result = verify(row, identity, reference)
        cases[row["delay"], row["mode"]].append(result)
    summarize(cases)
    print("BASE totals connections, RX, TX, payload",
          *(sum(len(r["pieces"]) if key == "pieces" else r[key]
                for rs in cases.values() for r in rs) for key in ("pieces", "down", "up")),
          64*SIZE)
    print("PASS", sum(map(len, cases.values())), "fresh children,", N, "F32 elements per trial")


if __name__ == "__main__":
    main()
