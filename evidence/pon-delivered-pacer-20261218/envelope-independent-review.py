#!/usr/bin/env python3
"""Independent scalar optimization checks; imports neither candidate script."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json

ROOT = Path('/tmp/chain-audit-16de6d-source/formal/pon-nakamoto-v1')
SUBJECTS = ('PACER_RESOURCE_ENVELOPE_REFINEMENT_V1.md',
            'pacer_resource_envelope_refinement_v1.py')


def pins():
    return {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in SUBJECTS}


def scalar_difference_optimizer(ell, d):
    """First sign change of f(k+1)-f(k), without the resource>=1 search."""
    z, y, gamma, pace = F(9,8), F(2), F(17,16), ell+6
    h, r = z**(-pace), gamma**pace
    threshold = (1-h)/(r-1)
    honest, resource, k = F(1), r/y**d, 0
    visited = []
    while resource/honest < threshold:
        visited.append(honest+resource)
        honest *= h
        resource *= r
        k += 1
    optimum = honest+resource
    assert all(value >= optimum for value in visited)
    assert honest*h+resource*r >= optimum
    # A separate wide enumerator has no access to the selected index above.
    enumerated = [(h**i + r**(i+1)/y**d, i) for i in range(4*d+20)]
    raw_minimum, first_argmin = min(enumerated)
    assert raw_minimum == optimum and first_argmin == k
    return dict(dead_slots=ell,deficit=d,first_difference_minimizer=k,
                minimum_numerator=optimum.numerator,minimum_denominator=optimum.denominator,
                clipped_numerator=min(F(1),optimum).numerator,
                clipped_denominator=min(F(1),optimum).denominator,
                brute_force_terms=len(enumerated))


def decimal_independent():
    with localcontext() as context:
        context.prec = 90
        threshold_checks, allocation_checks, rows = 0, 0, []
        for eta in (D('0.03'),D('1'),D('7.5')):
            for rho in (D('0.000001'),D('0.02'),D('1'),D('9')):
                for multiplier in (D('0.01'),D('0.99999999999999999999'),D(1),D('1.00000000000000000001'),D(10)):
                    coefficient=eta/rho*multiplier
                    # Parameterize by honest failure mass x=exp(-eta*b).
                    # f(x)=x+C*x^(-rho/eta) on 0<x<=1.
                    ratio=rho/eta
                    unconstrained=(ratio*coefficient).ln()/(ratio+1)
                    honest=unconstrained.exp() if multiplier<1 else D(1)
                    buffer=-honest.ln()/eta
                    resource=coefficient*(-ratio*honest.ln()).exp()
                    derivative=1-ratio*coefficient*(-(ratio+1)*honest.ln()).exp()
                    if multiplier<1:
                        assert buffer>0 and abs(derivative)<D('1e-75')
                    else:
                        # At the exact ratio boundary independent Decimal
                        # divisions may round the zero derivative by one ulp.
                        assert buffer==0 and derivative<=D('1e-75')
                    asserted=max(D(0),(eta/(rho*coefficient)).ln()/(eta+rho))
                    assert abs(asserted-buffer)<D('1e-75')
                    threshold_checks+=1
                for delta in (D('0.000000001'),D('0.001'),D('0.9')):
                    # Allocate the target delta between two tails. Feasibility is
                    # C <= (delta-x)*x^(rho/eta), whose derivative fixes x below.
                    x=rho*delta/(eta+rho)
                    independent_c=(delta-x)*(rho/eta*x.ln()).exp()
                    printed_c=eta/rho*((eta+rho)/eta*(delta*rho/(eta+rho)).ln()).exp()
                    assert abs(independent_c-printed_c)<max(D('1e-85'),abs(independent_c)*D('1e-75'))
                    for k in range(1,100):
                        probe=delta*D(k)/100
                        c=(delta-probe)*(rho/eta*probe.ln()).exp()
                        assert c <= independent_c*(1+D('1e-75'))
                        allocation_checks+=1
                    if eta==D('0.03') and rho==D('0.02'):
                        theta=D(2).ln();nu=D('0.08')
                        deficit=(rho/nu-independent_c.ln())/theta
                        rows.append(dict(delta=str(delta),required_deficit=str(deficit),
                                         honest_allocation=str(x),resource_allocation=str(delta-x),
                                         buffer_seconds=str(-x.ln()/eta)))
        # The rho->0 resource-only limit with fixed admissible eta and nu.
        eta,nu,delta=D('.03'),D('.08'),D('.001')
        errors=[]
        for rho in (D('1e-3'),D('1e-6'),D('1e-12'),D('1e-24')):
            x=rho*delta/(eta+rho)
            c=(delta-x)*(rho/eta*x.ln()).exp()
            deficit=(rho/nu-c.ln())/D(2).ln()
            error=deficit-(-delta.ln()/D(2).ln())
            assert error>0
            errors.append(error)
        assert all(a>b for a,b in zip(errors,errors[1:]))
        return dict(precision=90,constrained_optimizer_boundary_cases=threshold_checks,
                    independently_allocated_budget_grid_cases=allocation_checks,
                    required_deficits=rows,zero_rate_limit_excesses=[str(x) for x in errors],
                    outward_rounded_security_acceptance=False)


def main():
    before=pins()
    rational=[scalar_difference_optimizer(ell,d) for ell in (0,2,4)
              for d in (1,2,4,8,12,32,64)]
    decimal=decimal_independent()
    after=pins()
    assert before==after
    value=dict(schema='trnm-pacer-envelope-independent-review-v1',status='PASS',
               candidate_source_sha256=before,candidate_sources_unchanged=True,
               imports_candidate_or_original_script=False,rational_optimizer_cases=rational,
               independent_budget_allocation=decimal,
               native_qualified=False,physical_cost_calibrated=False,production_activated=False)
    out=Path(__file__).with_name('envelope-independent-review-result.json')
    with out.open('x') as stream: json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps(dict(status='PASS',result=str(out),rational_cases=len(rational),
                         boundary_cases=decimal['constrained_optimizer_boundary_cases'],
                         budget_grid_cases=decimal['independently_allocated_budget_grid_cases']),sort_keys=True))


if __name__=='__main__':main()
