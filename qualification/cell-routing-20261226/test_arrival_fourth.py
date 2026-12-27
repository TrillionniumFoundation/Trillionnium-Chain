import os
from pathlib import Path
import unittest

from arrival_fourth import body,check


class Extra(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = check(Path(os.environ["MASSIVE_DATA"]))

    def test_identity(self):
        self.assertEqual(body(self.f)+b"\n",Path("arrival_fourth.json").read_bytes())
        self.assertEqual(len(self.f["certified"]),8)
        self.assertEqual(len(self.f["local_certified"]),16)
        self.assertEqual(sum(v["proof"]["rows"] for v in self.f["certified"].values()),50560)
        self.assertEqual(sum(v["rows"] for v in self.f["local_certified"].values()),108672)

    def test_exit(self):
        new = self.f["accounts"]["guarded"]["new"]
        self.assertEqual(new["gain"][7],14)
        self.assertEqual(new["gain"][5],0)
        self.assertEqual(new["guaranteed"][1][7],0)
        self.assertEqual(self.f["accounts"]["guarded"]["all"]["guaranteed"][1][7],15)
        self.assertEqual(self.f["accounts"]["direct"]["new"]["peak"],11)

    def test_market(self):
        for group,chosen,opt in (("seen",4,28),("new",8,29)):
            score = self.f["fixed"][group]
            self.assertEqual(score["cases"][0]["net"],chosen)
            self.assertEqual(score["optimum"],opt)
            self.assertEqual(int(score["gap"]),opt-chosen)
            self.assertFalse(any(s["passed"] for s in score["cases"]))
