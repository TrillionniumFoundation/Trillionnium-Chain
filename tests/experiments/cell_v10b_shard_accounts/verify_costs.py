"""Independent checks for native reservation accounting, resource floors and wire scope."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import zlib

from fund import HERE, CONTROL, FILES, ARTIFACTS, inputs, sha, require, provenance, check_projection
from fixture import h, num, field, multiply
from audit_shards import NATIVE

POLICIES = ("payload", "arena", "balanced")
TEST_FACE = 48000
PAGE = 4096
SPAN = 80


def observed(args):
    d = args.records
    m = json.loads((d/"metadata.json").read_bytes())
    require(m["baseline"] == NATIVE and not m["smoke"] and m["rustc"].startswith("rustc 1.95.0 ")
            and set(m["owner_sources"]) == set(FILES), "candidate receipt")
    require(m["files"] == {k: sha((HERE/k).read_bytes()) for k in ("settlement.rs", "fund.py")},
            "driver sources")
    if args.candidate:
        for k, v in provenance(args.candidate).items():
            require(m[k] == v, "owner source hashes")
        config = args.candidate/"config/pon"
        dev = json.loads((config/"devnet-v1.json").read_bytes())
        ledger = json.loads((config/"ledger-v1.json").read_bytes())
        task = next(r for r in ledger["commands"] if r["tag"] == 2)
        require(task["name"] == "reserve_task" and task["fixed_payload_bytes"] == 80 and
                task["base_fee_units"] == 180 and dev["byte_fee_units"] == 1 and
                dev["genesis_funding_units_per_account"] == 10_000_000 and
                dev["coin_atomic_unit"] == "test-unit-no-market-value", "development fee profile")
    require({n.split("-")[0] for n in m["deps"]} == {"lib"+n for n in ARTIFACTS}, "library set")
    if args.deps:
        for n, fingerprint in m["deps"].items():
            require(Path(n).name == n and sha((args.deps/n).read_bytes()) == fingerprint, "library")
    if args.work:
        require(sha((args.work/"observe").read_bytes()) == m["binary"] and
                sha((args.work/"development_fixture.rs").read_bytes()) == m["fixture"], "build artifacts")
    require(set(m["trials"]) == {p+".txt" for p in POLICIES}, "three policies")
    for policy in POLICIES:
        raw = (d/(policy+".txt")).read_bytes()
        require(sha(raw) == m["trials"][policy+".txt"], "record")
        yield policy, json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))


def control(controls):
    # Use observed TCP counters even though no earlier delivery is a native payment.
    totals = []
    for cohort in controls:
        row = next(r for r in cohort if r["mode"] == "zreuse")
        responses = queries = 0
        for label in ("child", "parent"):
            phase = row[label]
            part = phase["control"]
            control = part["receive"]["value"]["ledger"]
            require(control[5] == part["offer"]["owner"][5], "control responses")
            responses += control[5]
            queries += 37*control[0]+6
            fetches = phase["fetch"]["value"]["reports"]
            downloaded = sum(x[8] for x in fetches)
            require(downloaded == sum(x["owner"][5] for x in phase["sources"]), "data responses")
            responses += downloaded
            queries += sum(37*x[3]+6 for x in fetches)
        totals.append([responses, queries, row["base"]+64])
    require(totals == [[90393, 2794, 15834]]*5, "prior transport bill")
    return totals[0]


def little(v, n=8):
    return v.to_bytes(n, "little")


def task_id(chain, i, face):
    tag = b"task-instance-v3"
    parts = [bytes.fromhex(chain[n]) for n in ("network", "parameters", "sponsor")]
    parts += [little(i+1), bytes.fromhex(chain["parties"][i%6]), little(face), little(120+i%6)]
    preimage = b"TRNM-PON1\0"+little(len(tag), 2)+tag+b"".join(little(len(p), 4)+p for p in parts)
    return h(preimage).hex()


def label(i):
    return bytes([i])*32


def reconstruct(jobs, pins, identities):
    owners = [bytes.fromhex(identifier) for identifier in identities]
    roster = [label(10+i)+owners[i]+label(30+i)+label(40+i)+label(50+i)+owners[i]
              for i in range(6)]
    require(len(set(owners)) == 6, "unique development owners")
    stores = [h(b"trnm.cell-rs46-provider-store.v1\0"+num(7, 8)+member) for member in roster]
    expected = []
    for j, ((mid, part, raw), pin) in enumerate(zip(jobs, pins, strict=True)):
        context = bytes.fromhex(pin["raw"])[4:]
        context = context[:1+context[0]+160]
        k = (len(raw)+3)//4
        src = raw.ljust(k*4, b"\0")
        pieces = [src[k*q:k*(q+1)] for q in range(4)]
        for a, b, c, d in ((27, 28, 18, 20), (28, 27, 20, 18)):
            pieces.append(bytes(multiply(a, src[q]) ^ multiply(b, src[k+q]) ^
                                multiply(c, src[2*k+q]) ^ multiply(d, src[3*k+q]) for q in range(k)))
        tag = mid+num(part, 4)+num(len(raw), 4)+h(raw)
        crc = b"CRC1"+tag+bytes.fromhex("".join(pin["ids"]))
        require(h(b"trnm.cell-rs46-codeword.v1\0"+crc).hex() == pin["code"], "original codeword")
        for slot, stripe in enumerate(pieces):
            wire = b"CRS1"+tag+bytes([slot])+num(k, 4)+stripe
            w = len(wire)
            require(h(b"trnm.cell-rs46-shard.v1\0"+wire).hex() == pin["ids"][slot], "original shard")
            manifest = (b"TCM1"+context+num(w, 8)+h(wire)+num(1 << 22, 4)+num(1, 4)+num(w, 4)+h(wire))
            physical = h(b"trnm.cell-manifest.v1\0"+manifest)
            funding = label(100+6*j+slot)
            limits = num(20, 8)+num(100, 8)+num(2*w, 8)
            descriptor = (b"CSP1"+label(80+j)+stores[slot]+num(7, 8)+funding+limits+
                          bytes([slot])+crc+b"".join(roster)+field(manifest))
            op = h(b"trnm.cell-rs46-provider-slot.v1\0"+descriptor)
            effect = h(b"trnm.cell-retention-contract.v1\0"+stores[slot]+op+funding+physical+limits+b"\0")
            reservation = ((w+PAGE-1)//PAGE)*PAGE
            expected.append([j, slot, op.hex(), stores[slot].hex(), pin["ids"][slot],
                             effect.hex(), w, reservation, 13*PAGE, w, 0])
    return expected


def feasibility(caps):
    large, small = caps[2*PAGE], caps[PAGE]
    require((large, small) == (30, 18), "physical layout")
    feasible = [t for t in range(1, TEST_FACE//large+1)
                if large*t+small*((t+1)//2) <= TEST_FACE]
    require(max(feasible) == 1230 and large*1231+small*616 == TEST_FACE+18, "integer boundary")
    for extra in (0, 4, 5, 6):
        demand = 101892+4177*extra
        arena = 270336+8192*extra
        print("prior parent slots", extra, "payload", demand, "arena", arena,
              "projected setup fees", (42+extra)*419)


def audit(policy, r, contracts):
    chain = r["fund"]
    faces = [1000 if policy != "balanced" else 1231 if c[7] == 8192 else 615 for c in contracts]
    require(sum(faces) == TEST_FACE and len(chain["blocks"]) == 20, "fixed sponsor envelope")
    require([sum(faces[s::6]) for s in range(6)] == [8000]*6, "same per-provider escrow")
    tasks = [task_id(chain, i, f) for i, f in enumerate(faces)]
    require(len(set(tasks)) == 48 and tasks == chain["tasks"], "distinct native escrow IDs")
    tx = 4+32+32+8+8+8+1+2+80+64
    fee = tx+180
    balance = 10_000_000
    for hgt, block in enumerate(chain["blocks"], 1):
        begin = min(4*(hgt-1), 48)
        group = faces[begin:begin+4]
        last = balance
        balance -= sum(group)+len(group)*fee
        require(block[:-1] == [hgt, len(group), tx*len(group), last, balance, begin+len(group)+1]
                and len(bytes.fromhex(block[-1])) == 32, "height, amounts, fee and sequence")
    require(balance == 9_931_888, "exact sponsor balance")
    stored = r["store"]["ledger"]
    require(stored == r["reopen"]["ledger"] and stored["sequence"] == 192 and
            stored["source_count"] == stored["claim_count"] == 48 and
            not any(stored[n] for n in ("authorizes_native_payment", "current_branch_payment_finality",
                                        "physical_capacity_verified_by_this_adapter","production_activation")),
            "unmodified journal across cold reopen")
    for phase, replay in (("store", "New"), ("reopen", "Done")):
        result = r[phase]
        require(result["height"] == 20 and result["tip"] == chain["blocks"][-1][-1]
                and result["balance"] == balance, "active funding checkpoint")
        billed = 0
        for i, (c, face, row, budget) in enumerate(zip(contracts, faces, result["rows"],
                                                      stored["budgets"], strict=True)):
            bytes_held = c[6] if policy == "payload" else c[7]
            billed += bytes_held
            require(row == c+[bytes_held, bytes_held*SPAN, face, replay], "per-slot effect and readback")
            usage = [bytes_held, bytes_held*SPAN, 0, 0]
            require(budget == dict(budget=label(160+i).hex(), cap=face, closed=False, committed_units=face,
                                   historically_observed_beneficiary_credit=0,
                                   historically_observed_native_gross_debit=0, lane="Storage",
                                   pending_effects=0, resource_cap=usage, resource_charge=usage,
                                   source="task:"+tasks[i], unallocated_units=0),
                    "M12 Task, physical resources and zero payment")
    require(billed == (126954 if policy == "payload" else 319488), "resource totals")
    floor = min(face*8192//c[7] for face, c in zip(faces, contracts, strict=True))
    require(floor == (1230 if policy == "balanced" else 1000), "normalized locked face floor")
    print(policy, "48 slots, fees", 48*fee, "locked", sum(faces), "paid 0, M12 byte-blocks",
          billed*SPAN, "normalized face floor", floor)


def main(a):
    jobs, pins = inputs()
    controls = check_projection.records(argparse.Namespace(records=CONTROL/"records",
                                                          candidate=None, work=None, deps=None))
    next(controls)
    next(controls)
    print("prior zreuse response / request / prepositioned", control(controls))
    networks = set()
    for policy, trial in observed(a):
        contracts = reconstruct(jobs, pins, trial["fund"]["parties"])
        audit(policy, trial, contracts)
        networks.add(trial["fund"]["network"])
    require(len(networks) == 3, "independent development chains")
    require(sum(c[6] for c in contracts) == 126954 and sum(c[7] for c in contracts) == 319488,
            "common physical bytes")
    feasibility(Counter(c[7] for c in contracts))
    print("PASS 144 newly funded physical effects and 144 reopens. No payment recorded.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    for name in ("candidate", "work", "deps"):
        p.add_argument("--"+name, type=Path)
    main(p.parse_args())
