import unittest
import json
from struct import unpack
from hgm import ROOT,WORDS,Q,SIZE,wire,digest,reference,panel


class HGM(unittest.TestCase):
    def test_packed(self):
        p=[Q,-3]+[2]*46+[Q]
        r=unpack("<1715q",reference([(p,4)]))
        self.assertEqual((len(r),WORDS,SIZE),(1715,1715,13720))
        self.assertEqual(r[:3],(Q*Q,-3*Q,2*Q))
        self.assertEqual(r[53],Q)
        self.assertEqual(r[59],9)
        self.assertEqual(r[-11],Q*Q)
        self.assertEqual(sum(r[-10:]),Q)

    def test_additive(self):
        rows=[([i]*(48)+[Q],i%10) for i in range(-10,10)]
        def vec(x):
            return unpack("<1715q",reference(x))
        a,b,z=[vec(r) for r in (rows[:5],rows[5:],rows)]
        self.assertTrue(all(i+j==v for i,j,v in zip(a,b,z,strict=True)))

    def test_refuse(self):
        for data in [[],[([Q]*48,0)],[([Q]*49,-1)],[([Q]*49,10)],
                     [([-4097]*48+[Q],1)],[([0]*49,0)]]:
            with self.assertRaises(ValueError):
                wire(data)

    def test_frozen(self):
        result=json.loads((ROOT/"hgm.json").read_bytes())
        self.assertEqual(result["meta"]["source"],digest((ROOT/"hgm.hepta").read_bytes()))
        jobs=panel()
        self.assertEqual(len(jobs),len(result["cases"]))
        self.assertEqual(sum(not q[3] for q in jobs),12)
        for key,x,n,status,body in jobs:
            self.assertEqual(result["cases"][key],dict(input_bytes=len(x),status=status,
                body=digest(body),buffer=digest(body+b"\xa5"*(n-len(body)))))
