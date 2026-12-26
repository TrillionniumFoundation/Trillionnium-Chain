"""Offline verification with an optional replay against the original public Python evaluator."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from math import comb
from pathlib import Path
import argparse
import json
import subprocess
import sys
from frontier import HERE, OLD, main as compute, require, check_plan


def alternative_capacity():
    # DP over class lengths, B slots and calibration slots. Keep minimum displaced old paths.
    states = {(0, 0, 0): 0}
    for prior in OLD:
        next_states = defaultdict(lambda: 10**6)
        for (total, b, c), displaced in states.items():
            for n in range(prior, 192-total):
                train = (n//10)*6 + max(0, n % 10 - 4)
                key = total+n, b+(n+7)//10, c+(n+6)//10
                next_states[key] = min(next_states[key], displaced + max(0, prior-train))
        states = next_states
    results = {}
    for g, single, train_only in product((20, 21), (True, False), (True, False)):
        value = min((n, d) for (n, b, c), d in states.items()
                    if b >= g and (not single or c >= 20) and (not train_only or not d))
        k = f"{g}_groups_" + ("single" if single else "multi")
        k += "_prior_in_train" if train_only else "_capacity"
        results[k] = value
    require(results['20_groups_multi_capacity'] == (179, 3))
    require(results['20_groups_single_capacity'] == (182, 3))
    return results


def check_original(data):
    require(data['actual_new_independent_observations'] == 0)
    require(data['source']['revision'] == check_plan()['revision'])
    require(data['source']['exposed_paths'] == list(OLD))
    cmp = data['comparison']
    require(cmp['all_control_tie'] == 'current' and not cmp['nineteen_unanimous_pass'])
    count = sum(80*sum(comb(w+l, j) for j in range(w, w+l+1)) <= 2**(w+l)
                for w in range(21) for l in range(21-w) if w > l)
    require(cmp['triangle_cases'] == 231 and cmp['triangle_passes'] == count)
    require(cmp['cutoff_boundary_checks'] == 828)
    for first, obs in cmp['tiny_gain'].items():
        mean = (9*F(1, 250)+F(1, int(first))-F(1, 25))/20
        require(F(obs['mean']) == mean and obs['gate'] == (mean > 0))
        require(obs['score'] == max(0, int(1000000*mean)))
    expected = dict(all_singletons=(191, 191, 744), doubleton=(179, 185, 744),
                    shared=(182, 182, 720), disjoint=(182, 182, 720))
    require(set(data['synthetic']) == set(expected))
    for mode, r in data['synthetic'].items():
        require(not r['authorized'] and r['selected'] == 'mean_merge')
        require((sum(r['files'].values()), sum(r['rows'].values()), r['evaluation_model_rows']) == expected[mode])
        require(r['evaluation_model_rows'] == 8*sum(r['rows'][p] for p in r['wins_losses_scores'])
                + 12*r['rows']['calibration'])
        scores = {k: F(int(x), int(y)) for k, (x, y) in r['controls'].items()}
        require(scores['mean_merge'] == 1 and sum(x == 1 for x in scores.values()) == 1)
        pass_sets = {}
        for p, tests in r['wins_losses_scores'].items():
            require(tests[0] == [r['files'][p], 0, 1000000])
            require(sum(w for w, _, _ in tests[1:]) == r['rows'][p])
            for i, (w, l, score) in enumerate(tests[1:]):
                require(l == 0)
                total = F(w) - (F(1, 2) if mode == 'doubleton' and i < 2 else 0)
                require(score == (int(total*1000000/r['files'][p]) if 2**w >= 80 else 0))
            pass_sets[p] = {i for i, t in enumerate(tests[1:]) if t[2]}
        require(sorted(pass_sets['evaluation_a'] & pass_sets['evaluation_b']) ==
                r['common_positive_marginals_AB'])
        require((len(set.intersection(*pass_sets.values())) == 3) == r['all_twelve_positive'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path)
    args = p.parse_args()
    raw = (HERE/'original.json').read_bytes()
    require(sha256(raw).hexdigest() == '877e82bf51cc19024acb4647e0930cf413f43894ea58126a7982e814923df271')
    check_original(json.loads(raw))
    expected = json.loads((HERE/'capacity.json').read_bytes())
    require(json.loads(json.dumps(compute())) == expected)
    for key, (paths, _) in alternative_capacity().items():
        require(expected['capacity'][key]['paths'] == paths)
    if args.repo:
        replay = subprocess.check_output([sys.executable, '-B', str(HERE/'original.py'),
                                          '--repo', str(args.repo.resolve(strict=True))])
        require(raw == replay)
        print('PASS original assessor and four synthetic frozen bundles')
    print('PASS eight path minima, conditional planning probabilities and recorded boundaries')
    print('Independent observations added 0')


if __name__ == '__main__':
    main()
