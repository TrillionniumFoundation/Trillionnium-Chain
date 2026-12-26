"""Verify portable public payloads, identifiers, owner pins and both native observations."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib

from sender import HERE, A, require, sha, driver
from replica import REV, ORDER
from check_catalog import Plan, cases, h, g, num, multiply, coded


def slots(job):
    mid, index, data = job
    binding = mid+num(index, 4)+num(len(data), 4)+h(data)
    n = (len(data)+3)//4
    data = data.ljust(4*n,b"\0")
    parts = [data[i*n:(i+1)*n] for i in range(4)]
    for a,b,c,d in ((27,28,18,20),(28,27,20,18)):
        parts.append(bytes(multiply(a,x)^multiply(b,y)^multiply(c,z)^multiply(d,t)
                           for x,y,z,t in zip(*parts[:4], strict=True)))
    result = [b"CRS1"+binding+bytes([i])+num(n,4)+v for i,v in enumerate(parts)]
    _, ids, _ = coded(job)
    require(ids == [h(b"trnm.cell-rs46-shard.v1\0"+s).hex() for s in result], "physical strands")
    return result


def audit(a):
    source = json.loads(a.origin.read_bytes())
    dest = json.loads(a.destination.read_bytes())
    owner = json.loads((HERE/"owner.json").read_bytes())
    require(sha((HERE/"owner.json").read_bytes()) == source["owner"] == dest["owner"]
            and source["compiled"]["catalog.rs"] == sha(driver())
            and dest["receiver"] == REV and dest["driver"] == sha((HERE/"receiver.rs").read_bytes()),
            "owner and two drivers")
    records = A/"records"
    require(sha((records/"metadata.json").read_bytes()) ==
            "face75437b3898e3ae1db9ec60335bbd73eef8dcdce51b116288585220912374", "previous run")
    meta = json.loads((records/"metadata.json").read_bytes())
    def read(name):
        b = (records/name).read_bytes()
        require(sha(b) == meta["trials"][name], "prior stage")
        return json.loads(zlib.decompress(base64.b64decode(b.strip(),validate=True)))
    table = cases()
    plan = Plan(7,read("fund.txt")["chain"],table)
    require(source["checkpoint"] == read("store.txt")["end"] and
            source["source_load"] == read("old.txt")["reads"][0], "new source matches original")
    require(source["plan"] == owner["plan"] == plan.plan and plan.retained.hex() == owner["retained"]
            and owner["lineage"] == table["packed"]["proof"]["commitment"]
            and owner["root"] == table["packed"]["proof"]["child_slot"], "retained set")
    for k,v in (("parent","parent"),("child","packed")):
        require(owner[k] == {n:table[v]["pins"][n] for n in ("version","tcv2")}, "loader owner")
    jobs = sorted(set(j for x in table.values() for j in x["jobs"]))
    encoded = list(zip(*(slots(j) for j in jobs), strict=True))
    expected = {"parent":table["parent"]["tcv2"], "packed":table["packed"]["tcv2"]}
    expected.update({"s"+str(i):b"".join(row) for i,row in enumerate(encoded)})
    require(set(owner["inventory"]) == set(expected) | {"plan-7.crp1"} and
            owner["inventory"] == dest["files"], "identical inventory")
    totals = [0,0,0]
    for name, row in owner["inventory"].items():
        txt = (a.received/(name+".txt")).read_bytes()
        compressed = base64.b64decode(txt,validate=True)
        raw = zlib.decompress(compressed)
        require(row == [len(raw),sha(raw),len(compressed),sha(compressed),len(txt),sha(txt)], "fingerprints")
        if name == "plan-7.crp1":
            require(len(raw) == plan.plan_bytes and
                    h(b"trnm.cell-retained-shard-plan.v1\0"+raw).hex() == plan.plan, "recreated CRP1")
        else:
            require(raw == expected[name], "content")
        totals = [n+row[2*i] for i,n in enumerate(totals)]
    require(totals == [358323,51456,68624], "recorded carrier")
    held = set()
    def storage():
        # One 275-byte TCM1 per CRS1 object, plus its 32-byte key and the chunk key.
        return [len(held)*(33874+13*(275+64)),len(held)*13,len(held)*13]
    for expected_action, (action,digits,trace) in zip(ORDER,dest["steps"],strict=True):
        require(expected_action == (action,digits) and trace["plan"] == plan.plan, "action and plan")
        row = trace["record"]
        chosen = [int(x) for x in digits]
        if action == "ingest":
            before = storage()
            require(not held.intersection(chosen), "one import per slot")
            held.update(chosen)
            require(row == dict(before=before,after=storage(),incoming=[[x,33874] for x in chosen]), "warm CAS")
        else:
            require(set(chosen) <= held, "actual cached sources")
            state = dict(chosen=chosen,held=storage(),lineage=None,available=[13*int(s in held) for s in range(6)])
            if len(chosen) >= 4:
                state.update(lineage=source["source_load"][-1],receiver=[84661,8,7],
                             codec=[131278,13*(6-len(chosen)),13,33874*len(chosen),334522,262556])
            require(row == state, "complete original lineage or ordinary hold")
    if a.observed:
        notes = json.loads(a.observed.read_bytes())
        require(notes["source_revision"] == "7f00287d4b0a1a6af9bc55d33b002afc1de5556c" and
                notes["destination_revision"] == REV and
                notes["disk_cas_attempt"] == dict(action="ingest",slots="014",result="Error: CacheWriterBusy",
                                                   status=1,completed_actions=0), "recorded disk attempt")
        repeat = notes["tmpfs_repeat"]
        rows = {n+".txt":v[-2:] for n,v in owner["inventory"].items()}
        rows["owner.json"] = [len((HERE/"owner.json").read_bytes()),dest["owner"]]
        require(repeat["synced"] == rows and repeat["owner"] == dest["owner"] and
                repeat["directory_fsynced"] and repeat["same_steps"] and repeat["reloaded"] and
                repeat["steps_hash"] == sha(json.dumps(dest["steps"],sort_keys=True).encode()), "second replay")
        print("Recorded regular-disk cache failure retained. Two tmpfs restores agree after file sync.")
    if a.work:
        require(sha((a.work/"consumer").read_bytes()) == dest["binary"], "receiver executable")
    if a.sender:
        require(sha((a.sender/"observe").read_bytes()) == source["binary"], "emitter executable")
    print("PASS public payloads raw / compressed / base64", *totals)
    print("3 slots deferred, 4 including parity and 4 systematic passed, then 6 passed")
    print("7 separate receiver processes and 3 complete cold model + environment lineage loads")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--received", type=Path, default=HERE/"objects")
    p.add_argument("--origin", type=Path, default=HERE/"origin.json")
    p.add_argument("--destination", type=Path, default=HERE/"destination.json")
    p.add_argument("--observed", type=Path, default=HERE/"observed.json")
    p.add_argument("--work", type=Path)
    p.add_argument("--sender", type=Path)
    audit(p.parse_args())