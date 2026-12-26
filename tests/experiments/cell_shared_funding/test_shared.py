"""Regression tests for the observed native dual-version accounting."""
import json
import unittest
from copy import deepcopy

from check import HERE, BACKENDS, affected, changed, check, validate_shared


class Sharing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=HERE/"observations"
        cls.records={}
        for f in cls.root.glob("*.jsonl"):
            for line in f.read_text().splitlines():
                r=json.loads(line)
                cls.records[r["backend"],r["mask"]]=r

    def test_accounting(self):
        self.assertEqual(check(self.root),dict(cases=16,member_reuse=16,new_members=32,
            changed_file_bytes=5208,second_version_copies=7012,second_version_tasks=48,
            second_version_holds=12800,protected_after_expiry=16,final_occupied=0,
            versions_read=112,payments=0,production=False))

    def test_context_change(self):
        self.assertEqual(changed(1),{200})
        self.assertEqual(affected(1),{200,217,234})
        for m in [0,2,4,6]:
            self.assertEqual(affected(m),changed(m))

    def test_identical_payload_distinct_root(self):
        for b in BACKENDS:
            old=self.records[b,0]["update"]
            self.assertEqual(old["details"]["status"],["Done"]*3)
            self.assertEqual(old["details"]["after"]["copied"],old["before"]["copied"])
            self.assertEqual(old["details"]["after"]["money"]-old["before"]["money"],400)
            self.assertNotEqual(old["details"]["old_receipt"],old["details"]["new_receipt"])

    def test_historical_accounting(self):
        for r in self.records.values():
            final=r["closed"]["after"]
            self.assertEqual(final["slots"],0)
            self.assertEqual(final["money"],r["update"]["details"]["after"]["money"])
            self.assertGreater(final["copied"],0)

    def reject(self,m,*path,value):
        for b in BACKENDS:
            record=deepcopy(self.records[b,m])
            target=record
            for k in path[:-1]:
                target=target[k]
            target[path[-1]]=value
            with self.assertRaises(ValueError):
                validate_shared(record,b,m)

    def test_reuse_classifications(self):
        self.reject(0,"update","details","status",0,value="New")
        self.reject(1,"update","details","members",1,3,value=True)
        self.reject(4,"update","details","members",0,2,value="0"*64)

    def test_expiring_references(self):
        self.reject(2,"objects_due","protected",value=[])
        self.reject(6,"objects_due","snapshot","duties",value=[2,2])
        self.reject(7,"old_expiry","due","service",value=True)

    def test_retirement(self):
        self.reject(2,"final","unlinked","slots",value=0)
        self.reject(1,"closed","after","money",value=0)
        self.reject(3,"objects_due","snapshot","physical",0,3,value=0)

    def test_ledger(self):
        self.reject(7,"closed","snapshot","events",value="")
        self.reject(3,"update","details","after","byte_blocks",value=16926)
        self.reject(5,"old_expiry","snapshot","journal",value="f"*64)


if __name__=="__main__":
    unittest.main()
