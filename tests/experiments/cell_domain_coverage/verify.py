"""Independent checks for the finite Cell placement and scheduling model."""
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations, combinations_with_replacement, product
import json
from pathlib import Path

import model

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("prior_oracle", HERE.parent/"cell_multisource_delivery"/"verify.py")
reference = module_from_spec(spec)
spec.loader.exec_module(reference)


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def mask(names):
    return sum(1 << "ABCD".index(ch) for ch in names)


def costs_and_payloads(output):
    """Recompute full files, replicas and per-source application framing from the prior fixture."""
    older, parent = reference.release(2)
    newer, owner = reference.release(3, bytes.fromhex(parent["root"]))
    old_chunks, new_chunks = [], []
    for files, blocks in ((older, old_chunks), (newer, new_chunks)):
        for member in files:
            payload = member["data"]
            blocks.append([payload[i:i+16384] for i in range(0, len(payload), 16384)])
    old = {p for file in old_chunks for p in file}
    new = {p for file in new_chunks for p in file}
    check(len(old & new) == 68 and len(new-old) == 33 and len(new | old) == 134, "fixture")
    facts = output["fixture"]
    check(facts["roots"] == [parent["root"], owner["root"]]
          and len(set(parent["keys"]+owner["keys"])) == facts["manifests"] == 10, "release IDs")
    check(facts["storage_bytes"] == dict(separate_files=6292808, equal_files=5243968,
                                         equal_pieces=4195040), "replica cost")
    for name, items in (("cold", new), ("update", new-old), ("joint", new | old),
                        ("separate", list(new)+list(old))):
        record = facts["work"][name]
        check(record["pieces"] == len(items) and record["payload"] == sum(map(len, items)), name)
    rotated = output["rotated"]
    pools = {d: set() for d in "ABCD"}
    locate = {}
    for copies, blocks in ((rotated["first"], old_chunks), (rotated["second"], new_chunks)):
        for names, parts in zip(copies, blocks, strict=True):
            for domain in names:
                pools[domain].update(parts)
            for part in parts:
                locate.setdefault(part, set()).update(names)
    by_domain = [sum(map(len, pool)) for pool in pools.values()]
    check(by_domain == rotated["payload_by_domain"] and max(by_domain) == 1310896
          and sum(by_domain) == rotated["storage_bytes"] == 4719504, "rotated payload")
    check(all(not old.issubset(pool) and not new.issubset(pool) for pool in pools.values()),
          "no complete single domain in rotated design")
    check(Counter("".join(sorted(v)) for v in locate.values()) == rotated["groups"]["joint"],
          "rotated eligibility")
    costs = {}
    for name, known in (("cold", set()), ("update", old)):
        traffic = []
        for file, parts in zip(newer, new_chunks, strict=True):
            missing = [p for p in parts if p not in known]
            traffic.append(reference.frames(len(file["data"]), len(parts), len(missing),
                                             sum(map(len, missing))) if missing else (0, 0))
        totals = [sum(v) for v in zip(*traffic)]
        check(totals == ([1576174, 2412] if not known else [525744, 978]), "application framing")
        costs[name] = [v[0] for v in traffic]
    return costs


def assignment_check(costs, copies, record):
    """Dynamic programming over residual loads, including the chosen source string."""
    worst = 0
    for lost in "ABCD":
        jobs = [(cost, model.label(group).replace(lost, "")) for cost, group in
                zip(costs, copies, strict=True) if cost]
        value = record["by_missing_domain"][lost]
        loads = Counter()
        states = {(0, 0, 0, 0)}
        for (charge, available), picked in zip(jobs, value["sources"], strict=True):
            check(picked in available, "source available after domain loss")
            loads[picked] += charge
            states = {tuple(load[i]+charge*(chosen == d) for i, d in enumerate("ABCD"))
                      for load in states for chosen in available}
        best = min(map(max, states))
        check(best == value["peak"] == max(loads.values()), "whole-member optimum")
        worst = max(best, worst)
    check(worst == record["worst"], "whole-member worst case")


def search_again(summary):
    """Use every subset of roles and every lost domain instead of subsets of providers."""
    sizes = dict(cold=[33, 33, 33, 1, 1], update=[0, 16, 16, 0, 1],
                 separate=[66, 66, 66, 2, 2], joint=[33, 49, 49, 1, 2])
    costs = {subset: [sum(x[j] for j in range(5) if subset >> j & 1)
                      for x in sizes.values()] for subset in range(1, 32)}
    hist = {k: Counter() for k in sizes}
    two = Counter()
    simultaneous = 0
    pairs = [mask("".join(p)) for p in combinations("ABCD", 2)]
    for layout in product(pairs, repeat=5):
        result = [0]*4
        union = [0]*32
        for subset, amounts in costs.items():
            low = subset & -subset
            group = union[subset] = union[subset-low] | layout[low.bit_length()-1]
            capacity = min((group & live).bit_count() for live in (14, 13, 11, 7))
            for i, demand in enumerate(amounts):
                result[i] = max(result[i], (demand+capacity-1)//capacity)
        for key, ticks in zip(sizes, result, strict=True):
            hist[key][str(ticks)] += 1
        simultaneous += int(result == [34, 16, 68, 49])
        two[str(sum(all(p & live for p in layout) for live in pairs))] += 1
    check(hist == summary["horizons"] and two == summary["two_loss_live_pairs"], "all placements")
    check(simultaneous == summary["all_file_aligned_minima"] == 936, "simultaneous optima")


def minimum_storage():
    """Check all minimum-total candidates up to a relabeling fixing the base on AB."""
    pairs = list(combinations("ABCD", 2))
    choices = [(a, b) for a in pairs for b in pairs if len(set(a) | set(b)) == 3]
    minimum, favorable, tried = 10**9, 0, 0
    for left, right in product(choices, repeat=2):
        bulk = []
        for domain in "ABCD":
            bulk.append((524376 if domain in "AB" else 0)
                        + sum((0, 524376, 786520)[int(domain in old)+int(domain in new)]
                              for old, new in (left, right)))
        for rules, env2, env3 in product(pairs, repeat=3):
            tried += 1
            peak = max(b+44*(d in rules)+30*(d in env2)+30*(d in env3)
                       for d, b in zip("ABCD", bulk, strict=True))
            minimum = min(minimum, peak)
            if peak > 1310896:
                continue
            # Exact one-outage joint test for each possible peak minimizer.
            profile = Counter({mask("AB"): 33})
            for old, new in (left, right):
                profile[mask(old)] += 16
                profile[mask(new)] += 16
                profile[mask(set(old) | set(new))] += 17
            profile[mask(rules)] += 1
            profile[mask(env2)] += 1
            profile[mask(env3)] += 1
            if model.robust(profile, 1) == 45:
                favorable += 1
    check(tried == 124416 and minimum == 1310896 and favorable > 0, "minimum-total class")
    return dict(candidates=tried, smallest_peak=minimum, peak_and_joint_optima=favorable)


def exhaustive_tiny():
    """Exact scheduling by reachable job sets, independent of flow or cut computation."""
    count = 0
    patterns = list(product(range(8), repeat=2))
    for jobs in combinations_with_replacement(range(1, 8), 3):
        supply = Counter(jobs)
        choices = {}
        for state in range(8):
            reachable = {0}
            for bit in (1, 2, 4):
                if state & bit:
                    reachable |= {done | (1 << i) for done in reachable for i, elig in
                                  enumerate(jobs) if elig & bit and not done >> i & 1}
            choices[state] = reachable
        for a, b in patterns:
            for u, v in ((0, 3), (1, 1), (1, 2), (2, 1), (2, 2)):
                best = max((x | y).bit_count() for x in choices[a] for y in choices[b]
                           if x.bit_count() <= u and y.bit_count() <= v and not x & y)
                answer = model.window(supply, [a, b], [u, v], n=3)
                check(best == answer["pieces_scheduled"], "finite matching counterexample")
                count += 1
    return count


def schedules(row, ticks):
    """Exercise full-sized integral schedules immediately below and at the robust horizon."""
    needs = Counter({mask(k): q for k, q in row.items()})
    failures = 0
    for survivor in (14, 13, 11, 7):
        for horizon in (ticks-1, ticks):
            result = model.dispatch(needs, [survivor]*horizon, [3]*horizon)
            check(all(0 <= t < horizon and survivor & group & (1 << d) for t, d, group in result),
                  "eligible source")
            check(len(set((t, d) for t, d, _ in result)) == len(result), "upload seats")
            check(max(Counter(t for t, _, _ in result).values(), default=0) <= 3, "receiver seats")
            assigned = Counter(g for _, _, g in result)
            check(assigned <= needs, "piece counts")
            if horizon == ticks:
                check(assigned == needs, "deadline met")
            else:
                failures += assigned != needs
    check(failures > 0, "strict lower horizon")


def verify():
    output = json.loads((HERE/"results.json").read_text())
    check(output == model.report(), "retained report")
    costs = costs_and_payloads(output)
    search_again(output["search"])
    groups = 0
    for name, values in output["plans"].items():
        for slot in values["slots"].values():
            schedules(slot["groups"], slot["one_loss"])
            groups += 1
        if name != "striped":
            for scenario, bill in costs.items():
                assignment_check(bill, model.LAYOUTS[name], output["per_domain_response_budget"]
                                 [name][scenario])
    rotated = output["rotated"]
    for name, row in rotated["groups"].items():
        schedules(row, rotated["one_loss"][name])
        groups += 1
    fixed = rotated["fixed_member_sources"]
    copies = tuple(map(mask, rotated["first"]+rotated["second"]))
    assignment_check(costs["cold"]+costs["update"], copies, fixed["response_bytes"])
    assignment_check([33, 33, 33, 1, 1, 0, 16, 16, 0, 1], copies, fixed["piece_slots"])
    check(fixed["piece_slots"]["worst"] == 49 and fixed["response_bytes"]["worst"] == 787827,
          "source granularity")
    check(output["windows"]["40"]["shortfall"] == 3 and
          output["windows"]["43"]["shortfall"] == 0, "window counterexample")
    check(model.robust({3: 1}, 2) is None and model.robust({3: 1}, 1) == 1, "copy floor")
    tiny = exhaustive_tiny()
    check(tiny == 26880, "tiny exhaustive coverage")
    print(json.dumps(dict(status="PASS", aligned=6**5, full_schedules=groups*8,
                          dynamic_tiny=tiny, fixed_member_assignments=10*4,
                          minimum_total_class=minimum_storage()), sort_keys=True))


if __name__ == "__main__":
    verify()
