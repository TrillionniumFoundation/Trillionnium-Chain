"""Read-only reconciliation of public inputs, all integer predictions, CAS and TCQ3."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

from run import LIBS, SNAP, libraries, source_id
from publisher import (HISTORY, HERE, VECTOR, LAYOUTS, KEYS, STEPS, check, compact,
                       materials, prediction, sha, h)


def setup(folder, history, work):
    meta = json.loads((folder/"metadata.json").read_bytes())
    check(meta["source"] == source_id() and meta["snapshot"] == SNAP and
          meta["scripts"] == {f: sha(HERE/f) for f in ("publisher.py", "run.py", "adapter.rs")},
          "source pins")
    check(meta["history"] == sha(history) and meta["vector"] == sha(VECTOR)
          and meta["nice"] == 10 and meta["jobs"] == 1 and meta["rustc"].startswith("rustc 1.95.0 ")
          and set(meta["linked"]) == set(LIBS)
          and all(len(bytes.fromhex(s)) == 32 for s in [meta["binary"], *meta["linked"].values()]),
          "native inputs")
    vector, plans, pins = materials(history)
    check(meta["pins"] == hashlib.sha256(compact(pins)).hexdigest()
          and len(pins) == len({p["tcv2"] for p in pins}) == 4
          and {p["anchor"]["release"] for p in pins} == {vector[k]["release"] for k in KEYS[:2]},
          "two observed releases only")
    expected = {i+1: prediction(vector, key) for i, key in enumerate(KEYS)}
    check(meta["neutral"] == expected[3] and expected[2]["predictions"] == expected[3]["predictions"]
          and expected[3]["artifact"] != expected[2]["artifact"], "offline neutral control")
    if work:
        check(sha(work/"adapter") == meta["binary"] and sha(work/"pins.json") == meta["pins"]
              and sha(work/"adapter.rs") == meta["scripts"]["adapter.rs"]
              and meta["linked"] == {k: sha(v) for k, v in libraries(work.resolve()).items()},
              "local executable, adapter, pins and direct libraries")
    check(sorted(meta["records"]) == ["cycle-1.json", "cycle-2.json"], "two cycles")
    return meta, plans, expected


def state(files, extra=()):
    manifests = {f["key"]: f["wire"] for f in [*files, *extra]}
    chunks = {h(f["data"]): f["data"] for f in files}
    logical = sum(32+len(blob) for blob in (*chunks.values(), *manifests.values()))
    check(logical <= (4 << 20) and max(len(chunks), len(manifests)) <= 16, "CAS bounds")
    return [logical, len(chunks), len(manifests)]


def release_result(selected, target, now):
    p = selected["owner"]["pins"]
    data = [f["data"] for f in selected["files"]]
    env = data.pop()
    a = p["anchor"]
    n = a["n"]
    check(len(env) == 416 and env[0:14] == b"LOCAL-ILM3-v1\0" and env[15] == n
          and env[14] == int(len(data) > 1) and int.from_bytes(env[16:24], "big") == a["included"]
          and int.from_bytes(env[24:32], "big") == a["confirmed"], "environment header")
    for index, key in enumerate(("network", "parameters", "family", "release", "parent", "artifact",
                                 "contribution", "tx", "block", "observed", "tasks", "digest")):
        check(env[32+index*32:64+index*32].hex() == a[key], "environment "+key)
    model = b"".join(data+([data[2]] if len(data) == 4 else []))
    check(len(model) == 7758 and h(model).hex() == a["digest"] == target[n]["digest"],
          "independent ILM3 reassembly")
    payload, count = len(env)+sum(map(len, data)), len(data)+1
    check(len(set(data+[env])) == count, "unique resident data")
    return dict(cpv4=[n, now, 1, payload, count], resident=[payload, count, count, 2],
                result=target[n], release=a["release"], version=p["tcv1"], content=p["tcv2"])


def observe(row, layout, n, warm, plan, target, seen):
    check((row["layout"], row["n"], row["warm"]) == (layout, n, warm), "attempt order")
    sizes = row["grant"]
    check(len(sizes) == 4 and sizes[:2] == [2047, 3573], "development CPK2 and CPV4")
    for ident in sizes[2:]:
        check(len(bytes.fromhex(ident)) == 32 and ident not in seen, "separate issuance")
        seen.add(ident)
    selected = plan[n]
    files, owner = selected["files"], selected["owner"]
    prior = plan[1]["files"] if warm else []
    before, prepared, final = state(prior), state(prior, files), state(prior+files)
    cached = {h(f["data"]) for f in prior}
    slots = [i for i, f in enumerate(files) if h(f["data"]) not in cached]
    k, m = len(slots), len(files)
    payload = sum(len(files[i]["data"]) for i in slots)
    total = sum(len(f["data"]) for f in files)
    r = row["receipt"]
    check(r["cache"] == [before, prepared, final] and r["readback"] == [m, total, m]
          and r["loaded"] == release_result(selected, target, 120), "TCV1 and CPV4 read")
    # Each new source gets one page for each nonresident file plus one piece
    # request. Native ledgers charge one additional read attempt at EOF.
    ports, sent, provision, peak = [], 0, 0, 0
    for packet, slot in zip(row["sources"], slots, strict=True):
        f = files[slot]
        ready = packet["ready"]
        port = ready["port"]
        check(port not in ports and 0 < port <= 65535 and ready["slot"] == slot
              and ready["id"] == f["key"].hex() and ready["cache"] == state([f], files),
              "distinct sources and one payload each")
        ports.append(port)
        raw = compact(dict(manifests=[f["wire"].hex() for f in files],
                           piece=f["data"].hex(), slot=slot))
        count = k+1
        rx = 10*k+9+len(f["data"])
        check(packet["input"] == len(raw) and packet["ledger"] == [1, 1, 0, count+1, count, rx]
              and count+1 <= 8 and rx <= 8192, "server ledger")
        sent += rx
        provision += len(raw)
        peak = max(rx, peak)
    check(r["suppliers"] == sorted(ports) and k <= 5 and sent <= 16384
          and k*(k+1) <= 40 and r["transport"] == [k, k*(k+1), sent, m-k, k, payload, 0],
          "TCQ3 aggregate")
    check(row["input"] == len(compact(dict(owner=owner, ports=ports))), "local receiver input")
    start, fetched, inferred = r["ns"]
    check(0 < start < fetched < inferred < 15_000_000_000 and fetched-start < 10_000_000_000
          and inferred < row["elapsed"], "receiver timing")
    rereads = [(n, 121)]+([(1, 122), (2, 123)] if warm else [])
    for rec, (i, at) in zip(row["reads"], rereads, strict=True):
        check(rec["cache"] == final and rec["loaded"] == release_result(plan[i], target, at)
              and 0 < rec["ns"] < 15_000_000_000, "reopened selected bytes")
    tx = 43*k*k + 37*k
    metadata = len(bytes.fromhex(owner["content"]))+len(bytes.fromhex(owner["parent"] or ""))
    return dict(tcp=k, requests=k*(k+1), rx=sent, tx=tx, wire=sent+tx,
                payload=payload, peak=peak, source_input=provision, receiver_input=row["input"],
                cache_bytes=final[0], raw_metadata=metadata, conditional=sent+tx+metadata+sum(sizes[:2]),
                scans=1+len(rereads), fetch_ns=fetched-start, inferred_ns=inferred, full_ns=row["elapsed"])


def verify(folder, history, work):
    meta, plans, expected = setup(folder, history, work)
    results, totals, seen = defaultdict(list), Counter(), set()
    for i, order in enumerate((LAYOUTS, LAYOUTS[::-1]), 1):
        name = f"cycle-{i}.json"
        check(sha(folder/name) == meta["records"][name], "capture digest")
        rows = json.loads((folder/name).read_bytes())
        sequence = [(layout, n, warm) for layout in order for n, warm in STEPS]
        for row, (layout, n, warm) in zip(rows, sequence, strict=True):
            c = observe(row, layout, n, warm, plans[layout], expected, seen)
            totals.update({k: c[k] for k in ("tcp", "requests", "payload", "wire", "scans")})
            results[f"{layout}-{n}-"+("warm" if warm else "cold")].append(c)
    check(len(seen) == 24 and totals["scans"] == 32 and totals["tcp"] == 36
          and totals["requests"] == 168, "full experiment")
    summary = {}
    for case, samples in results.items():
        a, b = samples
        values = {}
        for field in a:
            if field.endswith("_ns"):
                values[field[:-3]+"_ms"] = [round(t[field]/1e6, 3) for t in samples]
            elif field == "receiver_input":
                values[field] = [a[field], b[field]]
            else:
                check(a[field] == b[field], "repeated accounting")
                values[field] = a[field]
        summary[case] = values
    # Conditional model only. If all three reusable files are available with
    # probability p, a cold second delivery can save drop*p under the parts layout.
    # Prices add raw owner artifacts once, excluding provisioning and IP headers.
    cost = {k: s["conditional"] for k, s in summary.items()}
    whole = cost["whole-2-cold"]
    check(whole == cost["whole-2-warm"], "whole fallback")
    drop = cost["parts-2-cold"]-cost["parts-2-warm"]
    cold_delta = cost["parts-2-cold"]-whole
    first_delta = cost["parts-1-cold"]-cost["whole-1-cold"]
    model = dict(second_threshold=[cold_delta, drop], pair_threshold=[first_delta+cold_delta, drop],
                 pair_saving_at_full_reuse=drop-first_delta-cold_delta)
    check(0 < cold_delta < first_delta+cold_delta < drop, "conditional thresholds")
    return dict(status="PASS", confirmed=2, neutral_published=False, grants=12, reopened=20,
                conditional_byte_model=model,
                public_predictions=25*totals["scans"], offline_control_rows=25,
                correct=[expected[k]["correct"] for k in (1, 2, 3)], totals=totals, cases=summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, default=HERE/"records")
    parser.add_argument("--history", type=Path, default=HISTORY)
    parser.add_argument("--work", type=Path)
    args = parser.parse_args()
    print(compact(verify(args.records, args.history, args.work)).decode())
