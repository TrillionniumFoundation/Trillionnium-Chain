"""Public experiment readback. Full source restoration requires --repo."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import unittest

import coverage_fit as fit
import replay_coverage as replay
from finite_support import sweep

ROOT = None


class Accounting(unittest.TestCase):
    def test_free_routing(self):
        self.assertEqual(sweep(),dict(assignments=110592,internal=1352,external=2744,
                                     external_forced_loss=511))

    def test_outside_reference(self):
        rows = [dict(file="a",label=1),dict(file="a",label=0),dict(file="b",label=2)]
        out = replay.audit(rows,[1,1,1],[[1,1,1],[0,1,1],[1,1,0]],[0,0,2])
        self.assertEqual(out["possible_files"],1)
        self.assertEqual(out["ceiling"],[0,1,[-1,2],False,0])
        self.assertEqual(out["missed_choices"],0)

    def test_no_anchor_error(self):
        rows=[dict(file="a",label=0)]
        out=fit.coverage(rows,[[0]]*8)
        self.assertEqual(out["pairs"],[[0,0,[0,1],[1,1]]]*21)
        self.assertEqual(fit.ranking(out,out),0)

    def test_gate(self):
        self.assertEqual(replay.gate(6,1,25,F(1,2)),(False,0))
        self.assertEqual(replay.gate(7,0,19,F(1,2)),(False,0))
        self.assertEqual(replay.gate(7,0,20,F(1,2)),(True,500000))

    def test_fit_access(self):
        c=fit.Corpus.__new__(fit.Corpus)
        for kind in ("evaluation","evaluation_a","evaluation_b","consumer"):
            with self.assertRaises(ValueError):
                c.rows("model",kind)


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first=json.loads((fit.HERE/"fit.json").read_bytes())
        cls.second=json.loads((fit.HERE/"coverage.json").read_bytes())

    def test_locks(self):
        for name,stamp in {
            "coverage_fit.py":"fc76c30e2bc3d7c0a31dc178b9ccb4c357c2cd0adad28769720a4fa9ff36a3ab",
            "fit.json":"51c44b07d6abe77430ca52b0aa0f5e671e59aada47ed0c69061a7b7ea0fa51b6",
            "LOCK.md":"54403778f1778ce2d00221ddac9745a25e76edb005699e25332e16fb519e5a92",
            "coverage.json":"0c1e5e7d09be431bbf10da1e5ea5ddb2944276ade6c9b6f12fcb41bb20286465",
            "research-model.json":"d5c40432528fca2836ab73a4edc7d63702da0a44270241d35119d523b0182c7c"
        }.items():
            self.assertEqual(fit.digest((fit.HERE/name).read_bytes()),stamp)
        self.assertEqual(len((fit.HERE/"research-model.json").read_bytes()),13889)
        self.assertEqual(len(self.first["inputs"]),10)
        self.assertEqual(len(self.second["files"]),14)
        self.assertFalse(any(self.second[k] for k in ("production","ordinary_hepta","public_reward","independent")))

    def test_selection(self):
        trials=self.first["trials"]
        self.assertEqual([r["name"] for r in trials],list(fit.NAMES))
        self.assertEqual([r["recommend"] for r in trials],[True,True,False,False])
        self.assertEqual([r["selected_router"] for r in trials],[8,8,0,0])
        self.assertEqual(sum(r["examples_each"] for r in trials),11377800)
        for r in trials:
            self.assertEqual(r["examples_each"],r["n"]*45*120)
            self.assertEqual(sum(r["folds"]),r["n"])
            self.assertEqual(sum(r["target_counts"]),r["n"])
            win=fit.ranking(r["held"],r["validation"])
            self.assertEqual(r["group"],[0,*fit.PAIRS[win]])
            self.assertEqual(len(r["routers"]),11)
            self.assertEqual(len(r["single_scores"]),8)

    def test_support(self):
        nprimary=nmarginal=count=0
        for r,t in zip(self.first["trials"],self.second["trials"],strict=True):
            self.assertEqual((r["name"],r["selected_artifact"]),(t["name"],t["artifact"]))
            for data in t["panels"].values():
                self.assertEqual(sum(data["active"]),data["rows"])
                nprimary+=int(data["primary"][-1]>0)
                nmarginal+=sum(v[-1]>0 for v in data["marginal"])
                count+=1
                self.assertEqual(data["primary"],(data["anchor"] if data["controls"]=="anchor"
                                                       else data["controls"])["actual"])
                for summary in (data["anchor"],data["controls"]):
                    if summary=="anchor":
                        continue
                    rows=summary["files"]
                    self.assertEqual(sum(x[0] for x in rows),data["rows"])
                    self.assertEqual(len(rows),data["files"])
                    self.assertEqual(sum(x[5]-x[6] for x in rows),sum(x[3]-x[1] for x in rows))
                    self.assertEqual(summary["missed_choices"],sum(x[2]-x[3] for x in rows))
                    for key,k in (("actual",3),("ceiling",2)):
                        gains=[F(x[k]-x[1],x[0]) for x in rows]
                        w,l=sum(g>0 for g in gains),sum(g<0 for g in gains)
                        avg=sum(gains)/len(rows)
                        self.assertEqual(summary[key],[w,l,fit.ratio(avg),*replay.gate(w,l,len(rows),avg)])
        self.assertEqual((count,nprimary,nmarginal),(6,0,3))

    def test_main(self):
        trial=self.second["trials"][0]
        self.assertFalse(trial["preliminary_ab"])
        for name,before,after,fixed,lost in zip(
                ("evaluation_a","evaluation_b","consumer"),(5,7,6),(9,10,6),(25,15,13),(3,3,2),strict=True):
            data=trial["panels"][name]
            self.assertEqual(data["prior"]["ceiling"][0],before)
            self.assertEqual(data["anchor"]["ceiling"][0],after)
            self.assertEqual(data["anchor"]["corrections"],fixed)
            self.assertEqual(data["anchor"]["regressions"],lost)
            self.assertGreater(F(*data["versus_best"]),0)
            self.assertEqual(data["controls"],"anchor")

    def test_reproduce(self):
        if ROOT is None:
            self.skipTest("supply --repo to retrain and rerun original E3")
        observed=replay.run(ROOT)
        self.assertEqual(fit.compact(observed),(fit.HERE/"coverage.json").read_bytes())
        from model_contract import load_model_bytes
        import evaluation_bundle as e
        model=load_model_bytes((fit.HERE/"research-model.json").read_bytes())
        self.assertEqual(e.artifact_id(model),observed["trials"][0]["artifact"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path)
    opts,flags=p.parse_known_args()
    ROOT=opts.repo.resolve() if opts.repo else None
    unittest.main(argv=[sys.argv[0],*flags])
