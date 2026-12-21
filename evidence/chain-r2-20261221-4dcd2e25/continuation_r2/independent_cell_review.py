#!/usr/bin/env python3
"""Independent readback from saved inputs; never imports the experiment driver."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import math
import sys

ROOT = Path(__file__).resolve().parent
RAW = (ROOT / 'cell_async_composition_result.json').read_bytes()
DATA = json.loads(RAW)
PREREG = json.loads((ROOT / 'preregister.json').read_bytes())
F = Fraction


def dot(x, y):
    return sum(a*b for a, b in zip(x, y))


def quadratic_gain(h, b, x, u):
    # Exact quadratic identity, independent of the original loss-subtraction code.
    gradient = [b[i] + dot(h[i], x) for i in range(len(x))]
    return -dot(gradient, u) - sum(u[i]*h[i][j]*u[j]
        for i in range(len(x)) for j in range(len(x))) / 2


def positive_definite(h):
    # Exact symmetric Schur elimination, independent of the generating Gram matrix.
    a = [row[:] for row in h]
    n = len(a)
    assert all(a[i][j] == a[j][i] for i in range(n) for j in range(n))
    for k in range(n):
        assert a[k][k] > 0
        for i in range(k+1, n):
            for j in range(k+1, n):
                a[i][j] -= a[i][k]*a[k][j]/a[k][k]


def exact_case(row, pd):
    inp = row['inputs']
    h = [[F(x) for x in a] for a in inp['h']]
    b, w = [[F(x) for x in inp[k]] for k in ['b', 'w']]
    parents, updates = [[[F(x) for x in a] for a in inp[k]]
                        for k in ['parents', 'updates']]
    n = len(w)
    assert len(h) == len(b) == len(parents) == len(updates) == n
    assert all(len(a) == n for a in h + parents + updates)
    assert all(u[j] == 0 for i, u in enumerate(updates) for j in range(n) if j != i)
    if pd:
        positive_definite(h)
    old = [quadratic_gain(h, b, v, u) for v, u in zip(parents, updates)]
    now = [quadratic_gain(h, b, w, u) for u in updates]
    combined = [sum(u[j] for u in updates) for j in range(n)]
    gain = quadratic_gain(h, b, w, combined)
    radii = [abs(updates[i][i])*sum(abs(h[i][j])*abs(w[j]-parents[i][j])
                                  for j in range(n)) for i in range(n)]
    stale = sum(radii)
    pair = sum(abs(h[i][j])*abs(updates[i][i])*abs(updates[j][j])
               for i in range(n) for j in range(i+1, n))
    center = sum(old)
    vals = dict(gain=gain, old_sum=center, stale=stale, interaction=pair,
                lower=center-stale-pair, upper=center+stale+pair,
                only_interaction=center-pair, only_stale=center-stale,
                error=abs(gain-center))
    assert {k: F(v) for k, v in row['exact'].items()} == vals
    checks = [abs(gain-center) <= stale+pair, abs(gain-sum(now)) <= pair]
    checks += [abs(now[i]-old[i]) <= radii[i] for i in range(n)]
    assert checks == row['exact_checks'] and all(checks) and row['violations'] == 0
    assert row['old_gain_positive'] == all(x > 0 for x in old)
    return vals


def f_dot(x, y):
    return math.fsum(a*b for a, b in zip(x, y))


def norm2(block):
    # Closed 2x2 singular-value formula; no NumPy or original SVD is used.
    a, b = block[0]
    c, d = block[1]
    trace = math.fsum([a*a, b*b, c*c, d*d])
    det = a*d-b*c
    return math.sqrt(max(0.0, (trace+math.sqrt(max(0.0, trace*trace-4*det*det)))/2))


def nonlinear_case(row):
    inp = row['inputs']
    a, b, c, mu = [inp[k] for k in ['a', 'b', 'c', 'mu']]
    w, parents, updates = [inp[k] for k in ['w', 'parents', 'updates']]
    q, width, n = 4, 2, 8
    assert len(w) == n and len(parents) == len(updates) == q and mu == 0.3
    assert all(len(x) == n for x in a+c+parents+updates)
    assert all(u[j] == 0 for i, u in enumerate(updates) for j in range(n)
               if j//width != i)

    def loss(x):
        residual = [f_dot(v, x)-target for v, target in zip(a, b)]
        z = [abs(f_dot(v, x)) for v in c]
        logcosh = [v+math.log1p(math.exp(-2*v))-math.log(2) for v in z]
        return 0.5*f_dot(residual, residual)+0.025*f_dot(x, x)+mu*math.fsum(logcosh)

    h = [[math.fsum(v[i]*v[j] for v in a)+(0.05 if i == j else 0.0)
          for j in range(n)] for i in range(n)]
    bounds = [[norm2([[h[2*i+s][2*j+t] for t in range(2)] for s in range(2)])
               + mu*math.fsum(math.hypot(v[2*i], v[2*i+1])
                             * math.hypot(v[2*j], v[2*j+1]) for v in c)
               for j in range(q)] for i in range(q)]
    old = [loss(v)-loss([x+y for x, y in zip(v, u)]) for v, u in zip(parents, updates)]
    now = [loss(w)-loss([x+y for x, y in zip(w, u)]) for u in updates]
    lengths = [math.sqrt(f_dot(u, u)) for u in updates]
    radii = [lengths[i]*math.fsum(bounds[i][j]*math.hypot(w[2*j]-parents[i][2*j],
              w[2*j+1]-parents[i][2*j+1]) for j in range(q)) for i in range(q)]
    stale = math.fsum(radii)
    pair = math.fsum(bounds[i][j]*lengths[i]*lengths[j]
                    for i in range(q) for j in range(i+1, q))
    center = math.fsum(old)
    combined = [w[j]+math.fsum(u[j] for u in updates) for j in range(n)]
    gain = loss(w)-loss(combined)
    vals = dict(gain=gain, old_sum=center, stale=stale, interaction=pair,
                lower=center-stale-pair, upper=center+stale+pair,
                only_interaction=center-pair, only_stale=center-stale,
                error=abs(gain-center))
    tol = 2e-11*(1+abs(gain)+abs(center)+stale+pair)
    differences = [abs(vals[k]-row['approx'][k]) for k in vals]
    differences += [abs(bounds[i][j]-row['hessian_block_bounds'][i][j])
                    for i in range(q) for j in range(q)]
    assert max(differences) <= tol and abs(row['tolerance']-tol) <= tol*1e-10
    excess = [abs(gain-center)-stale-pair, abs(gain-math.fsum(now))-pair]
    excess += [abs(now[i]-old[i])-radii[i] for i in range(q)]
    assert max(excess) <= tol and row['violations'] == 0
    assert abs(max(excess)-row['max_bound_excess']) <= tol
    assert row['old_gain_positive'] == all(x > 0 for x in old)
    return vals, max(differences), max(excess)


def summary(rows):
    ans = {'cases': len(rows)}
    for key in ['old_sum', 'only_interaction', 'only_stale', 'lower']:
        ans[key] = {
            'accepted_positive': sum(v[key] > 0 for v in rows),
            'accepted_but_nonpositive_gain': sum(v[key] > 0 and v['gain'] <= 0 for v in rows),
            'conservative_rejection_of_positive_gain': sum(v[key] <= 0 and v['gain'] > 0 for v in rows)}
    return ans


def main():
    assert DATA['seed'] == PREREG['seed'] == 20261221
    assert len(DATA['exact_cases']) == PREREG['rational_cases'] == 256
    assert len(DATA['exact_equality']) == PREREG['analytic_equality_cases'] == 2
    assert len(DATA['nonlinear_cases']) == PREREG['nonlinear_cases'] == 256
    actual_source = hashlib.sha256((ROOT/'cell_async_composition_experiment.py').read_bytes()).hexdigest()
    assert DATA['source_sha256'] == actual_source
    equality = [exact_case(row, False) for row in DATA['exact_equality']]
    assert equality[0]['gain'] == equality[0]['lower'] == F(-3, 2)
    assert equality[1]['gain'] == equality[1]['lower'] == F(-3)
    exact = [exact_case(row, True) for row in DATA['exact_cases']]
    nonlinear = [nonlinear_case(row) for row in DATA['nonlinear_cases']]
    summaries = {'exact': summary(exact), 'nonlinear': summary([x[0] for x in nonlinear])}
    assert summaries == DATA['summaries']
    assert (ROOT/'cell_async_composition_result.json').read_bytes() == RAW
    result = {
        'status': 'PASS', 'reviewer': 'worker_persistence independent child',
        'input_result_sha256': hashlib.sha256(RAW).hexdigest(),
        'experiment_source_sha256': actual_source,
        'review_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'original_script_imported': False, 'numpy_used': False,
        'exact_cases_recomputed': len(exact), 'exact_equalities_recomputed': len(equality),
        'nonlinear_cases_recomputed': len(nonlinear),
        'exact_positive_definiteness_checked': True,
        'max_float_metric_or_bound_difference': max(x[1] for x in nonlinear),
        'max_recomputed_nonlinear_bound_excess': max(x[2] for x in nonlinear),
        'summaries': summaries, 'finite_sample_coverage_tested': False,
        'product_qualification': False,
    }
    (ROOT/'independent_cell_review_result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
