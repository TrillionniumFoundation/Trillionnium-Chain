"""Reconstruct the two retention rosters, every CSP1 and every balance independently."""
import argparse
import base64
import json
from pathlib import Path
import zlib

from joint import HERE, Q, inputs, provenance, support, sha, require
from fixture import cases, arguments, coded, g
from oracle import cache
from verify_costs import NATIVE, h, field, num, little, task_id, reconstruct, label


def trials(args):
    path = args.records
    meta = json.loads((path/"metadata.json").read_bytes())
    require(meta["baseline"] == NATIVE and not meta["smoke"] and meta["rustc"].startswith("rustc 1.95.0 ")
            and meta["files"] == {key: sha((HERE/key).read_bytes()) for key in ("joint.py", "joint.rs")},
            "pinned candidate and driver")
    if args.candidate:
        for k, v in provenance(args.candidate).items():
            require(meta[k] == v, "owner sources")
        require(meta["helpers"] == {n: sha(v) for n, v in support(args.candidate).items()}, "test helpers")
        cfg = json.loads((args.candidate/"config/pon/ledger-v1.json").read_bytes())
        dev = json.loads((args.candidate/"config/pon/devnet-v1.json").read_bytes())
        require([(r["tag"], r["base_fee_units"], r["fixed_payload_bytes"])
                 for r in cfg["commands"] if r["tag"] in (1, 2, 4, 5)] ==
                [(1, 100, 40), (2, 180, 80), (4, 120, 64), (5, 120, 64)] and
                dev["byte_fee_units"] == 1, "fee profile")
    if args.deps:
        for n, v in meta["deps"].items():
            require(Path(n).name == n and sha((args.deps/n).read_bytes()) == v, "library")
    if args.work:
        require(meta["binary"] == sha((args.work/"observe").read_bytes()), "binary")
        for n, v in meta["helpers"].items():
            require(Path(n).name == n and sha((args.work/n).read_bytes()) == v, "compiled inputs")

    policies = ("six", "four", "mixed")
    sections = ("initial", "overlap", "continuity", "final")
    require(set(meta["trials"]) == {f"{k}-{n}.txt" for k in policies for n in sections}, "record set")
    for kind in policies:
        full = {}
        for phase in sections:
            name = f"{kind}-{phase}.txt"
            blob = (path/name).read_bytes()
            require(sha(blob) == meta["trials"][name], name)
            data = json.loads(zlib.decompress(base64.b64decode(blob.strip(), validate=True)))
            require(not set(data).intersection(full), "phase uniqueness")
            full.update(data)
        # Restore the original rows from lossless value tables.
        require(set(full) == {"fund", "store", "old", "partial", "resume", "both", "switch",
                              "new", "last", "finish", "reopen"}, "phase coverage")
        for field, phase, key in (("sync", "store", "effects"), ("budgets", "partial", "journals")):
            entries = full[phase].pop(key)
            used = set()
            for value in full.values():
                source = value if field == "sync" else value.get("ledger", {})
                if field in source:
                    used.update(source[field])
                    source[field] = [entries[i] for i in source[field]]
            require(used == set(range(len(entries))), "all rows referenced")
        yield kind, full


def renewed(chain, jobs, pins, width):
    roster = [label(10+s)+bytes.fromhex(identity)+label(30+s)+label(40+s)+label(50+s)+bytes.fromhex(identity)
              for s, identity in enumerate(chain["parties"])]
    stores = [h(b"trnm.cell-rs46-provider-store.v1\0"+num(8, 8)+item) for item in roster]
    contracts = []
    for j, ((mid, position, raw), pin) in enumerate(zip(jobs, pins, strict=True)):
        key, ids, size = coded((mid, position, raw))
        require((key, ids, size) == (pin["code"], pin["ids"], pin["wire"]), "independent codeword")
        ctx = bytes.fromhex(pin["raw"])[4:]
        context = ctx[:1+ctx[0]+160]
        binding = mid+num(position, 4)+num(len(raw), 4)+h(raw)
        crc = b"CRC1"+binding+bytes.fromhex("".join(ids))
        limits = num(98, 8)+num(110, 8)+num(2*size, 8)
        for s, identity in enumerate(stores[:width]):
            # Per-slot codeword pin and old derivation checked by reconstruct().
            w = size-81
            padding = raw.ljust(4*w, b"\0")
            if s < 4:
                stripe = padding[s*w:(s+1)*w]
            else:
                from fixture import multiply
                coef = ((27, 28, 18, 20), (28, 27, 20, 18))[s-4]
                stripe = bytes(multiply(coef[0], padding[x]) ^ multiply(coef[1], padding[x+w]) ^
                               multiply(coef[2], padding[x+2*w]) ^ multiply(coef[3], padding[x+3*w])
                               for x in range(w))
            wire = b"CRS1"+binding+bytes([s])+num(w, 4)+stripe
            require(h(b"trnm.cell-rs46-shard.v1\0"+wire).hex() == ids[s], "renewal wire")
            physical = (b"TCM1"+context+num(size, 8)+h(wire)+num(1 << 22, 4)+num(1, 4)+num(size, 4)+h(wire))
            physical_id = h(b"trnm.cell-manifest.v1\0"+physical)
            claim = bytes([8, j*width+s])+label(8)[2:]
            desc = (b"CSP1"+label(70+j)+identity+num(8, 8)+claim+limits+bytes([s])+crc
                    +b"".join(roster)+field(physical))
            op = h(b"trnm.cell-rs46-provider-slot.v1\0"+desc)
            subject = h(b"trnm.cell-retention-contract.v1\0"+identity+op+claim+physical_id+limits+b"\0")
            contracts.append([j, s, op.hex(), identity.hex(), ids[s], subject.hex(),
                              size, (size+4095)//4096*4096, 53248, size, 0])
    return contracts


def reserve(chain, i, slot, face):
    if i < 48:
        return task_id(chain, i, face)
    tag = b"task-instance-v3"
    inputs = [bytes.fromhex(chain[n]) for n in ("network", "parameters", "sponsor")]
    inputs += [little(i+5), bytes.fromhex(chain["parties"][slot]), little(face), little(130+slot)]
    return h(b"TRNM-PON1\0"+little(len(tag), 2)+tag+b"".join(little(len(p), 4)+p for p in inputs)).hex()


def ledger(r, seq, tasks, faces, sizes, closed, paid):
    require(r["sequence"] == seq and r["source_count"] == r["claim_count"] == len(tasks)
            and not any(r[k] for k in ("authorizes_native_payment", "current_branch_payment_finality",
                                       "physical_capacity_verified_by_this_adapter", "production_activation")),
            "journal scope")
    for i, (t, b) in enumerate(zip(tasks, r["budgets"], strict=True)):
        w, a = sizes[i], faces[i]
        v = [w, w*(12 if i >= 48 else 80), 0, 0]
        require(b == dict(budget=label(160+i).hex(), cap=a, source="task:"+t, lane="Storage",
                          committed_units=a, unallocated_units=0, resource_cap=v, resource_charge=v,
                          historically_observed_beneficiary_credit=a if i < paid else 0,
                          historically_observed_native_gross_debit=a if i < paid else 0,
                          pending_effects=0, closed=closed), "budget row")


def reads(data, width, tips):
    table = cases()
    proof = arguments(table)["proof"]
    versions = sorted(bytes.fromhex(x["pins"]["version"]) for x in table.values())
    manifests = {m[0]:m[-1] for x in table.values() for m in x["pins"]["members"]}
    actual = cache(82040, 8, manifests.values())
    schedule = {"old": [(7, h) for h in range(20, 98)], "partial": [],
                "resume": [(7, 98), (8, 98)], "both": [(7, 99), (8, 99)],
                "switch": [(8, h) for h in range(100, 104)], "new": [(8, h) for h in range(104, 109)],
                "last": [(8, 109)], "finish": [], "reopen": []}
    for phase, expected in schedule.items():
        for (epoch, height), row in zip(expected, data[phase]["loads"], strict=True):
            n, lo, hi = (6, 20, 100) if epoch == 7 else (width, 98, 110)
            require(lo <= height < hi, "term")
            roster = g(b"RetainedVersions/v1", num(epoch, 8), num(2, 2),
                       b"".join(x+num(lo, 8)+num(hi, 8) for x in versions))
            pin = [epoch, height, roster.hex(), proof["commitment"], 2, 14, 131312]
            if epoch == 7:
                require(pin[2] == proof["retained"], "earlier retained set")
            tip = tips.setdefault(height, row[2])
            require(row == [epoch, height, tip, 8*n, 82040, (6-n)*8, 8, 21159*n,
                            208994, 164080, 8, 7, actual[0], pin], "complete read and budget")


def audit(kind, d, jobs, pins):
    width = 6 if kind == "six" else 4
    chain, stored = d["fund"], d["store"]
    old = reconstruct(jobs, pins, chain["parties"])
    contracts = old+renewed(chain, jobs, pins, width)
    n, half = len(contracts), 48+4*width
    require(n == 48+8*width and len({c[2] for c in contracts}) == n and
            len({c[3] for c in contracts}) == 6+width, "provider and operation generations")
    coll = [c[7] for c in contracts]
    faces = [1231 if w == 8192 else 615 for w in coll]
    tasks = [reserve(chain, i, c[1], faces[i]) for i, c in enumerate(contracts)]
    require(chain["tasks"] == tasks[:48] and d["old"]["tasks"] == tasks and
            len(set(tasks)) == n and d["resume"]["subjects"] == [c[5] for c in contracts],
            "tasks, beneficiaries and exact subject binding")
    for i, (row, c) in enumerate(zip(stored["rows"], old, strict=True)):
        require(row == c+[c[7], 80*c[7], faces[i], "New"], "initial ACK")
    expected_sync = {"old": (0, 48, 48), "partial": (0, half, 48), "resume": (0, n, half),
                     "both": (0, n, n), "switch": (48, n, n), "new": (48, n, n),
                     "last": (48, n, n), "finish": (0, 0, 0), "reopen": (0, 0, 0)}
    done = 0
    for phase, (begin, end, cut) in expected_sync.items():
        for i, row in zip(range(begin, end), d[phase]["sync"], strict=True):
            done += int(i < cut)
            require(row == [i]+contracts[i][2:]+[faces[i], "Done" if i < cut else "New"],
                    phase+" physical read and re-observed funding")
    retired = [[i, c[7], c[6], 0] for i, c in enumerate(contracts)]
    for phase in expected_sync:
        require(d[phase]["retired"] == {"switch": retired[:48], "finish": retired[48:],
                                         "reopen": retired}.get(phase, []), "retirement")
    paid = 48 if kind == "mixed" else n
    txs = d["finish"]["transactions"]
    require(d["reopen"]["transactions"] == txs and len(txs) == paid and
            len({x for t in txs for x in t[2:]}) == 2*paid and
            all(len(bytes.fromhex(x)) == 32 for t in txs for x in t[2:]), "payment pairs")
    heights, fees = {}, 0
    tips = {}
    by_height = {}
    for ix, tx in enumerate(txs):
        height = 101+ix//6 if ix < 48 else 111+(ix-48)//width
        require(tx[:2] == [ix, height], "receipt position")
        by_height.setdefault(height, []).append(ix)
    blocks = {i+1: block for i, block in enumerate(chain["blocks"])}
    require(set(blocks) == set(range(1, 21)), "opening heights")
    for phase, lo, hi in (("old", 82, 99), ("switch", 101, 105), ("new", 105, 110),
                          ("last", 110, 111), ("finish", 111, 141)):
        blocks.update(dict(zip(range(lo, hi), d[phase]["blocks"], strict=True)))
    balance = [10_000_000]*3+[0]*4
    for height in range(1, 141):
        old_funds = balance[0]
        count = 0
        if height <= 12 or 82 <= height <= 93:
            start = (height-1)*4 if height <= 12 else 48+4*(height-82)
            batch = faces[start:start+4]
            count = len(batch)
            balance[0] -= sum(batch)+419*count
            fees += 419*count
        elif height == 13:
            count = 4
            balance[0] -= (4096+299)*count
            balance[3:] = [4096]*count
            fees += 299*count
        for i in by_height.get(height, []):
            balance[0] -= 343
            balance[contracts[i][1]+1] += faces[i]-343
            fees += 686
            count += 2
        if kind == "mixed" and 130 <= height < 130+width:
            balance[0] += sum(faces[48+height-130::width])
        if height in blocks:
            row = blocks[height]
            tips[height] = row[-1]
            if height < 21:
                require(row[:-1] == [height, count, (199 if height == 13 else 239)*count,
                                      old_funds, balance[0], min(53, height*4+1)], "initial funding")
            else:
                require(row[:-1] == [height, count, balance], "subsequent balances")
        heights[height] = balance[:]
    require(stored["tip"] == tips[20] and stored["balance"] == heights[20][0]
            and stored["height"] == 20, "initial store")
    reads(d, width, tips)
    require(len(set(tips.values())) == len(tips) == 140 and
            all(len(bytes.fromhex(x)) == 32 for x in tips.values()), "all distinct tips")
    # Account for newly funded Tasks before physical admission, retired claims
    # before settlement, and zero-remaining Task rows before clock expiry.
    ledger(stored["ledger"], 192, tasks[:48], faces, coll, False, 0)
    first = [20, tips[20], heights[20], 48, 48000, 192, 48, [48000, 0, 0, 0, 319488, 25559040]]
    phases = [("old", 98, 48, 0, 0), ("partial", 98, half, 0, 0),
              ("resume", 99, n, 0, 0), ("both", 100, n, 0, 0),
              ("switch", 104, n, 48, 24), ("new", 109, n, 48, 48),
              ("last", 110, n, 48, 48), ("finish", 140, n, n, paid), ("reopen", 140, n, n, paid)]
    for phase, height, size, inactive, settled in phases:
        r = d[phase]
        closed = height == 140
        gross = sum(faces[:settled])
        seq = size*4+inactive+settled+int(closed)*n
        byte_blocks = sum(v*(80 if i < 48 else 12) for i, v in enumerate(coll[:size]))
        totals = [sum(faces[:size]), gross, gross, 0, sum(coll[:size]), byte_blocks]
        rows = [0, 0] if closed else [n, sum(faces)-gross]
        point = [height, tips[height], heights[height], *rows, seq, size, totals]
        require(r["start"] == first and r["end"] == point, "cold reconciliation "+phase)
        first = point
        if phase != "old":
            ledger(r["ledger"], seq, tasks[:size], faces, coll, closed, settled)
        if settled:
            observed = [[txs[i][3], height, tips[height], faces[i], faces[i]] for i in range(settled)]
            require(r["observed"] == observed, "reobserved native payments "+phase)
    require(sum(balance)+fees == 30_000_000 and fees == n*419+4*299+paid*686,
            "aggregate monetary conservation")
    require(d["resume"]["ledger"] == d["both"]["ledger"] and
            d["finish"]["ledger"] == d["reopen"]["ledger"], "cold identical M12 journal")
    billed = sum(coll)
    print(kind, "readbacks 92, repeated ACKs", done, "peak arena", billed,
          "byte-blocks", byte_blocks, "gross", gross, "refund", sum(faces)-gross,
          "fees", fees, "balances", balance)
    return chain["network"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    for name in ("candidate", "deps", "work"):
        p.add_argument("--"+name, type=Path)
    jobs, pins = inputs()
    result = {audit(k, row, jobs, pins) for k, row in trials(p.parse_args())}
    require(len(result) == 3, "three distinct local development networks")
    print("PASS 276 complete retained-set reads, 256 new obligations and 224 historical Task payments")
