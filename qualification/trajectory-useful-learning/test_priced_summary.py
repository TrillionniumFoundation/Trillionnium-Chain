from unittest import TestCase
from priced_summary import HERE,collect
import json


class Prices(TestCase):
    def setUp(self):
        self.raw=json.loads((HERE/"priced_shards.json").read_bytes())

    def test_complete(self):
        r=collect(self.raw)
        self.assertEqual(r,json.loads((HERE/"priced_totals.json").read_bytes()))
        self.assertEqual(r["panels"],640)
        for t,row in r["totals"]["positive"].items():
            self.assertEqual(row["bad"],0)
        self.assertEqual(r["totals"]["positive"]["middle"]["extra_cents"],-25540280)

    def test_incomplete(self):
        self.assertRaises(ValueError,collect,self.raw[:-1])
        self.raw[1]=self.raw[0]
        self.assertRaises(ValueError,collect,self.raw)

    def test_wrong_count(self):
        self.raw[0]["data"]["positive"]["bound"]["audits"]+=1
        self.assertRaises(ValueError,collect,self.raw)
