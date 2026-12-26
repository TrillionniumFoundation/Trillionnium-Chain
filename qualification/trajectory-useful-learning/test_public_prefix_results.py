"""Check logical counts against independent formulas, including writer operations."""
import json
from pathlib import Path
import unittest


class Evidence(unittest.TestCase):
    def get(self,key):
        return json.loads(Path(__file__).with_name("public_"+key+".json").read_bytes())

    def test_logical(self):
        rows = self.get("prefix_results")["rows"]
        self.assertEqual(len(rows),33)
        for n,r in enumerate(rows):
            self.assertEqual(r["n"],n)
            self.assertEqual(r["all"],[168+1629*n,n+1,1461*n*(n+1)//2,n+1])
            self.assertEqual(r["single"],[168+1461*n,1,1461*n,1])
            staged = 168+sum(168+1461*(i-1)+1629 for i in range(1,n+1))
            self.assertEqual(r["writer"],[staged,1+2*n,1461*n*n,2+3*n])

    def test_process(self):
        q = self.get("prefix_results")
        self.assertEqual(q["process"],self.get("segments_results"))
        self.assertEqual(len(set(map(tuple,q["refused"]))),8)
        for tag in ("time","repeat"):
            rows = self.get("prefix_"+tag)
            self.assertEqual([r["n"] for r in rows],list(range(33)))
            for r in rows:
                self.assertGreater(min(r["all"],r["single"]),0)
