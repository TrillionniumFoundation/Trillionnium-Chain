"""Rebuild public qualifications, ledgers, journal transitions and every callback."""
import argparse
from collections import Counter
from hashlib import sha512
import json
from pathlib import Path

from delivery import (KIT, SCRIPTS, HERE, assemble_inputs, inputs, sources, check,
                      compact, h, old, prev, sha)

ref = prev.reference
FULL = [1, 19708, 6]
ZERO = [0, 0, 0]
TIMELINE = ((121, 0, "decide"), (122, 0, "read"), (123, 1, "decide"),
            (123, 0, "read"), (124, 1, "decide"), (124, 1, "read"),
            (125, 1, "read"), (126, 1, "read"), (127, 0, "decide"),
            (128, 0, "read"), (140, 0, "read"))


def validate_screen(screen, kit):
    check(screen["matrix"] == kit["matrix"] and screen["eligible"] == kit["eligible"], "screen")
    reviews = {k: {f: kit["matrix"][k][f] for f in ("digest", "artifact", "grade")}
               for k in kit["models"]}
    check(screen["review"] == reviews and screen["input"] == len(compact(dict(models=kit["models"])))
          and screen["elapsed_ns"] > 0, "native ILM3 review of all distinct models")
    children = {}
    for row in screen["matrix"].values():
        if row["role"] != "child":
            continue
        check(row["score"] == 666666 and row["correct"][-1] == 18, "equal current scores")
        children[row["identity"]] = row
    check(len(children) == 6, "independent child identifiers")
    selected = {}
    for threshold in ((0, 0), (1, 0), (0, 1), (1, 1), (6, 8), (7, 8), (6, 9)):
        # Zero means omit this panel, not accept tied logits.
        selected[str(threshold)] = sorted(k for k, v in children.items()
                                          if all(not n or r[3] >= n
                                                 for n, r in zip(threshold, v["grade"], strict=True)))
    check([len(v) for v in selected.values()] == [6, 1, 2, 1, 1, 0, 0], "threshold comparison")
    return selected


def transport(rows, items):
    first, last = items
    env = dict(owner=first["owner"], files=first["files"][4:])
    prior, full = [], Counter()
    stages = []
    for i, (row, pkg, slots) in enumerate(zip(rows, [env, first, last],
                                              [[0, 1], list(range(4)), [0]], strict=True)):
        files, ports, tx, rx, volume = pkg["files"], [], 0, 0, 0
        present = {h(f["data"]) for f in prior}
        check(slots == [s for s, f in enumerate(files) if h(f["data"]) not in present], "cold objects")
        receipt = row["receipt"]
        k = len(slots)
        inventory = 1 if i == 0 else k
        for slot, server in zip(slots, row["sources"], strict=True):
            f, ready = files[slot], server["ready"]
            port = ready["port"]
            check(ready["slot"] == slot and ready["id"] == f["key"].hex() and
                  ready["cache"] == ref.inventory([f], files) and 0 < port <= 65535
                  and port not in ports, "one distinct payload per supplier")
            ports.append(port)
            payload = len(f["data"])
            size = payload+9+10*inventory
            check(size <= 8192 and inventory+2 <= 8 and
                  server["ledger"] == [1, 1, 0, inventory+2, inventory+1, size], "service and EOF")
            check(server["input"] == len(compact(old.source_input(files, slot))), "provisioning")
            if not i:
                r = receipt["reports"][slot]
                check([r["port"], r["transport"]] == [port, [1, 2, size, 0, 1, payload, 0]]
                      and 0 < r["ns"] < 10_000_000_000, "separate session")
            full.update(provider_input=server["input"])
            tx += 43*inventory+37
            rx += size
            volume += payload
        check(row["input"] == len(compact(dict(owner=pkg["owner"], ports=ports))), "receiver input")
        check(receipt["cache"] == [ref.inventory(prior), ref.inventory(prior, files),
                                   ref.inventory(prior+files)], "CAS accounting")
        if i:
            check(receipt["readback"] == [6, 19708, 6] and receipt["suppliers"] == sorted(ports)
                  and k*(k+1) <= 40 and rx <= 16384 and
                  receipt["transport"] == [k, k*(k+1), rx, 6-k, k, volume, 0], "complete version")
            a, b, c = receipt["ns"]
            check(0 < a < b <= c < 15_000_000_000 and b-a < 10_000_000_000, "bounded version")
        else:
            a, b = receipt["ns"]
            check(len(receipt["reports"]) == 2 and
                  0 < a < a+sum(r["ns"] for r in receipt["reports"]) <= b, "bounded sessions")
        stage = dict(tcp=k, requests=k*(inventory+1), payload=volume, rx=rx, tx=tx, wire=tx+rx)
        stages.append(stage)
        full.update(stage, receiver_input=row["input"])
        prior += files
    check(ref.inventory(prior) == [24532, 7, 10] and full["wire"] == 22627, "combined transport")
    return stages, full, ref.inventory(prior)


def timeline(data, kit, items, cache):
    owners = [item["owner"] for item in items]
    pins = [owner["pins"] for owner in owners]
    rosters, grants = data["roster"], data["grants"]
    table = [[(120, 140, False)], [(120, 123, False), (124, 136, False), (126, 136, True)]]
    commands, seen = [], set()

    def count(name, obj, line=0):
        commands.append([name, len(compact(obj))+line])

    def record(digest):
        check(len(bytes.fromhex(digest)) == 32 and digest not in seen, "distinct public records")
        seen.add(digest)

    for owner, key in zip(owners, rosters, strict=True):
        check(key[0] == 2047, "roster size")
        count("init", dict(owner=owner), 1)
        record(key[1])
    for events, messages in zip(table, grants, strict=True):
        for seq, (expected, grant) in enumerate(zip(events, messages, strict=True), 1):
            check(grant[:-1] == [seq, *expected, 3573], "CPV4 sequence and lifetime")
            record(grant[-1])
            if seq == 1:
                count("issue", dict(now=expected[0], until=expected[1], withdrawn=expected[2]), 1)
    check(data["documents"] == 2*2047+4*3573 and len(bytes.fromhex(data["cas_hash"])) == 32
          and min(data["adoption"], data["cas_files"], data["elapsed_ns"]) > 0, "storage receipts")
    floor = ref.initial(items[0]["meta"], pins[0])
    count("catalog", dict(parent=owners[0], candidates=owners))
    visits = [dict(scan=[k+1, 120, *FULL], result=ref.evidence(p).hex()) for k, p in enumerate(pins)]
    check(data["catalog"] == dict(cache=cache, floor=floor.hex(), visits=visits), "catalog")
    counts = Counter(checks=2, scans=2)
    selected, revision, emitted = None, 0, 1
    for (now, slot, op), entry in zip(TIMELINE, data["log"], strict=True):
        seq = sum(t <= now for t, _, _ in table[slot])
        start, end, retired = table[slot][seq-1]
        status = "lifetime" if not start <= now < end else "withdrawn" if retired else "current"
        ok = status == "current"
        if slot == 1 and seq > emitted:
            check(now == start and seq == emitted+1, "issue in order")
            count("issue", dict(now=now, until=end, withdrawn=retired), 1)
            emitted += 1
        tag = grants[slot][seq-1][-1]
        panel = kit["panels"][pins[slot]["anchor"]["name"]]
        answer = None
        if op == "read":
            check(selected == slot, "read selected only")
            doc = dict(parent=owners[0], chosen=owners[slot], floor=floor.hex())
            if ok:
                answer = panel
                counts.update(reads=1, child_reads=slot)
        else:
            doc = prev.decision(owners[0], owners[slot], revision+1, floor.hex())
            body = compact([KIT, doc["review"], seq, now, tag])
            doc.update(review=sha512(b"local-joint-review-v1\0"+body).hexdigest(),
                       request=h(b"local-joint-request-v1\0"+body).hex())
            if ok:
                revision += 1
                selected = slot
                floor, proof = ref.transition(floor, revision, doc, pins[slot])
                answer = [floor.hex(), proof.hex(), panel if slot else None]
                counts.update(decisions=1, child_previews=slot)
        count(op, dict(doc, sequence=seq, roster=rosters[slot][1], statement=tag, now=now))
        expected = dict(status=status, usage=FULL if ok else ZERO, revision=revision, cache=cache, value=answer)
        check(entry == [now, slot, op, seq, expected], f"owner and callback at {now} {op}")
        counts.update(checks=1, scans=int(ok), lifetime=int(status == "lifetime"), withdrawn=int(retired))
    check(revision == 3 and selected == 0 and counts["scans"] == 10 and counts["checks"] == 13
          and counts["child_reads"] == 2, "terminal selection")
    check([r[:2] for r in data["commands"]] == commands and
          all(n > 0 for _, _, n in data["commands"]) and
          sum(n for _, _, n in data["commands"]) < data["elapsed_ns"], "local clocks and inputs")
    counts.update(owner_input=sum(size for _, size in commands), documents=data["documents"],
                  reserved_payload_bytes=counts["scans"]*FULL[1], reserved_chunks=counts["scans"]*FULL[2])
    return counts


def audit(record_dir, kit_path, work, cached, kit):
    items = assemble_inputs(kit)
    meta = json.loads((record_dir/"metadata.json").read_bytes())
    helper = sources(kit, items)
    check(meta["source"] == old.source_id() and meta["snapshot"] == old.SNAP and
          meta["support"] == {name: h(raw).hex() for name, raw in helper.items()}
          and meta["kit"] == KIT and meta["jobs"] == 1 and meta["nice"] == 10
          and meta["scripts"] == {p: sha(HERE/p) for p in SCRIPTS}, "source inventory")
    check(meta["rustc"].startswith("rustc 1.95.0 ") and set(meta["linked"]) == set(old.LIBS)
          and all(len(bytes.fromhex(k)) == 32 for k in [meta["binary"], *meta["linked"].values()]),
          "build receipt")
    if work:
        check(meta["binary"] == sha(work/"consumer") and all((work/k).read_bytes() == raw
              for k, raw in helper.items()), "local compiled code")
        check(meta["linked"] == {k: sha(p) for k, p in old.libraries((cached or work).resolve()).items()},
              "linked libraries")
    check(meta["records"] == {name: sha(record_dir/name) for name in ("screen.json", "delivery.json")},
          "records")
    screen, data = [json.loads((record_dir/f"{name}.json").read_bytes()) for name in ("screen", "delivery")]
    selection = validate_screen(screen, kit)
    stages, total, cache = transport(data["deliveries"], items)
    access = timeline(data, kit, items, cache)
    widths = [[len(p["meta"]), len(bytes.fromhex(p["owner"]["content"])),
               len(bytes.fromhex(p["owner"]["parent"] or ""))] for p in items]
    return dict(status="PASS", threshold_sets=selection, wire_stages=stages, combined=total, access=access,
                cache=cache, metadata=widths, source_reviews=9, observed_histories=6,
                input_mode="reconstructed" if not kit_path else "pinned", linked_checked=bool(work))


def compare(left, right):
    def pair(name):
        return [json.loads((d/(name+".json")).read_bytes()) for d in (left, right)]

    def fingerprints(data):
        tags = [p[1] for p in data["roster"]]+[g[-1] for grants in data["grants"] for g in grants]
        decisions = [e["value"][0] for _, _, op, _, e in data["log"]
                     if op == "decide" and e["status"] == "current"]
        return set(tags), decisions

    meta, other = pair("metadata")
    for k in ("support", "linked", "kit", "scripts", "source", "rustc"):
        check(meta[k] == other[k], "repeat "+k)
    a, b = pair("delivery")
    first, second = fingerprints(a), fingerprints(b)
    check(a["catalog"] == b["catalog"] and not first[0] & second[0], "same catalog and fresh issuances")
    check(all(x != y for x, y in zip(first[1], second[1], strict=True)), "grant-bound journal")
    return dict(timeline_ns=[d["elapsed_ns"] for d in (a, b)],
                reviews_ns=[d["elapsed_ns"] for d in pair("screen")],
                common_main_cas_digest=a["cas_hash"] == b["cas_hash"],
                distinct_public_documents=len(first[0] | second[0]), distinct_decision_pairs=len(first[1]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    p.add_argument("--work", type=Path)
    p.add_argument("--kit", type=Path)
    p.add_argument("--cached", type=Path)
    p.add_argument("--compare", type=Path)
    p.add_argument("--other-work", type=Path)
    args = p.parse_args()
    kit = inputs(args.kit)
    result = audit(args.records, args.kit, args.work, args.cached, kit)
    if args.compare:
        check(bool(args.work) == bool(args.other_work), "both or neither build")
        second = audit(args.compare, args.kit, args.other_work, args.cached, kit)
        check(second == result, "same admission, transport and reservation totals")
        result["comparison"] = compare(args.records, args.compare)
    print(compact(result).decode())
