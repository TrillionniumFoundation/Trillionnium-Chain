"""Small synthetic trees keep historical data out of the tests."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import observe_projection as study


class Projection(unittest.TestCase):
    def setUp(self):
        self.changed = "evidence/synthetic"
        self.held = {"formal/held"}
        self.before = {self.changed:"old","formal/held":"keep","scripts/exact":"yes",
                       "docs/first":"one","config/next":"one","scripts/recent":"one"}
        self.public = {**self.before,self.changed:"public","docs/first":"two"}
        self.baseline = {**self.public,"config/next":"two"}
        self.head = {**self.baseline,"scripts/recent":"two"}
        self.trees = [self.before,self.public,self.baseline,self.head]
        self.pins = self.before.copy()
        self.rows = {self.changed:dict(redacted_sha256="hash")}

    def evaluate(self,content=None):
        return study.compare(self.trees,self.pins,self.rows,self.held,content)

    def test_separation(self):
        seen = []
        out = self.evaluate(lambda oid:seen.append(oid) or "hash")
        self.assertEqual(seen,["public"])
        self.assertEqual(out["groups"],dict(unchanged=2,public_projection=1,development_candidate=1,
                                            already_different_on_public_main=1,after_candidate=1))
        self.assertNotIn(self.changed,json.dumps(out))
        self.assertNotIn("formal/held",json.dumps(out))
        for field in ("historical_exact_gate_passed","qualification_granted","production_activation"):
            self.assertFalse(out[field])
        self.assertEqual(self.evaluate()["public_payload_sha256_checked"],0)

    def test_held_identity(self):
        self.held.add(self.changed)
        with self.assertRaises(ValueError):
            self.evaluate()
        self.held.remove(self.changed)
        self.head["formal/held"]="drift"
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_public_bytes_and_metadata(self):
        with self.assertRaises(ValueError):
            self.evaluate(lambda oid:"different")
        self.head[self.changed]="other"
        with self.assertRaises(ValueError):
            self.evaluate()
        self.head[self.changed]="public"
        self.pins[self.changed]="other"
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_missing_path(self):
        del self.head["scripts/exact"]
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_reject_unpinned_inputs(self):
        with patch.object(study,"git") as g:
            for head in ("HEAD","a"*39,"TREE:entry",""):
                with self.assertRaises(ValueError):
                    study.tree(head)
            g.assert_not_called()
        with self.assertRaises(ValueError):
            study.check_payloads(["HEAD:example"])

    def test_archived_scopes(self):
        here = Path(__file__).resolve().parent
        meta = json.loads((here/"metadata.json").read_bytes())
        public = json.loads((here/"projected.json").read_bytes())
        self.assertEqual(sum(meta["groups"].values()),2613)
        self.assertEqual((meta["held_files"],meta["held_in_corpus"]),(29,6))
        self.assertEqual(meta["public_payload_sha256_checked"],0)
        self.assertEqual(public,{**meta,"public_payload_sha256_checked":5000})
        self.assertFalse(public["historical_exact_gate_passed"])
        self.assertEqual(public["historical_payloads_read"],0)


if __name__=="__main__":
    unittest.main()
