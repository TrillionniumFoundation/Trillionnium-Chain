"""Independent audit of fixed graph assignments, receipts and quality comparisons."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import sys

PINS = {
    "codec_counts": "a6b78c11b6651e9b9d4152cc565663be2977e281bb7d35f2423959e62add600f",
    "energy_score": "b0758db7b9af01c4192a019b5c279a0e937fc8860624374d3211304d97791bc0",
    "gather_counts": "7d34e1654ae9c4ea1c050afe696f1695bc79a7d02380464395084eded30cc24f",
    "laplace_lock": "f1dd487d12fe5e4ebea8a579cd97394061441a51140b81f7b2a192759709152e",
    "laplace_score": "900370b46f15f88fde8eb691ff630e6c6c9e794004d76e1c7dc64eb27b39a56d",
    "peer_counts": "5d9a77c9bae39a44e2852270adad6eccc7ce548811f9873706c91409e493c8d5",
    "tree_wire": "7b53703d209774dd295cb32f4bc5afbbb3fdd7aed6e72ab1a1e520b5f76ed0a4"
}
KEYS = tuple(combinations(range(4), 2))
OWNERS = ("claude", "gpt", "mini", "o4")


def require(ok, note):
    if not ok:
        raise ValueError(note)


def load(folder):
    docs = {}
    for k, pin in PINS.items():
        raw = (folder/(k+".json")).read_bytes()
        require(sha256(raw).hexdigest() == pin, k)
        docs[k] = json.loads(raw)
    require(docs["laplace_score"]["digest"] == PINS["laplace_lock"], "score input")
    for a, b in (("tree_wire", "laplace_lock"), ("codec_counts", "tree_wire"),
                 ("energy_score", "codec_counts"), ("peer_counts", "laplace_lock"),
                 ("gather_counts", "peer_counts"), ("gather_counts", "laplace_lock")):
        require(docs[a]["files"][b+".json"] == PINS[b], "upstream pin")
    return docs


def edges(graph):
    require(type(graph) is int and 0 <= graph < 64, "graph")
    return {e for k, e in enumerate(KEYS) if graph & (1 << k)}


def degrees(graph, owners):
    pairs = edges(graph)
    require(all(i in owners and j in owners for i, j in pairs), "inactive edge")
    return [sum(i in p for p in pairs) for i in owners]


def distances(graph, owners, start):
    require(owners and type(start) is int and 0 <= start < len(owners)
            and list(owners) == sorted(set(owners)) and set(owners) <= set(range(4)), "root order")
    degrees(graph, owners)
    pairs = edges(graph)
    d = {(i, j): 0 if i == j else 1 if (min(i, j), max(i, j)) in pairs else 100
         for i, j in product(owners, repeat=2)}
    for middle in owners:
        for i, j in product(owners, repeat=2):
            d[i, j] = min(d[i, j], d[i, middle]+d[middle, j])
    ordered = owners[start:]+owners[:start]
    roots = {i: next(j for j in ordered if d[i, j] < 100) for i in owners}
    require(len(set(roots.values()))+len(pairs) == len(owners), "not a forest")
    hops = sum(d[i, r] for i, r in roots.items())
    size = {r: list(roots.values()).count(r) for r in set(roots.values())}
    return hops, size


def assess(lock, score):
    selected = lock["selected"]["sparse"]
    code = selected["code"]
    deg = degrees(code, range(4))
    require(code == score["sparse"] and deg == selected["degree"] and max(deg) <= 2
            and Q(selected["penalized"]) == Q(selected["calibration"])-Q(code.bit_count(), 800),
            "selected graph")
    alternatives = {j for j in range(64) if j != code and j.bit_count() == code.bit_count()}
    matched = {j for j in alternatives if degrees(j, range(4)) == deg}
    require({"alternative"+str(j) for j in alternatives} == set(score["alternatives"]), "alternatives")
    values = score["scores"]
    candidate = values["sparse"]
    full = Q(candidate["full"])
    out = {}
    for name, row in values.items():
        require(len(row["owners"]) == 4 and sum(map(Q, row["owners"]))/4 == Q(row["full"])
                and row["n"] == candidate["n"] and 0 <= row["hits"] <= row["n"], "weights")
        if name != "sparse":
            diff = full-Q(row["full"])
            hits = candidate["hits"]-row["hits"]
            out[name] = dict(group_delta=str(diff), hit_delta=hits, opposite=hits*diff < 0,
                             by_owner=[str(Q(u)-Q(v)) for u, v in zip(candidate["owners"], row["owners"])])
    advantage = True
    for tag, group in (("same_edges", alternatives), ("same_degree", matched)):
        comp = score["controls"][tag]
        require(set(lock[tag]) == group and comp["n"] == len(group), "rewire count")
        if group:
            rates = [Q(score["alternatives"]["alternative"+str(j)]) for j in group]
            avg = sum(rates)/len(rates)
            require(Q(comp["full"]["average"]) == avg and Q(comp["full"]["best"]) == max(rates)
                    and comp["full"]["better"] == sum(r > full for r in rates), "control accuracy")
            out[tag] = dict(n=len(group), delta=str(full-avg))
        else:
            out[tag] = dict(n=0)
        if tag == "same_degree":
            advantage = bool(group and full > avg)
    passed = advantage and all(Q(out[k]["group_delta"]) > 0 for k in ("complete", "pooled", "separate"))
    require(passed == score["passed"], "quality threshold")
    out.update(passed=passed, graph=code, positions=candidate["n"])
    return out


def schedules(data):
    lock = data["laplace_lock"]
    require(list(OWNERS) == lock["owners"] and [list(k) for k in KEYS] == lock["edges"], "codebook")
    for domain, c in (("airline", 15), ("retail", 16)):
        for wave, meta in enumerate(lock["domains"][domain]["waves"]):
            candidates = [(None, meta["selected"]["sparse"], meta["weights"]["sparse"])]
            if wave == 3:
                require(set(meta["leave_out"]) == set(OWNERS), "withdrawal cases")
                for name, info in meta["leave_out"].items():
                    candidates.append((name, info["selected"], info["digest"]))
            for lost, fit, head in candidates:
                members = tuple(i for i in range(4) if OWNERS[i] != lost)
                graph = fit["code"]
                require(degrees(graph, members) == fit["degree"], "degree")
                for offset in range(len(members)):
                    label = domain+"_"+str(wave)+("_minus_"+lost if lost else "")+"_"+str(offset)
                    hops, components = distances(graph, members, offset)
                    yield label, c, graph.bit_count(), hops, components, head


def ledger(values, expected, n, actions):
    require(len(values) == n and all(type(v) is int and v >= 0 for v in values)
            and sum(values) == expected and values[-1] == 24*actions, "cost ledger")


def run(folder):
    data = load(folder)
    plans = list(schedules(data))
    keys = {row[0] for row in plans}
    tree = data["tree_wire"]["cases"]
    codecs = data["codec_counts"]["cases"]
    energy = data["energy_score"]["detail"]
    peers = data["peer_counts"]["schedules"]
    central = data["gather_counts"]["details"]
    require(len(plans) == len(keys) == 56 and all(set(v) == keys for v in
            [tree, *codecs.values(), *energy.values(), *peers.values(), *central.values()]), "root coverage")
    totals = dict(components=0, edges=0, headers=0, actions=0, entries=0, raw_direct=0, raw_tree=0,
                  direct=0, tree=0, fully_rounded=0, direct_better=0, tree_better=0, double=0,
                  q27=0, q29=0, q27_changed=0, q29_changed=0, q27_certified=0, q29_certified=0)
    for label, c, edges_n, jumps, components, head in plans:
        row = tree[label]
        n = row["actions"]
        original = row["raw_reference"]
        uncompressed = 2*16 + 2*(65*66//2+65*c) + 4*65*c
        require(head == row["head"] and row["entries"] == sum(components.values())*65*c and
                row["frames"] == 2*edges_n and row["wire_bytes"] == edges_n*(32+8*(2145+130*c))
                and row["action_differences"] == row["q24_differences"] == 0, "reference")
        require(original == dict(hops=jumps, direct=uncompressed*edges_n, relayed=uncompressed*jumps),
                "uncompressed lengths")
        totals["components"] += len(components)
        totals["edges"] += edges_n
        totals["headers"] += 5*edges_n
        totals["actions"] += n
        totals["entries"] += row["entries"]
        totals["raw_direct"] += original["direct"]
        totals["raw_tree"] += original["relayed"]
        totals["double"] += row["wire_bytes"]
        for mode in energy:
            a, b = energy[mode][label], codecs[mode][label]
            require(n == a["actions"] == b["actions"] and a["changed"] == b["changed"]
                    and b["proved"] == a["coarse"] <= a["blanket"] <= a["paired"] <= n-a["changed"],
                    "propagated guarantee")
        for bits in ("27", "29"):
            p = peers[bits][label]
            ledger(p["bytes_by_kind"], p["bytes"], 5, edges_n)
            require(p["frames"] == 5*edges_n and p["bytes_by_kind"][2:4] ==
                    [edges_n*(16+c*(c-1))]*2 and p["actions"] == n
                    and 0 <= p["certified"] <= n-p["changed"]
                    and 0 <= p["complete"] <= p["components"] == len(components), "local check")
            totals["q"+bits] += p["bytes"]
            totals["q"+bits+"_changed"] += p["changed"]
            totals["q"+bits+"_certified"] += p["certified"]
        for method in ("direct", "tree"):
            g = central[method][label]
            ledger(g["stages"], g["bytes"], 3, edges_n)
            require(g["actions"] == n and g["q24_diff"] == g["missing"] == g["changed"] == 0
                    and set(map(int, g["roots"])) == components.keys(), "root agreement")
            for k, p in g["roots"].items():
                require(p["entries"] == components[int(k)]*65*c and p["missing"] == 0, "component")
                # Sufficient even across columns: compare closest boundary with largest residual.
                if (2*int(p["nearest_twice"]))**2 > int(p["max_squared"]):
                    totals["fully_rounded"] += 1
            totals[method] += g["bytes"]
            totals[method+"_better"] += int(g["bytes"] < peers["27"][label]["bytes"])
    for n, entry in data["peer_counts"]["summaries"].items():
        require(entry["certified"] == totals["q"+n+"_certified"] and entry["bytes"] == totals["q"+n]
                and entry["changed"] == totals["q"+n+"_changed"], "peer total")
    rates, final = {}, {}
    for domain, info in data["laplace_lock"]["domains"].items():
        rows = data["laplace_score"][domain]
        rates[domain] = [assess(lock, row) for lock, row in zip(info["waves"], rows, strict=True)]
        require(len(rows) == 4, "stages")
        last = rates[domain][-1]
        final[domain] = dict(positions=last["positions"], group_vs_independent=last["separate"]["group_delta"],
                             hits_vs_independent=last["separate"]["hit_delta"],
                             hits_vs_complete=last["complete"]["hit_delta"])
    gate = all(r[-1]["passed"] for r in rates.values())
    require(gate == data["laplace_score"]["passed"], "outcome")
    ratios = {k: str(Q(totals["q27"]-totals[k], totals[k])) for k in ("raw_tree", "raw_direct", "tree", "direct")}
    return dict(inputs=PINS, transport=totals, q27_relative=ratios, quality=rates, final=final,
                passes=gate, passing_stages=sum(int(s["passed"]) for r in rates.values() for s in r),
                observed_executions_are_independent_challenges=False)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2))
