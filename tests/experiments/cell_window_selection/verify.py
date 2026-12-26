"""Rebuild the expected journal, provider ledgers, cache and exact per-row predictions."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha512
import json
from pathlib import Path
from statistics import median

from binding import ARMS, HERE, WINDOW, STEPS, build, check, compact, h, old, sha, u16, u32, u64
from exercise import decision, support


def digest(scope, data):
    return sha512(b"TRNM/Cell/"+scope+b"/v1\0"+data).digest()


def initial(anchor, p):
    a = p["anchor"]
    execution = (bytes.fromhex(a["network"]+a["genesis"])+bytes([111])*32+
                 bytes.fromhex(a["owner"])+bytes([112])*32+bytes.fromhex(a["windows"]))
    limit = sha512(b"trnm.cell-model-update-boundary.v1\0"+u64(len(anchor))+anchor+
                   u64(1)+b"\x01"+execution+u64(6216)+u64(4)).digest()
    policy = digest(b"LocalAdoptionPolicy", b"TAP1"+bytes([104])*32+bytes([105])*32+
                    bytes([106])*32+limit+u32(4)+u32(7))
    return b"TAS1"+policy+u64(0)+b"\x00"+digest(b"LocalAdoptionInitial", policy)


def evidence(p):
    a = p["anchor"]
    raw = (b"TCE1\x01"+bytes.fromhex(a["evaluation"])+b"\x00\x01"+
           bytes.fromhex(a["observation"])+b"\x00")
    return digest(b"CandidateEvidenceReferences", raw)


def transition(before, rev, msg, pin):
    payload = bytes.fromhex(pin["tcv1"])
    refs = digest(b"LocalCandidateEvidenceSet", payload+evidence(pin))
    request = (b"TAD1"+bytes.fromhex(msg["request"])+u16(len(before))+before+
               bytes([4 if msg["rollback"] else 1])+payload+bytes.fromhex(msg["review"]))
    history = digest(b"LocalAdoptionDecision", request+refs+b"\x01"+payload)
    after = before[:68]+u64(rev)+b"\x01"+payload+history
    check(len(before) == (141 if rev == 1 else 205) and len(after) == 205, "floor shape")
    return after, refs


def inventory(files, extra=()):
    manifests = {f["key"]: f["wire"] for f in [*files, *extra]}
    chunks = {h(f["data"]): f["data"] for f in files}
    used = sum(len(v)+32 for v in (*chunks.values(), *manifests.values()))
    check(used <= (4 << 20) and max(len(manifests), len(chunks)) <= 16, "CAS limits")
    return [used, len(chunks), len(manifests)]


def charge(obj, request):
    check(obj["input"] == len(compact(request)), "local input length")
    return obj["response"]


def transfer(row, i, pkg, known, issued):
    files, owner = pkg["files"], pkg["owner"]
    check(row["index"] == i and row["issue_input"] == len(compact(dict(owner=owner))),
          "provisioning order")
    grant = row["grant"]
    check(grant[:2] == [2047, 3573] and len(grant) == 4, "development documents")
    for record in grant[2:]:
        check(record not in issued and len(bytes.fromhex(record)) == 32, "separate issuance")
        issued.add(record)
    before, prepared, after = inventory(known), inventory(known, files), inventory(known+files)
    check(len(files) == 5 and len(files[4]["data"]) == 3988, "signed environment")
    raw = b"".join(files[j]["data"] for j in (0, 1, 2, 3, 2))
    check(len(raw) == 7758 and h(raw).hex() == owner["pins"]["anchor"]["digest"], "ILM3")
    present = {h(f["data"]) for f in known}
    needed = [j for j, f in enumerate(files) if h(f["data"]) not in present]
    check(needed == ([0] if i else list(range(5))), "common cache reuse")
    k = len(needed)
    ports, sent, provision, downloaded = [], 0, 0, 0
    for slot, packet in zip(needed, row["sources"], strict=True):
        ready = packet["ready"]
        f, port = files[slot], ready["port"]
        check(ready["cache"] == inventory([f], files) and ready["slot"] == slot and
              ready["id"] == f["key"].hex() and 0 < port <= 65535 and port not in ports,
              "one payload per process")
        ports.append(port)
        local = compact(dict(slot=slot, piece=f["data"].hex(), manifests=[x["wire"].hex() for x in files]))
        amount = len(f["data"])+10*k+9
        check(amount <= 8192 and k+2 <= 8 and packet["ledger"] == [1, 1, 0, k+2, k+1, amount]
              and len(local) == packet["input"], "server ledger and EOF")
        sent += amount
        provision += len(local)
        downloaded += len(f["data"])
    r = charge(row["fetched"], dict(owner=owner, ports=ports))
    check(sent <= 16384 and k*(k+1) <= 40 and r["readback"] == [5, 10204, 5]
          and r["cache"] == [before, prepared, after] and r["suppliers"] == sorted(ports)
          and r["transport"] == [k, k*(k+1), sent, 5-k, k, downloaded, 0], "TCQ3 version")
    a, b, c = r["ns"]
    check(0 < a < b <= c < 15_000_000_000 and b-a < 10_000_000_000 and row["cas_files"] > 0, "timing")
    tx = 43*k*k+37*k
    return dict(tcp=k, requests=k*(k+1), payload=downloaded, rx=sent, tx=tx, wire=sent+tx,
                tcv2=len(bytes.fromhex(owner["content"])), parent=len(bytes.fromhex(owner["parent"] or "")),
                grant=sum(grant[:2]), source_input=provision, input=row["fetched"]["input"],
                issue_input=row["issue_input"], cas=after, files=row["cas_files"])


def scan(p, now):
    return [p["anchor"]["n"], now, 1, 10204, 5]


def check_choice(step, pkgs, pins, predictions, rev, index, previous, floor, cache):
    check(step["target"] == index and step["grant_files"] == 4*5620, "choice and credential sizes")
    check(previous is None and rev == 1 and index == 0 or
          previous == 0 and index > 0 or previous and index == 0, "return via parent")
    p = pins[index]
    msg = decision(pkgs[0]["owner"], pkgs[index]["owner"], rev, floor.hex())
    applied = charge(step["decision"], msg)
    current, refs = transition(floor, rev, msg, p)
    check(applied["floor"] == current.hex() and applied["evidence"] == refs.hex()
          and applied["scan"] == scan(p, msg["now"]) and 0 < applied["ns"] < 15_000_000_000,
          "exact local adoption decision")
    reference = dict(panel=predictions[index], resident=[10204, 5, 5, 2], content=p["tcv2"],
                     artifact=p["anchor"]["artifact"], release=p["anchor"]["release"])
    read_times = []
    for j, call in zip((1, 2), step["reads"], strict=True):
        now = msg["now"]+j
        observed = charge(call, dict(parent=pkgs[0]["owner"], chosen=pkgs[index]["owner"],
                                     floor=current.hex(), now=now))
        check(observed["guards"] == [t == index for t in range(4)]
              and observed["loaded"] == dict(result=reference, scan=scan(p, now))
              and observed["cache"] == cache and observed["revision"] == rev
              and observed["history"] == current[-64:].hex() and 0 < observed["ns"] < 15_000_000_000,
              "selected owner, CPV4 and integer predictions")
        read_times.append(observed["ns"])
    return current, read_times


def verify(records, window, work, cached):
    meta = json.loads((records/"metadata.json").read_bytes())
    pkgs, pins, predictions = build(window)
    check(meta["scripts"] == {p: sha(HERE/p) for p in ("binding.py", "exercise.py", "selector.rs")}
          and meta["snapshot"] == old.SNAP and meta["source"] == old.source_id()
          and meta["support"] == h(support()).hex() and meta["pins"] == h(compact(pins)).hex(),
          "pinned public inputs")
    check(meta["rustc"].startswith("rustc 1.95.0 ") and meta["nice"] == 10 and meta["jobs"] == 1
          and set(meta["linked"]) == set(old.LIBS) and
          all(len(bytes.fromhex(x)) == 32 for x in [meta["binary"], *meta["linked"].values()]),
          "build profile")
    if work:
        check(sha(work/"selector") == meta["binary"] and sha(work/"support.rs") == meta["support"]
              and sha(work/"pins.json") == meta["pins"] and
              sha(work/"selector.rs") == meta["scripts"]["selector.rs"], "original build")
        check({k: sha(v) for k, v in old.libraries((cached or work).resolve()).items()} ==
              meta["linked"], "direct libraries")
    check(sorted(meta["records"]) == ["cycle-1.json", "cycle-2.json"], "capture set")
    result = dict(status="PASS", artifacts={a: b["correct"] for a, b in zip(ARMS, predictions, strict=True)},
                  filesystem=meta["filesystem"], pin_json=len(compact(pins)), cycles=[])
    issued, histories, totals, timings = set(), [], Counter(), defaultdict(list)
    for i, order in enumerate(STEPS, 1):
        name = f"cycle-{i}.json"
        check(sha(records/name) == meta["records"][name], "capture digest")
        trial = json.loads((records/name).read_bytes())
        known, stages, trace = [], [], []
        for j, (row, pkg) in enumerate(zip(trial["received"], pkgs, strict=True)):
            cost = transfer(row, j, pkg, known, issued)
            known += pkg["files"]
            stages.append(cost)
            totals.update({f: cost[f] for f in ("tcp", "requests", "payload", "wire")})
        cache = inventory(known)
        check(cache == [18541, 8, 11], "shared four-version cache")
        owners = [p["owner"] for p in pkgs]
        catalog = trial["catalog"]
        visits = [dict(result=evidence(p).hex(), scan=scan(p, 120)) for p in pins]
        floor = initial(pkgs[0]["meta"], pins[0])
        check(charge(catalog, dict(parent=owners[0], candidates=owners)) ==
              dict(cache=cache, floor=floor.hex(), visits=visits), "unselected candidate catalog")
        previous, snapshots = None, []
        totals.update(scans=4)
        for rev, (target, step) in enumerate(zip(order, trial["actions"], strict=True), 1):
            floor, clock = check_choice(step, pkgs, pins, predictions, rev, target, previous, floor, cache)
            check(step["cas_files"] == stages[-1]["files"] and step["store"] > 0, "local file counts")
            snapshots.append(floor)
            previous = target
            totals.update(scans=3, decisions=1, rollback=int(rev > 1 and target == 0),
                          reads=2, probes=8, refused=6, predictions=74)
            timings["read"].extend(clock)
            timings["decision"].append(step["decision"]["response"]["ns"])
            trace.append([ARMS[target], step["decision"]["input"], step["reads"][0]["input"], step["store"]])
        check(len(set(snapshots)) == 7 and trial["elapsed_ns"] > 0, "seven distinct revisions")
        histories.append(snapshots)
        result["cycles"].append(dict(transfers=stages, trace=trace, catalog_input=catalog["input"],
                                    initial_store=catalog["store"], elapsed_ns=trial["elapsed_ns"]))
    check(len(issued) == 16 and histories[0][0] == histories[1][0] and
          all(a != b for a, b in zip(histories[0][1:], histories[1][1:], strict=True)),
          "separate documents and diverging journal histories")
    result.update(totals=totals, ms={name: [round(f(seq)/1e6, 3) for f in (min, median, max)]
                                    for name, seq in timings.items()})
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--window", type=Path, default=WINDOW)
    p.add_argument("--records", type=Path, default=HERE/"records")
    p.add_argument("--work", type=Path)
    p.add_argument("--cached", type=Path)
    args = p.parse_args()
    print(compact(verify(args.records, args.window, args.work, args.cached)).decode())
