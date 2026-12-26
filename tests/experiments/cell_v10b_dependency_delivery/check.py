"""Offline independent incidence test, packet accounting and typed release oracle."""
import argparse
import base64
from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
from statistics import median
import zlib

from run import PREVIOUS, ROOT, cases
from audit import MIB, NATIVE, NS
from oracle import BLOCK, EXTRA, PIECE, SIZE, cache, charges, fixture, framing, h
from study import FLAGS, helpers, require, sha, source
from whole import foundation

# One digit per holder, by piece in Base, then runtime, tokenizer, rules order.
ROSTER = {
    "paired":      ["0", "1", "0", "1", "0", "1", "0"],
    "independent": ["0", "1", "0", "1", "2", "3", "4"],
    "stripe":      ["0", "1", "0", "1", "0", "1", "0"],
    "basecopies":  ["01", "01", "01", "01", "0", "1", "0"],
    "copies":      ["01"]*7,
    "double":      ["01", "01", "02", "12", "01", "12", "02"],
    "short":       ["01", "01", "02", "12", "01", "1", "02"],
}
LENGTHS = [PIECE]*4+[34, 27, 59]
FULL = SIZE+EXTRA
BATCH = {"one": [[0, 1, 2, 3]], "tail": [[0], [1, 2, 3]], "all": [[0, 1, 2, 3]]}


def incidence():
    # Every minimal 3-slot placement with two holders per piece.
    checked, no_full_base, best, optima = 0, 0, 2*FULL, 0
    for placement in product(("01", "02", "12"), repeat=7):
        checked += 1
        require(all(all(set(x)-{lost} for x in placement) for lost in "012"), "coverage")
        if any(all(peer in x for x in placement[:4]) for peer in "012"):
            continue
        no_full_base += 1
        peak = max(sum(n for n, holders in zip(LENGTHS, placement, strict=True) if peer in holders)
                   for peer in "012")
        if peak < best:
            best, optima = peak, 0
        if peak == best:
            optima += 1
    require(checked == 3**7 and best == 3*PIECE+61, "minimum peak payload")
    print("Minimum-copy placements, no full Base, minimum peak, optimizers",
          checked, no_full_base, best, optima)


def receipts(args):
    d = args.records
    meta = json.loads((d/"metadata.json").read_bytes())
    require(meta["source"] == NATIVE and meta["flags"] == FLAGS and not meta["smoke"], "input")
    require(meta["study"] == sha((PREVIOUS/"study.py").read_bytes()) and
            meta["support"] == sha((PREVIOUS/"whole.py").read_bytes()) and
            meta["foundation"] == sha(foundation()), "prior public support")
    require(meta["scripts"]["driver.rs"] == sha((PREVIOUS/"driver.rs").read_bytes()), "driver")
    require(meta["experiment_sources"] == {n: sha((ROOT/n).read_bytes()) for n in
            ("run.py", "dependencies.rs")}, "experiment scripts")
    require(meta["scripts"]["fixture.rs"] ==
            "9c235f2a6d47f078a2aa3e5851948db551a050fb7362962193b7a9b7265976a6"
            and meta["scripts"]["helpers.rs"] ==
            "52b35ed6e5dee374774afa10864fb9507efa96e1c2bc2badc5c0669380ce9816",
            "candidate helper fingerprints")
    require(sha((PREVIOUS/"oracle.py").read_bytes()) ==
            "d4deef90a7f160a88af3e4c056330b10c19b77988eedca9059da4dea18a29710",
            "independent release checker")
    if args.candidate:
        require(source(args.candidate) == NATIVE and
                {n: sha(p) for n, p in helpers(args.candidate).items()} == meta["scripts"],
                "candidate sources")
    if args.deps:
        for n, digest in meta["rlibs"].items():
            require(Path(n).name == n and sha((args.deps/n).read_bytes()) == digest, "rlib")
    if args.binary:
        require(sha(args.binary.read_bytes()) == meta["experiment_binary"], "executable")
    require(len(meta["rlibs"]) == 6 and meta["rustc"].startswith("rustc 1.95.0 "), "toolchain")
    names = {f"batch-{k}.txt" for k in range(6)}
    require(set(meta["files"]) == names == {f.name for f in d.glob("batch-*.txt")}, "all batches")
    for k in range(6):
        name = f"batch-{k}.txt"
        raw = (d/name).read_bytes()
        require(sha(raw) == meta["files"][name], name)
        rows = json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))
        require([(q["mode"], q["delay"]) for q in rows] == list(cases(k)), "case order")
        yield from rows


def mask(holders, p):
    return [[j for j, roster in enumerate(holders[:4]) if p in roster]]+[
        [0] if p in roster else [] for roster in holders[4:]]


def network(r, identity, holders, absent):
    files = identity["members"]
    peers = sorted(set("".join(holders)))
    active = [p for p in peers if p != absent]
    size = len(active)
    have = [bool(set(owners) & set(active)) for owners in holders]
    require(len(r["layout"]) == len(peers) and
            [str(s["peer"]) for s in r["sources"]] == active, "active only")
    for p in peers:
        parts = mask(holders, p)
        total = sum(n for roster, n in zip(holders, LENGTHS, strict=True) if p in roster)
        manifests = [m[5] for m, pieces in zip(files, parts, strict=True) if pieces]
        expected = cache(total, sum(map(len, parts)), manifests)
        require(r["layout"][int(p)] == [parts, expected], "actual source holdings")
    sessions, proxies = [[] for _ in files], []
    allocations = {}
    for p in active:
        allocations[p] = [0] if p in "".join(holders[:4]) else []
    for j, options in enumerate(holders[4:], start=1):
        choices = sorted(set(active) & set(options))
        if choices:
            allocations[min(choices, key=lambda peer: len(allocations[peer]))].append(j)
    cpu, loads, reads, hashes, payload = 0, 0, 0, 0, 0
    for s in r["sources"]:
        p = s["peer"]
        allowed = [[2, 20, 3, 6], [1, 20, 3, 6], [1, 8, 2, 4], [1, 8, 1, 4], [1, 8, 1, 4]]
        limits = allowed[p] if size == 5 else [n//size for n in (6, 64, 10, 24)]
        require(s["share"] == limits and [c["index"] for c in s["calls"]] == allocations[str(p)],
                "planned per-owner limits and order")
        wire, work, stamp = [0]*7, [0]*3, 0
        for k, call in enumerate(s["calls"], 1):
            i, used, ledger = call["index"], call["wire"], call["work"]
            parts = mask(holders, str(p))[i]
            require(call["held"] == parts and not call["error"] and
                    0 < call["ns"] <= r["transfer_ns"], "provider call")
            if i == 0:
                info = bytes.fromhex(identity["info"])
                blocks = used[1]-wire[1]-framing(info, 0, False)[1]
                sent = blocks//(17*(PIECE//BLOCK))
                require(1 <= sent <= len(parts), "Base provider progress")
                frame = framing(info, sent, False)
                debit = charges(len(parts), sent, False)
                payload += sent*PIECE
            else:
                n = files[i][3]
                info = (b"d9:file treed8:cell.bind0:d6:lengthi%de11:pieces root32:" % n+
                        bytes.fromhex(files[i][4])+
                        b"eee12:meta versioni2e4:name8:cell.bin12:piece lengthi%dee" % PIECE)
                require(h(info).hex() == files[i][2] and parts == [0], "dependent binding")
                frame = framing(info, 1, False, n)
                debit = [2, 4*PIECE, 4*PIECE+4*n]
                payload += n
            wire = [a+b for a, b in zip(wire, frame, strict=True)]
            work = [a+b for a, b in zip(work, debit, strict=True)]
            require(used == wire and ledger[:3] == work and stamp < ledger[3] <= limits[2]*NS and
                    ledger[4:] == [k, False, False], "cumulative source")
            stamp = ledger[3]
            sessions[i].append(frame)
            proxies.append(frame[1:3])
        require(wire[0] <= limits[0] and max(wire[1:3]) <= limits[1]*MIB and
                sum(wire[3:5]) <= limits[2]*1000 and work[0] <= limits[3] and
                work[1] <= 8*MIB*limits[3] and work[2] <= 32*MIB*limits[3], "source caps")
        loads += work[0]
        reads += work[1]
        hashes += work[2]
        cpu += stamp
    require([sum(v) for v in zip(*(s["share"] for s in r["sources"]), strict=True)]
            == [6, 64, 10, 24], "fixed aggregate")
    require(r["proxies"] == (proxies if r["delay"] else []) and 0 < cpu <= r["complete_cpu_ns"],
            "network and CPU")
    require(sum(n for n, yes in zip(LENGTHS, have, strict=True) if yes) == payload, "exact payload")
    return have, sessions, (loads, reads, hashes, cpu, payload)


def check_wire(indexes, eligible, target, sessions, before):
    frames = [w for j in indexes for w in sessions[j]]
    count, tx, rx, inbound, outbound, _, _ = map(sum, zip(*frames, strict=True))
    inc = [a-b for a, b in zip(target, before, strict=True)]
    spare = inc[3]-outbound
    require(0 <= spare <= int(0 in indexes) and
            inc == [count, rx, tx, outbound+spare, inbound-count, 0, sum(eligible[j] for j in indexes)],
            "framed network conservation")
    require(target[0] <= 6 and max(target[1:3]) <= 64*MIB and sum(target[3:5]) <= 10000, "caps")


def check_receipt(index, receipt, sessions, files):
    n = files[index][3]
    peers = len(sessions[index])
    require(receipt["manifest"] == files[index][0] and receipt["digest"] == files[index][4]
            and receipt["pieces"] == [0, 4 if index == 0 else 1, n, peers], "pinned cold delivery")
    active, staged = receipt["peak"]
    require(1 <= active <= peers and min(PIECE, n) <= staged <= min(PIECE*active, n),
            "member high water")


def verify(row, identity, reference):
    require(row["exit"] == 0 and row["rss_kib"] > 0, "native process")
    r = row["record"]
    require((r["mode"], r["delay"]) == (row["mode"], row["delay"]), "trial identity")
    kind, how, lost = r["mode"].split("-")
    files = identity["members"]
    require(r["removed"] and r["initial"] == [0, 0, 0] and
            (r["transport"], r["content"]) == (identity["v2"], identity["v3"]), "initial")
    have, sessions, metrics = network(r, identity, ROSTER[kind], lost)
    eligible = [all(have[:4])]+have[4:]
    manifests = [m[5] for m, calls in zip(files, sessions, strict=True) if calls]
    require(r["final"] == cache(metrics[4], sum(have), manifests), "reopened CAS")
    client = [0]*7
    stage = 0
    facts, release_order = [], []
    calls = r["attempts"]
    timed = sum(c.get("ns", 0) for c in calls)
    if how == "v3":
        require([c["index"] for c in calls] == list(range(4)), "canonical order")
        scans = [0]*4
        for j, c in enumerate(calls):
            if not sessions[j]:
                require(c == {"index": j, "unserved": True}, "known unavailable")
                continue
            require(c["ns"] > 0, "member time")
            scans[0] += 1
            scans[1] += int(eligible[j])
            scans[2] += 2*files[j][3]
            scans[3] += 8 if j == 0 else 2
            require(c["scans"] == scans and scans[2] <= 2*FULL and scans[3] <= 14,
                    "reserved even when incomplete")
            check_wire([j], eligible, c["wire"], sessions, client)
            client = c["wire"]
            if eligible[j]:
                require(c["error"] is None, "member")
                check_receipt(j, c["receipt"], sessions, files)
                stage = max(stage, c["receipt"]["peak"][1])
            else:
                require(c["error"] == "cell: BEP52 storage pinned chunks unavailable"
                        and c["receipt"] is None, "partial outcome")
        tail = sum(c.get("ns", 0) for c in calls[1:])
    else:
        require(lost == "live", "matched V2")
        for batch, indices in zip(calls, BATCH[how], strict=True):
            check_wire(indices, eligible, batch["wire"], sessions, client)
            client = batch["wire"]
            require([m["index"] for m in batch["members"]] == indices and
                    sorted(batch["order"]) == indices and batch["polls"] >= 0, "completed batch")
            peak_members, reserved, active, high = batch["peak"]
            require(peak_members == (1 if how == "one" else len(indices)) and
                    reserved == peak_members+int(0 in indices) and 1 <= active <= reserved and
                    high <= 8*MIB, "shared scheduler")
            facts.append(active)
            stage = max(stage, high)
            release_order.extend(batch["order"])
            for m in batch["members"]:
                check_receipt(m["index"], m["receipt"], sessions, files)
                require(0 < m["elapsed"] <= batch["ns"] and
                        m["receipt"]["peak"][1] <= high, "member limits")
        if how == "one":
            tail = sum(m["elapsed"] for m in calls[0]["members"][1:])
        elif how == "tail":
            tail = calls[1]["ns"]
        else:
            tail = None  # Overlapping durations are not additive.
    require(client == r["client"] and r["readback"] == [1, int(all(have)), FULL, 7],
            "one original final read reservation")
    typed = 0
    if all(have):
        require(r["failure"] is None and "remaining" not in r and
                all(r["compute"][k] == v for k, v in reference.items()), "typed output")
        typed = r["compute"]["admission_and_compute_ns"]
        require(0 < r["compute"]["admission_ns"] < typed, "typed duration")
    else:
        remaining = [[True, [i for i, ok in enumerate(have[:4]) if ok]]]
        remaining += [[ok, [0] if ok else []] for ok in have[4:]]
        require(r["remaining"] == remaining and "compute" not in r and
                r["failure"] == "cell: no configured peer supplied the pinned bytes",
                "failed readback retains only verified pieces")
    require(0 < timed <= r["fetch_ns"] <= r["transfer_ns"] and 0 < r["read_ns"]
            and r["transfer_ns"]+r["read_ns"]+typed <= r["complete_ns"] < 60*NS
            and 0 < r["fixture_ns"] < r["setup_ns"] <= row["wall_ns"]-r["complete_ns"]
            and 0 < r["complete_cpu_ns"] <= row["cpu_us"]*1000, "trial timing")
    return dict(ok=all(have), complete=r["complete_ns"], fetch=r["fetch_ns"], tail=tail,
                cpu=r["complete_cpu_ns"], source_cpu=metrics[3], wall=row["wall_ns"],
                wire=client[:3], cost=metrics[:3], payload=metrics[4], memory=row["rss_kib"],
                active=facts, order=release_order, staged=stage)


def summary(live, controls):
    print("Delay Layout Mode n | medians ms fetch complete extras CPU providerCPU process | "
          "MiB/s through typed use | paired ratios vs V2 one and wins | active peers by call")
    for delay in (0, 20):
        for placement in ("paired", "independent"):
            for mode in ("one", "tail", "all", "v3"):
                rows = live[delay, placement, mode]
                require(len(rows) == 4 and all(r["ok"] and r["staged"] == 8*MIB for r in rows),
                        "full cold runs")
                print(delay, placement, mode, len(rows), end=" | ")
                for key in ("fetch", "complete", "tail", "cpu", "source_cpu", "wall"):
                    print("-" if rows[0][key] is None else
                          f"{median(r[key] for r in rows)/1e6:.2f}", end=" ")
                print(f"| {4*FULL*NS/MIB/sum(r['complete'] for r in rows):.2f}", end=" | ")
                if mode in ("tail", "all"):
                    before = live[delay, placement, "one"]
                    for key in ("fetch", "complete"):
                        ratios = [a[key]/b[key] for a, b in zip(before, rows, strict=True)]
                        print(f"{median(ratios):.3f}x {sum(v > 1 for v in ratios)}/4", end=" ")
                if mode in ("all", "tail"):
                    print(dict(Counter(tuple(r["active"]) for r in rows)), end=" ")
                if mode == "all":
                    print("order", dict(Counter(tuple(r["order"]) for r in rows)), end="")
                print()
    print("known omissions | deliveries trials | direct and delayed complete/refusal times ms")
    for kind in ("stripe", "basecopies", "copies", "double", "short"):
        data = controls[kind]
        print(kind, sum(row["ok"] for row in data), len(data),
              [round(r["complete"]/1e6, 2) for r in data])
    for group in (live, controls):
        rows = [r for items in group.values() for r in items]
        for ok in (True, False):
            subset = [r for r in rows if r["ok"] == ok]
            if subset:
                print("totals", ok, len(subset), "connections RX TX",
                      *map(sum, zip(*(r["wire"] for r in subset), strict=True)),
                      "received payload", sum(r["payload"] for r in subset),
                      "max RSS MiB", round(max(r["memory"] for r in subset)/1024, 2))
    counts = Counter((tuple(r["wire"]), tuple(r["cost"])) for group in live.values() for r in group)
    require(len(counts) == 1, "matched live work")
    print("matched connections, RX, TX, loads, reserved read and hash bytes", *next(iter(counts)))
    require(sum(map(len, controls.values())) == 24 and
            sum(r["ok"] for items in controls.values() for r in items) == 14, "omission totals")
    print("PASS 64/64 available trials, 14/24 known-omission trials delivered, 10/24 incomplete")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=ROOT/"records")
    for name in ("candidate", "deps", "binary"):
        p.add_argument("--"+name, type=Path)
    args = p.parse_args()
    incidence()
    live, controls = defaultdict(list), defaultdict(list)
    identity, reference = fixture()
    for row in receipts(args):
        result = verify(row, identity, reference)
        kind, how, absent = row["mode"].split("-")
        if absent == "live":
            live[row["delay"], kind, how].append(result)
        else:
            controls[kind].append(result)
    summary(live, controls)


if __name__ == "__main__":
    main()
