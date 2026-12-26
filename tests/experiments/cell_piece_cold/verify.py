"""Independent source inventory, framing, admission, cache and typed-read accounting."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from statistics import median


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FILES = {"run.py": "e67b546dd6e64cccf0e78bd2d21f387b14254dffd6e179739037bf6525284d01",
         "shared.rs": "47b8aaf5eaacc3f34522fb64166f9c740801d723c36c59f18cfa35f69d9fcc6f",
         "verify.py": "5c37e01047e0e619510d7625495d588d90246c42e8733229214ad365aeb37571"}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(directory, name):
    spec = spec_from_file_location("shared_"+name, directory/(name+".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sources(meta, directory):
    check(meta["snapshot"] == "984ab6ad177ad2cdf275f7890b427a0ae957b1a1"
          and meta["inputs"] == "0a997dd3ce7efec2a94448a1b8b5d75ac528ba003e7c22722094eac223bfa50a",
          "pinned build inputs")
    check(meta["nice"] == 10 and meta["jobs"] == 1 and meta["rustc"].startswith("rustc 1.95.0 ")
          and len(bytes.fromhex(meta["binary"])) == 32, "build limits")
    check(meta["scripts"] == {p: digest(HERE/p) for p in ("cold.rs", "location.rs", "run.py")}, "scripts")
    check(meta["shared"] == FILES == {p: digest(directory/p) for p in FILES}, "shared support")
    for tag, name, names in (
            ("fixture", "cell_multisource_delivery", ("run.py", "materials.py", "probe.rs", "verify.py")),
            ("previous", "cell_dht_pinned_retrieval", ("run.py", "fixture.py"))):
        check(meta[tag] == {p: digest(directory.parent/name/p) for p in names}, tag)
        check(meta[tag] == {p: digest(HERE.parent/name/p) for p in names}, "checkout "+tag)
    base = load(directory, "run")
    check(sha256(base.compact(base.source_files(ROOT))).hexdigest() == meta["inputs"],
          "checked-out build inputs")
    return load(directory, "verify")


def deployment(name):
    if name == "repair":
        return [(3, (0,))]
    plan = [(i, tuple(range(parity, 33, 2))) for i in range(3) for parity in (0, 1)]
    return plan + ([(3, (0,))] if name == "split" else []) + [(4, (0,))]


def discovery(raw, ports, members):
    n = len(ports)
    sig = 3309
    length = n*(291+sig)
    chunks = (length+16383)//16384
    manifest = 234+36*chunks
    writes = 1+chunks
    data = length+manifest+9*writes
    # The signed directory publishes one pointer to the descriptor. Its lookup
    # is already in the fetch receipt. Count the announcement separately.
    announcement, query = 28+32+sig, 28+1+3600+sig
    check(raw == dict(size=length, records=n, manifest=manifest, pieces=chunks,
                      members=members, ports=ports, roster=[8+2039*n, 2047, 2047],
                      signature_bytes=sig, announcement=[1, announcement, 3],
                      lookup=[1, query, 2, 0, 0, 0], catalog=[2, 0, 0, 5],
                      fetch=[1+writes, query+data, chunks, length, 0],
                      server=[writes, writes, data, 0]), "authenticated V3 descriptor and V1 fetch")
    check(query+data <= 131072 and length <= 65536 and writes <= 4 and data <= 65536,
          "descriptor quotas")
    return Counter(location_tcp=2+writes, location_rx=announcement+query+data,
                   location_tx=2*319+3600+sig+37*writes, local_rosters=sum(raw["roster"]))


def ledger(oracle, row, files):
    profile = row["mode"]
    missing = {(i, j) for i, f in enumerate(files) for j, _ in enumerate(oracle.ref.pieces(f["data"]))}
    if profile == "repair":
        missing = {(3, 0)}
    elif profile == "absent":
        missing.remove((3, 0))
    totals = Counter()
    plan = deployment(profile)
    ports, members, loads, provisioned = [], [], [], set()
    wires = [f["wire"] for f in files]
    pages = [3] if profile == "repair" else list(range(5))
    bitmap = sum((len(oracle.ref.pieces(files[i]["data"]))+7)//8 for i in pages)
    for packet, (role, indices) in zip(row["sources"], plan, strict=True):
        ready, server = packet["ready"], packet["ledger"]
        port = ready["port"]
        check(0 < port <= 65535 and port not in ports, "distinct source port")
        ports.append(port)
        members.append(files[role]["key"].hex())
        parts = oracle.ref.pieces(files[role]["data"])
        supplied = {(role, i) for i in indices}
        check(not provisioned & supplied and supplied <= missing, "disjoint source payload")
        provisioned |= supplied
        data = sum(len(parts[i]) for i in indices)
        expected = oracle.compact(dict(role=role, manifests=[v.hex() for v in wires],
                                       pieces=[[i, parts[i].hex()] for i in indices]))
        check(packet["input"] == len(expected), "provider setup input")
        logical = data+32*len(indices)+sum(len(w)+32 for w in wires)
        check(ready["cache"] == [logical, len(indices), 5]
              and ready["mask"] == sum(1 << i for i in indices)
              and ready["role"] == role and ready["id"] == members[-1],
              "only provisioned pieces and five declarations")
        check(ready["prepare_cpu_ns"] > 0 and ready["prepare_ns"] > 0
              and server["cpu_ns"] > ready["prepare_cpu_ns"]
              and 0 < server["elapsed_ns"]-ready["prepare_ns"] < 30_000_000_000, "provider clocks")
        limit = 1024 if role >= 3 else 270000
        # The absent rules file prompts a final normal miss per available peer.
        chunks = len(indices) + int(profile == "absent")
        requests = len(pages)+chunks
        sent = data+9*requests+bitmap
        tx = 43*len(pages)+37*chunks
        check(ready["ceiling"] == limit and sent <= limit
              and server["connections"] == server["workers"] == 1 and server["overloaded"] == 0
              and server["attempted"] == requests+1 <= 32
              and server["completed"] == requests and server["sent"] == sent, "source budget and EOF")
        totals.update(payload=data, arrived=len(indices), tcp=1, requests=requests, tx=tx, rx=sent,
                      seed_input=len(expected), source_logical=logical, source_budget=limit)
        loads.append(sent)
    check(provisioned == missing and totals["requests"] <= 160 and
          totals["tcp"] <= 8 and totals["rx"] <= 2 << 20, "piece union and whole-release quotas")
    r = row["report"]
    totals.update(discovery(r["discovery"], ports, members))
    if profile == "absent":
        check([r[k] for k in ("tcp", "requests", "rx")] ==
              [totals[k] for k in ("tcp", "requests", "rx")], "incomplete fetch ledger")
    else:
        check(r["transport"] == dict(cached=100 if profile == "repair" else 0,
              chunks=totals["arrived"], payload=totals["payload"], rejected=0, suppliers=sorted(ports),
              tcp=totals["tcp"], requests=totals["requests"], rx=totals["rx"]), "TCQ3 observation")
    return list(zip((role for role, _ in plan), ports, strict=True)), totals, max(loads)


def tcq(oracle, row, new, old, expected, seen):
    files, owner = new
    r = row["report"]
    assignment, c, peak = ledger(oracle, row, files)
    check(row["owner_files"][:2] == [2047, 3573] and len(row["owner_files"]) == 4, "full grant")
    for item in row["owner_files"][2:]:
        check(len(bytes.fromhex(item)) == 32 and item not in seen, "independent credential")
        seen.add(item)
    parent = bytes.fromhex(old[1]["content"])
    req = dict(owner=owner, mode=row["mode"], assignment=assignment, ports=[0]*5, operations=["0"*64]*5,
               parent=parent[8:8+int.from_bytes(parent[4:8], "big")].hex(), parent_pin=old[1]["tcv1"])
    check(row["receiver_input"] == len(oracle.compact(req)), "local receiver input")
    complete = oracle.ref.inventory(files)
    partial = [complete[0]-32-len(files[3]["data"]), 100, 5]
    prepared = [sum(len(f["wire"])+32 for f in files), 0, len(files)]
    absent = row["mode"] == "absent"
    repair = row["mode"] == "repair"
    stages = [partial, partial] if repair else [[0, 0, 0], prepared]
    check(r["state"] == stages+[partial if absent else complete], "receiver CAS transitions")
    wall, cpu = r["wall_ns"], r["cpu_ns"]
    check(all(len(v) == (2 if absent else 5) and v[0] > 0 and v == sorted(v) for v in (wall, cpu))
          and 0 < r["pre_ns"] < wall[0] and wall[1]-wall[0] < 10_000_000_000
          and wall[-1] < 20_000_000_000 and row["elapsed_ns"] > wall[-1]
          and row["child_cpu_us"] > 0, "receiver limits")
    if absent:
        check(r["failure"] == "cell: no configured peer supplied the pinned bytes"
              and r["cpv4"] is None and r["typed"] is None and "strong" not in r,
              "missing member withheld")
        masks = [[True, (1 << 33)-1] for _ in range(3)]+[[True, 0], [True, 1]]
        check(row["reopen"] == dict(state=partial, present=masks, cpv4=None, typed=None),
              "cold work persisted except the rules file")
        return c, peak
    check(r["version"] == owner["tcv1"] and r["content"] == owner["tcv2"], "release pins")
    last = wall[1]
    for i, (item, f) in enumerate(zip(r["strong"], files, strict=True)):
        begin, entered, end = item["window"]
        check(item["id"] == f["key"].hex() and item["i"] == i and item["port"] == 0
              and last <= begin <= entered < end <= wall[2]
              and item["tcp"] == [0, 0, 1, 0, 0, 0, 0]
              and item["pieces"] == [len(oracle.ref.pieces(f["data"])), 0, 0], "TCV2 readback")
        last = end
    check(r["cpv4"] == [3, 120, 1, 1573202, 101] and r["typed"] == expected
          and row["reopen"] == dict(state=complete, cpv4=[3, 121, 1, 1573202, 101],
                                    typed=expected), "CPV4 and typed reopening")
    return c, peak


def verify(directory, support, work, cached):
    meta = json.loads((directory/"metadata.json").read_text())
    v = sources(meta, support)
    if meta["cached"] is not None:
        check(set(meta["cached"]) == {"trnm_data_availability", "trnm_crypto_primitives",
                                      "trnm_protocol", "serde_json", "zeroize", "rustix",
                                      "sha2", "getrandom", "hex"}
              and all(len(bytes.fromhex(x)) == 32 for x in meta["cached"].values()), "library set")
    if cached:
        check(meta["cached"] is not None, "expected cached build")
        for name, value in meta["cached"].items():
            files = (cached/"target/release/deps").glob(f"lib{name}-*.rlib")
            check(any(digest(p) == value for p in files), "local library "+name)
    if work:
        binary = work/("cold_sources" if meta["cached"] else "target/release/examples/cold_sources")
        check(digest(binary) == meta["binary"] and digest(work/"observations.jsonl") == meta["journal"],
              "retained executable and journal")
    old = v.ref.release(2)
    new = v.ref.release(3, bytes.fromhex(old[1]["root"]))
    expected = v.ref.typed(*new)
    check([len(f["data"]) for f in new[0]] == [524376]*3+[44, 30]
          and expected["values"] == 393216, "frozen synthetic inputs")
    names = ("direct", "split", "absent", "repair")
    seen, journal, groups, totals = set(), sha256(), defaultdict(list), Counter()
    paths = [f"cycle-{j+1}.json" for j in range(3)]
    check(sorted(meta["records"]) == paths, "three cycles")
    for i, name in enumerate(paths):
        check(digest(directory/name) == meta["records"][name], "cycle digest")
        block = json.loads((directory/name).read_text())
        check(len(block) == 3, "three cold starts")
        for j, cold in enumerate(block):
            mode = names[(i+j) % 3]
            retry = cold.pop("repair", None)
            check(cold["mode"] == mode and (retry is not None) == (mode == "absent"),
                  "balanced cold order and retry")
            if retry:
                check(retry["mode"] == "repair", "one repair")
            pair = Counter()
            for row in ([cold, retry] if retry else [cold]):
                which, r = row["mode"], row["report"]
                journal.update(v.compact(dict(cycle=i, event=row))+b"\n")
                if which == "direct":
                    c = v.observe(row, which, False, new, old, expected, seen)
                    check(c["complete"] and c["payload"] == 1573202, "direct reference")
                    peak = max(ledger["tx"] for _, _, ledger in row["seeds"])
                    c["source_logical"] = sum(seed["cas"]["logical"] for _, seed, _ in row["seeds"])
                    children = sum(row["child_cpu_us"])
                else:
                    c, peak = tcq(v, row, new, old, expected, seen)
                    children = row["child_cpu_us"]
                wall, cpu = r["wall_ns"], r["cpu_ns"]
                stop = 1 if which == "absent" else 3
                sample = {k: c[k] for k in ("rx", "tx", "tcp", "payload", "location_tcp",
                         "location_rx", "location_tx", "local_rosters", "seed_input", "source_logical")}
                sample.update(peak=peak, receiver_input=row["receiver_input"],
                              discovery_ns=wall[0]-r.get("pre_ns", wall[0]),
                              fetch_ns=wall[1]-wall[0], decision_ns=wall[stop],
                              cpu_ns=cpu[stop], active_ns=wall[-1], children_ns=children*1000,
                              elapsed_ns=row["elapsed_ns"], wire=c["rx"]+c["tx"]+
                              c["location_rx"]+c["location_tx"], complete=int(stop == 3))
                groups[which].append(sample)
                pair.update(sample)
                totals.update({k: sample[k] for k in ("payload", "tcp", "location_tcp", "wire", "complete")})
            if retry:
                pair["peak"] = max(groups[k][-1]["peak"] for k in ("absent", "repair"))
                check(pair["payload"] == 1573202 and pair["complete"] == 1, "no duplicate payload")
                groups["combined"].append(pair)
    check(len(seen) == 24 and journal.hexdigest() == meta["journal"], "independent grants and journal")
    check(totals["tcp"] == 63 and totals["location_tcp"] == 42
          and totals["payload"] == 9*1573202 and totals["complete"] == 9, "coverage")
    result = dict(status="PASS", attempts=12, scans=18, typed_values=18*393216,
                  total=totals, filesystem=meta["filesystem"],
                  owner_files=5620, repeated_owner_json=len(v.compact(dict(owner=new[1]))))
    for key in names+("combined",):
        samples = groups[key]
        check(len(samples) == 3, "three samples per method")
        fixed, timings = {}, {}
        for field in samples[0]:
            values = [s[field] for s in samples]
            if field.endswith("_ns"):
                timings[field[:-3]] = [round(fn(values)/1e6, 3) for fn in (min, median, max)]
            elif field == "receiver_input":
                fixed[field] = [min(values), max(values)]
            else:
                check(len(set(values)) == 1, "fixed per-method traffic")
                fixed[field] = values[0]
        if key in ("direct", "split", "combined"):
            fixed["MiB_per_decision_s"] = round(3*1573202*1e9/(1 << 20)/
                                                sum(s["decision_ns"] for s in samples), 4)
        result[key] = dict(per_attempt=fixed, ms=timings)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--support", type=Path, default=HERE.parent/"cell_shared_store")
    parser.add_argument("--records", type=Path, default=HERE/"records")
    parser.add_argument("--work", type=Path, help="also check local executable and journal")
    parser.add_argument("--cached", type=Path, help="also check local linked library digests")
    args = parser.parse_args()
    verify(args.records, args.support.resolve(), args.work, args.cached)
