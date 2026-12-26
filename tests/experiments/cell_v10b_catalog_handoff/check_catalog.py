"""Rebuild exact TCA3 duties, CVA3 anchor chain, CRP1 files, M12 charges and ordinary balances."""
import argparse
import base64
import json
from pathlib import Path
import zlib

from catalog import HERE, cases, arguments, num, g, coded, sha, require, provenance, support, ARTIFACTS, STAGES
from fixture import h, field, multiply
from verify_costs import NATIVE, label, little


def records(args):
    path = args.records
    meta = json.loads((path/"metadata.json").read_bytes())
    require(meta["baseline"] == NATIVE and not meta["smoke"] and meta["rustc"].startswith("rustc 1.95.0 ")
            and meta["files"] == {k: sha((HERE/k).read_bytes()) for k in ("catalog.py", "catalog.rs")}
            and set(meta["trials"]) == {k+".txt" for k in STAGES}
            and {n.split("-")[0] for n in meta["deps"]} == {"lib"+n for n in ARTIFACTS}, "fixture")
    if args.candidate:
        for k, v in provenance(args.candidate).items():
            require(meta[k] == v, k)
        require(meta["helpers"] == {n:sha(v) for n,v in support(args.candidate).items()}, "test helpers")
        cfg = json.loads((args.candidate/"config/pon/ledger-v1.json").read_bytes())
        dev = json.loads((args.candidate/"config/pon/devnet-v1.json").read_bytes())
        require([(r["tag"], r["base_fee_units"], r["fixed_payload_bytes"])
                 for r in cfg["commands"] if r["tag"] in (1, 2, 4, 5)] ==
                [(1, 100, 40), (2, 180, 80), (4, 120, 64), (5, 120, 64)] and
                dev["byte_fee_units"] == 1 and dev["max_pending_tasks"] == 256, "fee profile")
    if args.deps:
        for n, v in meta["deps"].items():
            require(Path(n).name == n and sha((args.deps/n).read_bytes()) == v, "library")
    if args.work:
        require(meta["binary"] == sha((args.work/"observe").read_bytes()), "binary")
        for n, v in meta["helpers"].items():
            require(Path(n).name == n and sha((args.work/n).read_bytes()) == v, "compiled inputs")
    result = {}
    for key in STAGES:
        name = key+".txt"
        raw = (path/name).read_bytes()
        require(sha(raw) == meta["trials"][name], name)
        result[key] = json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))
    return result


def ident(i, tag):
    return bytes([tag, i])+label(tag)[2:]


def read_field(data):
    n = int.from_bytes(data[:4], "big")
    return data[4:4+n], data[4+n:]


def metadata(data):
    v, rest = read_field(data["tcv2"][4:])
    root, rest = read_field(v[4:])
    env, rest = read_field(rest)
    model, _ = read_field(root[4:])
    manifests = {}
    require(rest[:2] == num(4, 2), "manifest count")
    rest = rest[2:]
    for item in data["pins"]["members"]:
        raw, rest = read_field(rest)
        mid = h(b"trnm.cell-manifest.v1\0"+raw)
        require(item[0] == mid.hex(), "manifest")
        manifests[mid] = (raw, item[3])
    require(not rest, "TCV1 complete")
    def pin(closure, roles):
        release, _ = read_field(closure[44:])
        context = release[4:5+release[4]+160]
        return (h(b"trnm.cell-dependency-closure.v1\0"+closure)+context+closure[4:44]+
                bytes([len(roles), *roles])+num(65656, 8)+num(7, 8))
    return v, pin(model, [1, 2, 6])+pin(env, [6]), manifests


def physical(identity, op, claim, manifest, limits):
    return h(b"trnm.cell-retention-contract.v1\0"+identity+op+claim+manifest+limits+b"\0")


def anchors(store, roots):
    tip = h(b"trnm.cell-version-retention-genesis.v3\0"+store+num(37*4096, 8)+
            num(7, 4)+num(2, 4)+num(64 << 20, 8))
    out = []
    for i, (idx, state) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1), (0, 2), (1, 2)), 1):
        op, effect, _ = roots[idx]
        tip = h(b"trnm.cell-version-retention-event.v3\0"+store+num(i, 8)+op+effect+bytes([state])+tip)
        out.append(b"CVA3"+num(i, 8)+tip)
    return out


def shard_table(job, manifest, owner, stores, parties, base, generation, j, terms):
    mid, position, raw = job
    code, ids, w = coded(job)
    context = manifest[4:5+manifest[4]+160]
    n = w-81
    src = raw.ljust(n*4, b"\0")
    stripes = [src[s*n:(s+1)*n] for s in range(4)]
    for a,b,c,d in ((27,28,18,20), (28,27,20,18)):
        stripes.append(bytes(multiply(a,u)^multiply(b,v)^multiply(c,x)^multiply(d,y)
                             for u,v,x,y in zip(*stripes[:4], strict=True)))
    binding = mid+num(position, 4)+num(len(raw), 4)+h(raw)
    crc = b"CRC1"+binding+bytes.fromhex("".join(ids))
    require(h(b"trnm.cell-rs46-codeword.v1\0"+crc).hex() == code, "codeword")
    data = mid+num(position, 4)
    observed = []
    for s, piece in enumerate(stripes):
        k = 6*j+s
        wire = b"CRS1"+binding+bytes([s])+num(n, 4)+piece
        require(h(b"trnm.cell-rs46-shard.v1\0"+wire).hex() == ids[s], "stripe")
        m = b"TCM1"+context+num(w, 8)+h(wire)+num(1 << 22, 4)+num(1, 4)+num(w, 4)+h(wire)
        funding = ident(base+k, 2)
        period = terms+num(2*w, 8)
        desc = (b"CSP1"+owner+stores[s]+num(generation, 8)+funding+period+bytes([s])+crc+
                b"".join(parties)+field(m))
        operation = h(b"trnm.cell-rs46-provider-slot.v1\0"+desc)
        data += operation+field(desc)
        subject = physical(stores[s], operation, funding, h(b"trnm.cell-manifest.v1\0"+m), period)
        observed.append([k, operation.hex(), subject.hex(), "New", w, ((w+4095)//4096)*4096, 86016, w, 0])
    return data, observed


class Plan:
    def __init__(self, generation, chain, table):
        self.generation = generation
        self.base = base = (generation-7)*87
        self.lo, self.hi = (20, 100) if generation == 7 else (98, 110)
        store = ident(generation, 5)
        self.versions = [bytes.fromhex(x["pins"]["version"]) for x in table.values()]
        terms = num(self.lo, 8)+num(self.hi, 8)
        self.retained = g(b"RetainedVersions/v1", num(4, 8), num(2, 2),
                          b"".join(x+terms for x in sorted(self.versions)))
        versions = [metadata(x) for x in table.values()]
        objects = dict(sorted((versions[0][2] | versions[1][2]).items()))
        identities = [bytes.fromhex(x) for x in chain["parties"]]
        self.blobs, self.roots, self.effects, self.groups = {}, [], {}, []
        self.sizes, self.payloads = {}, {}
        for k, (mid, (wire, size)) in enumerate(objects.items(), 78):
            self.sizes[k], self.payloads[k] = ((size+4095)//4096)*4096, size
            op, claim = ident(base+k, 1), ident(base+k, 2)
            limits = terms+num(2*size, 8)
            self.effects[k] = physical(store, op, claim, mid, limits).hex()
            self.blobs[mid] = (k, op+claim+limits+b"\0"+field(wire))
        self.metadata_bytes = 0
        for r, (tcv1, pins, ms) in enumerate(versions):
            k = 85+r
            self.sizes[k] = self.payloads[k] = 65656
            op, claim = ident(base+k, 1), ident(base+k, 2)
            self.groups.append([self.blobs[mid][0] for mid in ms])
            raw = (b"TCA3"+op+claim+identities[0]+ident(generation, 7)+num(0, 2)+num(1, 2)+terms+
                   num(self.hi-1, 8)+field(tcv1)+pins+b"\0\0"+num(4, 2)+
                   b"".join(self.blobs[mid][1] for mid in ms))
            self.metadata_bytes += len(raw)
            effect = h(b"trnm.cell-version-retention-contract.v3\0"+store+raw)
            self.roots.append((op, effect, self.versions[r]))
            self.effects[k] = effect.hex()
        self.anchors = anchors(store, self.roots)
        parties = [label(10+s)+v+label(30+s)+label(40+s)+label(50+s)+v for s,v in enumerate(identities)]
        stores = [h(b"trnm.cell-rs46-provider-store.v1\0"+num(generation, 8)+party) for party in parties]
        jobs = sorted(set(j for x in table.values() for j in x["jobs"]))
        owner = ident(generation, 6)
        raw = (b"CRP1"+owner+store+self.anchors[3]+self.retained+terms+num(2, 2)+
               b"".join(b"".join(x) for x in self.roots)+num(7, 2)+
               b"".join(field(blob) for blob, n in objects.values())+num(13, 2))
        self.slots = []
        for j, job in enumerate(jobs):
            data, rows = shard_table(job, objects[job[0]][0], owner, stores, parties, base, generation, j, terms)
            raw += data
            self.slots.extend(rows)
        for k, row in enumerate(self.slots):
            self.sizes[k], self.payloads[k], self.effects[k] = row[5], row[4], row[2]
        self.plan = h(b"trnm.cell-retained-shard-plan.v1\0"+raw).hex()
        self.plan_bytes = len(raw)
        require(len(jobs) == 13 and len(self.slots) == 78 and self.metadata_bytes == 9176 and
                self.plan_bytes == 148795 and len(set(self.effects.values())) == 87 and
                sum(self.sizes.values()) == 798960, "complete physical and logical roster")
        self.charge = [1231 if self.payloads[k] > 4096 else 615 for k in range(87)]

    def inv(self, status):
        # status 0 active, 1 expired, 2 root retired, 3 physical reclamation.
        opened = status < 2
        return [self.generation, self.anchors[3 if opened else 5].hex(), 2, 2*opened, 0, 2*opened,
                2*int(status == 1), self.metadata_bytes, 7, 151552*int(status < 3), 0,
                151552*int(status == 2), 131278, 0]

    def check(self, data, height, tip, kind):
        new = kind in ("initial", "prefix")
        seen = set()
        roots = []
        for r, (_, effect, version) in enumerate(self.roots):
            members = []
            for k in self.groups[r]:
                w = self.payloads[k]
                members.append([k, self.effects[k], "New" if new and k not in seen else "Done",
                                w, self.sizes[k], w, 0])
                seen.add(k)
            roots.append([r, version.hex(), effect.hex(), "New" if new else "Done",
                          self.anchors[1 if new and r == 0 else 3].hex(), members])
        require(roots == data["roots"], "duties and shared-member readbacks")
        require(data["inventory"] == self.inv(0), "active catalog")
        require(data["stage"] == ([0, 0, 0] if kind == "cold" else [314347, 86, 85]), "staging costs")
        if new:
            require(data["plan"] == self.plan and data["size"] == self.plan_bytes, "fresh CRP1 file")
        if kind == "prefix":
            require(data["prefix"] == self.slots[:36], "ordinary prefix")
            return
        prefix = {"cold": 78, "resume": 36, "initial": 0}[kind]
        rows = [v[:3]+["Done" if k < prefix else "New"]+v[4:] for k,v in enumerate(self.slots)]
        quota = [13, 203244, 334522, 0]
        require(data["ack"] == dict(catalog=self.anchors[3].hex(), plan=self.plan, generation=self.generation,
                                    height=height, tip=tip, retained=self.retained.hex(), admission=quota,
                                    codec=quota, rows=rows), "native plan readback "+kind)

    def retire(self, data, repeat):
        require(data["before"] == self.inv(3 if repeat else 1) and data["after"] == self.inv(3 if repeat else 2)
                and data["final"] == self.inv(3), "catalog retirement")
        require(data["versions"] == [[self.base+85+r, v.hex(), effect.hex()]
                                     for r, (_,effect,v) in enumerate(self.roots)], "roots retired")
        require(data["shards"] == [[self.base+k, self.sizes[k], self.payloads[k], 0] for k in range(78)],
                "retired shards")
        require(data["members"] == [[self.base+k, int(k not in self.groups[0]), self.sizes[k], self.payloads[k], 0]
                                    for k in range(78,85)], "members retired once")


def slot(k):
    return k % 6 if k < 78 else 0


def due(i):
    k = i % 87
    return (125 if i < 87 else 140) + (slot(k) if k < 78 else 6)


def task(chain, i, amount):
    tag = b"task-instance-v3"
    parts = [bytes.fromhex(chain[k]) for k in ("network", "parameters", "sponsor")]
    parts.extend([little(i+1+(4 if i >= 87 else 0)), bytes.fromhex(chain["parties"][slot(i % 87)]),
                  little(amount), little(due(i))])
    return h(b"TRNM-PON1\0"+little(len(tag), 2)+tag+b"".join(little(len(p), 4)+p for p in parts)).hex()


def ledger(report, plans, indices, tasks, closed):
    seq = len(indices)*(7 if closed else 4)
    require(seq == report["sequence"] and report["claim_count"] == report["source_count"] == len(indices)
            and not any(report[k] for k in ("authorizes_native_payment", "current_branch_payment_finality",
                                            "physical_capacity_verified_by_this_adapter", "production_activation")),
            "M12 limits and sequence")
    for i, row in zip(indices, report["budgets"], strict=True):
        p = plans[7+i//87]
        amount, size = p.charge[i % 87], p.sizes[i % 87]
        use = [size, size*(p.hi-p.lo), 0, 0]
        require(row == dict(budget=ident(i, 3).hex(), cap=amount, source="task:"+tasks[i], lane="Storage",
                            committed_units=amount, resource_cap=use, resource_charge=use, closed=closed,
                            unallocated_units=0, pending_effects=0,
                            historically_observed_beneficiary_credit=amount if closed else 0,
                            historically_observed_native_gross_debit=amount if closed else 0), "M12 row")


def audit(d):
    chain = d["fund"]["chain"]
    table = cases()
    plans = {n: Plan(n,chain,table) for n in (7,8)}
    old, new = plans.values()
    require(len(set(old.effects.values()) | set(new.effects.values())) == 174, "distinct owner effects")
    amounts = old.charge+new.charge
    tasks = [task(chain, i, amount) for i, amount in enumerate(amounts)]
    require(len(set(tasks)) == 174 and d["fund"]["tasks"] == tasks[:87] and d["old"]["tasks"] == tasks,
            "Task identities")
    anchors = {0:chain["genesis"]}
    by_height = [b for a in STAGES for b in d[a]["blocks"]]
    balances = [[10000000]*3+[0]*4]
    txs = d["pay"]["transactions"]
    require(len(txs) == 174 and len({x for tx in txs for x in tx[2:]}) == 348 and
            all(len(bytes.fromhex(x)) == 32 for tx in txs for x in tx[2:]), "distinct transactions")
    receipts = 0
    fees = 0
    for hgt, record in zip(range(1,151), by_height, strict=True):
        net = balances[-1][:]
        count = 0
        if 1 <= hgt <= 15 or 80 <= hgt <= 94:
            start = 6*(hgt-1 if hgt < 80 else hgt-80)
            batch = old.charge[start:start+6]
            count = len(batch)
            fees += count*419
            net[0] -= sum(batch)+count*419
        if hgt == 16:
            count = 4
            net[0] -= 4*(4096+299)
            fees += 4*299
            net[3:] = [4096]*4
        if 101 <= hgt <= 130:
            for i in range(receipts,min(receipts+6,87 if hgt <= 115 else 174)):
                require(txs[i][:2] == [i,hgt] and hgt < due(i), "acceptance under Task deadline")
                net[0] -= 343
                net[1+slot(i % 87)] += amounts[i]-343
                count += 2
                receipts += 1
                fees += 686
        require(record[:-1] == [hgt,count,net], "height and exact balances")
        balances.append(net)
        anchors[hgt] = record[-1]
    require(receipts == 174 and len(set(anchors.values())) == 151 and all(
        len(bytes.fromhex(x)) == 32 for x in anchors.values()), "all active tips")
    require(sum(balances[150])+fees == 30_000_000 and fees == 174*1105+4*299, "fee conservation")
    all_ids = list(range(174))
    initial = list(range(87))
    prefix = initial+list(range(87,123))+list(range(165,174))
    ledger(d["handoff"]["ledger"], plans, prefix, tasks, False)
    ledger(d["resume"]["ledger"], plans, all_ids, tasks, False)
    ledger(d["final"]["ledger"], plans, all_ids, tasks, True)
    z = d["fund"]["start"]
    require(z == [0,anchors[0],balances[0],0,0,0,0,[0]*7], "genesis state")
    signature = (("fund",20,[],0,0),("store",20,initial,0,0),("old",98,initial,0,0),
                 ("handoff",98,prefix,0,0),("resume",99,all_ids,0,0),("both",100,all_ids,0,0),
                 ("switch",105,all_ids,87,30),("active",110,all_ids,87,60),("retire",115,all_ids,174,87),
                 ("pay",130,all_ids,174,174),("final",150,all_ids,174,174),("reopen",150,all_ids,174,174))
    for name, hgt, ids, retired, paid in signature:
        p = d[name]
        require(p["start"] == z, "same tip and persisted state before "+name)
        total = 87 if hgt == 20 else 174
        left = sum(due(i) >= hgt for i in range(total))
        gross = sum(amounts[:paid])
        allocated = sum(amounts[:total])
        n = len(ids)
        closed = n if hgt == 150 else 0
        capacity = sum(plans[7+i//87].sizes[i%87] for i in ids)
        byte_blocks = sum(plans[7+i//87].sizes[i%87]*(80 if i < 87 else 12) for i in ids)
        metres = [sum(amounts[i] for i in ids),gross,gross,0,capacity,byte_blocks,closed]
        seq = 4*n+retired+paid+closed
        z = [hgt,anchors[hgt],balances[hgt],left,allocated-gross,seq,n,metres]
        require(p["end"] == z, "end state "+name)
    old.check(d["store"]["original"],20,anchors[20],"initial")
    new.check(d["handoff"]["next"],98,anchors[98],"prefix")
    cold = {"old":[(7,20)], "resume":[(8,98)], "both":[(7,99),(8,99)], "switch":[(8,100)], "active":[(8,105)]}
    for action in STAGES:
        for row,(gen,hgt) in zip(d[action]["checks"],cold.get(action, []),strict=True):
            plans[gen].check(row,hgt,anchors[hgt],"resume" if action == "resume" else "cold")
    calls = [(7,h) for h in range(20,99)]+[(8,98),(7,99),(8,99)]+[(8,h) for h in range(100,110)]
    contents = [x for name in STAGES for x in d[name]["reads"]]
    for (gen,hgt), sample in zip(calls,contents,strict=True):
        p = plans[gen]
        require(p.lo <= hgt < p.hi, "inside term")
        observed = [4,hgt,p.retained.hex(),table["packed"]["proof"]["commitment"],2,14,131312]
        require(sample == [gen,hgt,anchors[hgt],78,131278,13,203244,334522,262556,8,7,84661,observed],
                "all 13 bindings and both versions at current tip")
    old.retire(d["switch"]["original_retired"], False)
    new.retire(d["retire"]["replacement_retired"], False)
    old.retire(d["reopen"]["original_retired"], True)
    new.retire(d["reopen"]["replacement_retired"], True)
    observations = [[i,t[3],150,anchors[150],amounts[i],amounts[i]] for i,t in enumerate(txs)]
    require(d["final"]["observations"] == d["reopen"]["observations"] == observations and
            d["final"]["ledger"] == d["reopen"]["ledger"], "historical payments and journal across restart")
    print("PASS two TCA3 catalogs, two CRP1 files, 7 aggregate passes, 92 cold lineages, 174 Task payments")
    print("gross", sum(amounts), "fees", fees, "final balances", balances[150], "M12 byte-blocks", byte_blocks)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    for name in ("candidate", "deps", "work"):
        p.add_argument("--"+name, type=Path)
    audit(records(p.parse_args()))
