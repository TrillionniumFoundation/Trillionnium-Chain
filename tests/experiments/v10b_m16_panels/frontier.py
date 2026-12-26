"""Exact public panel sizing under declared synthetic laws. Standard library only."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from math import comb
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
PLAN = HERE / 'PROTOCOL.json'
OLD = (35, 21, 46)
LIMIT = 420
TARGETS = (F(4, 5), F(9, 10))


def require(value):
    if not value:
        raise ValueError("comparison failed")


def check_plan():
    require(sha256(PLAN.read_bytes()).hexdigest() ==
            'ddd84315331c90e03b966ee50eaba7402602115f1d7ab404e1d588091a68c5a9')
    return json.loads(PLAN.read_bytes())


def slots(n):
    front = [sum(j % 10 == k for j in range(n)) for k in range(4)]
    return front + [n - sum(front)]


def minima():
    """Enumerate every positive extension in order of total cost, without resplitting data."""
    needed = set(product((20, 21), (False, True), (False, True)))
    ans = {}
    caps = {x: slots(x) for x in range(155)}
    for total in range(0, 101):
        for a in range(total + 1):
            for b in range(total - a + 1):
                sizes = tuple(x + y for x, y in zip(OLD, (a, b, total - a - b)))
                per = [caps[x] for x in sizes]
                if sum(p[2] for p in per) < 20:
                    continue
                agg = list(map(sum, zip(*per)))
                old_fit = all(p[4] >= k for p, k in zip(per, OLD))
                for g, single, old_train in sorted(needed):
                    if min(agg[:3]) < g or (single and agg[3] < 20) or (old_train and not old_fit):
                        continue
                    key = f"{g}_groups_" + ("single" if single else "multi")
                    key += "_prior_in_train" if old_train else "_capacity"
                    ans[key] = dict(paths=sum(sizes), added=total, sizes=sizes, slots=agg)
                    needed.remove((g, single, old_train))
        if not needed:
            break
    require(not needed)
    for g in (20, 21):
        for single in (True, False):
            k = f"{g}_groups_" + ("single" if single else "multi") + "_capacity"
            require(ans[k]['paths'] == 10*g - 21 + (23-g if single else 0))
    return ans


def fair_cutoffs():
    """Pascal recurrence. Threshold n+1 means impossible."""
    row = [1]
    threshold = []
    for d in range(LIMIT + 1):
        tail = 0
        cutoff = d + 1
        for wins in range(d, d//2, -1):
            tail += row[wins]
            if 80 * tail > 2**d:
                break
            cutoff = wins
        threshold.append(cutoff)
        row = [a+b for a, b in zip([0]+row, row+[0])]
    require(next(i for i, w in enumerate(threshold) if w <= i) == 7)
    # In this finite range, the sum of passing counts passes the pooled primary.
    checks = 0
    for i in range(7, LIMIT+1):
        for j in range(7, LIMIT-i+1):
            require(threshold[i]+threshold[j] >= threshold[i+j])
            checks += 1
    return threshold, checks


def weighted_pass(num, thresholds):
    row = [1]
    scores = []
    for t in thresholds:
        scores.append(sum(row[t:]))
        row = [(10-num)*a+num*b for a, b in zip(row+[0], [0]+row)]
    return scores


def convolve(f, g):
    result = []
    row = [1]
    for n in range(len(f)):
        result.append(sum(c*f[j]*g[n-j] for j, c in enumerate(row)))
        row = [a+b for a, b in zip([0]+row, row+[0])]
    return result


def brute(n, num, t):
    """Direct six-category multinomial. An independent check at minimum capacity."""
    count = 0
    exact = [0]*4
    primary = 0
    mass = 0
    route_pass = [0]*4
    for i in range(n+1):
        for j in range(n-i+1):
            k = n-i-j
            occupancy = comb(n, i)*comb(n-i, j)
            for a, b, c in product(range(i+1), range(j+1), range(k+1)):
                w = a+b+c
                weight = (occupancy*comb(i, a)*comb(j, b)*comb(k, c)
                          * num**w * (10-num)**(n-w))
                mass += weight
                count += 1
                passed = (a >= t[i]) + (b >= t[j]) + (c >= t[k])
                route_pass[passed] += weight
                if w >= t[n]:
                    primary += weight
                    exact[passed] += weight
    den = 30**n
    require(mass == den and count == comb(n+5, 5))
    require(exact[3] == route_pass[3])
    # Probability the primary and every member of a specified subset of r experts pass.
    f = [sum(F(exact[s]*comb(s, r), den*comb(3, r)) for s in range(r, 4)) for r in range(1, 4)]
    first = 3*f[0]**2 - 3*f[1]**2 + f[2]**2
    require(0 <= first <= F(primary, den)**2)
    return dict(outcome_counts=count, primary=F(primary, den), same_expert_AB=first, all_four=f[2])


def display(q):
    return f"{float(q):.10g}"


def workload(n):
    # Smallest raw counts for equal panels and one row per file. Three nonempty classes.
    cal = max(n-3, 20)
    groups = [7, 5, n-12]
    sizes = [10*g-7+(i < cal-(n-3)) for i, g in enumerate(groups)]
    tallies = list(map(sum, zip(*(slots(size) for size in sizes))))
    require(tallies == [n, n, n, cal, 6*(n-3)])
    return dict(panels_each=n, paths=sum(sizes), above_exposed_count=sum(sizes)-sum(OLD),
                training=tallies[-1], calibration=cal,
                evaluate_bundle_model_rows=24*n+12*cal,
                evaluate_bundle_infer_calls=24*((n+63)//64)+12*((cal+63)//64))


def panel_law(num, threshold):
    accepted = weighted_pass(num, threshold)
    pooled = convolve(convolve(accepted, accepted), accepted)
    all_four = [F(v, 30**n) for n, v in enumerate(pooled)]
    base = {}
    for n in (20, 21):
        ref = brute(n, num, threshold)
        require(ref['primary'] == F(accepted[n], 10**n) and ref['all_four'] == all_four[n])
        base[str(n)] = {k: (v if type(v) is int else str(v)) for k, v in ref.items()}
        base[str(n)]['same_expert_AB_decimal'] = display(ref['same_expert_AB'])
    first = {}
    for target in TARGETS:
        for rule in ('independent', 'union_bound'):
            probabilities = [(q**3 if rule == 'independent' else max(F(0), 3*q-2))
                             for q in all_four]
            n = next((i for i in range(20, LIMIT+1) if probabilities[i] >= target), None)
            key = str(target)+'_'+rule
            if n is None:
                first[key] = dict(search_ends=LIMIT, reached=False)
                continue
            prev = max(probabilities[20:n])
            require(prev < target <= probabilities[n])
            first[key] = dict(**workload(n), attained=display(probabilities[n]),
                              best_smaller=display(prev), per_panel=display(all_four[n]))
    return dict(at_capacity=base, first=first), all_four


def main():
    plan = check_plan()
    t, checks = fair_cutoffs()
    power = {}
    for num in (7, 8, 9, 10):
        report, law = panel_law(num, t)
        power[str(F(num, 10))] = report
    # At p=1 all successes, so only route occupancy remains.
    shock = {n: display(law[n]**3 / 2) for n in (21, 40, 80)}
    return dict(source=plan['revision'], capacity=minima(), minimum_wins_by_decisive_count=t[:31],
                combined_sign_threshold_pairs=checks, synthetic_laws=power,
                one_fair_shock_shared_by_all_rows_and_panels=shock, actual_new_independent_observations=0)


if __name__ == '__main__':
    print(json.dumps(main(), indent=2, sort_keys=True))
