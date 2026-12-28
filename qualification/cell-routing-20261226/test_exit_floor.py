from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase
from coalition_data import body
import exit_check
import exit_floor as ef


class Retention(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = ef.run()

    def test_reproduce(self):
        self.assertEqual((Path(__file__).parent/"exit_floor.json").read_bytes(),body(self.result)+b"\n")
        self.assertEqual(35, exit_check.verify(self.result))

    def test_fourth(self):
        expect = {"dev":"2","t_seen":"0","v_seen":"0","t_new":"3","v_new":"6",
                  "fourth_new":"4/3","fourth_seen":"3"}
        self.assertEqual(expect,{k:v["conditional_floor"] for k,v in self.result["panels"].items()})

    def test_counterexample(self):
        # Three pair coalitions each worth one. Fractional half-cover needs 3/2.
        w = [int(i.bit_count()>=2) for i in range(16)]
        r = ef.examine(w,7)
        self.assertIsNone(r["maximum"])
        self.assertEqual("1/2",r["at_zero"]["gap"])
        exit_check.verify_row(7,w,r["at_zero"],0)

    def test_zero(self):
        item = ef.panel([0]*16)
        self.assertEqual(("0","4"),(item["conditional_floor"],item["worst_one"]))

    def test_unanimity(self):
        w = [0]*15+[7]
        self.assertEqual("7/4",ef.examine(w,15)["maximum"]["floor"])
        self.assertEqual("0",ef.panel(w)["conditional_floor"])

    def test_integral(self):
        for member in ef.SCOPE:
            row = ef.examine([0]*15+[9],member)["at_one"]
            self.assertEqual(F(row["gap"]),max(0,member.bit_count()-9*int(member==15)))

    def test_invalid(self):
        for w in ([0]*15, [0]*15+[True], [0,1]+[0]*14, [0,0,0,1]+[0]*12):
            with self.assertRaises(ValueError):
                ef.examine(w,15)

    def test_mutations(self):
        for name,value in (("floor","2"),("budget","0"),("retained",["0","1","3",None]),
                           ("obstruction",[[7,"1"]]),("dual",[[7,"1"],[7,"1"]]),("gap","-1")):
            r = deepcopy(self.result)
            r["panels"]["fourth_new"]["states"]["7"]["maximum"][name] = value
            with self.assertRaises(ValueError):
                exit_check.verify(r)
