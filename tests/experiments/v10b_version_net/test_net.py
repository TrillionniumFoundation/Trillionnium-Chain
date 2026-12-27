"""Finite independent enumeration and optional original-oracle readback."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import unittest

from bounds_net import compare,extremes,gap
from certificate import HERE,allowance,contamination,frozen,guard,regenerate
from serving_net import apply,batched,can_pass

REPO=None


def subset(lengths,labels,k,s):
    if 1 in labels:
        return 0
    if labels.count(2)!=k:
        return 1
    return 2+int(sum(x for x,c in zip(lengths,labels) if c==2)==s)


def score(rows,classes):
    return sum(r[y] for y,r in zip(classes,rows,strict=True))/len(classes)


def small():
    sizes=[2,4,3,4,3,1]
    def generate(j):
        sequence=[]
        for i,n in enumerate(sizes):
            raw=[((i+1)*j+t*t+2*t+j*j)%3 for t in range(n)]
            sequence.append([F(raw.count(c),n) for c in range(3)])
        return sequence
    return sizes,{key:generate(j) for j,key in enumerate(("old","a","b"))}


class Finite(unittest.TestCase):
    def test_joint_regret(self):
        n,models=small()
        report=compare(n,models,3,9)
        actions=dict(models)
        for key in ("a","b"):
            selected=guard(models["old"],models[key])
            actions[key+"_known"]=[[a+b for a,b in zip(old,row)] for old,row in zip(models["old"],selected)]
            actions[key+"_any"]=models["old"]
        for level in range(4):
            cases=[y for y in product(range(3),repeat=len(n)) if subset(n,y,3,9)>=level]
            self.assertEqual(len(cases),report["feasible"][level])
            competitor=[max(score(m,y) for m in models.values()) for y in cases]
            prior=[score(models["old"],y) for y in cases]
            for key,values in actions.items():
                here=[score(values,y) for y in cases]
                delta=[v-p for v,p in zip(here,prior)]
                loss=max([F()]+[v-p for v,p in zip(competitor,here)])
                item=report["policies"][key]
                self.assertEqual((min(delta),max(delta)),item["gain"][level])
                self.assertEqual(loss,item["regret"][level])

    def test_edge_margins(self):
        n,models=small()
        rows=gap(models["a"],models["old"])
        for k in (0,len(n)):
            s=sum(n) if k else 0
            bounds,count=extremes(n,rows,k,s)
            value=score(rows,[2 if k else 0]*len(n))
            self.assertEqual((value,value),bounds[-1])
            self.assertEqual(count[-2:],(1,1))

    def test_support_uncertainty(self):
        n,models=small()
        for name in ("a","b"):
            for diff in (gap,lambda a,b:guard(b,a)):
                table=diff(models[name],models["old"])
                seq=contamination(table)
                cases=list(product(range(3),repeat=len(n)))
                for m in range(1+len(n)):
                    exact=min(score(table,y)*len(n) for y in cases if y.count(1)<=m)
                    self.assertEqual(seq[m],exact)
                self.assertLessEqual(seq[-1],0)
        self.assertRaises(ValueError,contamination,[[F(1)]*3])

    def test_earliest_decline(self):
        pairs=0
        for n in range(1,6):
            vectors=list(product(range(3),repeat=n))
            for x in vectors:
                old=list(x)
                totals=[x.count(c) for c in range(3)]
                for y in vectors:
                    pairs+=1
                    child=list(y)
                    use=min(y.count(c)-x.count(c) for c in (0,2))>0
                    want=(use,child if use else old)
                    seen=[]
                    def next_one(i):
                        seen.append(i)
                        return child[i]
                    plain=apply(old,next_one)
                    bat=batched(old,lambda start,size:child[start:start+size])
                    self.assertEqual(bat,plain)
                    self.assertEqual(plain[:2],want)
                    reads=plain[-1]
                    self.assertEqual(seen,list(range(reads)))
                    if use:
                        self.assertEqual(reads,n)
                    if reads<n:
                        self.assertFalse(can_pass(totals,[y[:reads].count(c) for c in range(3)],n-reads))
                    if reads:
                        self.assertTrue(can_pass(totals,[y[:reads-1].count(c) for c in range(3)],n-reads+1))
        self.assertEqual(pairs,66429)

    def test_suffix_feasibility(self):
        for n in range(1,6):
            parents={(i,n-i-k,k) for i in range(n+1) for k in range(n-i+1)}
            for consumed in range(n+1):
                prefixes={(i,consumed-i-k,k) for i in range(consumed+1) for k in range(consumed-i+1)}
                for old,prefix in product(parents,prefixes):
                    possible=any(all(prefix[c]+tail.count(c)>old[c] for c in (0,2))
                                 for tail in product(range(3),repeat=n-consumed))
                    self.assertEqual(possible,can_pass(old,prefix,n-consumed))

    def test_strict_budget(self):
        self.assertIsNone(allowance(F(-1),29))
        self.assertIsNone(allowance(F(0),29))
        delta=F(8779,162690)
        rule=allowance(delta,29)
        tail=rule["outside_fraction"]
        self.assertEqual(delta*(1-tail)-tail,0)
        self.assertEqual(rule["cost_per_cohort"],F(8779,5610))


class Archive(unittest.TestCase):
    def test_frozen_records(self):
        evidence=frozen()
        data=(HERE/"sensitivity.json").read_bytes()
        self.assertEqual(sha256(data).hexdigest(),"f3bd032ff4f4985194065a335945dfe988943257a29e8e31023be6bc69a3ac32")
        report=json.loads(data)
        self.assertIsNone(report["net_gain_in_service"])
        self.assertFalse(evidence["independent"] or evidence["release"])
        chain=evidence["chain"]
        self.assertEqual(chain["observed"]["old"]["second"][0],[24,25,1,0,0])
        self.assertEqual(chain["receipts"]["change_packet_bytes"],6339987)
        self.assertEqual(chain["observed"]["target"]["minimum"]["policies"]["second"]["gain"][1],
                         [[-1,29],[0,1]])
        self.assertNotEqual(chain["receipts"]["network"],evidence["windows"]["receipts"]["network"])
        for base,candidates in (("first",["second"]),("old72",["new72","both72","all185"])):
            for name in candidates:
                family="chain" if base=="first" else "windows"
                item=report["sensitivity"][family][name]
                for panel in ("full","minimum"):
                    self.assertEqual(item[panel]["whole"]["allowance"][0],None)
                    counts=report["reads"][base][panel][name]
                    self.assertEqual(counts["child_outputs"],item[panel]["filter"]["child_rows_used"])
                    self.assertEqual(sum(map(sum,counts["batches"])),counts["child_predictions"])
                    self.assertEqual(counts["parent_predictions"],counts["child_predictions"]+counts["saved_prediction_rows"])
                    if panel=="minimum":
                        self.assertEqual(counts["child_predictions"],0)
        old=report["sensitivity"]["windows"]
        self.assertEqual([old[k]["historical_losses"] for k in ("new72","both72","all185")],[11,4,0])
        self.assertEqual(old["new72"]["full"]["filter"]["floor_through_first_nonpositive"],
                         [[8779,5610],[182,2805],[-9557,11220]])

    def test_optional_oracle(self):
        if REPO is None:
            self.skipTest("supply --repo for full source replay")
        self.assertEqual(regenerate(REPO),(HERE/"sensitivity.json").read_bytes())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path)
    args=parser.parse_args()
    if args.repo is not None:
        REPO=args.repo.resolve()
    unittest.main(argv=["test_net.py"],verbosity=2)
