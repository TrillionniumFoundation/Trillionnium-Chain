"""Check contract bounds, claim accounting and retained restart evidence."""
from copy import deepcopy
import json
import unittest

from validate import HERE, BACKENDS, check_one, label, verify
from plan import terms


class Budget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=HERE/"observations"
        cls.rows={}
        for f in cls.folder.glob("*.jsonl"):
            for line in f.read_text().splitlines():
                r=json.loads(line)
                cls.rows[label(r)]=r

    def test_comparison(self):
        a=verify(self.folder)
        for k in ["all","bounded"]:
            self.assertEqual(a[k]["two_blocks"],24)
            self.assertEqual(a[k]["refused"],0)
        self.assertEqual(a["bounded"]["extra_byte_blocks"],44268)
        self.assertEqual(a["all"]["extra_byte_blocks"],62496)
        self.assertEqual(a["delayed"]["refused"],12)
        self.assertEqual(a["bounded"]["service_blocks"],64)
        self.assertEqual(a["all"]["service_blocks"],92)

    def test_minimum_terms(self):
        for h in (4,5):
            for q in range(1,4):
                d,e=terms("bounded",h,q)
                for m in range(1,4):
                    finish=h+next(n for n in range(1,4) if n*q>=m)+6
                    self.assertLessEqual(finish,d)
                    self.assertLessEqual(finish+2,e)
                    if m==3:
                        self.assertEqual(finish,d)
                        self.assertEqual(finish+2,e)
                self.assertEqual(terms("all",h,q),(14,16))

    def test_scope(self):
        for p,h,q in [("unknown",4,1),("all",6,2),("bounded",5,0),("bounded",4,4)]:
            with self.assertRaises(ValueError):
                terms(p,h,q)

    def reject(self,h,q,p,late,*path,value):
        for b in BACKENDS:
            v=deepcopy(self.rows[b,14,q,h,p,late])
            ref=v
            for k in path[:-1]:
                ref=ref[k]
            ref[path[-1]]=value
            with self.assertRaises(ValueError):
                check_one(v)

    def test_charge(self):
        self.reject(4,1,"bounded",0,"local","initial","byte_blocks",value=16926)
        self.reject(4,1,"all",0,"again","read","ledger","money",value=0)

    def test_delay(self):
        self.reject(4,3,"bounded",1,"local","refusal",value=None)
        self.reject(5,1,"bounded",1,"deadline",value=15)
        self.reject(5,2,"bounded",1,"final","sequence",value=28)

    def test_confirmation(self):
        self.reject(4,1,"bounded",0,"local","observations",5,"items",2,4,value=True)
        self.reject(4,1,"all",0,"local","dispatch_height",value=12)

    def test_reopen(self):
        self.reject(4,3,"bounded",0,"again","read","horizon",2,value=True)
        self.reject(5,2,"all",0,"again","read","result","read",value=0)


if __name__=="__main__":
    unittest.main()
