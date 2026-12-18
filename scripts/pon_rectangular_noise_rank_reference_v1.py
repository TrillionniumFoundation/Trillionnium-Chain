#!/usr/bin/env python3
"""Exact finite-field rank-stratified product probabilities; abstract math only.

No protocol/runtime imports, network use, protocol inputs, or attack experiment.
Composite prime powers use field-cardinality identities, never modular-ring
arithmetic. Direct matrix-pair enumeration is left to an independent reviewer.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
from math import isqrt, prod
from pathlib import Path
import platform
import sys
import time

FIELDS = (2, 3, 4, 5, 7, 8, 9, 11, 16, 4294967291)
SCHEMA = 'trnm-rectangular-noise-rank-observation-v1'


def check(condition, message):
    if not condition:
        raise ValueError(message)


@lru_cache(maxsize=None)
def prime_power(q):
    if type(q) is not int or q < 2:
        return False
    p = next((d for d in range(2, isqrt(q) + 1) if q % d == 0), q)
    rest = q
    while rest % p == 0:
        rest //= p
    return rest == 1


def domain(q, m, n, r):
    check(prime_power(q), 'q must be a prime power')
    check(type(m) is int and m >= 1 and type(n) is int and n >= 1,
          'outer dimensions must be positive')
    check(type(r) is int and 0 <= r <= min(m, n), 'invalid inner dimension')


@lru_cache(maxsize=None)
def gaussian(q, n, k):
    if not 0 <= k <= n:
        return 0
    if k == 0 or k == n:
        return 1
    return gaussian(q, n - 1, k) + q ** (n - k) * gaussian(q, n - 1, k - 1)


def surjections(q, source_dimension, image_dimension):
    return prod(q ** source_dimension - q ** i for i in range(image_dimension))


def rank_count_product(q, m, n, k):
    answer = Fraction(1)
    for i in range(k):
        answer *= Fraction((q ** m - q ** i) * (q ** n - q ** i), q ** k - q ** i)
    check(answer.denominator == 1, 'rank count is not integral')
    return answer.numerator


def rank_count_subspaces(q, m, n, k):
    return gaussian(q, m, k) * surjections(q, n, k)


def factorization_count(q, m, n, r, k):
    # Choose im(L) of dimension s containing fixed im(M) of dimension k;
    # choose a surjection onto that image; independently lift each of n columns.
    return sum(gaussian(q, m - k, s - k) * surjections(q, r, s)
               * q ** (n * (r - s)) for s in range(k, r + 1))


def exact(value):
    return {'numerator_hex': hex(value.numerator), 'denominator_hex': hex(value.denominator)}


def classified_dominance(q, m, n, r):
    if r == 0:
        return True
    d = (m - r) * (n - r)
    if d == 0:
        return False
    if q >= 3 or d >= 2:
        return True
    return r == 1  # The sole binary interior equality case: m=n=2,r=1.


def case(q, m, n, r, full_ambient_count=True):
    domain(q, m, n, r)
    largest = min(m, n) if full_ambient_count else r
    ranks = [rank_count_product(q, m, n, k) for k in range(largest + 1)]
    independent = [rank_count_subspaces(q, m, n, k) for k in range(largest + 1)]
    check(ranks == independent, 'two rank-count methods disagree')
    check(independent == [rank_count_subspaces(q, n, m, k) for k in range(largest + 1)],
          'transpose rank-count identity')
    ambient, source = q ** (m * n), q ** (r * (m + n))
    if full_ambient_count:
        check(sum(ranks) == ambient, 'ambient rank strata do not normalize')
    factors = [factorization_count(q, m, n, r, k) for k in range(r + 1)]
    check(factors == [factorization_count(q, n, m, r, k) for k in range(r + 1)],
          'transpose factorization identity')
    check(sum(ranks[k] * factors[k] for k in range(r + 1)) == source,
          'factor-pair probability law does not normalize')
    gl = surjections(q, r, r)
    check(factors[r] == gl and min(factors) == gl, 'sharp minimum factor count')
    check(all(factors[k] >= factors[k + 1] for k in range(r)), 'rank density monotonicity')
    support = sum(ranks[:r + 1])
    complement = Fraction(ambient - support, ambient)
    internal_deficit = sum(ranks[k] * max(Fraction(0), Fraction(1, ambient) - Fraction(factors[k], source))
                           for k in range(r + 1))
    tv = complement + internal_deficit
    minimum_density = Fraction(gl * ambient, source)
    equality = tv == complement
    check(equality == (minimum_density >= 1) == classified_dominance(q, m, n, r),
          'sharp condition/classification disagreement')
    check(Fraction(0) <= tv <= Fraction(1), 'invalid TV')
    return {
        'q': q, 'm': m, 'n': n, 'r': r,
        'rank_counts_hex': [hex(x) for x in ranks],
        'factorizations_per_rank_point_hex': [hex(x) for x in factors],
        'support_count_hex': hex(support), 'ambient_count_hex': hex(ambient),
        'factor_pair_count_hex': hex(source), 'minimum_relative_density': exact(minimum_density),
        'tv': exact(tv), 'uniform_outside_support': exact(complement),
        'internal_deficit': exact(internal_deficit),
        'tv_equals_uniform_outside_support': equality,
        'ambient_rank_normalization_checked': full_ambient_count,
        'pair_normalization_checked': True,
    }


def experiment():
    rows = [case(q, m, n, r) for q in FIELDS for m in range(1, 9)
            for n in range(1, 9) for r in range(min(m, n) + 1)]
    refused = []
    for args in ((6, 2, 2, 1), (2, 0, 2, 0), (2, 2, 2, -1), (2, 2, 2, 3)):
        try:
            domain(*args)
        except ValueError as error:
            refused.append({'parameters': args, 'reason': str(error)})
        else:
            raise ValueError('invalid mathematical domain accepted')
    examples = [case(*args) for args in ((2, 2, 2, 1), (3, 2, 2, 1),
                                        (2, 3, 3, 2), (2, 4, 4, 3), (2, 1, 1, 1))]
    q, m, n, r = 4294967291, 64, 64, 8
    current = case(q, m, n, r, full_ambient_count=False)
    support = int(current['support_count_hex'], 16)
    ambient = q ** (m * n)
    d = (m - r) * (n - r)
    with localcontext() as context:
        context.prec = 90
        complement = Decimal(support) / Decimal(ambient)
        current['one_minus_tv_decimal_90_digits'] = str(complement)
        current['one_minus_tv_times_q_to_codimension_decimal_90_digits'] = str(complement * Decimal(q) ** d)
        current['log2_one_minus_tv_decimal_90_digits'] = str(complement.ln() / Decimal(2).ln())
    current['rank_r_codimension'] = d
    return {
        'schema': SCHEMA, 'all_arithmetic_checks_pass': True,
        'grid_cases': len(rows), 'grid': rows,
        'support_complement_exact_cases': sum(x['tv_equals_uniform_outside_support'] for x in rows),
        'strict_extra_deficit_cases': sum(not x['tv_equals_uniform_outside_support'] for x in rows),
        'sharp_minimum_density_equality_cases': sum(x['minimum_relative_density'] == exact(Fraction(1)) for x in rows),
        'examples': examples, 'domain_refusals': refused,
        'current_abstract_parameters': current,
        'scope': 'independent uniform finite-field factor distribution only',
        'direct_matrix_pairs_enumerated': 0,
        'protocol_runtime_imported': False, 'protocol_inputs_generated': False,
        'node_or_network_executed': False, 'security_qualification_granted': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    args = parser.parse_args()
    check(args.output.absolute() != args.receipt.absolute(), 'output paths must be distinct')
    check(not args.output.exists() and not args.receipt.exists(), 'outputs are create-only')
    source = Path(__file__).read_bytes()
    started = time.perf_counter()
    receipt = {
        'schema': 'trnm-rectangular-noise-rank-execution-v1',
        'started_utc': datetime.now(timezone.utc).isoformat(),
        'source_sha256': hashlib.sha256(source).hexdigest(),
        'python': sys.version, 'platform': platform.platform(),
        'argv': sys.argv, 'exit_code': None,
    }
    try:
        result = experiment()
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, sort_keys=True, separators=(',', ':'))
            stream.write('\n')
        receipt['exit_code'] = 0
        receipt['result_sha256'] = hashlib.sha256(args.output.read_bytes()).hexdigest()
        print(json.dumps({k: result[k] for k in ('all_arithmetic_checks_pass', 'grid_cases',
                                                'support_complement_exact_cases', 'strict_extra_deficit_cases',
                                                'sharp_minimum_density_equality_cases')}))
    except Exception as error:
        receipt['exit_code'] = 1
        receipt['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        receipt['wall_seconds'] = time.perf_counter() - started
        receipt['source_unchanged'] = Path(__file__).read_bytes() == source
        with args.receipt.open('x', encoding='utf-8') as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2)
            stream.write('\n')


if __name__ == '__main__':
    main()
