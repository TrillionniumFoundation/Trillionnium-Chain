"""Deterministic checks. Use --repo to include fresh training and original evaluation."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import sys
import unittest

import allocate
import evaluate
import fit
from finite_assignments import sweep
from source_rows import HERE, Corpus, NAMES, compact, digest

ROOT = None


class Arithmetic(unittest.TestCase):
    def test_all_small_assignments(self):
        self.assertEqual(sweep(),dict(cases=6912,assignments=55296,tied=6720,strict_gain=1248))

    def test_mixed_files(self):
        rows = [dict(file="first",label=1),dict(file="first",label=1),dict(file="last",label=2)]
        # One correction in the two-row file and a regression in the one-row file.
        p = evaluate.contribution(rows,[1,0,0],[0,0,2],[0,1,1])
        self.assertEqual(p,[[1,1,0,[1,4]],[2,0,1,[-1,2]],[0,0,0,[0,1]]])

    def test_calibration_only(self):
        trial = Corpus.__new__(Corpus)
        for kind in ("consumer","evaluation","evaluation_a","evaluation_b"):
            with self.assertRaises(ValueError):
                trial.rows("model",kind)

    def test_selection_ties(self):
        def arm(a,c):
            return dict(accuracy=[a,10],selected="current",control_scores={"current":[c,10]},
                        routes=[3,3,0])
        arms = [arm(5,3),arm(5,2),arm(5,2),arm(4,0)]
        self.assertEqual(fit.choose(arms,[dict(accuracy=[4,10])]),(1,True))
        self.assertEqual(fit.choose(arms,[dict(accuracy=[5,10])]),(1,False))


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage1 = json.loads((HERE/"fit.json").read_bytes())
        cls.stage2 = json.loads((HERE/"allocation.json").read_bytes())
        cls.scored = json.loads((HERE/"panels.json").read_bytes())

    def test_fitting(self):
        for filename,stamp in allocate.LOCKS.items():
            self.assertEqual(digest((HERE/filename).read_bytes()),stamp)
        runs = self.stage1["trials"]
        self.assertEqual([r["name"] for r in runs],list(NAMES))
        self.assertEqual([r["choice"] for r in runs],[2,5,4,0])
        self.assertEqual([r["development_choice"] for r in runs],[False]*4)
        self.assertEqual([r["development_choice"] for r in self.stage2["trials"]],[True,True,False,True])
        self.assertEqual(len(self.stage1["inputs"]),10)
        self.assertEqual(sum(r["example_steps"] for r in runs),11377800)
        self.assertEqual(sum(r["held_back_steps"] for r in self.stage2["trials"]),11377800)
        for r in runs:
            self.assertEqual(sum(n*s for _,n,s in r["calls"]),120*45*r["train"])
            self.assertEqual(sum(r["weak"]),r["train"])
            self.assertEqual(sum(r["folds"]),r["train"])
            self.assertEqual(fit.choose(r["arms"],r["pooled"]),(r["choice"],False))
        for item in self.stage2["trials"]:
            self.assertEqual(sum(p["tried"] for p in item["plans"]),55566)
            self.assertEqual(item["pick"],max(range(6),key=lambda k:
                             Fraction(*item["plans"][k]["accuracy"])))

    def test_frozen_choices(self):
        self.assertFalse(self.scored["public_reward_eligible"] or self.scored["production_activation"]
                         or self.scored["ordinary_hepta_entry"])
        for first,second,receipt in zip(self.stage1["trials"],self.stage2["trials"],
                                        self.scored["trials"],strict=True):
            self.assertEqual(receipt["choice"],first["choice"])
            self.assertEqual(receipt["second_recommendation"],second["development_choice"])
            for item,result in zip(first["arms"]+[second],receipt["arms"],strict=True):
                self.assertEqual(result["artifact"],item["artifact"])
                self.assertEqual(result["selected"],item["selected"])
                self.assertEqual(result["preliminary"],evaluate.gate(result["panels"]))
                for kind,panel in result["panels"].items():
                    ctrl = receipt["control"][kind]
                    value = Fraction(*panel["accuracy"])
                    static = list(map(lambda x:Fraction(*x),panel["single"]))
                    cols = panel["contributions"]
                    self.assertEqual(sum(c[0] for c in cols),ctrl["rows"])
                    self.assertEqual(sum(Fraction(*c[3]) for c in cols),value-static[result["best_single"]])
                    self.assertEqual(panel["beats_single"],value>max(static) and sum(c[0]>0 for c in cols)>1)
                    self.assertEqual(Fraction(*panel["vs_long"]),value-Fraction(*ctrl["long"]))
                    self.assertEqual(Fraction(*panel["vs_best_pool"]),
                                     value-max(Fraction(*pair) for pair in ctrl["pool"]))
                    self.assertEqual(Fraction(*panel["vs_history"]),value-Fraction(*ctrl["history"]))

    def test_panels(self):
        self.assertEqual(digest((HERE/"panels.json").read_bytes()),
                         "ecbe592abf3f30b0382be24dd3d93db4b89df99c5897051daae2ead0f88be3b1")
        cases = [(trial["name"],i,p,q) for trial in self.scored["trials"]
                 for i,arm in enumerate(trial["arms"]) for p,q in arm["panels"].items()]
        self.assertEqual(len(cases),42)
        self.assertEqual(sum(x["primary"][-1]>0 for _,_,_,x in cases),0)
        self.assertEqual(sum(m[-1]>0 for _,_,_,x in cases for m in x["marginal"]),15)
        self.assertEqual([(n,i,k) for n,i,k,x in cases if x["beats_single"]],
                         [("model",6,"consumer"),("cycle-1",3,"evaluation"),
                          ("cycle-3",2,"evaluation"),("cycle-3",6,"evaluation")])
        self.assertFalse(any(x["beats_pool"] for _,_,_,x in cases))
        for trial in self.scored["trials"]:
            for arm in trial["arms"]:
                if trial["name"]=="model":
                    self.assertFalse(arm["preliminary"]["passed"])
                else:
                    self.assertIsNone(arm["preliminary"])
        for a,b,counts in self.scored["overlap"]:
            if a!="model":
                self.assertFalse(any(counts.values()))
            else:
                self.assertEqual(counts["file"],82)
        self.assertEqual(len(self.scored["public_evaluation_files"]),20)

    def test_export(self):
        raw = (HERE/"research-model.json").read_bytes()
        self.assertEqual(len(raw),14083)
        self.assertEqual(digest(raw),"a6ef000b413f3a62dbe0a3783960ee25192d0a8e1df1b50024fbfd64f1ed6c52")
        self.assertEqual(self.stage2["trials"][0]["bytes"],len(raw))

    def test_chosen_corrections(self):
        model = self.scored["trials"][0]["arms"][6]
        self.assertEqual(model["selected"],"best_single")
        rows = [model["panels"][s] for s in ("evaluation_a","evaluation_b","consumer")]
        self.assertEqual([p["primary"][:2] for p in rows],[[4,1],[5,2],[6,1]])
        self.assertEqual([p["primary"][2] for p in rows],
                         [[29619,671000],[9343,162540],[52721,2990520]])
        self.assertEqual([sum(c[1] for c in p["contributions"]) for p in rows],[17,10,27])
        self.assertEqual([sum(c[2] for c in p["contributions"]) for p in rows],[3,2,3])
        self.assertEqual([p["vs_long"][0]>0 for p in rows],[False,True,True])
        self.assertEqual([p["vs_history"][0]>0 for p in rows],[True]*3)


class Original(unittest.TestCase):
    def test_fit_and_original_e3(self):
        if ROOT is None:
            self.skipTest("supply --repo to restore Git inputs, train and repeat the original evaluator")
        self.assertEqual(compact(evaluate.run(ROOT)),(HERE/"panels.json").read_bytes())
        from model_contract import load_model_bytes
        from evaluation_bundle import artifact_id
        row = json.loads((HERE/"allocation.json").read_bytes())["trials"][0]
        self.assertEqual(artifact_id(load_model_bytes((HERE/"research-model.json").read_bytes())),
                         row["artifact"])


if __name__=="__main__":
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--repo",type=Path)
    args,tail=p.parse_known_args()
    if args.repo is not None:
        ROOT=args.repo.resolve()
    unittest.main(argv=[sys.argv[0]]+tail)
