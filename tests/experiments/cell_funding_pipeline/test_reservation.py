"""Check the two-stage timing model and the supplied evidence without running a node."""
import copy
import json
from pathlib import Path
import unittest
from account import check, verify, predict, HERE
from reservation import finite, required


class SlotTests(unittest.TestCase):
    def test_all_calendars(self):
        self.assertEqual(finite(),{"0":729,"2":722,"3":10678,"None":993})

    def test_widths(self):
        for q in range(1,5):
            r=required([q]*8)
            self.assertEqual(r,0 if q==4 else 3)
            for p in range(4):
                for m in range(4):
                    a,z,h,t,ok=predict(q,p,m)
                    self.assertEqual(ok,p>=min(m,r))
                    self.assertEqual(h,6+(4+q-1)//q)
                    if ok:
                        self.assertEqual(t,6+(4+m+q-1)//q if p>=m else 14)

    def test_partial_cover(self):
        for last in range(4):
            slots=(4,3,0,0,0,0,0,last)
            self.assertEqual(required(slots),3-last)
            self.assertEqual(required(slots,1),3)

    def test_inclusion_late(self):
        self.assertEqual(required([0]*7+[7]),3)
        self.assertIsNone(required([0]*7+[7],1))
        self.assertIsNone(required([0]*7+[6]))

    def test_other_scales(self):
        self.assertEqual(required([2]*12,originals=2,repairs=9,depth=1),0)
        self.assertEqual(required([1]*4,originals=2,repairs=2,depth=0),0)
        self.assertEqual(required([1]*4,originals=4,repairs=0),0)
        self.assertIsNone(required([],originals=1,repairs=0))

    def test_invalid(self):
        for x in [-1,1.3,True]:
            with self.assertRaises(ValueError):
                required([x,3])
        with self.assertRaises(ValueError):
            required([5],originals=0)


class NativeTests(unittest.TestCase):
    def test_fixed_matrix(self):
        r=verify(HERE/"observations")
        self.assertEqual(r["total"]["cases"],128)
        self.assertEqual([r["by_spares"][p]["complete"] for p in ("0","1","2","3","adaptive")],
                         [14,20,26,32,32])
        self.assertEqual(r["by_spares"]["3"]["unused"],48)
        self.assertEqual(r["by_spares"]["adaptive"]["unused"],36)

    def test_observation_fields(self):
        lines=(HERE/"observations/authenticated-4-0.jsonl").read_text().splitlines()
        row=json.loads(lines[0])
        def confirm(item):
            return check(item,"authenticated",4,0,14)
        self.assertEqual(confirm(row)["active_tasks"],3)
        # Regression controls on private copies of the record. No database or protocol input.
        for keys in [("setup","observations",-1,"items",3,-1),
                     ("local","dispatch","horizon",1),("again","read","result","read"),
                     ("final","sequence"),("initial","objects",0,1)]:
            sample=copy.deepcopy(row)
            v=sample
            for key in keys[:-1]:
                v=v[key]
            v[keys[-1]]=None
            with self.assertRaises(ValueError):
                confirm(sample)


if __name__=="__main__":
    unittest.main()
