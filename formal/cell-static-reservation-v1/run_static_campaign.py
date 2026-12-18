"""Frozen bounded finite campaign; standard library, no network or tensors."""
from __future__ import annotations
from collections import Counter
from dataclasses import replace
import gzip
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import sys
import time

import static_capacity_reference as reference


ROOT = Path(__file__).resolve().parent
FAMILIES = (
    ('two_cells_one_row_three_domains', (1, 1), 3, 2),
    ('two_cells_two_rows_two_domains', (2, 2), 2, 2),
    ('one_cell_two_rows_three_domains', (2,), 3, 2),
    ('two_cells_one_row_four_domains', (1, 1), 4, 1),
)
PRESERVE = (
    Path('/workspace/scratch/cd98d30d8251/cell_deadline_experiment/cell_deadline_flow_v1.py'),
    Path('/workspace/scratch/cd98d30d8251/cell_deadline_independent_review/independent_deadline_review.md'),
    Path('/workspace/scratch/cd98d30d8251/cell_deadline_independent_review/finite_check_result.json'),
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'


def compare(instance):
    valid, solutions, candidates = reference.binary_constraint_solutions(instance)
    independent_valid, independent_solutions, offline = reference.independent_delivery_oracle(instance)
    assert valid == independent_valid, ('capacity/placement mismatch', instance)
    assert solutions == independent_solutions, ('linear/oracle mismatch', instance)
    domain_condition = {p for p in valid if reference.row_subset_domain_characterization(instance, p)}
    assert domain_condition == solutions, ('domain-subset mismatch', instance)
    assert not solutions or offline, ('static must imply offline', instance)
    if instance.failures == 0:
        assert bool(solutions) == offline, ('f=0 mismatch', instance)
    return valid, solutions, candidates, offline


def examples():
    original = reference.Instance((1, 1), (1, 1), (1, 1, 1), (1 << 6) - 1, 1)
    valid, solutions, candidates, offline = compare(original)
    assert len(valid) == 27 and not solutions and offline
    witnesses = []
    for plan in sorted(valid):
        failure = reference.first_failing_scenario(original, plan)
        assert failure is not None
        witnesses.append(dict(plan_mask=plan, plan=reference.unpack_plan(original, plan), **failure))
    full = [p for p in valid if p.bit_count() == 3]
    assert len(full) == 8
    offline_witnesses = []
    for failed in reference.failure_sets(original):
        possible = []
        for plan in sorted(valid):
            ok = all(any(plan & reference.edge_bit(original, row, d)
                         for d in range(3) if d not in failed) for row in range(2))
            if ok:
                possible.append(plan)
        assert possible
        offline_witnesses.append(dict(failed_domains=sorted(failed),
            plan=reference.unpack_plan(original, possible[0]), plan_mask=possible[0]))
    capacity = replace(original, capacities=(2, 1, 1))
    capacity_plan = sum(reference.edge_bit(capacity, row, d)
                        for row, d in ((0, 0), (1, 0), (0, 1), (1, 2)))
    _, capacity_solutions, _, _ = compare(capacity)
    assert capacity_plan in capacity_solutions
    added_domain = reference.Instance((1, 1), (1, 1), (1, 1, 1, 1), (1 << 8) - 1, 1)
    added_domain_plan = sum(reference.edge_bit(added_domain, row, d)
                            for row, d in ((0, 0), (0, 1), (1, 2), (1, 3)))
    _, added_solutions, _, _ = compare(added_domain)
    assert added_domain_plan in added_solutions
    shared_three = replace(capacity, shared_budgets=(((0, 1, 2), 3),))
    _, shared_three_solutions, _, _ = compare(shared_three)
    shared_four = replace(capacity, shared_budgets=(((0, 1, 2), 4),))
    _, shared_four_solutions, _, _ = compare(shared_four)
    assert not shared_three_solutions and capacity_plan in shared_four_solutions
    # One Cell, k=2: two surviving copies of row 0 do NOT reconstruct the Cell.
    distinct = reference.Instance((2,), (2,), (1, 1), 15, 0)
    duplicate_plan = reference.edge_bit(distinct, 0, 0) | reference.edge_bit(distinct, 0, 1)
    _, distinct_solutions, _, _ = compare(distinct)
    assert duplicate_plan not in distinct_solutions
    assert reference.first_failing_scenario(distinct, duplicate_plan)['surviving_distinct_rows'] == [1]
    # One Cell, k=1: any available one of two distinct rows is enough; each row
    # need not have f+1 replicas. The row-subset criterion retains this distinction.
    diversity = reference.Instance((2,), (1,), (1, 1), 15, 1)
    diverse_plan = reference.edge_bit(diversity, 0, 0) | reference.edge_bit(diversity, 1, 1)
    _, diversity_solutions, _, _ = compare(diversity)
    assert diverse_plan in diversity_solutions
    y_checks = 0
    for instance in (original, capacity, added_domain, shared_three, shared_four, distinct, diversity):
        valid_plans, static, _, _ = compare(instance)
        for plan in valid_plans:
            assert reference.exact_y_constraints(instance, plan) == (plan in static)
            y_checks += 1
    return dict(
        original=dict(valid_static_plans=len(valid), full_plans=len(full),
                      robust_plans=len(solutions), offline_all_failures=offline,
                      witnesses=witnesses, offline_witnesses=offline_witnesses,
                      failure_witness_sizes=dict(Counter(len(w['failed_domains']) for w in witnesses))),
        increased_capacity=dict(capacities=list(capacity.capacities),
            plan=reference.unpack_plan(capacity, capacity_plan), feasible=True,
            robust_solution_count=len(capacity_solutions)),
        added_domain=dict(capacities=list(added_domain.capacities),
            plan=reference.unpack_plan(added_domain, added_domain_plan), feasible=True,
            robust_solution_count=len(added_solutions)),
        shared_budget=dict(capacity_three_feasible=False, capacity_four_feasible=True),
        distinctness=dict(two_copies_of_one_row_do_not_satisfy_k2=True,
                          two_distinct_single_copies_can_tolerate_one_loss_for_k1=True),
        auxiliary_y_plan_comparisons=y_checks)


def negative_inputs():
    valid = reference.Instance((1, 1), (1, 1), (1, 1, 1), 63, 1)
    bad = (replace(valid, failures=True), replace(valid, failures=4),
           replace(valid, capacities=(1, -1, 1)), replace(valid, thresholds=(2, 1)),
           replace(valid, thresholds=(1,)), replace(valid, holders_mask=64),
           replace(valid, capacities=(True, 1, 1)), replace(valid, row_counts=()),
           replace(valid, shared_budgets=(((0, 0), 1),)))
    for instance in bad:
        try:
            instance.validate()
        except AssertionError:
            continue
        raise AssertionError(('invalid input accepted', instance))
    return len(bad)


def main():
    started = time.monotonic()
    original_hashes = {str(path): sha(path) for path in PRESERVE}
    source_hashes = {name: sha(ROOT / name) for name in
                     ('static_capacity_reference.py', 'run_static_campaign.py', 'preregistration.json')}
    totals = Counter()
    summaries = []
    stream_hash = hashlib.sha256()
    output = ROOT / 'static_comparisons.jsonl.gz'
    with output.open('wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as stream:
        for family, row_counts, domains, maximum_capacity in FAMILIES:
            family_start = time.monotonic()
            counts = Counter()
            for holders in range(1 << (sum(row_counts) * domains)):
                for capacities in product(range(maximum_capacity + 1), repeat=domains):
                    for thresholds in product(*(range(1, n + 1) for n in row_counts)):
                        for failures in range(domains + 1):
                            instance = reference.Instance(row_counts, thresholds, capacities, holders, failures)
                            valid, solutions, candidates, offline = compare(instance)
                            gap = offline and not solutions
                            counts['instances'] += 1
                            counts['candidate_plan_evaluations'] += candidates
                            counts['valid_plan_evaluations'] += len(valid)
                            counts['static_feasible_instances'] += bool(solutions)
                            counts['offline_conditioned_feasible_instances'] += offline
                            counts['quantifier_gap_instances'] += gap
                            counts['exact_f_equals_zero_checks'] += failures == 0
                            record = dict(family=family, holders_mask=holders, capacities=capacities,
                                thresholds=thresholds, f=failures, valid_plans=len(valid),
                                static_solution_count=len(solutions), offline_conditioned=offline,
                                quantifier_gap=bool(gap))
                            encoded = canonical(record)
                            stream_hash.update(encoded); stream.write(encoded)
            totals.update(counts)
            summary = dict(family=family, rows=row_counts, domains=domains,
                           maximum_capacity=maximum_capacity, counts=dict(counts),
                           wall_seconds=time.monotonic()-family_start)
            summaries.append(summary)
            print(json.dumps(summary), flush=True)
    example_result = examples()
    refused = negative_inputs()
    for path in PRESERVE:
        assert sha(path) == original_hashes[str(path)], ('previous artifact changed', str(path))
    for name, digest in source_hashes.items():
        assert sha(ROOT/name) == digest, ('campaign source changed', name)
    (ROOT/'example_readback.json').write_text(json.dumps(example_result, indent=2)+'\n')
    result = dict(schema='static-cell-reservation-campaign-v1', status='PASS',
        counts=dict(totals), families=summaries, negative_inputs_refused=refused,
        auxiliary_y_plan_comparisons=example_result['auxiliary_y_plan_comparisons'],
        sequential_records_sha256=stream_hash.hexdigest(), compressed_records_sha256=sha(output),
        source_sha256=source_hashes, preserved_artifact_sha256=original_hashes,
        python=sys.version, platform=platform.platform(), wall_seconds=time.monotonic()-started,
        network_executed=False, physical_service_guarantees_validated=False,
        model_executed=False, adaptive_online_scheduler_implemented=False,
        production_data_availability=False)
    (ROOT/'static_campaign_result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
