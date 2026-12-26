from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

import e6_price as p

HERE = Path(__file__).resolve().parent
S = p.SCALE


class Utility(unittest.TestCase):
    def test_atom(self):
        # A quarter of the returns are -1, the remainder +1. One call.
        lo,hi = p.check_row(F(1),[[S//2,S,0,S//4,0]]*4)
        self.assertLessEqual(lo,F(24,100))
        self.assertGreaterEqual(hi,F(24,100))
        self.assertLessEqual(hi-lo,F(601,100*S))

    def test_wrong_threshold(self):
        self.assertRaises(ValueError,p.check_row,F(1),[[0,S,S//4,S//2,0]]*4)
        self.assertRaises(ValueError,p.check_row,F(1),[[0,S,0,S//32,0]]*4)
        self.assertRaises(ValueError,p.check_row,F(1),[[0,S,0,S//8,1<<30]]*4)
        self.assertRaises(ValueError,p.check_row,F(1),[[0,S,0,S//8,0]]*3)
        self.assertRaises(ValueError,p.check_row,F(1),[[False,S,0,S//4,0]]*4)

    def test_endpoints_do_not_suffice(self):
        # Candidate law A pays -1 with mass 1/10 and +1 otherwise.
        # B pays a constant 9/20. Base always pays 43/100.
        base = F(43,100)*F(5,4)
        a = F(4,5)-F(1,4)
        b = F(9,20)*F(5,4)
        mixed = (F(4,5)+F(9,20))/2-F(1,4)
        self.assertTrue(a>base and b>base and mixed<base)

    def test_summary(self):
        r = json.loads((HERE/"e6_price.json").read_bytes())
        self.assertFalse(r["accepted_for_payment"])
        methods = r["methods"]
        self.assertEqual(set(methods),p.NAMES)
        self.assertEqual({k for k,v in methods.items() if v["beats_base_on_all_mixtures"]},
                         {"hard_wait","direct_wait","apg_wait"})
        for k,v in methods.items():
            self.assertLess(F(v["mixture_advantage_upper"]),-F(3366,100000))
            if v["beats_base_on_all_mixtures"]:
                self.assertGreater(F(v["worst_gain_lower"]),F(544,100000))
                self.assertLess(F(v["worst_gain_vertex_upper"])-F(v["worst_gain_lower"]),F(1,10**18))

    @unittest.skipUnless(os.getenv("E6_LAWS"),"sealed 224-row experiment")
    def test_rebuild(self):
        path = Path(os.environ["E6_LAWS"])
        r = p.read(path)
        self.assertEqual(r,json.loads((HERE/"e6_price.json").read_bytes()))
        data = json.loads(path.read_bytes())
        for name in p.LAW:
            for k,v in data["rows"][name].items():
                self.assertAlmostEqual(v["j"],r["methods"][k]["by_law"][name]["j_mid"],places=13)
                v["j"] = 1234
        self.assertEqual(p.certify(data),r)
        for key,value in (("production",True),("shard_sizes",[32,32,31,33]),("scale",1)):
            edited=deepcopy(data)
            edited[key] = value
            self.assertRaises(ValueError,p.certify,edited)
        data["rows"]["own"].pop("adam_terminal")
        self.assertRaises(ValueError,p.certify,data)
