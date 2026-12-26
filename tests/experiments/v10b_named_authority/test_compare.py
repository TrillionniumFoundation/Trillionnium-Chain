"""Check receipt accounting and independent selection of feature profiles."""
import sys
from pathlib import Path
import unittest
import compare as v

source = None


class Join(unittest.TestCase):
    def setUp(self):
        self.doc = v.c.read(v.D/"inputs.json")

    def test_original(self):
        self.assertEqual(v.verify(self.doc,source),v.c.read(v.D/"summary.json"))

    def test_denominators(self):
        names, extra = v.required(self.doc)
        self.assertEqual(len({extra}.union(*map(set,names.values()))),177)
        self.assertEqual(1+sum(len(row) for k,row in names.items() if k!="cell"),155)
        self.assertEqual(sum(len(names[k]) for k in names if k.endswith("_cli")),12)

    def test_feature(self):
        r = self.doc["feature_off"]
        r["features"] = ["default"]
        with self.assertRaisesRegex(ValueError,"separate binary"):
            v.feature_off(r,r["test"],None)

    def test_failed_builds(self):
        r = self.doc["feature_off"]
        r["earlier"].pop()
        with self.assertRaisesRegex(ValueError,"retain attempts"):
            v.feature_off(r,r["test"],None)

    def test_registry(self):
        self.doc["groups"]["system"]["registry"] -= 1
        with self.assertRaisesRegex(ValueError,"registry"):
            v.registry(self.doc,"system")

    def test_owners(self):
        self.doc["owner"]["roster"].pop()
        with self.assertRaisesRegex(ValueError,"owner group"):
            v.verify(self.doc)

    def test_gate(self):
        self.doc["hosted"] = True
        with self.assertRaisesRegex(ValueError,"scope"):
            v.verify(self.doc)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--source"]:
        source = Path(sys.argv[2])
        del sys.argv[1:3]
    unittest.main()
