#!/usr/bin/env python3
"""Exact finite checks for replicated-shard failure-domain conditions.

Standard library only. No network, repository mutation, native loading or random
sampling. The preregistered labelled placement space includes empty supports;
all-stored placements are also counted separately. A placement counts one
(codeword, shard index, domain) incidence, not unique deduplicated blob bytes.
"""
from __future__ import annotations
import argparse
from fractions import Fraction
import hashlib
from itertools import product
import json
from math import comb
from pathlib import Path
import sys


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fraction_json(value: Fraction) -> dict[str, int]:
    return {"numerator": value.numerator, "denominator": value.denominator}


def placement_record(D: int, supports: tuple[int, ...]) -> dict:
    rows = [[] for _ in range(D)]
    for i, a in enumerate(supports):
        for d in range(D):
            if a & (1 << d):
                rows[d].append(i)
    return {
        "support_masks": list(supports),
        "support_domains": [[d for d in range(D) if a & (1 << d)] for a in supports],
        "domain_shard_sets": rows,
        "replication_degrees": [a.bit_count() for a in supports],
        "incidences": sum(a.bit_count() for a in supports),
        "all_labels_stored": all(supports),
    }


def profile_record(D: int, n: int, f: int, k: int) -> dict:
    return {
        "D": D, "n": n, "f": f, "k": k,
        "survivor_incidence_lower_bound": (D * k + D - f - 1) // (D - f),
        "all_stored_combined_lower_bound": max(n, (D * k + D - f - 1) // (D - f)),
        "robust_placements": 0,
        "robust_all_stored_placements": 0,
        "minimum_incidences": None,
        "minimum_all_stored_incidences": None,
        "minimum_example_support_masks": None,
        "minimum_all_stored_example_support_masks": None,
        "minimum_placement_count": 0,
        "minimum_all_stored_placement_count": 0,
        "incidence_bound_met_but_not_robust": 0,
        "average_loss_bound_met_but_not_robust": 0,
        "both_bounds_met_but_not_robust": 0,
        "all_stored_both_bounds_met_but_not_robust": 0,
    }


def inspect_grid(D: int, n: int) -> dict:
    """Enumerate each labelled support tuple, including A_i=empty, exactly once."""
    width = 1 << D
    all_domains = width - 1
    faults_by_size = [[F for F in range(width) if F.bit_count() == f] for f in range(D + 1)]
    weights = [[comb(D - r, f - r) if r <= f else 0 for r in range(D + 1)] for f in range(D)]
    profiles = [[profile_record(D, n, f, k) for k in range(1, n + 1)] for f in range(D)]
    label_sizes = [s.bit_count() for s in range(1 << n)]
    label_low_indices = [((s & -s).bit_length() - 1) if s else -1 for s in range(1 << n)]
    placements = 0
    all_stored_count = 0
    fault_checks = 0
    cut_checks = 0
    average_identity_checks = 0
    for supports in product(range(width), repeat=n):
        placements += 1
        all_stored = all(supports)
        all_stored_count += int(all_stored)
        degrees = [a.bit_count() for a in supports]
        m = sum(degrees)
        rows = [0] * D
        for i, a in enumerate(supports):
            for d in range(D):
                if a & (1 << d):
                    rows[d] |= 1 << i
        losses = [0] * width
        # Independent domain->shard union and shard->domain containment views.
        for F in range(width):
            alive_union = 0
            for d in range(D):
                if not F & (1 << d):
                    alive_union |= rows[d]
            lost = sum((a & (all_domains ^ F)) == 0 for a in supports)
            if n - lost != alive_union.bit_count():
                raise AssertionError(("union/containment", D, n, supports, F))
            losses[F] = lost
            fault_checks += 1
        # Compute every nonempty label-subset support union once.
        support_unions = [0] * (1 << n)
        min_union_size = [D + 1] * (n + 1)
        for labels in range(1, 1 << n):
            low = labels & -labels
            u = support_unions[labels ^ low] | supports[label_low_indices[labels]]
            support_unions[labels] = u
            ell = label_sizes[labels]
            if u.bit_count() < min_union_size[ell]:
                min_union_size[ell] = u.bit_count()
        for f in range(D):
            failures = faults_by_size[f]
            max_lost = max(losses[F] for F in failures)
            total_lost = sum(losses[F] for F in failures)
            formula_total = sum(weights[f][r] for r in degrees)
            if total_lost != formula_total:
                raise AssertionError(("average-loss identity", D, n, f, supports))
            average_identity_checks += 1
            for k, pr in enumerate(profiles[f], start=1):
                robust = max_lost <= n - k
                dual_cut = min_union_size[n - k + 1] >= f + 1
                if robust != dual_cut:
                    raise AssertionError(("label-cut equivalence", D, n, f, k, supports))
                cut_checks += 1
                incidence_met = m >= pr["survivor_incidence_lower_bound"]
                average_met = total_lost <= (n - k) * len(failures)
                if robust:
                    if not incidence_met or not average_met or (all_stored and m < n):
                        raise AssertionError(("necessary bound", D, n, f, k, supports))
                    pr["robust_placements"] += 1
                    old = pr["minimum_incidences"]
                    if old is None or m < old:
                        pr["minimum_incidences"] = m
                        pr["minimum_example_support_masks"] = list(supports)
                        pr["minimum_placement_count"] = 1
                    elif m == old:
                        pr["minimum_placement_count"] += 1
                    if all_stored:
                        pr["robust_all_stored_placements"] += 1
                        old = pr["minimum_all_stored_incidences"]
                        if old is None or m < old:
                            pr["minimum_all_stored_incidences"] = m
                            pr["minimum_all_stored_example_support_masks"] = list(supports)
                            pr["minimum_all_stored_placement_count"] = 1
                        elif m == old:
                            pr["minimum_all_stored_placement_count"] += 1
                else:
                    pr["incidence_bound_met_but_not_robust"] += int(incidence_met)
                    pr["average_loss_bound_met_but_not_robust"] += int(average_met)
                    both = incidence_met and average_met
                    pr["both_bounds_met_but_not_robust"] += int(both)
                    pr["all_stored_both_bounds_met_but_not_robust"] += int(both and all_stored)
    expected = 1 << (D * n)
    expected_all_stored = (width - 1) ** n
    if placements != expected or all_stored_count != expected_all_stored:
        raise AssertionError(("coverage", D, n))
    flat = [pr for fs in profiles for pr in fs]
    for pr in flat:
        if pr["minimum_incidences"] is None or pr["minimum_all_stored_incidences"] is None:
            raise AssertionError(("missing feasible placement", D, n, pr["f"], pr["k"]))
        if pr["f"] == 0:
            if pr["minimum_incidences"] != pr["k"] or pr["minimum_all_stored_incidences"] != n:
                raise AssertionError(("f=0 exact optimum", pr))
        if pr["k"] == n:
            if pr["minimum_incidences"] != n * (pr["f"] + 1):
                raise AssertionError(("k=n exact optimum", pr))
    return {
        "D": D, "n": n,
        "labelled_placements_checked": placements,
        "all_stored_placements_checked": all_stored_count,
        "union_containment_fault_checks_including_all_D_failed": fault_checks,
        "exact_f_average_identity_checks": average_identity_checks,
        "profile_dual_cut_checks": cut_checks,
        "all_checks_passed": True,
        "profiles": flat,
    }


def evaluate(D: int, n: int, k: int, f: int, supports: tuple[int, ...]) -> dict:
    assert len(supports) == n
    failures = [F for F in range(1 << D) if F.bit_count() == f]
    losses = [(F, sum(a & ~F == 0 for a in supports)) for F in failures]
    maximum = max(v for _, v in losses)
    average = Fraction(sum(v for _, v in losses), len(losses))
    degrees = [a.bit_count() for a in supports]
    degree_average = sum((Fraction(comb(f, r), comb(D, r)) if r <= f else Fraction(0)) for r in degrees)
    assert average == degree_average
    data = placement_record(D, supports)
    data.update({
        "D": D, "n": n, "k": k, "f": f,
        "failure_sets": [{"domain_mask": F, "lost_distinct_shards": v, "surviving_distinct_shards": n - v} for F, v in losses],
        "worst_lost_distinct_shards": maximum,
        "worst_surviving_distinct_shards": n - maximum,
        "average_loss": fraction_json(average),
        "robust": maximum <= n - k,
        "incidence_lower_bound": (D * k + D - f - 1) // (D - f),
        "average_necessary_condition_met": average <= n - k,
    })
    return data


def exact_joint_probability(D: int, stripes: list[tuple[tuple[int, ...], int]], p: Fraction) -> Fraction:
    result = Fraction(0)
    for F in range(1 << D):
        if all(sum(bool(a & ~F) for a in supports) >= k for supports, k in stripes):
            result += (1 - p) ** F.bit_count() * p ** (D - F.bit_count())
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--manifest', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    raw_manifest = args.manifest.read_bytes()
    manifest = json.loads(raw_manifest)
    source_sha = digest(Path(__file__).read_bytes())
    if source_sha != manifest['source_sha256']:
        raise SystemExit('Frozen source SHA mismatch')
    if args.output.exists():
        raise SystemExit('Refusing to overwrite an existing result')
    grid = [(x['D'], x['n']) for x in manifest['grid']]
    expected_grid = [(D, n) for D in range(1, 5) for n in range(1, 5)] + [(3, 6)]
    if grid != expected_grid:
        raise SystemExit('Unexpected preregistered grid')
    checks = []
    for D, n in grid:
        record = inspect_grid(D, n)
        checks.append(record)
        print(json.dumps({'grid_complete': {'D': D, 'n': n}, 'placements': record['labelled_placements_checked']}), flush=True)
    profiles = {(p['D'], p['n'], p['f'], p['k']): p for g in checks for p in g['profiles']}
    assert profiles[3, 3, 1, 3]['minimum_incidences'] == 6
    assert profiles[3, 6, 2, 4]['minimum_incidences'] == 12
    cyclic = (5, 5, 3, 3, 6, 6)
    examples = {
        'mean_bound_5_not_attainable': evaluate(3, 3, 3, 1, (3, 3, 1)),
        'all_shards_required_optimum_6': evaluate(3, 3, 3, 1, (3, 6, 5)),
        'cyclic_rs6_4_optimum_12': evaluate(3, 6, 4, 2, cyclic),
        'same_degrees_and_average_but_colocated_fails': evaluate(3, 6, 4, 2, (3, 3, 3, 3, 3, 3)),
        'empty_support_extension_not_all_stored': evaluate(3, 3, 1, 1, (3, 0, 0)),
    }
    assert not examples['mean_bound_5_not_attainable']['robust']
    assert examples['all_shards_required_optimum_6']['robust']
    assert examples['cyclic_rs6_4_optimum_12']['robust']
    assert not examples['same_degrees_and_average_but_colocated_fails']['robust']
    assert examples['same_degrees_and_average_but_colocated_fails']['average_necessary_condition_met']
    assert examples['empty_support_extension_not_all_stored']['robust']
    p = Fraction(19, 20)
    single = exact_joint_probability(3, [(cyclic, 4)], p)
    shared = exact_joint_probability(3, [(cyclic, 4), (cyclic, 4)], p)
    disjoint = exact_joint_probability(6, [(cyclic, 4), (tuple(a << 3 for a in cyclic), 4)], p)
    assert single == Fraction(7999, 8000) and shared == single and shared != single * single
    assert disjoint == single * single
    result = {
        'schema': 'trnm.replicated-domain-bounds.exact-finite-results.v1',
        'manifest_sha256': digest(raw_manifest),
        'source_sha256': source_sha,
        'method': 'Complete labelled support-tuple enumeration, with independent domain-row union, dual label-cut and exact average-loss identities; no stochastic trials.',
        'grid_count': len(checks),
        'profile_count': len(profiles),
        'labelled_placements_checked': sum(g['labelled_placements_checked'] for g in checks),
        'all_stored_placements_checked': sum(g['all_stored_placements_checked'] for g in checks),
        'union_containment_fault_checks_including_all_D_failed': sum(g['union_containment_fault_checks_including_all_D_failed'] for g in checks),
        'exact_f_average_identity_checks': sum(g['exact_f_average_identity_checks'] for g in checks),
        'profile_dual_cut_checks': sum(g['profile_dual_cut_checks'] for g in checks),
        'all_invariants_passed': True,
        'grid_results': checks,
        'explicit_counterexamples_and_witnesses': examples,
        'joint_probability_example': {
            'assumption': 'Independent domain Bernoulli availability p=19/20, every available domain serves every assigned complete authenticated shard. This is an illustrative law, not a measured probability.',
            'single_stripe_availability': fraction_json(single),
            'two_stripes_same_three_domains_joint': fraction_json(shared),
            'incorrect_independence_product_for_shared_domains': fraction_json(single * single),
            'two_stripes_six_disjoint_independent_domains_joint': fraction_json(disjoint),
        },
        'qualification': {
            'deployment_verified': False, 'failure_domains_independent_in_real_system': False,
            'retention_verified': False, 'time_bounded_fetch_verified': False,
            'multi_version_model_execution_verified': False, 'production_activation': False,
        },
    }
    assert result['labelled_placements_checked'] == manifest['expected_labelled_placements']
    assert result['profile_count'] == manifest['expected_profile_count']
    args.output.write_text(json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'result_written': str(args.output), 'result_bytes': args.output.stat().st_size, 'result_sha256': digest(args.output.read_bytes()), 'all_invariants_passed': True}), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
