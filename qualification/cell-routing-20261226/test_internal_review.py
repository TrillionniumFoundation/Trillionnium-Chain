import copy
import json
import unittest

from internal_review import instance,run,two_suppliers
from internal_review_check import verify
from payout_check import get


class InternalReviewTests(unittest.TestCase):
    def test_rebuild(self):
        self.assertEqual(json.loads(json.dumps(run())),get("internal_review.json"))

    def test_independent_buyer_enumeration(self):
        self.assertEqual(verify(get("internal_review.json")),get("internal_review_verified.json"))

    def test_strictness_matters_on_first_two(self):
        self.assertTrue(set(instance(3,2,False)[1][0]) & set(instance(3,2,False)[1][3]))
        self.assertFalse(set(instance(3,2,True)[1][0]) & set(instance(3,2,True)[1][3]))

    def test_neutral_allowed_on_first_and_third(self):
        for f in (1,2):
            fact = two_suppliers(f)
            self.assertEqual(fact["tight"],107)
            self.assertEqual(len(fact["possible_first"]),6)
            self.assertEqual([t["task"] for t in fact["tasks"] if t["proper"]<t["value"]],[2,4])
            self.assertTrue(all((i,j)!=(2,4) for i,j,_ in fact["possible_first"]))

    def test_bad_records(self):
        r = get("internal_review.json")
        for key in ("settlement","external_verified","external_less_than_one_review"):
            with self.assertRaises(ValueError):
                verify(dict(r,**{key:not r[key]}))
        for field,value in [("coalition",15),("proper",0),("value",0),("winners",[])]:
            altered = copy.deepcopy(r)
            altered["universal"][0]["tasks"][0][field] = value
            with self.assertRaises(ValueError):
                verify(altered)

    def test_spurious_match(self):
        r = get("internal_review.json")
        r["rows"][0][0]["eligible"][0].remove(3)
        with self.assertRaises(ValueError):
            verify(r)


if __name__=="__main__":
    unittest.main()
