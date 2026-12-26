"""Generate deterministic results. No model files or external data are needed."""
from fractions import Fraction as F
import json
from math import factorial
from paired_cost import (Law, METHODS, run, audit_length, BIAS,
                         LEVEL_INVERSE, PREVALENCE, RECORD, require)


def design_bound():
    # Single preplanned bet. With error 1/40, log 40 < 4 and log 5 < 2,
    # 64/d^2 independent units suffice at power 4/5 for a normalized gap d.
    gap=F(1,16)
    focused=gap/PREVALENCE
    require(LEVEL_INVERSE==40 and gap==Law(F(3,4),F()).gain,'planning constants')
    require(sum(F(4**i, factorial(i)) for i in range(7))>40,'log bound')
    require(sum(F(2**i, factorial(i)) for i in range(4))>5,'log bound')
    out={}
    for key,d in (('global',gap),('focus_given_equal',focused)):
        n=-(-64//(d*d))
        out[key]=dict(gap=str(d),bet=str(d/4),sufficient_units=n)
    return out


def main():
    laws={'null_equal':Law(F(1,2),F()), 'benefit_equal':Law(F(3,4),F()),
          'null_shift':Law(F(5,8),BIAS), 'benefit_shift':Law(F(3,4),BIAS)}
    results={}
    for label,law in laws.items():
        results[label]=dict(q=str(law.q),cold=str(law.cold),population_gain=str(law.gain),
                            methods=[run(law,m) for m in METHODS])
    return dict(scope='Synthetic finite distributions. Decimal display after exact rational counts.',
                independent_unit_cap=512,level=str(F(1,LEVEL_INVERSE)),
                cold_bias_allowance=str(BIAS),cold_audit_cap=audit_length(),
                record_bytes=RECORD.size,high_priority_prevalence=str(PREVALENCE),
                fixed_bet_planning=design_bound(),cases=results)


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
