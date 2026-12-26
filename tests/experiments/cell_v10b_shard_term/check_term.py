"""Reconcile every observed service height, arena, Task ID, ledger and development balance."""
import argparse
import base64
import json
from pathlib import Path
import zlib

from term import HERE, Q, inputs, provenance, support, sha, require
from verify_costs import NATIVE, h, field, num, little, task_id, reconstruct, label


def trials(args):
    path = args.records
    meta = json.loads((path/"metadata.json").read_bytes())
    require(meta["baseline"] == NATIVE and not meta["smoke"] and meta["rustc"].startswith("rustc 1.95.0 ")
            and meta["files"] == {key: sha((HERE/key).read_bytes()) for key in ("term.py", "term.rs")},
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
    for kind in ("settle", "lapse"):
        full = {}
        for phase in ("initial", "service", "final"):
            name = f"{kind}-{phase}.txt"
            blob = (path/name).read_bytes()
            require(sha(blob) == meta["trials"][name], name)
            full.update(json.loads(zlib.decompress(base64.b64decode(blob.strip(), validate=True))))
        yield kind, full


def renewal(chain, pin, raw):
    tag = b"task-instance-v3"
    inputs = [bytes.fromhex(chain[n]) for n in ("network", "parameters", "sponsor")]
    inputs += [little(53), bytes.fromhex(chain["parties"][0]), little(1231), little(130)]
    task = h(b"TRNM-PON1\0"+little(len(tag), 2)+tag+b"".join(little(len(p), 4)+p for p in inputs))
    roster = [label(10+s)+bytes.fromhex(identity)+label(30+s)+label(40+s)+label(50+s)+bytes.fromhex(identity)
              for s, identity in enumerate(chain["parties"])]
    identity = h(b"trnm.cell-rs46-provider-store.v1\0"+num(8, 8)+roster[0])
    binding = bytes.fromhex(pin["manifest"])+num(0, 4)+num(len(raw), 4)+h(raw)
    crc = b"CRC1"+binding+bytes.fromhex("".join(pin["ids"]))
    wire = b"CRS1"+binding+b"\0"+num(4096, 4)+raw[:4096]
    ctx = bytes.fromhex(pin["raw"])[4:]
    physical = (b"TCM1"+ctx[:1+ctx[0]+160]+num(4177, 8)+h(wire)
                +num(1 << 22, 4)+num(1, 4)+num(4177, 4)+h(wire))
    mid = h(b"trnm.cell-manifest.v1\0"+physical)
    span = num(100, 8)+num(110, 8)+num(8354, 8)
    desc = b"CSP1"+label(71)+identity+num(8, 8)+label(148)+span+b"\0"+crc+b"".join(roster)+field(physical)
    op = h(b"trnm.cell-rs46-provider-slot.v1\0"+desc)
    subject = h(b"trnm.cell-retention-contract.v1\0"+identity+op+label(148)+mid+span+b"\0")
    return task.hex(), identity.hex(), op.hex(), subject.hex()


def journal(r, seq, tasks, faces, sizes, closed, paid):
    require(r["sequence"] == seq and r["source_count"] == r["claim_count"] == len(tasks)
            and not any(r[k] for k in ("authorizes_native_payment", "current_branch_payment_finality",
                                       "physical_capacity_verified_by_this_adapter", "production_activation")),
            "journal scope")
    for i, (t, a, w, b) in enumerate(zip(tasks, faces, sizes, r["budgets"], strict=True)):
        v = [w, w*(10 if i == 48 else 80), 0, 0]
        require(b == dict(budget=label(160+i).hex(), cap=a, source="task:"+t, lane="Storage",
                          committed_units=a, unallocated_units=0, resource_cap=v, resource_charge=v,
                          historically_observed_beneficiary_credit=a if paid else 0,
                          historically_observed_native_gross_debit=a if paid else 0,
                          pending_effects=0, closed=closed), "complete budget record")


def audit(kind, run, jobs, pins):
    paid = kind == "settle"
    chain, stored, live, outcome, final = [run[k] for k in ("fund", "store", "term", "finish", "reopen")]
    contracts = reconstruct(jobs, pins, chain["parties"])
    sizes = [row[7] for row in contracts]
    faces = [1231 if w == 8192 else 615 for w in sizes]
    tasks = [task_id(chain, i, face) for i, face in enumerate(faces)]
    require(chain["tasks"] == tasks and len(set(tasks)) == 48 and sum(faces) == 48000, "funded tasks")
    sponsor = 10_000_000
    require(len(chain["blocks"]) == 20, "funding window")
    for hgt, block in enumerate(chain["blocks"], 1):
        a = (hgt-1)*4
        amount = faces[a:a+4]
        old = sponsor
        if hgt == 13:
            sponsor -= 4*(4096+299)
            count, length = 4, 4*199
        else:
            sponsor -= sum(amount)+419*len(amount)
            count, length = len(amount), 239*len(amount)
        require(block[:-1] == [hgt, count, length, old, sponsor, min(53, hgt*4+1)], "funding balances")
    require(sponsor == stored["balance"] == 9_914_308 and
            chain["blocks"][-1][-1] == stored["tip"] == live["term"][0][-1], "continuity")
    for row, c, face in zip(stored["rows"], contracts, faces, strict=True):
        require(row == c+[c[7], 80*c[7], face, "New"], "original physical observation")
    journal(stored["ledger"], 192, tasks, faces, sizes, False, False)
    starting = [sponsor, 10_000_000, 10_000_000, 4096, 4096, 4096, 4096]
    require(live["before"] == starting, "service opening balances")
    replacement, store, op, effect = renewal(chain, pins[0], jobs[0][2])
    require((live["renewal_task"], live["new_store"], live["new_op"], live["new_cost"]) ==
            (replacement, store, op, 239) and live["subjects"] == [c[5] for c in contracts]+[effect],
            "distinct extension and all subjects")
    tasks.append(replacement)
    faces.append(1231)
    sizes.append(8192)
    for hgt, sample in zip(range(20, 100), live["term"], strict=True):
        require(sample[:-1] == [hgt, 48, 126954, 82040, 8, 126954, 208994], "original service reads")
    for hgt, sample in zip(range(100, 110), live["extended"], strict=True):
        require(sample[:-1] == [hgt, 4177], "single-slot extension")
    require(live["height"] == 110, "end of replacement")
    retired = [[i, 100, c[7], c[6], 0] for i, c in enumerate(contracts)]+[[48, 110, 8192, 4177, 0]]
    require(live["retired"] == retired and sorted(final["retired"]) ==
            [[i, aligned, initial, extra] for i, _, aligned, initial, extra in retired],
            "all retirements and reopens")
    journal(live["ledger"], 245, tasks, faces, sizes, False, False)
    balance = starting[:]
    balance[0] -= 1231+419
    require(live["end"] == outcome["before"] == balance, "separate new Task")
    txs = outcome["transactions"]
    require(len(txs) == 49*int(paid), "receipts and sponsor accepts")
    for hgt, sample in zip(range(111, 133), outcome["steps"], strict=True):
        count = 0
        if paid:
            for i in range(6*(hgt-111), min(49, 6*(hgt-110))):
                count += 2
                require(txs[i][:2] == [i, hgt], "receipt/accept height")
                balance[0] -= 343
                balance[1+i%6] += faces[i]-343
        elif 120 <= hgt <= 125:
            balance[0] += sum(faces[hgt-120:48:6])
        elif hgt == 130:
            balance[0] += 1231
        require(sample[:-1] == [hgt, count, balance], "per-height sponsor/provider movements")
    tip = outcome["steps"][-1][-1]
    blocks = [row[-1] for row in live["term"]+live["extended"]+outcome["steps"]]
    require(all(len(bytes.fromhex(x)) == 32 for x in blocks) and len(set(blocks)) == 112,
            "distinct sampled tips")
    require(outcome["end"] == final["end"] == balance and final["absent"] == 49, "closed escrow")
    journal(outcome["ledger"], 343 if paid else 294, tasks, faces, sizes, True, paid)
    require(outcome["ledger"] == final["ledger"] and outcome["payments"] == final["payments"],
            "idempotent reobservation")
    require(len({t for tx in txs for t in tx[2:]}) == 2*len(txs) and
            outcome["payments"] == [[tx[3], 132, tip, faces[i], faces[i]] for i, tx in enumerate(txs)],
            "payment identities at final observation")
    fees = 49*419+4*299+2*343*len(txs)
    require(sum(balance)+fees == 30_000_000, "sponsor and six providers net of fees")
    print(kind, "fees", fees, "gross", sum(faces) if paid else 0,
          "refund", 0 if paid else sum(faces), "final balances", balance)
    return chain["network"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    for name in ("candidate", "deps", "work"):
        p.add_argument("--"+name, type=Path)
    jobs, pins = inputs()
    result = {audit(k, row, jobs, pins) for k, row in trials(p.parse_args())}
    require(len(result) == 2, "separate development networks")
    print("PASS per chain 3840 original slot reads, 640 reconstructions, 10 new-slot reads, 49 retirements")
