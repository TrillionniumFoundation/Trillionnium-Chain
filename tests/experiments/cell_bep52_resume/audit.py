"""Independently verify retained pieces, interrupted I/O and every final release."""
import argparse
import base64
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
import zlib

from study import (HERE, GOALS, ROUNDS, LIBS, SNAP, check, compact, helpers, libraries, order, sha, source_id)
sys.path.insert(0, str(HERE.parent/"cell_piece_scale"))
from verify import files, identity, peer, MIB, K, N

PAYLOAD = 16*MIB+228
WIDTH = 16*MIB+16
ZERO = [0, 0, 0]


def fixtures():
    parent = None
    result = {}
    raw = {k[-1]: v for k, v in files() if k[:2] == (MIB, True)}
    for change in range(3):
        members, logical, rules = raw[change]
        root, canonical, sizes = identity(members, rules, MIB, parent)
        if not change:
            parent = root
        result[change] = root[0].hex(), canonical, logical, sizes
    check(len({v[2] for v in result.values()}) == 3, "version-specific outputs")
    return result


def inventory(chunks, manifests):
    return [sum(chunks.values())+sum(manifests.values())+32*(len(chunks)+len(manifests)),
            len(chunks), len(manifests)]


def transcript(item):
    service, rx = item["service"], item["consumer"]
    setup, closed, elapsed = item["ns"]
    check(0 < item["setup"] < setup < closed <= elapsed and
          0 < service["ns"] <= elapsed and 0 < rx["ns"][-1] < closed < 40*10**9, "process clocks")
    for u in (rx["usage"], service["usage"]):
        check(all(i >= 0 for i in u) and u[0] <= 4 and max(u[1:3]) <= 18*MIB and
              u[3]+u[4] <= 2200, "one original reservation")
    return service, rx


def interruption(case, base, chunks, manifests):
    goal = case["goal"]
    sv, rx = transcript(case["pause"])
    observed = case["examine"]
    digests = observed["digests"]
    count = len(digests)
    mid, wire, (_, _, size, _, parts) = base
    check(goal <= count < 17 and size == WIDTH and len(parts) == 17 and
          digests == [digest.hex() for digest, _ in parts[:count]], "exact recovered prefix")
    chunks.update(parts[:count])
    manifests[mid] = len(wire)
    check(rx["cache"] == observed["cache"] == inventory(chunks, manifests) and
          0 < observed["ns"] < case["examine_ns"] and rx["goal"] == goal
          and rx["polls"] > 0 and rx["readback_attempts"] == 0, "no release credit")
    a, b, c = rx["ns"]
    check(0 < a < b <= c, "cancellation clock")

    # Derive fixed traffic from the independent full-frame encoder. A paused
    # client never sends the final five-byte not-interested message.
    _, full_tx, full_rx, _, _ = peer(MIB, size, 17, K, 1)
    tx0, rx0 = full_tx-17-5, full_rx-13-K
    conn, got, sent, read, wrote, refused, complete = rx["usage"]
    server_conn, accepted, returned, recvmsg, sentmsg, errors, _ = sv["usage"]
    check(conn == server_conn == 1 and complete == 0 and refused <= 1 and
          errors == int(sv["end"] != "normal") and sv["end"] in
          ("normal", "BrokenPipe", "ConnectionReset", "UnexpectedEof", "ConnectionAborted"),
          "normal cancellation outcomes")
    q, partial = divmod(sent-tx0, 17)
    requests = q+int(partial > 0)
    low = count*(MIB//K)
    check(low <= q <= 1025 and tx0+17*low <= accepted <= sent and
          wrote in (requests+3, requests+4) and read in (q+3, q+4, q+5) and
          recvmsg in (q+3, q+4, q+5) and sentmsg in (q+3, q+4), "request framing")
    bound = rx0+min(1024, q)*(K+13)+max(0, q-1024)*(16+13)
    floor = rx0+low*(K+13)
    check(floor <= got <= returned <= bound and returned-got <= K+13, "in-flight frame bound")
    return Counter(pauses=1, requested_prefix=goal*MIB, verified_prefix=count*MIB,
                   reset=int(sv["end"] == "ConnectionReset"),
                   next_frame_only=int(q == low+1 and returned == floor+K+13),
                   prefix_header_only=int(got == floor+4),
                   overshoot=(count-goal)*MIB, pause_tx=sent, pause_rx=got,
                   pause_seed_tx=returned, pause_seed_rx=accepted, socket_tail=returned-got,
                   client_surplus=got-floor, server_surplus=returned-floor,
                   prefix_requests=q, pause_ns=case["pause"]["ns"][-1], reopen_ns=case["examine_ns"],
                   normal_eof=int(sv["end"] == "normal"), refusal=refused, seed_refusal=errors)


def access(row, tick, cache, logical):
    valid = tick < 170
    check(row["tick"] == tick and row["cache"] == cache and
          row["logical"] == (logical if valid else None) and
          row["scan"] == ([1, PAYLOAD, 20] if valid else ZERO), "content and lifetime")
    a, b, c = row["ns"]
    check(0 < a < b <= c < 30*10**9, "access clock")


def verify_case(case, change, fixture, base):
    k = case["goal"]
    _, members, logical, sizes = fixture[change]
    chunks, manifests = {}, {}
    t = interruption(case, base, chunks, manifests) if k else Counter()
    check(bool(k) == ("pause" in case) == ("examine" in case), "independent control")
    sv, rx = transcript(case["finish"])
    check(rx["initial"] == inventory(chunks, manifests), "same reopened prefix")
    expected_server = [0]*5
    rows, payload, requests = [], 0, 0
    for mid, wire, (_, _, length, _, parts) in members:
        manifests[mid] = len(wire)
        missing = [(digest, n) for digest, n in parts if digest not in chunks]
        chunks.update(parts)
        size = sum(n for _, n in missing)
        frames = sum((n+K-1)//K for _, n in missing)
        tx = peer(MIB, length, len(parts), size, frames)
        expected_server = [a+b for a, b in zip(expected_server, tx, strict=True)]
        payload += size
        requests += frames
        rows.append([len(parts)-len(missing), len(missing), size])
    tcp, sent, received, in_frames, out_frames = expected_server
    cache = inventory(chunks, manifests)
    check(tcp == 4 and sv["end"] == "normal" and sv["usage"] == expected_server+[0, 0]
          and rx["usage"] == [tcp, received, sent, out_frames, in_frames-tcp, 0, 4]
          and rx["rows"] == rows and rx["readback"] == [1, 1, *sizes[:2]], "final transfer")
    credit = PAYLOAD-payload
    check(credit == (0 if change == 2 else t["verified_prefix"]), "new version reuse")
    access(rx["access"], 121, cache, logical)
    access(case["valid"], 169, cache, logical)
    access(case["expired"], 170, cache, logical)
    ready, got, full, end = rx["ns"]
    check(0 < ready < got < full < rx["access"]["ns"][0] < rx["access"]["ns"][-1] < end, "delivery clock")
    post = case["valid"]["ns"][-1]+case["expired"]["ns"][-1]
    complete = case["finish"]["ns"][-1]
    check(post < case["offline_ns"] and t["pause_ns"]+t["reopen_ns"]+complete < case["delivery_ns"],
          "separate processes")
    # Sender bytes count client sends and supplier sends once each, including
    # any response bytes not consumed before cooperative cancellation.
    wire = received+sent+t["pause_seed_tx"]+t["pause_tx"]
    t.update(completed=1, tcp=tcp+int(k > 0), credited=credit, finish_payload=payload, finish_blocks=requests,
             finish_rx=received, finish_tx=sent, sender_bytes=wire, receive_bytes=received+sent+t["pause_rx"]+
             t["pause_seed_rx"], finish_ns=complete, elapsed_ns=case["delivery_ns"], offline_ns=case["offline_ns"],
             readback=PAYLOAD, scans=2*PAYLOAD, expired=1, checked_f32=2*N, new_logical_bytes=cache[0],
             valid_ns=case["valid"]["ns"][-1], expired_ns=case["expired"]["ns"][-1])
    return t


def batch(row, change, goals, fixture, seen, versions):
    check(row["change"] == change and [v["goal"] for v in row["cases"]] == list(goals), "rotated design")
    chunks, manifests = {}, {}
    pub = row["publish"]
    widths = {}
    for i, packet in zip(sorted({0, change}), pub["owners"], strict=True):
        root, members, _, widths_i = fixture[i]
        body = packet["receipt"]
        check(root == body["root"] and body["sizes"] == widths_i and
              len(bytes.fromhex(body["content"])) == 64 and versions.setdefault(i, body["content"]) == body["content"]
              and len(body["documents"]) == 2, "pinned owner")
        for tag in (packet["digest"], *body["documents"]):
            check(len(bytes.fromhex(tag)) == 32 and tag not in seen, "independent public receipts")
            seen.add(tag)
        for mid, wire, (_, _, _, _, parts) in members:
            manifests[mid] = len(wire)
            chunks.update(parts)
        widths[i] = packet["bytes"]
        check(widths[i] == (23940 if i == 0 else 25360), "packet width")
    check(pub["cache"] == inventory(chunks, manifests) and 0 < pub["ns"] < row["ready"], "publisher")
    base, = [m for m in fixture[0][1] if m[2][2] == WIDTH]
    cases = {q["goal"]: verify_case(q, change, fixture, base) for q in row["cases"]}
    clock = row["ready"]+sum(c["elapsed_ns"]+c["offline_ns"] for c in cases.values())
    check(0 < clock < row["elapsed"] and len(row["costs"]) == 26 and
          all(min(c) > 0 for c in row["costs"]) and row["boundary_bytes"] > 0, "process accounting")
    for q in cases.values():
        q.update(extra_wire=q["sender_bytes"]-cases[0]["sender_bytes"],
                 owner_imports=4*widths[change]+(3*widths[0] if q["pauses"] else 0))
    return cases


def summarize(rows):
    t = Counter(pauses=0, refusal=0, normal_eof=0, seed_refusal=0)
    for r in rows:
        t.update(r)
    n = len(rows)
    return dict(counts=t, offline_ms=[round(t[k]/n/1e6, 2) for k in ("valid_ns", "expired_ns")],
                avg_ms=[round(t[k]/n/1e6, 2) for k in ("pause_ns", "reopen_ns", "finish_ns", "elapsed_ns", "offline_ns")],
                median_ms=round(median(r["elapsed_ns"] for r in rows)/1e6, 2),
                logical_mib_s=round(n*16*1e9/t["elapsed_ns"], 2))


def audit(folder, work, cached):
    meta = json.loads((folder/"metadata.json").read_bytes())
    support = helpers()
    check(meta["source"] == source_id() and meta["snapshot"] == SNAP and meta["fs"] == "ext4" and
          meta["jobs"] == 1 and meta["nice"] == 10 and meta["rust"].startswith("rustc 1.95.0 ") and
          meta["scripts"] == {n: sha(HERE/n) for n in ("pause.rs", "study.py")} and
          meta["include"] == {n: sha256(v).hexdigest() for n, v in support.items()} and set(meta["libs"]) == set(LIBS),
          "source and build manifest")
    if work:
        check(meta["binary"] == sha(work/"pause") and sha(work/"pause.rs") == sha(HERE/"pause.rs")
              and meta["libs"] == {k: sha(v) for k, v in libraries((cached or work).resolve()).items()}
              and all((work/k).read_bytes() == v for k, v in support.items()), "compiled evidence")
    check(meta["records"] == {f"round-{k}.txt": sha(folder/f"round-{k}.txt") for k in range(ROUNDS)},
          "retained rounds")
    models, seen, versions = fixtures(), set(), {}
    groups, every, overhead = defaultdict(list), [], Counter()
    for k in range(ROUNDS):
        data = (folder/f"round-{k}.txt").read_bytes().strip()
        cases = json.loads(zlib.decompress(base64.b64decode(data, validate=True)))
        for row, (change, goals) in zip(cases, order(k), strict=True):
            results = batch(row, change, goals, models, seen, versions)
            for goal, result in results.items():
                every.append(result)
                groups[f"{change}/{goal:02d}"].append(result)
            overhead.update(workers=len(row["costs"]), cpu_us=sum(v[0] for v in row["costs"]),
                            total_ns=row["elapsed"], published_ns=row["ready"],
                            owner_bytes=sum(p["bytes"] for p in row["publish"]["owners"]))
            overhead["max_storage"] = max(overhead["max_storage"], row["boundary_bytes"])
            overhead["max_rss_kib"] = max(overhead["max_rss_kib"], max(v[1] for v in row["costs"]))
    check(len(set(versions.values())) == 3 and len(seen) == 60 and len(every) == 48 and
          len(groups) == 12 and all(len(v) == ROUNDS for v in groups.values()), "design coverage")
    return dict(status="PASS", compiled_checked=bool(work), overall=summarize(every), process=overhead,
                groups={k: summarize(v) for k, v in sorted(groups.items())})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    p.add_argument("--work", type=Path)
    p.add_argument("--cached", type=Path)
    p.add_argument("--brief", action="store_true")
    args = p.parse_args()
    results = audit(args.records, args.work, args.cached)
    if args.brief:
        for key, item in results.pop("groups").items():
            c = item["counts"]
            print(key, [c.get(k, 0)//4 for k in ("verified_prefix", "credited", "finish_payload",
                                                 "sender_bytes", "extra_wire")],
                  item["avg_ms"], item["median_ms"], item["logical_mib_s"])
    print(compact(results).decode())
