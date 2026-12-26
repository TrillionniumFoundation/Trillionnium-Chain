"""Check exact M09 trial inputs, CAS, sockets, typed reads, startup and matched order."""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SNAPSHOT = "984ab6ad177ad2cdf275f7890b427a0ae957b1a1"
TOOLS = {"run.py": "e67b546dd6e64cccf0e78bd2d21f387b14254dffd6e179739037bf6525284d01",
         "shared.rs": "47b8aaf5eaacc3f34522fb64166f9c740801d723c36c59f18cfa35f69d9fcc6f",
         "verify.py": "5c37e01047e0e619510d7625495d588d90246c42e8733229214ad365aeb37571"}


def check(ok, description):
    if not ok:
        raise ValueError(description)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(folder, name):
    spec = spec_from_file_location(name, folder/(name+".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sources(meta, directory):
    check(meta["snapshot"] == SNAPSHOT and meta["inputs"] ==
          "0a997dd3ce7efec2a94448a1b8b5d75ac528ba003e7c22722094eac223bfa50a", "build tree")
    check(meta["nice"] == 10 and meta["jobs"] == 1 and meta["rustc"].startswith("rustc 1.95.0 ")
          and meta["filesystems"]["ram"] == "tmpfs"
          and meta["filesystems"]["disk"] in ("ext4", "xfs", "btrfs"), "capture limits")
    check(meta["script"] == digest(HERE/"run.py") and len(bytes.fromhex(meta["binary"])) == 32,
          "harness identity")
    check(meta["shared"] == TOOLS == {p: digest(directory/p) for p in TOOLS}, "support identity")
    for tag, name, keys in (
            ("fixture", "cell_multisource_delivery", ("run.py", "materials.py", "probe.rs", "verify.py")),
            ("previous", "cell_dht_pinned_retrieval", ("run.py", "fixture.py"))):
        check(meta[tag] == {p: digest(directory.parent/name/p) for p in keys}, tag)
        check(meta[tag] == {p: digest(HERE.parent/name/p) for p in keys}, tag+" checkout")
    staged = load(directory, "run")
    check(sha256(staged.compact(staged.source_files(ROOT))).hexdigest() == meta["inputs"],
          "checked-out pinned build inputs")
    return load(directory, "verify")


def stats(values):
    if not values:
        return None
    return [round(f(values)/1e6, 3) for f in (min, median, max)]


def inspect(folder, directory):
    meta = json.loads((folder/"metadata.json").read_text())
    oracle = sources(meta, directory)
    old = oracle.ref.release(2)
    new = oracle.ref.release(3, bytes.fromhex(old[1]["root"]))
    materials = [old, new]
    typed = [oracle.ref.typed(*f) for f in materials]
    casts = [("direct", False), ("hybrid", False), ("hybrid", True), ("direct", True)]
    orders = ("0132", "1203", "2310", "3021")
    expected = ["disk-1", "ram-1", "ram-2", "disk-2", "disk-3", "ram-3", "ram-4", "disk-4"]
    order = [key+".json" for key in expected]
    check(meta["order"] == order and sorted(meta["records"]) == sorted(order), "record order")
    stamps, outcome = set(), {}
    for kind in ("disk", "ram"):
        counts = Counter()
        lengths = {1: [], 33: []}
        data = {key: {} for key in casts}
        for k, permutation in enumerate(orders):
            name = f"{kind}-{k+1}.json"
            check(digest(folder/name) == meta["records"][name], "cycle digest")
            trial = json.loads((folder/name).read_text())
            ready_base = "record" in trial["primer"]
            slots = [("direct", False)]+[casts[int(j)] for j in permutation]
            for position, ((mode, warm), event) in enumerate(
                    zip(slots, [trial["primer"]]+trial["tests"], strict=True)):
                primer = position == 0
                if "skipped" in event:
                    check(not ready_base and warm and event == dict(skipped="no primer", mode=mode,
                                                                    warm=True), "no primer")
                    counts["skipped"] += 1
                    continue
                check(not warm or ready_base, "warm base")
                counts["scheduled"] += 1
                members = [1, 2, 4] if warm else list(range(5))
                ready = event["ready"]
                check(0 < len(ready) <= len(members), "startup attempts")
                for i, (index, duration, status) in enumerate(ready):
                    check(index == members[i] and duration > 0, "startup order")
                    if status:
                        lengths[33 if index < 3 else 1].append(duration)
                        counts["ready"] += 1
                    else:
                        check(i == len(ready)-1 and duration >= 10_000_000_000
                              and event.get("timeout") == "seed startup", "timed out provider")
                        counts["timeouts"] += 1
                if "record" not in event:
                    check(not ready[-1][2] and event["mode"] == mode and event["warm"] == warm,
                          "no credit")
                    continue
                check(len(ready) == len(members) and all(r[2] for r in ready), "ready roster")
                generation = 0 if primer else 1
                observation = oracle.observe(event["record"], mode, warm, materials[generation],
                                             None if primer else old, typed[generation], stamps)
                check(observation["complete"] == 1 and observation["tcp"] == len(ready),
                      "authorized snapshot and connected peers")
                check([observation[q] for q in ("rx", "tx", "added", "stored")] ==
                      ([525744, 978, 524318, 33] if warm else [1576174, 2412, 1573202, 101]),
                      "traffic and stored counts")
                counts += observation
                if primer:
                    counts["primers"] += 1
                else:
                    wall = event["record"]["report"]["wall_ns"]
                    observation["setup_ns"] = wall[0]
                    observation["merge_ns"] = wall[2]-wall[1]
                    observation["admission_ns"] = wall[3]-wall[2]
                    data[mode, warm][k] = observation
        check(counts["scheduled"]+counts["skipped"] == 20
              and counts["scheduled"] == counts["complete"]+counts["timeouts"], "all attempted")
        groups = {}
        for (mode, warm), samples in data.items():
            group = sum(samples.values(), Counter())
            key = mode+("_warm" if warm else "_cold")
            groups[key] = dict(n=len(samples), time_ms={
                q: stats([v[q+"_ns"] for v in samples.values()])
                for q in ("decision", "cpu", "fetch", "typed", "elapsed")},
                credited_MiB_per_s=(round(group["credited"]*1e9/(1 << 20)/group["decision_ns"], 4)
                                    if samples else None),
                extra_bytes=group["extra_bytes"], sockets=group["tcp"])
        for warm in (False, True):
            a, b = data["direct", warm], data["hybrid", warm]
            matched = a.keys() & b.keys()
            phases = ("setup", "fetch", "merge", "admission", "decision", "elapsed")
            differences = {q: sum(b[k][q+"_ns"]-a[k][q+"_ns"] for k in matched) for q in phases}
            check(sum(differences[q] for q in phases[:4]) == differences["decision"],
                  "paired phase accounting")
            groups["paired_"+("warm" if warm else "cold")] = dict(
                n=len(matched), hybrid_minus_direct_ns=differences,
                mean_delta_ms={q: round(v/len(matched)/1e6, 3) for q, v in differences.items()}
                if matched else {},
                hybrid_faster=sum(a[k]["decision_ns"] > b[k]["decision_ns"] for k in matched))
        outcome[kind] = dict(counts=counts, sizes={
            j: [len(durations), stats(durations)] for j, durations in lengths.items()}, groups=groups)
    check(len(stamps) == 2*sum(row["counts"]["complete"] for row in outcome.values()),
          "independent transient grants")
    print(json.dumps(dict(status="PASS", filesystems=meta["filesystems"], **outcome), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--support", type=Path, default=HERE.parent/"cell_shared_store")
    parser.add_argument("--records", type=Path, default=HERE/"records")
    args = parser.parse_args()
    inspect(args.records, args.support.resolve())
