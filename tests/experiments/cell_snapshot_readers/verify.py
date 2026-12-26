"""Independent read-only consistency checks for the paired snapshot records."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from materials import BASE, material, h, pieces, union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NATIVE = ("pq/content.rs", "version_retention/owner.rs", "version_retention/inventory.rs",
          "residency.rs", "residency/release_selection.rs", "release_snapshot.rs",
          "residency/tensor.rs", "tensor.rs", "bep52.rs", "bep52_peer.rs", "bep52_peer/dht.rs",
          "bep52_peer/dht/lookup.rs", "version.rs", "version_content.rs")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cas(files):
    size, n, _ = union(files)
    return [size + n*32 + sum(32+len(f["wire"]) for f in files), n, len(files)]


def full_read(files, gen):
    dense = files["model"]["data"]
    header = int.from_bytes(dense[:8],"little")
    raw = dense[8+header:]
    check(len(raw) == 32768, "F32 shape")
    composite = dense + files["rules"]["data"] + files["env"]["data"]
    return [gen,h(composite).hex(),h(raw).hex(),2.0 if gen==2 else -3.0]


def authorize(n,now):
    return [n,now,1,49307,6]


def transport(row, files, owners, totals):
    route, seeds, events = row["udp"], row["seeds"], row["events"]
    ports = route + [s["port"] for s in seeds.values()]
    check(len(route)==2 and len(seeds)==5 and len(set(ports))==7 and
          all(1 <= x <= 65535 for x in ports), "endpoints")
    check([len(e) for e in events]==[5,5], "two-hop records")
    check(len(row["transfers"])==2 and row["issued"]=={"issued":2}, "two versions")
    history, existing, topics, event = [], set(), set(), 0
    for n, (version, owner, item) in enumerate(zip(files,owners,row["transfers"])):
        gen = owner["generation"]
        check((item["n"], item["tcv2"], item["cts1"]) == (gen,owner["tcv2"],owner["cts1"]),
              "content and typed snapshot pins")
        check(item["authorized"] == authorize(gen,120), "received CPV4 read")
        check(item["before"] == cas(history), "prior inventory")
        sessions = [[0]*5,[0]*5]
        members = []
        for role, f in sorted(version.items(), key=lambda r:r[1]["key"]):
            slot = int(role == "env")
            chunks = pieces(f["data"])
            missing = [p for p in chunks if p not in existing]
            payload = sum(map(len,missing))
            remaining = len(missing)
            totals["payload"] += payload
            history.append(f)
            existing.update(chunks)
            sessions[slot][4] += 1
            endpoint = None
            if missing:
                topic = f["magnet"][-64:-24]
                check(topic not in topics, "one supplier per missing file")
                topics.add(topic)
                seed = seeds[topic]
                endpoint = seed["port"]
                check(seed["magnet"] == f["magnet"] and seed["id"] == f["key"].hex(),
                      "full infohash and manifest")
                size, parts, _ = cas([f])
                check(seed["cas"] == dict(files=1,chunks=parts,logical=size), "one-file seed CAS")
                for hop, target in enumerate([route[1],endpoint]):
                    response = [109,90][hop]
                    check(events[hop][event] == [topic,target,108,response], "UDP response route")
                    sessions[slot][0] += 1
                    sessions[slot][2] += response
                    sessions[slot][3] += 108
                event += 1
                s = seed["usage"]
                check([s[k] for k in ("tcp","udp","complete","rx_msg","tx_msg")] ==
                      [1,0,0,5+remaining,4+remaining], "TCP session including seed EOF")
                check(s["tx"]>payload and s["rx"]>0, "TCP payload with framing")
                sessions[slot][1] += 1
                sessions[slot][2] += s["tx"]
                sessions[slot][3] += s["rx"]
            members.append([slot,f["key"].hex(),route if missing else [],endpoint,
                            len(chunks)-remaining,remaining,payload])
        check(item["members"]==members and item["after"]==cas(history), "member receipts and CAS")
        check(item["sessions"]==sessions, "opposite socket ledgers")
        check(all(s[0]+s[1] <= cap for s,cap in zip(sessions,(6,3))), "finite component orders")
        check(sum(m[-1] for m in members)==[49307,32859][n], "per-version download")
        for udp,tcp,rx,tx,_ in sessions:
            totals.update(udp=udp,tcp=tcp,rx=rx,tx=tx)
    check(event==5 and topics==set(seeds), "complete endpoint coverage")


def verify_pair(row, order, totals):
    check(row["order"] == order, "balanced order")
    files, owners = zip(*(material(name) for name in order))
    transport(row,files,owners,totals)
    gens = [o["generation"] for o in owners]
    results = [full_read(f,n) for f,n in zip(files,gens)]
    check(results[0] != results[1] and owners[0]["environment"] != owners[1]["environment"],
          "distinct runtime and model identities")
    all_files = [*files[0].values(),*files[1].values()]
    occupied = [sum((len(f["data"])+4095)//4096*4096 for f in group.values()) for group in files]
    check(occupied == [61440,61440], "4 KiB aligned arena")
    before_gc = [[2,1,0,61440,0,49307,3],[4,2,0,122880,0,98614,6]]
    check(row["retained"] == dict(authorized=[authorize(g,121) for g in gens],inventory=before_gc),
          "both physical ACKs and authorization")
    seen = row["reopened"]
    check(seen["empty"]==[0,0,0] and seen["restored"]==cas(all_files), "cold rehydration")
    check(seen["authorized"]==[authorize(g,122) for g in gens], "restored CPV4 checks")
    a = [*union(files[0].values()),2]
    b = [*union(files[1].values()),2]
    together = [*union(all_files),4]
    staged = [*union([*files[0].values(),files[1]["model"],files[1]["rules"]]),3]
    check(together==[82166,10,12,4] and seen["pool"]==[a,together,b], "resident union")
    limits = [dict(reason=f"resident {resource} budget", staged=staged, retained=results[0],after=a)
              for resource in ("byte","reference","closure")]
    check(seen["limits"]==limits, "one-below limits and retained reads")
    check(seen["revisions"]==[1,2] and seen["stale"]=="resident release selection mismatch",
          "ticket transition")
    check(seen["pinned"]==["resident local selection pinned"]*2, "protected current pair")
    for revision, name in enumerate(["old","mixed"],start=1):
        wave = seen[name]
        check(wave["writer_blocked"] and len(wave["readers"])==4, "simultaneous read guards")
        for i,reader in enumerate(wave["readers"]):
            chosen = revision==1 or i>=2
            expected = results[int(revision==2 and chosen)]
            check(reader==dict(slot=i,selected=chosen,revision=revision,before=expected,after=expected),
                  "whole paired files and dense values agree on both reads")
    check(seen["surviving_read"]==results[1], "post-eviction new selected bytes")
    check(seen["gc"]==[[4,2,1,122880,0,98614,6],[5,1,0,122880,61440,98614,6],
                       [5,1,0,61440,0,98614,6]], "expiry, logical retirement and slot release")
    check(seen["surviving_cas"]==cas(list(files[1].values())) and
          seen["surviving_authorization"]==authorize(gens[1],123), "post-GC survivor")
    totals.update(rounds=1,concurrent_handles=8,concurrent_readbacks=16,writer_exclusions=2,
                  capacity_refusals=3,cpv4_scans=7,cpv4_reserved_bytes=7*49307)


def verify(directory):
    meta = json.loads((directory/"metadata.json").read_text())
    check(meta["source"]=="660e56ddb933c9a30740599d86ea932d07dc6f5e", "revision")
    check(meta["lock"]=="86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e", "lock")
    if meta["libraries"] is not None:
        check(meta["libraries"]["trnm_data_availability"]==
              "54e5b0d859e35b72c23244274600e5eb227f395e12481e00b2b30ccb0dd0dbf4","baseline")
    check(meta["probe"]=={f:digest(HERE/f) for f in ("run.py","materials.py","snapshot.rs","readers.rs")},
          "probe sources")
    check(meta["previous"]=={f:digest(BASE/f) for f in ("run.py","fixture.py","retrieve.rs")},
          "previous probe")
    if (ROOT/"trillionnium").exists():
        src = ROOT/"trillionnium/crates/trnm-data-availability/src/cell"
        check(meta["native"] == {n:digest(src/n) for n in NATIVE}
              and digest(ROOT/"trillionnium/Cargo.lock")==meta["lock"], "native source comparison")
    check(set(meta["records"]) == {f"pair-{i}.jsonl" for i in (1,2,3)}, "record set")
    totals = Counter()
    for name, fingerprint in sorted(meta["records"].items()):
        path = directory/name
        check(digest(path)==fingerprint, "part fingerprint")
        lines = path.read_text().splitlines()
        check(len(lines)==2, "balanced pair")
        for raw,order in zip(lines,["ab","ba"]):
            verify_pair(json.loads(raw),order,totals)
    print(json.dumps({"status":"PASS",**totals},sort_keys=True))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path,nargs="?",default=HERE/"records")
    verify(parser.parse_args().directory)
