import json
import unittest
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from demo import main
from paired_cost import (Law, BIAS, Stream, StopLaw, adjusted_ratio, audit_length,
                         first_winning_count, run)


def literal(n,u,v,z,ratio,cap):
    # Prefix products use integers. Independent enumeration includes null events
    # and scores every continuation of a path even if it stopped at an earlier time.
    tables={}
    for m in range(n+1):
        for k in range(m+1):
            value=sum((1+h*ratio)**k*(1-h)**(m-k) for h in (F(1,2),F(1,4),F(1,8)))/3
            tables[m,k]=value>=cap
    total=work=winner=win_work=0
    for path in product((-1,0,1),repeat=n):
        m=k=0
        first=None
        mass=1
        for i,s in enumerate(path,1):
            mass*= (v,z,u)[s+1]
            m+=int(s!=0)
            k+=int(s>0)
            if first is None and tables[m,k]:
                first=i
        total+=mass
        work+=(first or n)*mass
        if first:
            winner+=mass
            win_work+=mass*first
    return F(winner,total),F(work,total),F(win_work,winner) if winner else None


class Checks(unittest.TestCase):
    def test_reproduce(self):
        expected=json.loads(Path(__file__).with_name('results.json').read_bytes())
        self.assertEqual(main(),expected)

    def test_literal_ternary_paths(self):
        # 3^12 + 3^10 complete event strings, including early prefixes.
        for n,u,v,z,ratio,cap in ((12,3,2,3,F(1),40),(10,4,1,2,F(3,5),3)):
            d=u+v+z
            expected=literal(n,u,v,z,ratio,cap)
            tv=StopLaw(F(u,d),F(v,d),ratio,cap).at(n)
            self.assertEqual((tv.probability,tv.expected_pairs,tv.expected_given_pass),expected)
            self.assertGreater(tv.probability,0)

    def test_direct_stream(self):
        # In a loss-first ordering a crossing, if any, occurs on the final
        # monotone segment. Check the complete transition against the search boundary.
        for r in (F(1),F(3,5)):
            for n in range(1,45):
                for k in range(n+1):
                    e=Stream(r)
                    for s in [-1]*(n-k)+[0,0]+[1]*k:
                        outcome=e.update(s)
                    self.assertEqual(outcome,k>=first_winning_count(n,r))
                    used=sum((x.bit_length()+7)//8 for x in e.products+(e.den,))
                    self.assertLessEqual(used,e.integer_payload_bound(n))

    def test_marginal_algebra(self):
        for q in (F(1,2),F(3,4),F(5,8)):
            for cold in (F(),BIAS):
                l=Law(q,cold)
                for method in ('independent','paired'):
                    a,b=l.nonzero(method)
                    self.assertEqual(a-b,l.gain)
        n=audit_length()
        self.assertEqual(n,102)
        self.assertLessEqual((1-BIAS)**n,F(1,40))
        self.assertGreater((1-BIAS)**(n-1),F(1,40))

    def test_bias_control(self):
        l=Law(F(5,8),BIAS)
        self.assertEqual(l.gain,0)
        wrong=run(l,'focus_equal')
        self.assertFalse(wrong['assumptions_satisfied'])
        self.assertGreater(wrong['pass_probability'],.99)
        self.assertLessEqual(run(l,'focus_bound')['pass_probability'],.025)
        with self.assertRaises(ArithmeticError):
            adjusted_ratio(F(1,7))

    def test_ideal_and_impossible_paths(self):
        for p in (F(),F(1)):
            a=StopLaw(p,1-p,F(1))
            u=a.at(100)
            self.assertEqual(u.probability,p)
            if p:
                self.assertEqual(u.expected_pairs,a.at_least(100))
            else:
                self.assertIsNone(u.expected_given_pass)
                self.assertEqual(u.expected_pairs,100)


if __name__=='__main__':
    unittest.main()
