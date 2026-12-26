"""Offline checks for full confirmation and current service, using both native backends."""
from copy import deepcopy
import json
import unittest
from check import BACKENDS, HERE, case_id, check, verify_case


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=HERE/"observations"
        cls.rows={}
        for p in cls.folder.glob("*.jsonl"):
            for line in p.read_text().splitlines():
                r=json.loads(line)
                cls.rows[case_id(r)]=r

    def test_complete(self):
        s=check(self.folder)
        for mode in ("current","confirmed"):
            self.assertEqual(s[mode]["service_after_confirmation"],6)
            self.assertEqual(s[mode]["cases"],24)
            self.assertEqual(s[mode]["observed_transactions"],448)
            self.assertEqual(s[mode]["body_checks"],320)
        self.assertEqual(s["current"]["repair_bytes"]-s["confirmed"]["repair_bytes"],9446)

    def test_tight_boundary(self):
        for b in BACKENDS:
            for c,n in [(14,3),(16,2),(18,1)]:
                for q in range(1,n+1):
                    for h in [4,5]:
                        r=self.rows[b,c,q,h,"confirmed"]
                        self.assertEqual(r["again"]["read"]["service"],h==4 and q==n)

    def test_confirmations_are_separate(self):
        for b in BACKENDS:
            v=self.rows[b,14,1,4,"current"]["local"]["observations"]
            self.assertEqual([x[4] for x in v[4]["items"]],[True,False,False])
            self.assertEqual([x[4] for x in v[5]["items"]],[True,True,False])
            self.assertEqual([x[4] for x in v[6]["items"]],[True,True,True])

    def reject(self,q,h,policy,*path,value):
        for b in BACKENDS:
            r=deepcopy(self.rows[b,14,q,h,policy])
            target=r
            for k in path[:-1]:
                target=target[k]
            target[path[-1]]=value
            with self.assertRaises(ValueError):
                verify_case(r)

    def test_credit(self):
        self.reject(3,4,"confirmed","local","observations",5,"items",0,4,value=True)
        self.reject(2,4,"current","local","observations",6,"items",2,2,value=10)
        self.reject(1,5,"confirmed","local","observations",6,"items",1,3,value=10)

    def test_funding_inclusion(self):
        self.reject(2,4,"confirmed","local","transactions",0,2,value="0"*64)
        self.reject(2,5,"current","local","observations",0,"bodies",value=1)
        self.reject(1,4,"confirmed","local","observations",1,"ancestry",value=0)

    def test_post_confirmation_read(self):
        self.reject(3,4,"confirmed","again","read","result","read",value=0)
        self.reject(3,5,"current","again","read","service",value=True)
        self.reject(1,4,"current","again","observation","height",value=11)

    def test_deadline(self):
        self.reject(3,5,"confirmed","local","dispatch_height",value=11)
        self.reject(2,4,"confirmed","local","refusal",value=None)
        self.reject(1,4,"confirmed","final","sequence",value=28)


if __name__=="__main__":
    unittest.main()
