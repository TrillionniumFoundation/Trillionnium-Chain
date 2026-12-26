"""Verify the socket ledgers, origins, CAS states and exact typed outputs with standard Python."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256, sha512
import itertools
import json
from pathlib import Path
from statistics import median
import struct

from materials import BASE, check, compact, pieces, release

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODES = ("direct", "serial", "parallel")
NATIVE = ("bep52.rs", "bep52_peer.rs", "pq.rs", "pq/content.rs", "version.rs",
          "version_content.rs", "store.rs", "cache_wal.rs", "cache_budget.rs",
          "release_snapshot.rs", "residency.rs", "residency/tensor.rs",
          "residency/release_selection.rs", "tensor.rs")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def sources(meta):
    check(meta["source"] == "660e56ddb933c9a30740599d86ea932d07dc6f5e" and
          meta["lock"] == "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
          "source and lock")
    if meta["libraries"] is not None:
        check(meta["libraries"]["trnm_data_availability"] ==
              "54e5b0d859e35b72c23244274600e5eb227f395e12481e00b2b30ccb0dd0dbf4", "baseline")
    for name, directory, files in (
            ("probe", HERE, ("probe.rs", "materials.py", "run.py")),
            ("previous", BASE, ("fixture.py", "retrieve.rs", "run.py"))):
        check(meta[name] == {k: digest(directory/k) for k in files}, name)
    if (ROOT / "trillionnium").exists():
        path = ROOT / "trillionnium/crates/trnm-data-availability/src/cell"
        check(meta["native"] == {k: digest(path/k) for k in NATIVE}
              and digest(ROOT / "trillionnium/Cargo.lock") == meta["lock"], "native sources")


def inventory(files):
    chunks = {p for f in files for p in pieces(f["data"])}
    logical = sum(32+len(p) for p in chunks) + sum(32+len(f["wire"]) for f in files)
    return [logical, len(chunks), len(files)]


def typed(files, owner):
    vectors = []
    for slot, f in enumerate(files[:3]):
        data = f["data"]
        length, = struct.unpack_from("<Q", data)
        header = json.loads(data[8:8+length])
        check(header == {"weight": dict(dtype="F32", shape=[128, 1024], data_offsets=[0, 524288])},
              "typed header")
        # Independently map absolute offsets to the intended per-piece pattern.
        values = data[8+length:]
        check(len(values) == 524288, "matrix bytes")
        for j, (v,) in enumerate(struct.iter_unpack("<f", values)):
            position = j*4+8+length
            piece, offset = divmod(position, 16384)
            delta = 500 if owner["generation"] == 3 and slot > 0 and 8 <= piece < 24 else 0
            check(v == (slot+1)*100+piece+delta+((offset//4) % 17)/32, "F32 element")
        vectors.append(sha512(values).hexdigest())
    check(json.loads(files[3]["data"]) == dict(profile="three-matrices", files=[0, 1, 2])
          and json.loads(files[4]["data"]) == dict(generation=owner["generation"], dtype="F32"),
          "composition and runtime")
    return dict(values=393216, tensors=vectors, pool=[1573202, 101, 101, 2],
                selected=owner["cts1"], revision=1)


def frames(size, count, downloaded, payload):
    # Recreate protocol sizes without referring to the observed byte counters.
    info = (b"d9:file treed8:cell.bind0:d6:lengthi" + str(size).encode()
            + b"e11:pieces root32:" + bytes(32)
            + b"eee12:meta versioni2e4:name8:cell.bin12:piece lengthi16384ee")
    extension = 2+len(b"d1:md11:ut_metadatai1eee")
    metadata = 2+len(b"d8:msg_typei0e5:piecei0ee")
    tx = 68 + 4+extension + 4+metadata + 5+5 + 17*downloaded
    rx = 68 + 4+extension+len(f"13:metadata_sizei{len(info)}e")
    rx += 4+1+(count+7)//8 + 4+metadata+len(f"10:total_sizei{len(info)}e")+len(info)+5
    rx += 13*downloaded+payload
    return rx, tx


def peer_rows(row, files, old, mode, warm):
    result = row["report"]
    seeds = row["seeds"]
    check([s[0] for s in seeds] == ([1, 2, 4] if warm else list(range(5))), "member assignment")
    assignments = {i: (seed, ledger) for i, seed, ledger in seeds}
    ports = [0]*5
    previous = {p for f in old for p in pieces(f["data"])}
    loaded = tx = rx = hits = first = last = prefill = 0
    overlap = []
    timestamps = result["wall_ns"]
    for i, (m, observation) in enumerate(zip(files, result["sessions"], strict=True)):
        parts = pieces(m["data"])
        missing = [p for p in parts if p not in previous]
        repeats = len(parts)-len(missing)
        moved = sum(map(len, missing))
        loaded += moved
        prefill += len(m["data"])-moved
        hits += repeats
        begin, entered, finish = observation["window"]
        check(timestamps[0] <= begin <= entered < finish <= timestamps[1], "member time")
        if mode != "parallel":
            check(begin >= last, "serial order")
        last = finish
        traffic = [0, 0, 1, 0, 0, 0, 0]
        if missing:
            seed, used = assignments[i]
            logical, count, manifest_count = inventory([m])
            ports[i] = seed["port"]
            check(0 < ports[i] <= 65535 and ports.count(ports[i]) == 1, "distinct endpoints")
            check(seed == dict(cas=dict(chunks=count, logical=logical, files=manifest_count),
                               port=ports[i], id=m["key"].hex(), magnet=m["magnet"]),
                  "one-file seed inventory")
            incoming, outgoing = frames(len(m["data"]), count, len(missing), moved)
            messages = 4+len(missing)
            check(used == dict(complete=0, rx=outgoing, tx=incoming, rx_msg=messages+1,
                               tx_msg=messages, tcp=1, udp=0), "seed ledger including EOF")
            traffic = [1, 0, 1, incoming, outgoing, messages, messages]
            check(incoming <= 1 << 20 and outgoing <= 1 << 20 and messages*2+1 <= 256,
                  "unmodified session bounds")
            rx += incoming
            tx += outgoing
            if i < 3:
                overlap.append((entered, finish))
        check(observation == dict(i=i, id=m["key"].hex(), port=ports[i],
                                  pieces=[repeats, len(missing), moved], tcp=traffic,
                                  window=[begin, entered, finish]), "piece and socket agreement")
    check([loaded, hits, rx, tx] == ([524318, 68, 525744, 978] if warm else
                                    [1573202, 0, 1576174, 2412]), "complete delivery totals")
    check(result["state"] == [inventory(old), inventory(old+files)], "final CAS contents")
    direct = mode == "direct"
    check(result["prefill"] == ([0, 0] if direct else [hits, prefill])
          and result["merge"] == ([0, 0] if direct else [101-hits, loaded])
          and result["staged"] == ([] if direct else [inventory([f]) for f in files]),
          "temporary and merged storage")
    simultaneous = max(0, min(f for _, f in overlap)-max(s for s, _ in overlap))
    check(mode == "parallel" or simultaneous == 0, "one active serial member")
    return ports, loaded, rx, tx, simultaneous


def inspect(row, mode, warm, material, previous, expected, seen, totals):
    files, owner = material
    check(row["warm"] == warm and row["mode"] == mode, "balanced trial order")
    check(row["owner_files"][:2] == [2047, 3573], "current full roster and grant")
    for stamp in row["owner_files"][2:]:
        check(len(bytes.fromhex(stamp)) == 32 and stamp not in seen, "new development credentials")
        seen.add(stamp)
    report = row["report"]
    check(report["version"] == owner["tcv1"] and report["content"] == owner["tcv2"],
          "trusted release pins")
    n = owner["generation"]
    check(report["cpv4"] == [n, 120, 1, 1573202, 101] and report["typed"] == expected,
          "verified full CPV4 and typed release")
    check(row["reopen"] == dict(cpv4=[n, 121, 1, 1573202, 101], typed=expected,
                                state=report["state"][1]), "second read after peer and stage removal")
    ports, amount, rx, tx, shared = peer_rows(row, files, previous[0] if warm else [], mode, warm)
    packet = dict(owner=owner, mode=mode, ports=ports, operations=["0"*64]*5)
    if previous:
        parent = previous[1]
        raw = bytes.fromhex(parent["content"])
        packet.update(parent=raw[8:8+int.from_bytes(raw[4:8], "big")].hex(),
                      parent_pin=parent["tcv1"])
    check(len(compact(packet)) == row["receiver_input"], "local adapter input")
    wall, cpu = report["wall_ns"], report["cpu_ns"]
    check(all(len(series) == 5 and series == sorted(series) and series[0] > 0 for series in (wall, cpu))
          and wall[-1] < 20_000_000_000 and min(row["child_cpu_us"]) > 0, "monotone timing")
    totals.update(releases=1, cpv4_scans=2, scan_bytes=2*1573202,
                  payload=amount, rx=rx, tx=tx, tcp=len(row["seeds"]), typed_values=2*393216)
    return dict(prep=wall[0], fetch=wall[1]-wall[0], merge=wall[2]-wall[1],
                verified=wall[3], typed=wall[4], cpu_verified=cpu[3], cpu_typed=cpu[4],
                servers=row["child_cpu_us"][1]*1000, overlap=shared, payload=amount)


def stats(values):
    summary = {k+"_ms": round(median(v[k] for v in values)/1e6, 3) for k in values[0] if k != "payload"}
    summary["new_MiB_per_s"] = round(median(v["payload"]*1e9/(1 << 20)/v["verified"] for v in values), 3)
    summary["verified_range_ms"] = [round(fn(v["verified"] for v in values)/1e6, 3) for fn in (min, max)]
    return summary


def verify(directory):
    meta = json.loads((directory / "metadata.json").read_text())
    sources(meta)
    old = release(2)
    new = release(3, bytes.fromhex(old[1]["root"]))
    o, n = typed(*old), typed(*new)
    check(inventory(old[0]+new[0]) == [2111730, 134, 10], "two-version union")
    keys = [f"cycle-{i+1}.json" for i in range(6)]
    check(set(meta["records"]) == set(keys), "six cycles")
    totals, seen, groups = Counter(), set(), defaultdict(list)
    for i, (key, order) in enumerate(zip(keys, itertools.permutations(MODES), strict=True)):
        path = directory/key
        check(digest(path) == meta["records"][key], "record digest")
        section = json.loads(path.read_text())
        inspect(section["origin"], "direct", False, old, None, o, seen, totals)
        check(len(section["tests"]) == 6, "six matched candidates")
        for j, mode in enumerate(order):
            for k in range(2):
                warm = bool((i+j+k) % 2)
                record = section["tests"][2*j+k]
                metrics = inspect(record, mode, warm, new, old, n, seen, totals)
                groups[warm, mode].append(metrics)
    check(len(seen) == 84 and totals["releases"] == 42 and totals["tcp"] == 174, "coverage")
    final = dict(status="PASS", totals=totals)
    for warm, kind in ((False, "cold"), (True, "warm")):
        data = {name: stats(groups[warm, name]) for name in MODES}
        parallel = groups[warm, "parallel"]
        data["overlap_trials"] = sum(sample["overlap"] > 0 for sample in parallel)
        for other in ("serial", "direct"):
            for phase in ("fetch", "verified", "typed"):
                pairs = zip(parallel, groups[warm, other], strict=True)
                data[f"parallel_faster_than_{other}_{phase}"] = sum(a[phase] < b[phase] for a, b in pairs)
        final[kind] = data
    print(json.dumps(final, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=HERE / "records")
    verify(parser.parse_args().directory)
