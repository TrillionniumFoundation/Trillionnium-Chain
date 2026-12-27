"""Standard-library validation and independent enumeration."""
from fractions import Fraction
from itertools import product
import sys
import unittest

from cost_plan import ARMS,HERE,ORIGINAL,choose,encode,pins,schedule
from check_cost import read,frontier
from detail import audit
from proximity import orders,paired

pins()
sys.path.insert(0,str(ORIGINAL))
from serving_net import batched


class Tests(unittest.TestCase):
    def test_counterbalance(self):
        slots={k:[] for k in ARMS}
        for i in range(8):
            ordered=schedule(0,i)
            self.assertEqual(ordered[::-1],schedule(1,i))
            self.assertEqual(set(ordered),set(product(ARMS,[0,1])))
            self.assertEqual(len(ordered),16)
            for j,(name,timed) in enumerate(ordered):
                if timed==0:
                    slots[name].append(j)
        for entries in slots.values():
            self.assertEqual(set(j//2 for j in entries),set(range(8)))
            self.assertEqual(sum(j%2 for j in entries),4)

    def test_cost_frontier(self):
        result=read(HERE/"sample")
        costs=dict(result["sizes"])
        costs.pop("parent")
        for ratio in [Fraction(44,57)]+[Fraction(i,63) for i in range(201)]:
            work={k:a+ratio*b for k,(a,b) in costs.items()}
            for name,v in work.items():
                region=frontier(costs,name)
                expected=region is not None and Fraction(*region[0])<=ratio and (
                    region[1] is None or ratio<=Fraction(*region[1]))
                self.assertEqual(v==min(work.values()),expected)
        self.assertEqual(result["frontier"]["batch1"],[[0,1],[44,57]])
        self.assertEqual(result["frontier"]["initial"],[[44,57],None])

    def test_ordered_file(self):
        total=0
        for length in range(1,6):
            vectors=[list(v) for v in product(range(3),repeat=length)]
            for old,child in product(vectors,repeat=2):
                total+=1
                required=all(child.count(c)>old.count(c) for c in (0,2))
                expected=child if required else old
                for mode in ARMS:
                    fetched=[]
                    def fetch(i,n):
                        fetched.extend(range(i,i+n))
                        return child[i:i+n]
                    take,result,cost=choose(old,fetch,mode,batched)
                    self.assertEqual(fetched,list(range(cost)))
                    self.assertEqual((take,result),(False,old) if mode=="parent" else (required,expected))
                    if mode=="batch1":
                        stop=cost
                    elif mode.startswith("batch"):
                        self.assertLessEqual(stop,cost)
                        self.assertLessEqual(cost-stop,int(mode[5:])-1)
                        self.assertEqual(cost==0,stop==0)
                    elif mode=="initial":
                        self.assertEqual(cost,length if old.count(1)>=2 else 0)
        self.assertEqual(total,66429)

    def test_minimax(self):
        for length in range(1,5):
            outputs=[list(v) for v in product(range(3),repeat=length)]
            for old in outputs:
                possible=any(all(x.count(c)>old.count(c) for c in (0,2)) for x in outputs)
                self.assertEqual(possible,old.count(1)>=2)
                worst={arm:0 for arm in ARMS[1:]}
                for child in outputs:
                    for arm in worst:
                        calls=[]
                        def ask(j,n):
                            calls.append(n)
                            return child[j:j+n]
                        choose(old,ask,arm,batched)
                        worst[arm]=max(worst[arm],sum(calls)+len(calls)*2)
                self.assertEqual(worst["initial"],min(worst.values()))
                self.assertEqual(worst["initial"],length+2 if possible else 0)

    def test_blocks(self):
        samples=[]
        for k,order in enumerate(orders()):
            samples.append((order,[[100+k*5+j,110+k*5+j] for j in range(4)]))
        for ix in range(2):
            self.assertEqual(paired(samples,ix)["ppm"],[1000000]*4)

    def test_retained(self):
        summary=read(HERE/"sample")
        self.assertEqual(encode(summary),(HERE/"summary.json").read_bytes())
        values=audit(HERE/"sample")
        self.assertEqual(encode(values),(HERE/"detail.json").read_bytes())
        self.assertEqual(values["proximity_sha256"],"0b9c4aff5560ef7a131ec1dd4c14b33bee1a362fb132196f643b50e394beeb45")
        self.assertEqual(summary["selected"],"initial")
        self.assertEqual(summary["fastest_reverse"],"batch16")
        self.assertEqual([summary[s]["batch1"]["wall"][2] for s in ("first","reverse")],[0,5])
        self.assertEqual([r["faster"] for r in values["proximity"]["all"]],[4,4])


if __name__=="__main__":
    unittest.main(verbosity=2)
