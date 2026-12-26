"""Check every transmitted packet, CRS1 identity, debit and reopened version."""
import argparse
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import zlib

import codec
from run_projection import HERE, support, sha, FLAGS, source, short
from fixture import cases, arguments, N, h, num, field, g
from check_loop import manifests
from audit_shards import (expected_operations, inspect_read, usage, receipt,
                          OBSERVER_LIBS, NATIVE, require, cache)

BOTH = 53


def records(a):
    d = a.records.resolve()
    m = json.loads((d/"metadata.json").read_bytes())
    require(m["source"] == NATIVE and not m["smoke"] and m["flags"] == FLAGS
            and m["rustc"].startswith("rustc 1.95.0 "), "candidate and build")
    require(m["runner"] == sha((HERE/"run_projection.py").read_bytes()) and
            m["helpers"]["carrier.rs"] == sha((HERE/"carrier.rs").read_bytes()), "driver")
    require(m["codec"] == sha((HERE/"codec.py").read_bytes()), "codec source")
    if d == (HERE/"records").resolve():
        require(m["libs"] == OBSERVER_LIBS, "exact baseline rlibs")
    if a.candidate:
        require(source(a.candidate) == NATIVE and
                m["helpers"] == {n: sha(b) for n, b in support(a.candidate).items()}, "native sources")
    if a.deps:
        for n, v in m["libs"].items():
            require(Path(n).name == n and sha((a.deps/n).read_bytes()) == v, "library")
    if a.work:
        require(sha((a.work/"carrier").read_bytes()) == m["binary"], "binary")
        for n, v in m["helpers"].items():
            require(Path(n).name == n and sha((a.work/n).read_bytes()) == v, "compilation inputs")
    names = ["publication.txt", "vectors.txt"] + [f"round-{i}.txt" for i in range(5)]
    require(set(m["files"]) == set(names) == {f.name for f in d.glob("*.txt")}, "round set")
    for n in names:
        data = (d/n).read_bytes()
        require(m["files"][n] == sha(data), "per-round receipt")
        yield json.loads(zlib.decompress(base64.b64decode(data.strip(), validate=True)))


def packet_manifest(packet):
    ctx = field(b"bep52-parallel-observer-v1", 1)+b"".join(bytes([i])*32 for i in range(1, 6))
    parts = [packet[i:i+16384] for i in range(0, len(packet), 16384)]
    n = len(parts)
    encoded = (b"TCM1"+ctx+num(len(packet), 8)+h(packet)+num(16384, 4)+num(n, 4)
               + b"".join(num(len(x), 4)+h(x) for x in parts))
    return h(b"trnm.cell-manifest.v1\0"+encoded).hex(), len(encoded), n


def make_catalog(jobs, pins, terms):
    rows = []
    for j, (mid, part, data) in enumerate(jobs):
        digest, ids, _ = pins["codes"][j]
        crc = b"CRC1"+mid+num(part, 4)+num(len(data), 4)+h(data)+bytes.fromhex("".join(ids))
        require(h(b"trnm.cell-rs46-codeword.v1\0"+crc).hex() == digest, "CRC1")
        rows.append({"crc": crc.hex(), "ops": [x[4] for x in terms if x[0] == j]})
    return rows


def packet_set(vectors, catalog, table, physical):
    decoded = {k: base64.b64decode(v, validate=True) for k, v in vectors.items()}
    result = {}
    prior = []
    for parent, key, kind in [(False, "child", "packed"), (True, "parent", "parent")]:
        v = table[kind]
        files = codec.decode(decoded["raw-"+key], catalog, [])
        require(sum(map(len, files)) == (13935 if parent else 57999), "canonical packet inputs")
        require(files[0] == v["tcv2"] and list(map(len, files[:6])) == v["metadata"], "raw TCV2")
        require(g(b"TensorReleaseSnapshot/v1", files[1]).hex() == v["pins"]["snapshot"], "CTS1")
        for blob, member in zip(files[2:6], v["pins"]["members"], strict=True):
            require(h(b"trnm.cell-bep52-storage-mapping.v2\0"+blob).hex() == member[1], "CBM2")
        for pos, desc in enumerate(files[6:]):
            j, s = codec.jobs(parent)[pos//4], codec.SLOTS[pos%4]
            require(desc[:4] == b"CSP1" and len(desc) == 1832 and
                    h(b"trnm.cell-manifest.v1\0"+desc[-275:]).hex() == physical[j, s]
                    and desc[133:401].hex() == catalog[j]["crc"], "exact slot contract")
        for mode in codec.MODES:
            packet = (decoded[mode+"-"+key] if mode.startswith("z") else
                      codec.encode(mode, parent, files))
            require(packet[:6] == b"APP1"+bytes([codec.MODES.index(mode), int(parent)]), "prefix")
            require(codec.decode(packet, catalog, prior) == files, "all original bytes reconstructed")
            if mode.startswith("z"):
                direct = codec.encode(mode[1:], parent, files)
                require(zlib.decompress(packet[6:]) == direct[6:], "compressed packet exact expansion")
            result[mode, key] = (packet, [sha(b) for b in files])
        if not parent:
            prior = files[6:10]
    return result


def control_check(row, packet, expected, prior, totals):
    digest, width, pieces = packet_manifest(packet)
    n = len(packet)
    fresh = cache(n, pieces, [width])
    final = [a+b for a, b in zip(fresh, prior, strict=True)]
    frames = pieces+2
    rx = n+width+9*frames+1
    tx = 37*frames+6
    s, r = row["offer"], receipt(row["receive"], "receive", 0)
    require(0 < row["ready"] < row["done"] and row["encode"] > 0 and row["decode"] > 0
            and 0 < s["ns"] < row["done"] and 0 < r["ns"] < row["receive"]["elapsed"] < row["done"],
            "control clocks")
    require(row["digest"] == sha(packet) and row["files"] == expected and s["cache"] == fresh
            and s["cells"] == [n, pieces] and s["manifest"] == width and r["pin"] == digest == s["pin"],
            "control pins")
    require(s["owner"] == [frames, 1, 0, frames, 1, rx] and
            r["ledger"] == [frames, 1, 0, pieces, n, rx, 0] and
            r["before"] == prior and r["after"] == final, "control TCP and CAS")
    require(rx+tx+32 == n+370+82*pieces, "break-even expression")
    totals.update(control_rx=rx, control_tx=tx, control_frames=frames, capsule=n)
    return final, rx+tx+32


def data_check(x, key, jobs, terms, codes, ids, totals):
    latest = key == "child"
    idle = key == "replay"
    selected = range(8) if idle else codec.jobs(not latest)
    count = len(selected)
    n = sum(codes[j][2] for j in selected)
    fetched = receipt(x["fetch"], "fetch", BOTH)
    initial = [95484, 32, 32] if idle else ([0]*3 if latest else [77420, 28, 28])
    require(fetched["before"] == initial and fetched["after"] ==
            ([77420, 28, 28] if latest else [95484, 32, 32]), "wire cache")
    if not idle:
        for s, server in zip(codec.SLOTS, x["sources"], strict=True):
            require(server["published"] == [[j, terms[6*j+s][4], ids[j, s], codes[j][2]] for j in selected]
                    and server["slot"] == s and server["cache"] == cache(n, count, [275]*count),
                    "served roles and physical IDs")
            ledger = server["owner"]
            require(ledger[:4] == [2*count, count, 0, 2*count] and ledger[4] in (1, 2) and
                    ledger[5] == n+19*count, "source debit")
            require(0 < server["stage_ns"] < server["ns"] < x["delivered"], "source clock")
        require(x["control"]["done"] + x["fetch"]["elapsed"] < x["delivered"] < x["ns"] and
                x["cpu_us"] > 0, "delivery clock")
    amount = 0
    for (j, s), r in zip([(j, s) for j in selected for s in codec.SLOTS], fetched["reports"], strict=True):
        w = codes[j][2]
        expected = [True, 0, 0, 1, 0, 0, 0, 0] if idle else [False, 2, 1, 0, 1, w, w+19, 0]
        require(r[:-1] == [j, s]+expected and 0 < r[-1] < fetched["ns"], "physical fetch")
        totals.update(data_rx=r[8], data_tx=80*r[4], wire=r[7], data_frames=r[3],
                      data_connections=r[4], hits=r[5])
        amount += r[8]+80*r[4]
    require(amount == (0 if idle else 4*(n+99*count)), "data bytes")
    return amount


def verify(x, table, key, jobs, codes, semantic, totals):
    latest = key == "child"
    load = receipt(x["load"], "load", BOTH)
    result, components, cost = usage(jobs, codes, BOTH, 6, range(7 if latest else 8))
    read = receipt(x["read"], "open", BOTH)
    elapsed = x["read"]["elapsed"]
    require(load["components"] == components and load["budget"] == cost and load["added"] is None,
            "reconstruction budget")
    if latest:
        v = table["packed"]
        require(read["ledger"] == {"wire": [0]*7, "scans": [0]*4, "readback": [1, 1, 65656, 7]},
                "child-only V3")
        typed = read["typed"]
        require(all(typed[k] == v0 for k, v0 in v["typed"].items()) and
                0 < typed["admission_ns"] < typed["admission_and_compute_ns"] < elapsed,
                "child-only computation")
        require(load["cas"] == [67216, 7, 4] and read["inventory"] ==
                {"cache": load["cas"], "files": [[True, list(range(4 if i == v["pins"]["index"] else 1))]
                                               for i in range(4)]}, "complete child")
        totals["elements"] += N
    else:
        require(inspect_read(read, table, result, (True, True), semantic, jobs, totals, elapsed)
                == load["cas"], "whole pair")
    require(x["fetch"]["elapsed"]+x["load"]["elapsed"]+elapsed < x["ns"], "phase clock")
    totals.update(scans=1 if latest else 2, pairs=int(not latest), recovered=cost[0],
                  recon_input=cost[1], reconstructed=cost[2], cached=cost[3])


def main(a):
    table = cases()
    pins = arguments(table)
    p, q = table["parent"], table["packed"]
    jobs = q["jobs"] + p["jobs"][:1]
    semantic = {m[0]: m[-1] for v in (p, q) for m in v["pins"]["members"]}
    codes = pins["codes"]
    terms = expected_operations(table, pins)
    ids = manifests(table, jobs)
    setup, vectors, *rounds = records(a)
    published = []
    for call, (name, mask) in zip(setup, [("start", 63), ("retain", 63), ("fill", 15), ("fill", 30)],
                                  strict=True):
        data = receipt(call, name, mask)
        published += data["added"]["published"]
        if name == "fill":
            taken, actions, cost = usage(jobs, codes, mask, len(published)-43, [7])
            require(taken == [7] and data["components"] == actions and data["budget"] == cost,
                    "published recovery sources")
    require(published == terms, "exact source operations")
    catalog = make_catalog(jobs, pins, terms)
    packets = packet_set(vectors, catalog, table, ids)
    basis = len(short(catalog))+len(short(pins))
    totals = Counter()
    times = defaultdict(list)
    offline = []
    for i, cohort in enumerate(rounds):
        for r, mode in zip(cohort, codec.MODES[i:]+codec.MODES[:i], strict=True):
            require(r["mode"] == mode and r["base"] == basis == 15770, "order and owner data")
            prior = [0]*3
            total = basis
            measurements = []
            for key in ("child", "parent", "replay"):
                x = r[key]
                ctl = 0
                if key != "replay":
                    packet, hashes = packets[mode, key]
                    prior, ctl = control_check(x["control"], packet, hashes, prior, totals)
                    measurements.extend([len(packet), ctl, x["ns"]/1e6, x["delivered"]/1e6,
                                         (x["control"]["encode"]+x["control"]["decode"])/1e6])
                else:
                    offline.append(x["ns"]/1e6)
                total += ctl+data_check(x, key, jobs, terms, codes, ids, totals)
                verify(x, table, key, jobs, codes, semantic, totals)
            require(total == basis+87804+measurements[1]+measurements[6], "whole delivery bill")
            times[mode].append([total, *measurements, measurements[2]+measurements[7]])
    require(totals["pairs"] == 50 and totals["scans"] == 125 and totals["elements"] == 125*N and
            totals["data_connections"] == totals["hits"] == 800, "complete schedules")
    print("PASS", dict(totals))
    print("mode total then child and parent packet/control/wall/transport/codec, combined wall ms")
    for mode, metrics in times.items():
        print(mode, *[round(median(x), 3) for x in zip(*metrics, strict=True)])
    print("offline median ms", round(median(offline), 3))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--records", type=Path, default=HERE/"records")
    for name in ("candidate", "deps", "work"):
        cli.add_argument("--"+name, type=Path)
    main(cli.parse_args())
