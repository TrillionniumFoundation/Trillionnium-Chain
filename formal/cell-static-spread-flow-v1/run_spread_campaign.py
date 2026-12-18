"""Frozen bounded check of the restricted spread flow; no network or model."""
from pathlib import Path
import argparse
import gzip
import hashlib
import importlib.util
import io
import itertools
import json
import platform
import sys
import time

from spread_flow_reference import solve, direct_restricted_plan, literal_robust

EXPECTED_REFERENCE = 'e541a76f82ff7cca83f7f38a9a236823417f5ca23f986ed3dd4baee1ff9e790f'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reference', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    if args.output.exists():
        raise ValueError('OUTPUT_EXISTS')
    prior = args.reference.read_bytes()
    if hashlib.sha256(prior).hexdigest() != EXPECTED_REFERENCE:
        raise ValueError('PRIOR_REFERENCE_IDENTITY')
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('_pinned_flow_reference', args.reference)
    reference = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = reference
    spec.loader.exec_module(reference)
    args.output.mkdir(parents=True, exist_ok=False)
    began = time.monotonic()
    stream = io.BytesIO()
    counter = {'instances':0, 'restricted_feasible':0,
               'accepted_plan_survival_checks':0, 'direct_plan_survival_checks':0}
    for mask in range(1 << 8):
        supports = tuple(tuple(tuple(d for d in range(2)
                       if mask & (1 << ((i*2+j)*2+d))) for j in range(2))
                       for i in range(2))
        for capacities in itertools.product(range(3), repeat=2):
            for needs in itertools.product((1, 2), repeat=2):
                problem = reference.Problem(needs, supports, capacities)
                for failures in range(3):
                    actual = solve(reference, problem, failures)
                    expected = direct_restricted_plan(problem, failures)
                    if actual['restricted_feasible'] != (expected is not None):
                        raise AssertionError('RESTRICTED_EXISTENCE_DIFFERENTIAL')
                    if actual['restricted_feasible']:
                        if not literal_robust(problem, failures, actual['assignments']):
                            raise AssertionError('FLOW_PLAN_SURVIVAL')
                        if not literal_robust(problem, failures, expected):
                            raise AssertionError('DIRECT_PLAN_SURVIVAL')
                        counter['restricted_feasible'] += 1
                        counter['accepted_plan_survival_checks'] += 1
                        counter['direct_plan_survival_checks'] += 1
                    counter['instances'] += 1
                    row = {'holders':mask,'capacities':capacities,'needs':needs,
                           'failures':failures,**actual}
                    stream.write((json.dumps(row,separators=(',',':'))+'\n').encode())
    if counter['instances'] != 27648:
        raise AssertionError('INSTANCE_COUNT')
    # Six coding rows, threshold four, five distinct reservation domains.
    positive = reference.Problem((4,), (tuple((i % 5,) for i in range(6)),), (1,)*5)
    positive_result = solve(reference, positive, 1)
    if not positive_result['restricted_feasible'] or not literal_robust(positive,1,positive_result['assignments']):
        raise AssertionError('MDS_SIX_FOUR_CONSTRUCTION')
    # General static feasibility does not imply feasibility of this restriction.
    general = reference.Problem((2,), (((0,),(0,),(1,),(1,)),), (2,2))
    general_plan = ((0,0,0),(0,1,0),(0,2,1),(0,3,1))
    negative_result = solve(reference, general, 1)
    if negative_result['restricted_feasible'] or not literal_robust(general,1,general_plan):
        raise AssertionError('STRICT_SUFFICIENCY_COUNTEREXAMPLE')
    raw = stream.getvalue()
    compressed = gzip.compress(raw,mtime=0)
    (args.output/'spread_comparisons.jsonl.gz').write_bytes(compressed)
    sources = {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
               for name in ('spread_flow_reference.py','run_spread_campaign.py','preregistration.json')}
    if args.reference.read_bytes() != prior:
        raise AssertionError('ORIGINAL_REFERENCE_CHANGED')
    result = {'schema':'cell-static-spread-flow-finite-v1','status':'PASS',
              'counts':counter,'sequence_sha256':hashlib.sha256(raw).hexdigest(),
              'compressed_sha256':hashlib.sha256(compressed).hexdigest(),
              'source_sha256':sources,'prior_reference_sha256':EXPECTED_REFERENCE,
              'positive_mds_six_four':positive_result,
              'strict_sufficiency_example':{'restricted_result':negative_result,
                  'valid_general_static_plan':general_plan},
              'python':sys.version,'platform':platform.platform(),
              'wall_seconds':time.monotonic()-began,'network_executed':False,
              'physical_capacity_validated':False,'general_static_solver':False}
    (args.output/'spread_campaign_result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
