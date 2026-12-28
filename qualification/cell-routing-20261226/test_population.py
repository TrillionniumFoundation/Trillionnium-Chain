from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase

from coalition_data import body
from population import construct,feasible,necessary,run
from population_check import verify


class Joint(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=run()

    def test_replay(self):
        self.assertEqual((Path(__file__).parent/"population.json").read_bytes(),body(self.report)+b"\n")
        self.assertEqual(verify(self.report),(105,336,455))
        losses={k:p["loss"] for k,p in self.report["panels"].items()}
        self.assertEqual(losses.pop("t_seen"),"1")
        self.assertEqual(set(losses.values()),{"0"})
        self.assertEqual(self.report["panels"]["t_seen"]["obstruction"],[9,[13,11]])

    def test_partial_witnesses(self):
        for key,value in (("loss","0"),("loss","2"),("floor","1"),
                          ("obstruction",[9,[9,9]]),("obstruction",[9,[11,13]]),
                          ("obstruction",[9,[13,True]]),("obstruction",None)):
            out=deepcopy(self.report)
            out["panels"]["t_seen"][key]=value
            with self.assertRaises(ValueError):
                verify(out)

    def test_population_veto(self):
        # Keep every coalition in its core and preserve the total but violate one joining constraint.
        out=deepcopy(self.report)
        row=out["panels"]["t_seen"]["allocation"]
        self.assertEqual(row["9"],["3",None,None,"1"])
        row["9"]=["4",None,None,"0"]
        with self.assertRaises(ValueError):
            verify(out)

    def test_panel_and_assignment(self):
        for key,value in (("15",["7","6","2","0"]),("2",[None,"0","0",None]),
                          ("1",["0/2",None,None,None]),("9",["-1",None,None,"5"])):
            out=deepcopy(self.report)
            out["panels"]["t_seen"]["allocation"][key]=value
            with self.assertRaises(ValueError):
                verify(out)
        out=deepcopy(self.report)
        del out["panels"]["dev"]["allocation"]["7"]
        with self.assertRaises(ValueError):
            verify(out)

    def test_bespoke_games(self):
        self.assertEqual(necessary([0]*16),(0,None))
        self.assertEqual(construct([int(m==15) for m in range(16)],F(0))["loss"],"0")
        # Every triple can split exactly 1, while foursome value is also 1.
        with self.assertRaisesRegex(ValueError,"incompatible"):
            necessary([int(m.bit_count()>=3) for m in range(16)])
        with self.assertRaisesRegex(ValueError,"unattainable"):
            feasible([({(1,1):1},F(1,3)),({(1,1):-1},F(-1,4))])
        with self.assertRaisesRegex(ValueError,"unattainable"):
            construct([0]*16,F(1,8))
