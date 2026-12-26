"""Conformance tests for the source register projection only."""
import argparse
import hashlib
import json
import unittest
from scopes import D, index, pins


class SourceScope(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((D/"pins.json").read_bytes())

    def test_inputs(self):
        self.assertEqual(hashlib.sha256((D/"pins.json").read_bytes()).hexdigest(),
            "35050564d5219d0dd00ccd0063a53e1d95fea3c05ecbd35883214f2b3ebacc89")
        self.assertEqual(index(self.doc),json.loads((D/"scope.json").read_bytes()))

    def test_separate_sets(self):
        cells = index(self.doc)["intersections"]
        self.assertEqual(4,sum(not v for v in cells.values()))
        self.assertEqual({"authorization","migration_and_rollback"},
                         set().union(*(set(v) for v in cells.values())))

    def test_missing_evidence(self):
        self.doc["files"].popitem()
        self.assertRaises(ValueError,index,self.doc)

    def test_no_status_promotion(self):
        for name in self.doc["gates"]:
            self.doc["gates"][name]["status"] = "PASS"
            self.assertRaises(ValueError,index,self.doc)
            self.doc["gates"][name]["status"] = "UNQUALIFIED"

    def test_lifetime_absent(self):
        self.doc["lifetime_bound"] = 0
        self.assertRaises(ValueError,index,self.doc)

    def test_full_claim_unavailable(self):
        for name in ("production_activation","coverage_complete","whole_chain_pq_qualified"):
            self.doc[name] = True
            self.assertRaises(ValueError,index,self.doc)
            self.doc[name] = False


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=pins.Path)
    a = p.parse_args()
    if a.source:
        data = pins.read(a.source.resolve())
        pins.need(json.dumps(data,sort_keys=True,indent=2)+"\n" == (D/"pins.json").read_text(),
                  "exact source register")
    unittest.main(argv=["test_scopes"])
