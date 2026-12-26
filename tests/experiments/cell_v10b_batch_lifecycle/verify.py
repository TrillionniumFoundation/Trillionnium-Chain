"""Check independent fixture identities, piece inventories, framed bytes and owner debits."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import zlib

from exercise import HERE, OWNER
from build import BASE, LIB, FLAGS, OPTS, inputs
from audit import NATIVE, MIB, NS
from oracle import PIECE, SIZE, EXTRA, N, fixture, framing, charges, cache, h
from study import helpers, require, sha, source

FULL = SIZE + EXTRA
CAP = [4, 4, 2*FULL, 14]
PIECES = [4, 1, 1, 1]
PHASES = ["init", "cancel", "missing", "itemized", "resume", "offline"]
OP = [202, 203, 206, 204, 205]
ALL = set(range(5))
# Active sources, held handshakes and manifests admitted at the stop.
POINTS = {
    "runtime": ({2}, {0, 1, 3}, 3),
    "base": ({0, 1}, {2, 3}, 3),
    "both": ({0, 1, 2}, {3, 4}, 4),
    "partial": ({0}, {1, 2}, 2),
}
SHARE = [[2, 20, 3, 6], [1, 20, 3, 6], [1, 8, 2, 4], [1, 8, 1, 4], [1, 8, 1, 4]]
CANCEL = "cell: BEP52 operation cancelled"
ABSENT = "cell: BEP52 storage pinned chunks unavailable"
MISSING = "cell: no configured peer supplied the pinned bytes"
NO_FETCH = "cell: BEP52 content remaining member-work budget"
NO_READ = "cell: BEP52 content remaining full readback budget"
PATCH = "aa30a2a1abd9d2ca6b9b4c3020d18aa4dc61c77c5bb4b4f19c38156e74a37b0f"


def evidence(args):
    d = args.records
    m = json.loads((d/"metadata.json").read_bytes())
    prior = args.build/"build.json" if args.build else OWNER/"records/metadata.json"
    b = json.loads(prior.read_bytes())
    v = b["variants"]["experimental"]
    require(m["candidate"] == b["source"] == NATIVE and not m["smoke"], "candidate and design")
    require(m["owner_patch"] == b["patch"] == PATCH == sha((OWNER/"entry.patch").read_bytes())
            and b["build"] == sha((OWNER/"build.py").read_bytes()), "experimental inputs")
    require(m["sources"] == v["sources"] and m["support"] == b["support"]
            and m["driver_flags"] == b["driver_flags"] == FLAGS and b["flags"] == OPTS
            and m["rustc"] == b["rustc"] and m["rustc"].startswith("rustc 1.95.0 "), "build")
    require(m["scripts"] == {n: sha((HERE/n).read_bytes()) for n in ("lifecycle.rs", "exercise.py")}
            and sha((BASE/"oracle.py").read_bytes()) ==
            "d4deef90a7f160a88af3e4c056330b10c19b77988eedca9059da4dea18a29710", "drivers")
    for name, data in inputs().items():
        require(m["support"][name] == sha(data), name)
    if args.candidate:
        require(source(args.candidate) == NATIVE and
                {k: sha(v) for k, v in (helpers(args.candidate) | inputs()).items()} == m["support"],
                "candidate tree and helpers")
    if args.binary:
        require(sha(args.binary.read_bytes()) == m["binary"], "actual binary")
    lib = f"lib{LIB}.rlib"
    require(len(m["linked"]) == 6 and m["linked"][lib] == v["library"], "experimental rlib")
    for name, digest in m["linked"].items():
        require(Path(name).name == name, "library file")
        if name == lib:
            if args.build:
                require(sha((args.build/"experimental"/lib).read_bytes()) == digest, "library")
        else:
            require(b["rlibs"][name] == digest, "dependency receipt")
            if args.deps:
                require(sha((args.deps/name).read_bytes()) == digest, name)
    files = {f"cycles-{i}.txt" for i in range(4)}
    require(set(m["files"]) == files == {p.name for p in d.glob("cycles-*.txt")}, "rounds")
    order = list(POINTS)
    for i in range(4):
        name = f"cycles-{i}.txt"
        body = (d/name).read_bytes()
        require(sha(body) == m["files"][name], "record hash")
        rows = json.loads(zlib.decompress(base64.b64decode(body.strip(), validate=True)))
        require([r["point"] for r in rows] == order[i:]+order[:i], "rotations")
        yield from rows


def model(identity):
    files = identity["members"]
    require([f[3] for f in files] == [SIZE, 34, 27, 59], "canonical roles")
    providers = []
    for p in sorted(ALL):
        i = max(0, p-1)
        f = files[i]
        if not i:
            info = bytes.fromhex(identity["info"])
            indexes = [p, p+2]
            frame, work, n = framing(info, 2, False), charges(2, 2, False), 2*PIECE
        else:
            n = f[3]
            info = (b"d9:file treed8:cell.bind0:d6:lengthi%de11:pieces root32:" % n+
                    bytes.fromhex(f[4])+b"eee12:meta versioni2e4:name8:cell.bin12:piece lengthi%dee" % PIECE)
            indexes = [0]
            frame, work = framing(info, 1, False, n), [2, 4*PIECE, 4*PIECE+4*n]
        require(h(info).hex() == f[2], "BEP52 identity")
        hello = b"\x13BitTorrent protocol"+bytes(5)+b"\x10\0\0"+h(info)[:20]+b"-CV2001-read-peer001"
        providers.append((i, indexes, frame, work, n, sha(hello)))
    return providers


def state(providers, files, included, manifests):
    pieces, payload = [[] for _ in range(4)], 0
    for p in included:
        i, held, _, _, n, _ = providers[p]
        pieces[i].extend(held)
        payload += n
    usage = cache(payload, sum(map(len, pieces)), [f[5] for f in files[:manifests]])
    return {"files": [[i < manifests, sorted(v)] for i, v in enumerate(pieces)], "cache": usage}


def network(r, providers, live, waits, completed):
    frames, gates = [], []
    require([s.get("peer", s.get("gate")) for s in r["sources"]] == sorted(live | waits),
            "expected listeners")
    for s in r["sources"]:
        if "peer" not in s:
            p = s["gate"]
            require(p in waits and s["rx"] == 68 and s["handshake"] == providers[p][5],
                    "exact native handshake")
            gates.append(s["ordinal"])
            last = s["ordinal"] == len(waits)
            require(s["signalled"] == last and s["witnessed"] ==
                    ([0, 2] if last and r["point"] == "partial" else []), "cancellation barrier")
            continue
        p = s["peer"]
        require(p in live and s["share"] == SHARE[p], "provider share")
        i, held, wire, debit, _, _ = providers[p]
        call, = s["calls"]
        require(call["index"] == i and call["held"] == held and call["error"] is None
                and call["wire"] == wire and 0 < call["ns"] <= r["elapsed_ns"], "source frames")
        w = call["work"]
        connections, mib, units, loads = SHARE[p]
        require(w[:3] == debit and 0 < w[3] <= units*NS and w[4:] == [1, False, False]
                and w[0] <= loads and w[1] <= 8*MIB*loads and w[2] <= 32*MIB*loads
                and wire[0] <= connections and max(wire[1:3]) <= mib*MIB
                and sum(wire[3:5]) <= units*1000, "provider work")
        frames.append(wire)
    require(sorted(gates) == list(range(1, len(waits)+1)), "unique arrival sequence")
    conn, tx, rx, rxmsg, txmsg, _, _ = [sum(col) for col in zip(*frames, strict=True)]
    client = r["final"]["wire"]
    # Each active Base connection can reserve at most one read that remains unused.
    spare = client[3]-txmsg
    require(0 <= spare <= len(live & {0, 1})-int({0, 1} <= live)
            and client == [conn+len(waits), rx, tx+68*len(waits), txmsg+spare, rxmsg-conn, 0, completed]
            and client[0] <= 6 and max(client[1:3]) <= 64*MIB and sum(client[3:5]) <= 10000,
            "conserved application bytes, frame reservations and caps")
    return [sum(providers[p][4] for p in live)]+client[:3]


def items(r, files, cached):
    completed = cost = chunks = 0
    for i, (q, f, count) in enumerate(zip(r["items"], files, cached, strict=True)):
        ok = count == PIECES[i]
        completed += ok
        cost += 2*f[3]
        chunks += 2*PIECES[i]
        result = {"error": ABSENT}
        if ok:
            result = {"receipt": {"manifest": f[0], "digest": f[4], "peak": [0, 0],
                                  "pieces": [count, 0, 0, 0]}}
        usage = {"readback": [0]*4, "scans": [i+1, completed, cost, chunks],
                 "wire": [0]*6+[completed]}
        require(q == {"i": i, "usage": usage, "result": result}, "individual missing owner")


def release(report, files, cached):
    require(sorted(report["order"]) == list(range(4)), "all members complete")
    peak_bytes = peak_peers = opened = active = 0
    for i, (q, f, count) in enumerate(zip(report["members"], files, cached, strict=True)):
        needed = PIECES[i]-count
        n = needed*PIECE if not i else needed*f[3]
        peers = (needed//2 if not i else needed)
        require(q["manifest"] == f[0] and q["digest"] == f[4]
                and q["pieces"] == [count, needed, n, peers], "exactly missing chunks")
        high, staged = q["peak"]
        require(int(peers > 0) <= high <= peers and
                min(PIECE, n) <= staged <= min(PIECE*high, n), "member staging")
        peak_bytes = max(peak_bytes, staged)
        peak_peers = max(peak_peers, high)
        opened += peers
        active += int(peers > 0)
    members, reservations, peers, staged = report["peak"]
    require(members == active and reservations == opened <= 5
            and peak_peers <= peers <= opened and peak_bytes <= staged <= 8*MIB,
            "global high water")


def verify(row, identity, reference, providers):
    point = row["point"]
    live, waits, n = POINTS[point]
    files = identity["members"]
    raw = row["phases"]
    require([p["stage"] for p in raw] == PHASES and all(
            p["exit"] == 0 and p["child_ns"] > 0 and p["record"]["pin"] == identity["v3"]
            for p in raw), "ordered child exits and pins")
    init, cancelled, absent, single, resumed, offline = [q["record"] for q in raw]
    require(init["snapshot"] == reference["snapshot_sha512"] and init["initial"] == [0, 0, 0]
            and init["metadata_bytes"] == [3126, 3049, 180, 84, 84, 84]
            and init["stores"] == [cache(payload, len(indices), [files[i][5]])
                                   for i, indices, _, _, payload, _ in providers], "producer split")
    states = [state(providers, files, set(), 0), state(providers, files, live, n),
              state(providers, files, live, 4), state(providers, files, live, 4),
              state(providers, files, ALL, 4), state(providers, files, ALL, 4)]
    cached = [len(q[1]) for q in states[1]["files"]]
    k = sum(a == b for a, b in zip(cached, PIECES, strict=True))
    require(4-k >= 2, "at least two files missing")
    for j, p in enumerate(raw[1:]):
        stage, r = p["stage"], p["record"]
        require(r["phase"] == stage and r["point"] == point and r["op"] == OP[j]
                and r["seeds_available"] == (stage in ("cancel", "resume")), "fresh owner")
        require(0 < r["fixture_ns"] < r["elapsed_ns"] < 60*NS
                and r["elapsed_ns"] < p["child_ns"], "bounded child")
        require(r["initial"] == states[j] and r["post"] == states[j+1], "CAS across processes")
        done = stage in ("resume", "offline")
        scans = {"cancel": 0, "missing": k, "itemized": k, "resume": 4}
        final = r["final"]
        if stage == "offline":
            require(final["wire"] == [0]*7 and final["scans"] == [0]*4
                    and "sources" not in r and "fetch_ns" not in r, "offline only")
        else:
            require(r["after_fetch"] == dict(final, readback=[0]*4) and
                    final["scans"] == [4, scans[stage], 2*FULL, 14]
                    and r["retry"] == (CANCEL if stage == "cancel" else NO_FETCH)
                    and 0 < r["fetch_ns"] < r["elapsed_ns"], "member debits and repeated request")
        require(final["readback"] == ([0]*4 if stage == "cancel" else [1, int(done), FULL, 7])
                and r["retry_read"] == (CANCEL if stage == "cancel" else NO_READ), "readback")
        require(("report" in r) == (stage == "resume") and ("items" in r) == (stage == "itemized")
                and r.get("fetch_error") == {"cancel": CANCEL, "missing": ABSENT}.get(stage),
                "batch outcomes")
        if done:
            actual = r["compute"]
            require("read_error" not in r and all(actual[k] == v for k, v in reference.items())
                    and 0 < actual["admission_ns"] < actual["admission_and_compute_ns"]
                    < r["elapsed_ns"], "snapshot and F32 result")
        else:
            require(r["read_error"] == (CANCEL if stage == "cancel" else MISSING)
                    and "compute" not in r, "no read or compute from incomplete CAS")
    require(cancelled["idle"] == sorted(ALL-live-waits) and not resumed["idle"], "idle sockets")
    left = network(cancelled, providers, live, waits, k)
    right = network(resumed, providers, ALL-live, set(), 4)
    require([a+b for a, b in zip(left, right, strict=True)] ==
            [FULL, 5+len(waits), 16792344, 18129+68*len(waits)], "cycle total")
    require(absent["final"] == single["final"] and absent["final"]["wire"] == [0]*6+[k]
            and not any(r["sources"] or r["idle"] for r in (absent, single)), "offline parity")
    items(single, files, cached)
    release(resumed["report"], files, cached)
    return point, k, tuple(left), tuple(right)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    for arg in ("candidate", "build", "binary", "deps"):
        p.add_argument("--"+arg, type=Path)
    identity, reference = fixture()
    providers = model(identity)
    counts = Counter(verify(r, identity, reference, providers) for r in evidence(p.parse_args()))
    require(len(counts) == 4 and set(counts.values()) == {4}, "complete matrix")
    print("point, cycles, transport completions, cancel / resume (payload, connections, RX, TX)")
    total = [0]*4
    completions = 0
    for (name, k, a, b), repeats in counts.items():
        print(name, repeats, k, a, b)
        completions += repeats*k
        total = [x+repeats*(y+z) for x, y, z in zip(total, a, b, strict=True)]
    print("total", total, "complete and unavailable single-member controls", completions, 64-completions)
    print("PASS 96 children, 16 cancelled, 32 incomplete reads refused, 16 recovered,",
          "16 read-only reopens, checked typed elements", 32*N)


if __name__ == "__main__":
    main()
