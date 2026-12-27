"""Check the per-job lower bound and both constructive response policies."""
from fractions import Fraction
from itertools import product,permutations
import json
import unittest
import order as o
from order import HERE,h,c,S


class Schedules(unittest.TestCase):
    def test_exact_or_unresolved(self):
        count=0
        nonoptimal=0
        for period,work,loads,delay,budget in product(
                (1,3),(2,5,7),((1,1,1),(2,1,2)),((4,2,2),(5,5,1),(2,3,4)),(1,2,4)):
            seg=[]
            tape=[]
            prev=0
            for i,wait in enumerate(delay):
                due=(1+period*i)*S
                start=max(due,prev)
                finish=start+work*S
                seg.append(dict(h=i+1,due=due,ready=due,base=start,work=work*S,finish=finish,change=(work-1)*S))
                target=due+wait*S
                tape.append([target,wait,start+S,0,0,loads[i]*S,[i,i+1]])
                prev=finish
            # Exhaust all delivery permutations, with no gaps except waiting
            # for the next demanded or produced reply.
            case=o.solve(seg,tape,budget*S)
            lower=Fraction(*case["lower"])if case["lower"]is not None else None
            exact=[]
            for seq in permutations(tape):
                rate,_=o.constrained(seg,seq,[r["change"]for r in seg],budget*S,False)
                if rate is not None:
                    exact.append(rate)
                    self.assertIsNotNone(lower)
                    self.assertGreaterEqual(rate,lower)
            if case["attained"]or case["sorted_attained"]:
                self.assertEqual(lower,min(exact))
            if case["impossible"]:
                self.assertEqual(exact,[])
            if lower is not None and (not exact or min(exact)>lower):
                nonoptimal+=1
                self.assertFalse(case["attained"]or case["sorted_attained"])
            count+=1
        self.assertEqual(count,108)
        self.assertGreater(nonoptimal,0)


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=c.collect(c.HERE/"observations")
        cls.full=o.report(cls.rows)

    def test_record(self):
        self.assertEqual(self.full,json.loads((HERE/"report.json").read_bytes()))
        self.assertEqual(len(self.rows),8)
        self.assertTrue(self.full["conditional"])
        self.assertFalse(self.full["production"])

    def test_lower_and_witness(self):
        previous=json.loads((h.HERE/"report.json").read_bytes())
        for row,new,old in zip(self.rows,self.full["trials"],previous["trials"],strict=True):
            tape=row[4]["tail"]["requests"]
            seg=h.split(row[4])
            saves=h.reductions(seg,"change")
            original=old["sensitivity"][-1]
            for z,k in zip(new["decisions"],original["limits"][1:],strict=True):
                self.assertEqual((z["recorded"],z["budget"]),(k["fraction"],k["budget"]))
                self.assertTrue(z["impossible"]or z["attained"]or z["sorted_attained"])
                if z["impossible"]:
                    self.assertIsNone(z["block_only"])
                    continue
                q=Fraction(*z["lower"])
                ends,delays=h.replay(seg,saves,o.order(tape),q)
                self.assertEqual(max(delays),Fraction(*z["strict_max"]))
                self.assertTrue(all(f<=r["due"]+6*S for f,r in zip(ends,seg,strict=True)))
                self.assertLessEqual(max(delays),z["budget"])
                rows,times=o.earliest(seg,tape,saves,q)
                self.assertEqual(sorted(rows),sorted((r[-1][0],r[1])for r in tape))
                self.assertLessEqual(max(times),z["budget"])


if __name__=="__main__":
    unittest.main()
