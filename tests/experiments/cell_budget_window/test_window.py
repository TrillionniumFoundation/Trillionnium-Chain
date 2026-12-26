"""Offline regression tests for block allocation, complete service and expiry."""
import json
import unittest
from copy import deepcopy

from check import BACKENDS, HERE, check, expected, key, keys, validate_window


class TestWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=HERE/"observations"
        cls.rows={}
        for f in cls.root.glob("*.jsonl"):
            for s in f.read_text().splitlines():
                row=json.loads(s)
                cls.rows[key(row)]=row

    def test_full_sample(self):
        stats=check(self.root)
        self.assertEqual(set(self.rows),set(keys()))
        self.assertEqual(stats["total"]["rows"],100)
        self.assertEqual(stats["guard"]["service"],stats["send"]["service"])
        self.assertEqual(stats["guard"]["refusals"],0)
        self.assertEqual(stats["guard"]["partial_bytes"],0)

    def test_last_block_capacity(self):
        for n,c in [(1,18),(2,16),(3,14)]:
            for q in range(1,n+1):
                first=11-(n+q-1)//q
                self.assertEqual(expected(c,q,first,True)[3],n)
                self.assertEqual(expected(c,q,first+1,True)[3],0)
                self.assertTrue(expected(c,q,first+1,True)[0])

    def test_service_and_read_are_distinct(self):
        for b in BACKENDS:
            for h in [11,12]:
                x=self.rows[b,19,1,h,"send"]["last"]
                self.assertEqual(x["outcome"]["read"],651)
                self.assertEqual(x["service"],h==11)

    def test_batch_admission(self):
        for b in BACKENDS:
            for policy in ["send","guard"]:
                x=self.rows[b,14,3,10,policy]["first"]
                self.assertEqual(x["blocks"],[[11,3]])
                self.assertEqual(x["repair"],[234,200,217])
                self.assertTrue(x["service"])

    def test_partially_executed_case(self):
        for b in BACKENDS:
            x=self.rows[b,14,1,10,"send"]["first"]
            self.assertEqual(x["blocks"],[[11,1],[12,1]])
            self.assertEqual(x["repair"],[234])
            self.assertEqual(x["after"]["money"],1200)
            self.assertEqual(x["after"]["pending"],4)
            self.assertFalse(x["service"])

    def reject(self,c,q,h,policy,*path,value):
        for b in BACKENDS:
            v=deepcopy(self.rows[b,c,q,h,policy])
            t=v
            for k in path[:-1]:
                t=t[k]
            t[path[-1]]=value
            with self.assertRaises(ValueError):
                validate_window(v)

    def test_missing_ledger_or_tx(self):
        self.reject(14,2,10,"send","first","sent",value=2)
        self.reject(14,2,10,"send","after","sequence",value=12)
        self.reject(14,3,10,"guard","first","tx_bytes",value=716)

    def test_conservation_and_receipts(self):
        self.reject(16,1,9,"send","first","after","repair_limit",value=200)
        self.reject(16,1,9,"guard","after","repairs",value=[])
        self.reject(18,1,10,"guard","last","outcome","receipt",value="0"*64)

    def test_pending_or_expired(self):
        self.reject(19,1,12,"send","last","service",value=True)
        self.reject(19,1,12,"send","first","expired",value=0)
        self.reject(18,1,11,"guard","first","after","pending",value=0)
        self.reject(18,1,11,"send","first","failure",value=None)


if __name__=="__main__":
    unittest.main()
