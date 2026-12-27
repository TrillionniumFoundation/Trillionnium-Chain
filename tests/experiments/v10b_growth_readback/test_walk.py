import json
from pathlib import Path
import sys
import unittest

import walk
from walk import HERE

sys.path.insert(0,str(HERE.parent/"v10b_growth_metering"))
import compare as pair


class NativeReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a,cls.b=[json.loads((HERE/(q+".json")).read_bytes())for q in ("tmpfs","disk")]
        cls.sizes=json.loads((HERE/"reader_inputs.json").read_bytes())

    def test_two_sources(self):
        self.assertEqual(self.a,self.b)
        for medium,v in zip(("tmpfs","disk"),(self.a,self.b)):
            timing,receipt,_=pair.one(medium)
            db=receipt["database_files"]["native.sqlite"]
            self.assertEqual(v["db_sha256"],db["sha256"])
            self.assertEqual(v["bytes"],db["bytes"])
            self.assertEqual(v["native_root"],receipt["state_root"])
            self.assertEqual(v["native_tip"],receipt["tip"])
            self.assertEqual(v["export_sha256"],receipt["native_json_sha256"])
            self.assertEqual(v["active_keys"],receipt["actual_state_keys"])
            self.assertEqual([self.sizes[medium][key]for key in ("native.sqlite-wal","owner.lock")],[0,0])

    def test_snapshots(self):
        self.assertEqual(self.a["block_count"],258)
        self.assertEqual(self.a["snapshots"],65)
        self.assertEqual(len(self.a["rows"]),258)
        self.assertEqual(len(self.a["updates"]),257)
        self.assertEqual(sum(self.a["updates"]),67309)
        pages=self.a["pages"]
        self.assertEqual(pages[0]*pages[1],self.a["bytes"])
        forward=sum(r[1]+r[2]for r in self.a["rows"]if r[0]==0 or r[0]>=194)
        self.assertEqual(self.a["forward_keys"],forward)
        self.assertEqual(self.a["reverse_keys"],forward-65562)

    def test_each_height(self):
        for i,row in enumerate(self.a["rows"]):
            height,accounts,working,balance,locked,nonce=row
            self.assertEqual(height,i)
            self.assertEqual(accounts,pair.m.accounts(i))
            self.assertEqual(accounts,4+nonce)
            self.assertEqual(working,5+min(20,i))
            self.assertEqual(balance+locked,40000000+1000*i)
        self.assertEqual(self.a["rows"][-1],[257,65537,25,38783561,1473439,65533])

    def test_reversal(self):
        state={"alice":{"nonce":7,"balance":0},"reward":125}
        start=state.copy()
        changes=[("alice",state["alice"],{"nonce":8,"balance":0}),("reward",125,None),("new",None,125)]
        walk.apply(state,changes)
        self.assertEqual(state,{"alice":{"nonce":8,"balance":0},"new":125})
        walk.apply(state,changes,True)
        self.assertEqual(state,start)


if __name__=="__main__":
    unittest.main()
