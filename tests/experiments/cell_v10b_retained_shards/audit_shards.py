"""Audit every native provider operation, availability subset, owner and tensor result."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
from statistics import median
import zlib

from fixture import (HERE, BASE, TOTAL, SIZE, PIECE, N, arguments, cases, multiply,
                     field, h, num)
from trial import support
from audit import NATIVE
from study import IDS, FLAGS, sha, require, source, short
from oracle import cache


UNAVAILABLE = "cell: no configured peer supplied the pinned bytes"
ARENA = 13 * 4096
# Exact test-profile dependency pins from the prior V10b observer.
OBSERVER_LIBS = {
    "libhex-2fc7d26d85c71ab4.rlib": "fb3b9085613d77a74731a71f79e687a17f8b9773d19547a97be9e46b33d45e8d",
    "librustix-a1af3d27a12e026b.rlib": "a86b96c5fa56d6022bd87e08249f6ba5425e42aada5123d0f8bd436e1aa72f33",
    "libserde_json-9733387d040083fa.rlib": "a602a1ec42d3302424563a86f85ea025fb7a728c9374b7a3db11c0b353427c17",
    "libsha2-9f922834f7213f62.rlib": "0221958ab46b532ab9bec8ca65b9dbd6518f1e94f8a4d6a23832a576f59f4d0c",
    "libtempfile-3eeabcd6c176d59d.rlib": "c0020252622d013dc29c609e35a8232590d335eb0e13c769a9df962fe137261a",
    "libtrnm_data_availability-20820597bacddc51.rlib": "b860e562fdad6713ea98a45879ae3626bd6362e55be3b96157d2af6c7de567ad"
}


def rows(args):
    d = args.records
    m = json.loads((d/"metadata.json").read_bytes())
    require(m["source"] == NATIVE and m["flags"] == FLAGS and not m["smoke"]
            and m["rustc"].startswith("rustc 1.95.0 "), "original candidate")
    require(m["scripts"] == {n: sha((HERE/n).read_bytes()) for n in
            ["trial.py", "shards.rs", "fixture.py"]}, "study drivers")
    require(sha((BASE/"oracle.py").read_bytes()) ==
            "d4deef90a7f160a88af3e4c056330b10c19b77988eedca9059da4dea18a29710", "release primitives")
    if args.candidate:
        require(source(args.candidate) == NATIVE and
                {k: sha(b) for k, b in support(args.candidate).items()} == m["helpers"],
                "candidate, helper sources")
    require(len(m["libs"]) == len(IDS) and {n.split("-")[0] for n in m["libs"]} ==
            {"lib"+name for name in IDS}, "native dependencies")
    if d.resolve() == (HERE/"records").resolve():
        require(OBSERVER_LIBS == m["libs"], "same candidate rlibs")
        prior = BASE/"records/metadata.json"
        if prior.is_file():
            older = json.loads(prior.read_bytes())
            require(older["rlibs"] == m["libs"] and older["source"] == NATIVE, "prior build")
    if args.deps:
        for n, v in m["libs"].items():
            require(Path(n).name == n and sha((args.deps/n).read_bytes()) == v, "library fingerprint")
    if args.work:
        require(sha((args.work/"shards").read_bytes()) == m["binary"], "driver receipt")
        for n, v in m["helpers"].items():
            require(Path(n).name == n and sha((args.work/n).read_bytes()) == v, "compiled fragments")
    full = 'Error: Invalid("retention capacity exhausted")'
    controls = [[8, "start", 1, full]]
    for pages in (11, 12):
        controls += [[pages, "start", 0, "", 42, 6*11*4096], [pages, "retain", 1, full]]
    require(m["capacity"] == controls, "bounded arena controls")
    names = {f"round-{i}.txt" for i in range(4)}
    require(set(m["files"]) == names == {p.name for p in d.glob("round-*.txt")}, "four rounds")
    for i in range(4):
        path = d/f"round-{i}.txt"
        data = path.read_bytes()
        require(sha(data) == m["files"][path.name], "record digest")
        batch = json.loads(zlib.decompress(base64.b64decode(data.strip(), validate=True)))
        yield batch


def expected_operations(table, pins):
    def label(i):
        return bytes([i])*32

    placements = [b"".join(label(x+i) for x in range(10, 61, 10)) for i in range(6)]
    contexts = {}
    for v in table.values():
        for member, rest in zip(v["pins"]["members"], v["tcv2"].split(b"TCM1")[1:], strict=True):
            require(h(b"trnm.cell-manifest.v1\0TCM1"+rest[:member[-1]-4]).hex() == member[0],
                    "canonical manifest")
            contexts[bytes.fromhex(member[0])] = rest[:1+rest[0]+5*32]
    require(len(contexts) == 7, "runtime manifest shared")
    jobs = table["packed"]["jobs"]+table["parent"]["jobs"][:1]
    rows = []
    for j, (mid, index, raw) in enumerate(jobs):
        tag = mid+num(index, 4)+num(len(raw), 4)+h(raw)
        key, ids, n = pins["codes"][j]
        crc = b"CRC1"+tag+bytes.fromhex("".join(ids))
        require(h(b"trnm.cell-rs46-codeword.v1\0"+crc).hex() == key, "codeword")
        size = n-81
        data = raw.ljust(4*size, b"\0")
        parts = [data[s*size:(s+1)*size] for s in range(4)]
        for coefs in ((27, 28, 18, 20), (28, 27, 20, 18)):
            out = bytearray(size)
            for coef, block in zip(coefs, parts[:4], strict=True):
                for k, byte in enumerate(block):
                    out[k] ^= multiply(coef, byte)
            parts.append(bytes(out))
        for slot, part in enumerate(parts):
            wire = b"CRS1"+tag+num(slot, 1)+num(size, 4)+part
            require(len(wire) == n and h(b"trnm.cell-rs46-shard.v1\0"+wire).hex() == ids[slot],
                    "independent shard ID")
            physical = (b"TCM1"+contexts[mid]+num(n, 8)+h(wire)+num(1 << 22, 4)
                        + num(1, 4)+num(n, 4)+h(wire))
            store = h(b"trnm.cell-rs46-provider-store.v1\0"+num(7, 8)+placements[slot])
            descriptor = (b"CSP1"+label(80+j)+store+num(7, 8)+label(100+6*j+slot)
                          + num(20, 8)+num(100, 8)+num(2*n, 8)+num(slot, 1)
                          + crc+b"".join(placements)+field(physical))
            op = h(b"trnm.cell-rs46-provider-slot.v1\0"+descriptor)
            rows.append([j, slot, n, len(descriptor), op.hex(), store.hex(), ids[slot],
                         n, ((n+4095)//4096)*4096, ARENA, n, 0])
    require(len({r[4] for r in rows}) == 48 and len({r[5] for r in rows}) == 6, "discrete terms")
    return rows


def usage(jobs, codes, mask, old, wanted):
    # Each requested chunk receives the first four eligible slots or no reads.
    recovered = []
    actions = []
    reserved = [0]*4
    for j in wanted:
        slots = [s for s in range(old if j == 7 else 6) if mask & (1 << s)][:4]
        if len(slots) != 4:
            actions.append([j, [], 0])
            continue
        n, w = len(jobs[j][2]), codes[j][2]
        actions.append([j, slots, 4*w])
        recovered.append(j)
        for i, cost in enumerate((1, 4*w, n+6*w, 2*n)):
            reserved[i] += cost
    return recovered, actions, reserved


def receipt(call, kind, mask):
    require(call["command"] == kind and call["mask"] == mask and call["elapsed"] > 0,
            "process and exact allowed slots")
    return call["value"]


def inspect_read(read, table, result, expected, manifests, jobs, totals, elapsed):
    child, parent = expected
    size = sum(len(jobs[i][2]) for i in result)
    actual = cache(size, len(result), manifests.values())
    for name, version, ok in (("child", "packed", child), ("parent", "parent", parent)):
        v = table[version]
        report = read[name]
        choices = []
        for member in v["pins"]["members"]:
            parts = []
            for mid, index, data in v["jobs"]:
                if mid.hex() == member[0] and data in (jobs[i][2] for i in result):
                    parts.append(index)
            choices.append([True, parts])
        require(report["inventory"] == {"cache": actual, "files": choices}, "actual inventory")
        require(report["ledger"] == {"wire": [0]*7, "scans": [0]*4,
                                     "readback": [1, int(ok), TOTAL, 7]}, "real V3 full scan")
        typed = report["typed"]
        if ok:
            require(all(typed[k] == item for k, item in v["typed"].items())
                    and 0 < typed["admission_ns"] < typed["admission_and_compute_ns"] < elapsed,
                    "all typed inputs and outputs")
            totals["elements"] += N
        else:
            require(typed == UNAVAILABLE, "readback explicitly unavailable")
    graph = read["both"]
    proof = table["packed"]["proof"]
    archive = [7, 2*TOTAL-34, 13]
    scans = 2 if parent else 1
    require(proof["child_slot"] == 1, "parent first in canonical lineage")
    require(graph["archive_charge"] == [1]+archive and
            graph["archive"] == (archive if parent else UNAVAILABLE) and
            graph["content_charge"] == [scans, scans*TOTAL, 7*scans] and
            graph["lineage"] == (True if parent else UNAVAILABLE) and
            graph["size"] == proof["size"] and graph["cas"] == actual and
            graph["pin"] == proof["commitment"] and graph["retained"] == proof["retained"] and
            0 < graph["elapsed_ns"] < elapsed, "archive and strong history pin")
    return actual


def main(args):
    table = cases()
    p, q = table["parent"], table["packed"]
    pins = arguments(table)
    jobs = q["jobs"] + p["jobs"][:1]
    manifests = {member[0]: member[-1] for v in (p, q) for member in v["pins"]["members"]}
    codes = pins["codes"]
    expected = expected_operations(table, pins)
    totals = Counter()
    committed = []
    latency = {"absent": [], "latest": [], "both": []}
    phases = [(0, "start", 63), (4, "retain", 63), (5, "fill", 15), (6, "fill", 30)]
    for index, (r, (old, action, selected)) in enumerate(zip(rows(args), phases, strict=True)):
        require(r["count"] == old and len(r["requests"]) == 64, "complete enumeration")
        phase = receipt(r["phase"], action, selected)
        if old == 0:
            for key, v in (("parent", p), ("child", q)):
                require(phase[key] == [cache(TOTAL, 7, [m[-1] for m in v["pins"]["members"]]),
                                      v["pins"]["v3"]], "initial CAS and pins")
        if old >= 5:
            taken, components, cost = usage(jobs, codes, selected, old-1, [7])
            require(taken == [7] and phase["components"] == components and phase["budget"] == cost
                    and phase["cas"] == cache(PIECE, 1, [m[-1] for m in p["pins"]["members"]]),
                    "reconstruct parent source using only previous live slots")
        added = phase["added"]
        new = expected[len(committed):42+old]
        require(added["published"] == new, "all physical CSP1 operations and arena debits")
        batch = Counter(row[0] for row in new)
        require(added["stage"] == [cache(codes[j][2]*k, k, [275]*k) for j, k in batch.items()],
                "per-source staging ledger")
        committed += new
        catalog = [{"crc": "0"*(2*268), "ops": ["0"*64]*(old if j == 7 else 6)}
                   for j in range(8 if old else 7)]
        require(r["metadata"] == sum(sum(v["metadata"]) for v in (p, q)) and
                r["inputs"] == len(short(pins)) and r["catalog"] == len(short(catalog)),
                "separate owner inputs, mappings and codeword catalogs")
        for s in range(6):
            group = [u for u in committed if u[1] == s]
            require(sum(t[8] for t in group) == 4096*(11+2*(s < old)) and
                    r["logical_files"][str(s)] >= ARENA+sum(t[3] for t in group), "per-store layout")
        passed = Counter()
        for mask, (fetch, opened) in enumerate(r["requests"]):
            data = receipt(fetch, "load", mask)
            read = receipt(opened, "open", mask)
            result, components, cost = usage(jobs, codes, mask, old, range(8))
            child = mask.bit_count() >= 4
            parent = (mask & ((1 << old)-1)).bit_count() >= 4
            require(result == list(range(7*int(child)+int(parent))) and data["added"] is None and
                    data["components"] == components and data["budget"] == cost, "exact recovery")
            require(inspect_read(read, table, result, (child, parent), manifests, jobs, totals,
                                 opened["elapsed"]) == data["cas"], "reopen")
            totals.update(child=int(child), both=int(parent), chunks=cost[0], input=cost[1],
                          reconstruction=cost[2], cached=cost[3])
            passed[6-mask.bit_count()] += int(parent)
            state = "both" if parent else ("latest" if child else "absent")
            latency[state].append((fetch["elapsed"]+opened["elapsed"])/1e6)
        require([passed[k] for k in range(7)] == [
            [0, 0, 0], [1, 2, 1], [1, 6, 5], [1, 6, 15]][index]+[0]*4, "loss classes")
        print("parent slots", old, "both by 0,1,2 losses", [passed[k] for k in range(3)],
              "CRS1", sum(t[2] for t in committed), "reserved", sum(t[8] for t in committed),
              "file lengths", sum(r["logical_files"].values()))
    require(totals["elements"] == 126*N and totals["child"] == 88 and totals["both"] == 38 and
            totals["chunks"] == 654, "matrix totals")
    print("PASS 256 fresh recovery and reopen pairs", dict(totals))
    for name, times in latency.items():
        print(name, len(times), "median load + open ms", round(median(times), 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, default=HERE/"records")
    for name in ("candidate", "deps", "work"):
        parser.add_argument("--"+name, type=Path)
    main(parser.parse_args())
