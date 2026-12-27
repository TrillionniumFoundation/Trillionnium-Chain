"""Check all success supports of one initial desk and independently compare policy families."""
from itertools import product
import os
from pathlib import Path
import unittest

from desk_check import audit,catalog,encode,execute,load,need,policy,worlds
from desk_planner import blind,check_tree,information,optimizer,run,split
from desk_reads import analyze,compile_policy,decide,envelope,required,roll

BASE = Path(__file__).resolve().parent


class Independent(unittest.TestCase):
    def test_rank_ties(self):
        rows = [[0,1,1,2,2] for _ in range(480)]
        rows[-1][4]+=1
        self.assertEqual(policy(rows,"rank"),[0]*479+[4])
        self.assertEqual(policy(rows,"center"),[0]*479+[4])
        self.assertEqual(policy(rows,"raw"),[3]*479+[4])
        rows[-1][0]=True
        with self.assertRaises(ValueError):
            policy(rows,"rank")

    def test_late_stop(self):
        p = next(worlds("length"))
        row = list(map(need,range(480)))
        ok = execute(p,row)
        self.assertTrue(ok[3])
        self.assertEqual(len(ok[2]),3)
        row[p[-1]]=2
        bad = execute(p,row)
        self.assertEqual(bad[3:],[False,-1])
        self.assertEqual(len(bad[2]),4)
        self.assertIsNone(bad[2][-1][-1])

    def test_forced(self):
        paths = next(iter(split(worlds("novel")).values()))
        seq = [tuple(map(need,p)) for p in paths]
        choice = compile_policy(paths,seq)
        with self.assertRaises(ValueError):
            compile_policy([paths[0]]*2,[(0,),(1,)])
        self.assertEqual(decide(choice,paths[0][0],(),lambda:self.fail("used a read")),seq[0][0])
        for path,w in zip(paths,seq,strict=True):
            self.assertEqual(roll(choice,path),(w,3))

    def test_all_subsets(self):
        paths = next(iter(split(worlds("length")).values()))
        words = [tuple(map(need,p)) for p in paths]
        prices,caps = envelope(words)
        best = [[10000,10000] for _ in prices]
        peak = [0]*5
        for keep in product(range(2),repeat=12):
            asks = [w if v else () for w,v in zip(words,keep,strict=True)]
            cost,high,n = required(paths,asks)
            for j,p in enumerate([cost,n]):
                best[sum(keep)][j] = min(best[sum(keep)][j],p)
            for b in range(high,5):
                peak[b] = max(peak[b],sum(keep))
        self.assertEqual(peak,caps)
        self.assertEqual(best,[x[:2] for x in prices])

    def test_budgets(self):
        w = information(worlds("novel"))[2]
        for objective in ("wins","net"):
            best = optimizer(objective)
            self.assertEqual(best(w,0,False)[0],blind(w,objective))
            for b,v in enumerate((1,3,6,12,12)):
                value,node = best(w,b,False)
                check_tree(node,w,b,False)
                self.assertEqual(value[0],v)
            with self.assertRaises(ValueError):
                check_tree(best(w,3,False)[1],w,2,False)


@unittest.skipUnless("DESK_DATA" in os.environ,"set DESK_DATA to the public data directory")
class Paired(unittest.TestCase):
    def test_data(self):
        root = Path(os.environ["DESK_DATA"])
        files = load(root)
        a = audit(root)
        b = run(catalog(files))
        c = analyze(files)
        self.assertEqual(c["cap_max"],[r["wins"] for r in b["curves"]["wins"]])
        self.assertEqual(c["total"][300],764)
        for label,doc in (("check",a),("bound",b),("reads",c)):
            self.assertEqual((BASE/("desk_"+label+".json")).read_bytes(),encode(doc)+b"\n")
        files["words"][0][1]="changed"
        with self.assertRaises(ValueError):
            catalog(files)


if __name__=="__main__":
    unittest.main()
