"""Independent schedule, arithmetic and attribution checks."""
from collections import Counter
from itertools import permutations, product
import json
import unittest

from effects import HERE, contrasts, sign, summary
from verify_raw import expected, schedule, records, packed, outcome, decode
from prepare import module


class Design(unittest.TestCase):
    def test_balanced(self):
        s=list(schedule(128))
        self.assertEqual(len(s),256)
        self.assertEqual(len(list(schedule(16))),8)
        for h in (16,48,64,128):
            trials=[[m for height,rnd,slot,m in s if (height,rnd)==(h,i)] for i in range(8)]
            for column in zip(*trials):
                self.assertEqual(sorted(column),list(range(8)))
            adj=Counter((a,b) for seq in trials for a,b in zip(seq,seq[1:]))
            self.assertEqual(adj,Counter(permutations(range(8),2)))
            heights=[i//8%4 for i,x in enumerate(s) if x[0]==h and x[2]==0]
            self.assertEqual(Counter(heights),Counter({i:2 for i in range(4)}))

    def test_effect_identity(self):
        for values in product((1,4),repeat=8):
            y=dict(enumerate(values))
            v=contrasts(y)
            self.assertEqual(v[0],sum(y.values()))
            for bit in (1,2,4):
                expected_delta=sum(y[k|bit]-y[k] for k in range(8) if k&bit==0)
                self.assertEqual(v[bit],expected_delta)
        for k in range(1,8):
            v=contrasts({m:100+3*sign(m,k) for m in range(8)})
            self.assertEqual(v[0],800)
            self.assertEqual(v[k],24)
            self.assertEqual(sum(abs(z) for z in v[1:]),24)

    def test_repeated_records(self):
        for h in range(1,129):
            order=[]
            for i in range(h,0,-1):
                order.extend([i,i-1])
            order.extend([0,0])
            retained=set()
            for phase in ("cold","warm"):
                hits=0
                for key in order:
                    if key in retained:
                        hits+=1
                    elif len(retained)<64:
                        retained.add(key)
                self.assertEqual(expected(h,64)[phase][0],hits)

    def test_test_only_scope(self):
        text=module().decode()
        for part in ("#[ignore","query_only=ON","let initial = anchors()","scope.unchanged()",
                     "tx.rollback()","assert_eq!(end, warm)","assert_eq!(cuts, reference_cuts)",
                     "assert_eq!(warm_cuts, reference_cuts)", "assert_eq!(all, done)"):
            self.assertIn(part,text)
        self.assertEqual(text.count(".clear();"),3)


class Observations(unittest.TestCase):
    def test_independent_status_checks(self):
        data=json.loads(decode((HERE/"observations/full-64-factors.z64").read_bytes()))
        first=data["rows"][0]
        for vector,index in ((first[8],0),(first[9],1),(first[10],0),(first[10],5),(first[10],9)):
            vector[index]+=1
            with self.assertRaises(ValueError):
                outcome(data,128,64)
            vector[index]-=1

    def test_reconstruction(self):
        folder=HERE/"observations"
        datasets=list(records(folder))
        self.assertEqual([(b,n) for b,n,_ in datasets],[(64,16),(64,128),(256,128)])
        self.assertEqual(summary(folder),json.loads((HERE/"summary.json").read_bytes()))
        self.assertEqual(len(packed(folder/"receipt.json")["records"]),3)


if __name__=="__main__":
    unittest.main()
