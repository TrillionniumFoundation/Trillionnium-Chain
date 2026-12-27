import json
import os
from pathlib import Path
import unittest

import calc_external as r


class Check(unittest.TestCase):
    def test_body(self):
        self.assertEqual(r.simple("There were 2 apples and 0 lemons."),(2,["2","2","2","0",None]))
        self.assertEqual(r.simple("only 1"),(1,[None]*5))
        self.assertEqual(r.simple("2,000 and 2.5 then 1"),(3,["2000","4005/2","3995/2","5000","800"]))

    def test_target(self):
        with self.assertRaisesRegex(ValueError,"source range"):
            r.chosen({},0,[[1154]*5+[None,1154,1154],[1154],[1154]],{},[],"1")

    def test_result(self):
        z = json.loads(Path(__file__).with_name("calc_external.json").read_bytes())
        overall = z["panels"]["all"]
        for key,total in overall["scores"].items():
            self.assertEqual(sum(r["scores"][key] for k,r in z["panels"].items() if k!="all"),total)
            actual,new,lost = z["vs_write"][key]
            self.assertEqual(actual,total)
            self.assertEqual(actual-24,new-lost)
        self.assertEqual(z["out_of_pool"]["difference"],207)
        self.assertEqual([z["any_arithmetic"],z["union_if_oracle"]],[445,569])
        self.assertEqual(overall["uniform"],"225/2")
        self.assertTrue(z["simple_stronger"])
        self.assertFalse(z["settlement"] or z["production"])

    @unittest.skipUnless(all(os.getenv(k) for k in ("ARITHMETIC_ROOT","CALC_BASE","TRANSFER_INPUT","TRANSFER_SEALS")),"public inputs")
    def test_full(self):
        z = r.report(*(Path(os.environ[k]) for k in ("ARITHMETIC_ROOT","CALC_BASE","TRANSFER_INPUT","TRANSFER_SEALS")))
        self.assertEqual(r.encode(z)+b"\n",Path(__file__).with_name("calc_external.json").read_bytes())
