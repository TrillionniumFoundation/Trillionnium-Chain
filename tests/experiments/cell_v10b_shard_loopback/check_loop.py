"""Reconcile real TCQ receiver and server ledgers with independently pinned RS jobs."""
import argparse
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import zlib

from run_loop import HERE, support, sha, FLAGS, source, short
from fixture import cases, arguments, N, h, num, multiply
from audit_shards import (expected_operations, inspect_read, usage, receipt,
                          OBSERVER_LIBS, NATIVE, require, cache)

BOTH = 0b110101
A = 0b010001
B = 0b100100


def records(a):
    d = a.records.resolve()
    m = json.loads((d/"metadata.json").read_bytes())
    require(m["source"] == NATIVE and not m["smoke"] and m["flags"] == FLAGS
            and m["rustc"].startswith("rustc 1.95.0 "), "candidate and build")
    require(m["runner"] == sha((HERE/"run_loop.py").read_bytes()) and
            m["helpers"]["bridge.rs"] == sha((HERE/"bridge.rs").read_bytes()), "driver")
    if d == (HERE/"records").resolve():
        require(m["libs"] == OBSERVER_LIBS, "exact baseline rlibs")
    if a.candidate:
        require(source(a.candidate) == NATIVE and
                m["helpers"] == {n: sha(b) for n, b in support(a.candidate).items()}, "native sources")
    if a.deps:
        for n, v in m["libs"].items():
            require(Path(n).name == n and sha((a.deps/n).read_bytes()) == v, "library")
    if a.work:
        require(sha((a.work/"bridge").read_bytes()) == m["binary"], "binary")
        for n, v in m["helpers"].items():
            require(Path(n).name == n and sha((a.work/n).read_bytes()) == v, "compilation inputs")
    names = ["publication.txt"] + [f"round-{i}.txt" for i in range(4)]
    require(set(m["files"]) == set(names) == {f.name for f in d.glob("*.txt")}, "round set")
    for n in names:
        data = (d/n).read_bytes()
        require(m["files"][n] == sha(data), "per-round receipt")
        yield json.loads(zlib.decompress(base64.b64decode(data.strip(), validate=True)))


def manifests(table, jobs):
    # Construct each physical TCM1 directly, without any candidate executable.
    ctx = {}
    for v in table.values():
        for m, raw in zip(v["pins"]["members"], v["tcv2"].split(b"TCM1")[1:], strict=True):
            ctx[bytes.fromhex(m[0])] = raw[:1+raw[0]+160]
    results = {}
    for job, (mid, index, payload) in enumerate(jobs):
        k = (len(payload)+3)//4
        data = payload.ljust(4*k, b"\0")
        for slot in (0, 2, 4, 5):
            if slot < 4:
                part = data[slot*k:(slot+1)*k]
            else:
                a, b, c, d = ((27, 28, 18, 20), (28, 27, 20, 18))[slot-4]
                part = bytes(multiply(a, data[i]) ^ multiply(b, data[k+i]) ^
                             multiply(c, data[2*k+i]) ^ multiply(d, data[3*k+i]) for i in range(k))
            body = (b"CRS1"+mid+num(index, 4)+num(len(payload), 4)+h(payload)
                    + bytes([slot])+num(k, 4)+part)
            n = len(body)
            raw = (b"TCM1"+ctx[mid]+num(n, 8)+h(body)+num(1 << 22, 4)
                   + num(1, 4)+num(n, 4)+h(body))
            require(len(raw) == 275, "manifest width")
            results[job, slot] = h(b"trnm.cell-manifest.v1\0"+raw).hex()
    require(len(set(results.values())) == 32, "distinct physical objects")
    return results


def selects(mask):
    return [i for i in range(6) if mask & (1 << i)]


def physical(k):
    return cache(21159*k, 8*k, [275]*(8*k))


def run(a):
    table = cases()
    p, q = table["parent"], table["packed"]
    pins = arguments(table)
    jobs = q["jobs"] + p["jobs"][:1]
    semantic = {member[0]: member[-1] for v in (p, q) for member in v["pins"]["members"]}
    codes = pins["codes"]
    manifest_ids = manifests(table, jobs)
    terms = expected_operations(table, pins)
    setup, *rounds = records(a)
    published = []
    paths = [("start", 63), ("retain", 63), ("fill", 15), ("fill", 30)]
    for call, (name, mask) in zip(setup, paths, strict=True):
        data = receipt(call, name, mask)
        published += data["added"]["published"]
        if name == "fill":
            taken, rows, costs = usage(jobs, codes, mask, len(published)-43, [7])
            require(taken == [7] and data["components"] == rows and data["budget"] == costs,
                    "original repair source")
    require(published == terms, "exact published store operations")
    schedule = [("TCQ2", False), ("TCQ3", True), ("TCQ3", False), ("TCQ2", True)]
    order = [[0, 1, 2, 3], [3, 2, 1, 0], [2, 3, 0, 1], [1, 0, 3, 2]]
    sequence = [[BOTH, A], [B, BOTH], [BOTH, B], [A, BOTH]]
    grouped = defaultdict(list)
    totals = Counter()
    previous = []
    for k, batch in enumerate(rounds):
        planned = [(*schedule[i], pattern) for i in order[k] for pattern in sequence[k]]
        for record, (mode, preload, first) in zip(batch, planned, strict=True):
            require((record["profile"], record["preload"], record["first"]) == (mode, preload, first)
                    and record["metadata"] == 13310+7657+len(short(pins)), "sequence and common inputs")
            active = [BOTH, 0] if first == BOTH else [first, BOTH^first, 0]
            inventory = int(mode == "TCQ3")
            frames = 1 + inventory + int(not preload)
            response = 9*frames + inventory + 275*int(not preload)
            request = 37*frames + 6*inventory
            cumulative = 0
            local = Counter()
            for stage, allowed in zip(record["phases"], active, strict=True):
                loaded = cumulative
                require(allowed & loaded == 0, "disjoint batches")
                cumulative |= allowed
                require(stage["active"] == allowed and stage["union"] == cumulative, "phase mask")
                clocks = stage["clocks"]
                require(0 < clocks["ready"] < clocks["done"] < clocks["ns"] and clocks["cpu_us"] > 0,
                        "process lifetime")
                counts = Counter()
                for r, slot in zip(stage["sources"], selects(allowed), strict=True):
                    require(r["slot"] == slot and r["cache"] == physical(1) and
                            0 < r["stage_ns"] < r["ns"] < clocks["done"], "source")
                    require(r["published"] == [[j, terms[j*6+slot][4], manifest_ids[j, slot], codes[j][2]]
                                                for j in range(8)], "source contracts and payloads")
                    owner = r["owner"]
                    require(owner[:4] == [8*frames, 8, 0, 8*frames] and 1 <= owner[4] <= 2
                            and owner[5] == 21159+8*response, "bounded server and bytes")
                    counts.update(responses=owner[5], requests=owner[3], sockets=owner[1])
                fetched = receipt(stage["fetch"], "fetch", cumulative)
                require(fetched["before"] == physical(loaded.bit_count()) and
                        fetched["after"] == physical(cumulative.bit_count()) and
                        0 < fetched["ns"] < stage["fetch"]["elapsed"] <= clocks["done"]-clocks["ready"],
                        "physical cache and fetch clock")
                jobs_in_order = [(j, s) for j in range(8) for s in selects(cumulative)]
                for r, (j, s) in zip(fetched["reports"], jobs_in_order, strict=True):
                    online = int(s in selects(allowed))
                    n = codes[j][2]
                    require(r[:-1] == [j, s, not online, online*frames, online, 1-online,
                                       online, online*n, online*(n+response), 0]
                            and 0 < r[-1] < fetched["ns"], "one exact persistent fetch")
                    counts.subtract({"responses": r[8], "requests": r[3], "sockets": r[4]})
                    local.update(payload=r[7], rx=r[8], tx=online*request, requests=r[3],
                                 cached=r[5], connections=r[4])
                require(not any(counts.values()), "source equals receiver")
                result, components, cost = usage(jobs, codes, cumulative, 6, range(8))
                load = receipt(stage["recover"], "load", cumulative)
                opened = receipt(stage["read"], "open", cumulative)
                ok = cumulative == BOTH
                require(result == (list(range(8)) if ok else []) and
                        load["components"] == components and load["budget"] == cost
                        and load["added"] is None, "recovery from exact accumulated inputs")
                require(inspect_read(opened, table, result, (ok, ok), semantic, jobs, totals,
                                     stage["read"]["elapsed"]) == load["cas"], "full native read")
                require(stage["files"]["descriptors"] == cumulative.bit_count()*8*1832 and
                        min(stage["files"].values()) > 0, "provisioned descriptors")
                require(clocks["done"]+stage["recover"]["elapsed"]+stage["read"]["elapsed"]
                        <= clocks["ns"], "sum of sequential operations")
                if allowed:
                    local.update(wall=clocks["ns"], cpu=clocks["cpu_us"], offer=clocks["done"])
                else:
                    previous.append(clocks["ns"])
                totals.update(pairs=int(ok), incomplete=int(not ok), sources=len(stage["sources"]),
                              recon_input=cost[1], recon=cost[2], cas=cost[3])
            require(local["payload"] == 84636 and local["connections"] == 32 and
                    local["cached"] == (32 if first == BOTH else 48), "entire selection")
            totals.update(local)
            grouped[mode, preload, first != BOTH].append(local)
    require(len(previous) == 32 and all(len(v) == 4 for v in grouped.values()) and len(grouped) == 8,
            "balanced trials")
    require(totals["pairs"] == 64 and totals["incomplete"] == 16 and
            totals["elements"] == 128*N and totals["sources"] == 128, "all cases")
    print("PASS", dict(totals))
    for g, rows in sorted(grouped.items()):
        r = rows[0]
        print(*g, "frames/response/request/combined", r["requests"], r["rx"], r["tx"], r["rx"]+r["tx"],
              "median ms full/child CPU/offer", *[round(median(x[key] for x in rows)/scale, 3)
              for key, scale in (("wall", 1e6), ("cpu", 1e3), ("offer", 1e6))])
    print("offline replay median ms", round(median(previous)/1e6, 3))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--records", type=Path, default=HERE/"records")
    for name in ("candidate", "deps", "work"):
        cli.add_argument("--"+name, type=Path)
    run(cli.parse_args())
