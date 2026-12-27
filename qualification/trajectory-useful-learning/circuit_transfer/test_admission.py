import json
import os
import unittest
from pathlib import Path
from dataclasses import replace

import admission as a

SOURCE = os.getenv("ADMISSION_EVENTS")
R = json.loads(Path(__file__).with_name("admission.json").read_bytes())


def event(day,right,i=0):
    return a.Event("retail",i,day,0,(0,0,1,1,1,1,1,1,0,0,0,1),1,(right,)*5,510)


class Admission(unittest.TestCase):
    def test_prior(self):
        data = [event(0,2),event(0,2,1),event(1,1),event(2,2,1)]
        self.assertEqual(a.online(data),[0,0,1,0])
        self.assertEqual(a.online(data[::-1])[::-1],a.online(data))
        self.assertEqual(a.online(data,"local"),[0,0,1,1])
        revised = [replace(e,hits=(1,)*5,kind=2) if e.tick==2 else e for e in data]
        self.assertEqual(a.online(data),a.online(revised))

    def test_limits(self):
        s = [event(0,2),event(1,2),event(2,2),event(3,1)]
        self.assertEqual(a.upper(s,"domain","five"),[1,1,1,0,2])
        s[0] = replace(s[0],hits=(2,0,2,2,2))
        self.assertEqual(a.upper(s,"domain","five"),[1,1,0,0,2])

    def test_primary(self):
        self.assertFalse(R["pass_panel"] or R["settlement"])
        self.assertEqual(R["online"]["domain/five"]["all"],[756,123,123,4,4,-4,33,33])
        self.assertEqual(R["limits"]["domain/five"],[55,13,5,13,13])

    @unittest.skipUnless(SOURCE,"Hepta event bits")
    def test_input(self):
        self.assertEqual(a.run(SOURCE),R)
        source = json.loads(Path(SOURCE).read_bytes())
        data = a.parse(source)
        self.assertEqual(a.online(data),a.online(data[::-1])[::-1])
        src = json.loads(Path(SOURCE).with_name("order_admit.json").read_bytes())
        for i,k in enumerate(a.NAMES):
            full = src["totals"]["summary"]["all"][k]
            n,old,hit,w,l,net,_,c = R["fixed"][k]
            self.assertEqual([n,hit,c,w,l],full)
            self.assertEqual(net,w-2*l)
            for j in range(4):
                expected = sum(q["without"][str(j)][i] if str(j) in q["without"] else q["summary"]["all"][k][1]
                               for q in src["folds"].values())
                self.assertEqual(expected,R["without"][k][j])
        source["events"]["airline/claude"][0][-1] ^= 1
        with self.assertRaises(ValueError):
            a.parse(source)


if __name__=="__main__":
    unittest.main()
