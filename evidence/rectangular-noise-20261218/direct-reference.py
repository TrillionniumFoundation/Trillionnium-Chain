"""Independent small-field product-distribution arithmetic; no protocol inputs."""
from collections import Counter
from fractions import Fraction
from itertools import product
from math import prod
from pathlib import Path
import hashlib
import json
import time


def rank(matrix, m, n, q):
    a = [list(matrix[i*n:(i+1)*n]) for i in range(m)]
    row = 0
    for col in range(n):
        pivot = next((i for i in range(row, m) if a[i][col]), None)
        if pivot is None:
            continue
        a[row], a[pivot] = a[pivot], a[row]
        inverse = pow(a[row][col], -1, q)
        a[row] = [(x*inverse) % q for x in a[row]]
        for i in range(m):
            if i != row and a[i][col]:
                k = a[i][col]
                a[i] = [(x-k*y) % q for x, y in zip(a[i], a[row])]
        row += 1
        if row == m:
            break
    return row


def rank_count(m, n, k, q):
    return prod((q**m-q**i)*(q**n-q**i) for i in range(k)) // prod(q**k-q**i for i in range(k))


def ratio(value):
    return {'numerator': value.numerator, 'denominator': value.denominator}


def inspect(q, m, n, r):
    assert q in (2, 3, 5) and 0 <= r <= min(m, n)
    left = list(product(range(q), repeat=m*r))
    right = list(product(range(q), repeat=r*n))
    counts = Counter()
    for a in left:
        for b in right:
            value = tuple(sum(a[i*r+k]*b[k*n+j] for k in range(r)) % q
                          for i in range(m) for j in range(n))
            counts[value] += 1
    pairs = len(left)*len(right)
    ambient = q**(m*n)
    support = len(counts)
    support_by_rank = Counter()
    factor_counts_by_rank = {}
    for value, count in counts.items():
        k = rank(value, m, n, q)
        support_by_rank[k] += 1
        factor_counts_by_rank.setdefault(k, set()).add(count)
    expected = {k: rank_count(m, n, k, q) for k in range(r+1)}
    assert dict(support_by_rank) == expected
    assert sum(counts.values()) == pairs
    gl = prod(q**r-q**i for i in range(r))
    assert factor_counts_by_rank[r] == {gl}
    assert min(counts.values()) == gl
    # Direct absolute probability differences, including every absent output.
    tv = Fraction(sum(abs(c*ambient-pairs) for c in counts.values())
                  + (ambient-support)*pairs, 2*pairs*ambient)
    complement = Fraction(ambient-support, ambient)
    min_density_ratio = Fraction(gl*ambient, pairs)
    equality = min_density_ratio >= 1
    assert (tv == complement) == equality
    assert equality or tv > complement
    return {'q': q, 'm': m, 'n': n, 'r': r, 'factor_pairs': pairs,
            'ambient_matrices': ambient, 'observed_support': support,
            'support_by_rank': dict(sorted(support_by_rank.items())),
            'factor_counts_by_rank': {str(k): sorted(v) for k, v in sorted(factor_counts_by_rank.items())},
            'min_density_ratio': ratio(min_density_ratio),
            'total_variation_direct': ratio(tv),
            'uniform_support_complement': ratio(complement),
            'sharp_equality_condition': equality, 'checks_passed': True}


def main():
    cases = [(2,1,1,0),(2,1,1,1),(2,2,2,1),(2,2,2,2),
             (2,3,3,1),(2,3,3,2),(2,4,4,2),(2,2,3,1),
             (2,3,4,2),(3,2,2,1),(3,3,3,1),(3,3,3,2),(5,2,2,1)]
    started = time.monotonic()
    rows = [inspect(*case) for case in cases]
    source = Path(__file__)
    result = {'schema': 'abstract-rectangular-product-noise-enumeration-v1',
              'method': 'direct factor-pair enumeration; Gaussian elimination ranks; exact rational TV',
              'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'cases': rows, 'case_count': len(rows),
              'total_factor_pairs': sum(row['factor_pairs'] for row in rows),
              'wall_seconds': time.monotonic()-started,
              'protocol_inputs_generated': False, 'protocol_execution': False,
              'adversarial_work_cost_bound': False, 'quantum_security_claim': False,
              'scope': 'independent uniform factors over the stated small prime fields only'}
    output = source.with_name('root_exact_enumeration_results.json')
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k != 'cases'}))


if __name__ == '__main__':
    main()
