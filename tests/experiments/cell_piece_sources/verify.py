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
    check(meta["scripts"] == {p: digest(HERE/p) for p in ("piece.rs", "run.py")}, "scripts")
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
    if name == "split":
        return [(i, tuple(j for j in range(8, 24) if j % 2 == parity))
                for i in (1, 2) for parity in (0, 1)]+[(4, (0,))]
    indices = tuple(range(33)) if name == "intact" else tuple(range(8, 24))
    return [(1, indices), (2, indices), (4, (0,))]


def ledger(oracle, row, files, old):
    profile = row["mode"]
    known = {p for f in old for p in oracle.ref.pieces(f["data"])}
    missing = {(i, j) for i, f in enumerate(files) for j, p in enumerate(oracle.ref.pieces(f["data"]))
               if p not in known}
    totals = Counter()
    plan = deployment(profile)
    ports, loads, provisioned = [], [], set()
    wires = [files[i]["wire"] for i in (1, 2, 4)]
    for packet, (role, indices) in zip(row["sources"], plan, strict=True):
        ready, server = packet["ready"], packet["ledger"]
        port = ready["port"]
        check(0 < port <= 65535 and port not in ports, "distinct source port")
        ports.append(port)
        parts = oracle.ref.pieces(files[role]["data"])
        supplied = {(role, i) for i in indices}
        check(not provisioned & supplied, "no overlapping source payload")
        provisioned |= supplied
        assigned = supplied & missing
        check(bool(assigned), "every provider contributes")
        data = sum(len(parts[i]) for i in indices)
        expected = oracle.compact(dict(role=role, manifests=[v.hex() for v in wires],
                                       pieces=[[i, parts[i].hex()] for i in indices]))
        check(packet["input"] == len(expected), "provider setup input")
        logical = data+32*len(indices)+sum(len(w)+32 for w in wires)
        check(ready["cache"] == [logical, len(indices), 3]
              and ready["mask"] == sum(1 << i for i in indices)
              and ready["role"] == role and ready["id"] == files[role]["key"].hex(),
              "only provisioned pieces and three declarations")
        check(ready["prepare_cpu_ns"] > 0 and ready["prepare_ns"] > 0
              and server["cpu_ns"] > ready["prepare_cpu_ns"]
              and server["elapsed_ns"] > ready["prepare_ns"], "provider clocks")
        limit = 256 if role == 4 else 150000 if profile == "split" else 300000
        # One TCQ3 inventory query for each of the three changed files. Payload queries
        # have a 37-byte prefix and every response has a 9-byte prefix.
        page_sizes = [(len(oracle.ref.pieces(files[i]["data"]))+7)//8 for i in (1, 2, 4)]
        requests = len(wires)+len(assigned)
        payload = sum(len(parts[j]) for _, j in assigned)
        sent = payload+9*requests+sum(page_sizes)
        tx = 43*len(wires)+37*len(assigned)
        check(ready["ceiling"] == limit and sent <= limit
              and server["connections"] == server["workers"] == 1 and server["overloaded"] == 0
              and server["attempted"] == requests+1 <= 32
              and server["completed"] == requests and server["sent"] == sent, "source budget and EOF")
        totals.update(payload=payload, arrived=len(assigned), tcp=1, requests=requests, tx=tx, rx=sent,
                      seed_input=len(expected), source_payload=data, source_logical=logical,
                      source_budget=limit, source_cpu_ns=server["cpu_ns"], provisioned=len(indices))
        loads.append(sent)
    check(provisioned >= missing and (profile == "intact" or provisioned == missing), "union")
    check(totals["source_budget"] == 600256 and totals["requests"] <= 64
          and totals["tcp"] <= 5 and totals["rx"] <= 1 << 20, "common quotas")
    transport = row["report"]["transport"]
    check(transport == dict(cached=68, chunks=33, payload=524318, rejected=0,
                            suppliers=sorted(ports), tcp=totals["tcp"], requests=totals["requests"],
                            rx=totals["rx"]), "whole-version TCQ3 observation")
    check(totals["payload"] == 524318 and totals["arrived"] == 33, "payload conservation")
    return ports, totals, max(loads)


def tcq(oracle, row, new, old, expected, seen):
    files, owner = new
    r = row["report"]
    ports, c, peak = ledger(oracle, row, files, old[0])
    check(row["owner_files"][:2] == [2047, 3573] and len(row["owner_files"]) == 4, "full grant")
    for item in row["owner_files"][2:]:
        check(len(bytes.fromhex(item)) == 32 and item not in seen, "independent credential")
        seen.add(item)
    parent = bytes.fromhex(old[1]["content"])
    req = dict(owner=owner, mode=row["mode"], providers=ports, ports=[0]*5, operations=["0"*64]*5,
               parent=parent[8:8+int.from_bytes(parent[4:8], "big")].hex(), parent_pin=old[1]["tcv1"])
    check(row["receiver_input"] == len(oracle.compact(req)), "local receiver input")
    initial = oracle.ref.inventory(old[0])
    prepared = [initial[0]+sum(len(f["wire"])+32 for f in files), initial[1], initial[2]+len(files)]
    complete = oracle.ref.inventory(old[0]+files)
    check(r["version"] == owner["tcv1"] and r["content"] == owner["tcv2"]
          and r["state"] == [initial, prepared, complete], "manifests and complete cache")
    wall, cpu = r["wall_ns"], r["cpu_ns"]
    check(all(len(v) == 5 and v[0] > 0 and v == sorted(v) for v in (wall, cpu))
          and wall[1]-wall[0] < 10_000_000_000 and wall[4] < 20_000_000_000
          and row["elapsed_ns"] > wall[-1] and row["child_cpu_us"] > 0, "receiver limits")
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
        binary = work/("piece_sources" if meta["cached"] else "target/release/examples/piece_sources")
        check(digest(binary) == meta["binary"] and digest(work/"observations.jsonl") == meta["journal"],
              "retained executable and journal")
    old = v.ref.release(2)
    new = v.ref.release(3, bytes.fromhex(old[1]["root"]))
    a, b = v.ref.typed(*old), v.ref.typed(*new)
    names = ("direct", "intact", "sparse", "split")
    orders = ("0132", "1203", "2310", "3021")
    seen, journal, groups, all_totals = set(), sha256(), defaultdict(list), Counter()
    paths = [f"cycle-{j+1}.json" for j in range(4)]
    check(sorted(meta["records"]) == paths, "four cycles")
    for i, (name, order) in enumerate(zip(paths, orders, strict=True)):
        check(digest(directory/name) == meta["records"][name], "cycle digest")
        block = json.loads((directory/name).read_text())
        primer = v.observe(block["primer"], "direct", False, old, None, a, seen)
        all_totals.update(rx=primer["rx"], tx=primer["tx"], tcp=primer["tcp"], payload=primer["payload"])
        for row, slot in zip(block["tests"], order, strict=True):
            mode = names[int(slot)]
            check(row["mode"] == mode, "balanced order")
            journal.update(v.compact(dict(cycle=i, event=row))+b"\n")
            wall, cpu = row["report"]["wall_ns"], row["report"]["cpu_ns"]
            if mode == "direct":
                c = v.observe(row, mode, True, new, old, b, seen)
                check(c["complete"] and c["payload"] == 524318, "direct reference")
                peak = max(ledger["tx"] for _, _, ledger in row["seeds"])
                c["source_payload"] = sum(len(new[0][i]["data"]) for i in (1, 2, 4))
                c["source_logical"] = sum(seed["cas"]["logical"] for _, seed, _ in row["seeds"])
                children = sum(row["child_cpu_us"])
            else:
                c, peak = tcq(v, row, new, old, b, seen)
                children = row["child_cpu_us"]
            all_totals.update(rx=c["rx"], tx=c["tx"], tcp=c["tcp"], payload=c["payload"])
            groups[mode].append(dict(prep_ns=wall[0], transfer_ns=wall[1]-wall[0],
                                     extra_ns=wall[2]-wall[1], decision_ns=wall[3],
                                     typed_ns=wall[-1], cpu_ns=cpu[3], elapsed_ns=row["elapsed_ns"],
                                     children_ns=children*1000, peak=peak, rx=c["rx"], tx=c["tx"],
                                     tcp=c["tcp"], seed_input=c["seed_input"],
                                     receiver_input=row["receiver_input"], source_payload=c["source_payload"],
                                     source_logical=c["source_logical"], payload=c["payload"]))
    check(len(seen) == 40 and journal.hexdigest() == meta["journal"], "independent grants and journal")
    check(all_totals["tcp"] == 76 and all_totals["payload"] == 4*1573202+16*524318, "coverage")
    result = dict(status="PASS", releases=20, scans=40, typed_values=40*393216,
                  total=all_totals, filesystem=meta["filesystem"],
                  owner_files=5620, repeated_owner_json=len(v.compact(dict(owner=new[1]))))
    for key in names:
        samples = groups[key]
        check(len(samples) == 4, "four candidates per method")
        fixed, timings = {}, {}
        for field in samples[0]:
            values = [s[field] for s in samples]
            if field.endswith("_ns"):
                timings[field[:-3]] = [round(fn(values)/1e6, 3) for fn in (min, median, max)]
            else:
                check(len(set(values)) == 1, "fixed per-method traffic")
                fixed[field] = values[0]
        fixed["new_MiB_per_s"] = round(4*524318*1e9/(1 << 20)/sum(s["decision_ns"] for s in samples), 4)
        result[key] = dict(per_release=fixed, ms=timings)
    result["split_earlier"] = {k: sum(a["decision_ns"] < b["decision_ns"]
                                      for a, b in zip(groups["split"], groups[k], strict=True))
                               for k in names if k != "split"}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--support", type=Path, default=HERE.parent/"cell_shared_store")
    parser.add_argument("--records", type=Path, default=HERE/"records")
    parser.add_argument("--work", type=Path, help="also check local executable and journal")
    parser.add_argument("--cached", type=Path, help="also check local linked library digests")
    args = parser.parse_args()
    verify(args.records, args.support.resolve(), args.work, args.cached)
