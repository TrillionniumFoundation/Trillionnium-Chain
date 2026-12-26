from fractions import Fraction as Q
from itertools import combinations
import json
from pathlib import Path
import unittest

from role_audit import CODE,ROUTES,combine,rebuild,rows,train_record
from role_tariff import check,payoff,separate,solve


class TestRoleAudit(unittest.TestCase):
    def test_solve(self):
        self.assertIsNone(solve([((0,1),0),((0,2),0)]))
        self.assertEqual(solve([((0,2),1),((3,1),1)]),(Q(1,6),Q(1,2)))

    def test_mixture_needed(self):
        candidate=dict(right_tool=2,false_tool=2,wrong_name=0)
        rivals=dict(a=dict(right_tool=4,false_tool=4,wrong_name=0),
                    b=dict(right_tool=0,false_tool=0,wrong_name=0))
        proof=separate(candidate,rivals)
        self.assertEqual(proof["mixture"],dict(a=Q(1,2),b=Q(1,2)))
        proof["mixture"]["a"]+=1
        with self.assertRaisesRegex(ValueError,"mass"):
            check(payoff(candidate),{k:payoff(v) for k,v in rivals.items()},proof)

    def test_trade_with_call_cost(self):
        a=dict(right_tool=3,false_tool=0,wrong_name=1)
        b=dict(right_tool=1,false_tool=0,wrong_name=0)
        v=separate(b,{"a":a})
        self.assertIn("prices",v)
        self.assertGreater(v["margin"],0)
        v["prices"]=[0,0,0]
        with self.assertRaisesRegex(ValueError,"strict"):
            check(payoff(b),{"a":payoff(a)},v)

    def test_additive_roles(self):
        x={k:dict(hits=i,full=Q(i,17)) for i,k in enumerate(CODE)}
        y={k:dict(hits=i*i,full=Q(i*i,23)) for i,k in enumerate(CODE)}
        z=rebuild(x,y)
        self.assertEqual(set(z),set(ROUTES))
        for a,b in combinations(CODE,2):
            for c,d in combinations(CODE,2):
                self.assertEqual(combine(z[a+c],z[b+d]),combine(z[a+d],z[b+c]))

    def test_reject_changes(self):
        d=dict(n=8,targets=5,hits=4,right_tool=2,false_tool=1,wrong_name=1,miss=2,
               full="1/3",tools="1/4",reply="1/2",binary="3/8",
               vs_flat=[0]*4,vs_learned=[0]*4)
        self.assertEqual(rows(d,d,d)["full"],Q(1,3))
        for k,v in [("hits",3),("right_tool",3),("vs_flat",[1,1,2,0]),("binary","1/4"),("n",True)]:
            with self.assertRaises(ValueError):
                rows(dict(d,**{k:v}),d,d)

    def test_tie_order(self):
        s=dict(n=64,tasks=2,scores={k:"1/2" for k in CODE})
        record=dict(tasks=2,rows=128,search=8,study_refits=6,selection=[s,s],route="UU",
                    refit_required=1,retained_weights=1806,per_row_weights=1806)
        self.assertEqual(train_record(record,"128"),"UU")
        record["route"]="TT"
        with self.assertRaises(ValueError):
            train_record(record,"128")

    def test_common_tariff_endpoints(self):
        report=json.loads(Path(__file__).with_name("role_check.json").read_bytes())
        r=report["followup"]
        lo,hi=map(Q,r["common"])
        fee=Q(r["fee"])
        self.assertLess(lo,fee)
        self.assertLess(fee,hi)
        radius=Q(r["supremum"])
        self.assertGreater(radius,0)
        def utility(m,c,a,b):
            right,wrong,extra=(m[k] for k in ("right_tool","wrong_name","false_tool"))
            return right*(1-c)-wrong*(b+c)-extra*(a+c)
        def worst(c,h):
            margins=[]
            for table in report["panels"].values():
                data=table["counts"]
                for name in (*ROUTES,"reply","all","learned","flat"):
                    if name=="UT":
                        continue
                    for a in (0,h):
                        for b in (0,h):
                            margins.append(utility(data["UT"],c,a,b)-utility(data[name],c,a,b))
            return min(margins)
        self.assertEqual(worst(lo,0),0)
        self.assertEqual(worst(hi,0),0)
        self.assertGreater(worst(fee,radius/2),0)
        self.assertEqual(worst(fee,radius),0)
        self.assertLess(worst(fee,radius*2),0)

    def test_every_witness_from_counts(self):
        report=json.loads(Path(__file__).with_name("role_check.json").read_bytes())
        self.assertEqual(report["rectangles"],432)
        for d in report["panels"].values():
            scores={k:payoff(v) for k,v in d["counts"].items()}
            for pair,proof in d["prices"].items():
                name,other=pair.split("_vs_")
                refs=ROUTES if other=="fixed" else [other]
                check(scores[name],{k:scores[k] for k in refs if k!=name},proof)
            self.assertIn("mixture",d["prices"]["learned_vs_fixed"])
            self.assertIn("prices",d["prices"]["UT_vs_fixed"])


if __name__=="__main__":
    unittest.main()
