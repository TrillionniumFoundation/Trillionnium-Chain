import json
from unittest import TestCase
from pilot_summary import aggregate,HERE
from pilot_trials import run


class TrialCheck(TestCase):
    def test_snapshot(self):
        inputs=json.loads((HERE/"pilot_shards.json").read_text())
        z=aggregate(inputs)
        self.assertEqual(z,json.loads((HERE/"pilot_totals.json").read_text()))
        for x in z.values():
            self.assertEqual(x["counts"]["n"],1280)
        self.assertRaises(ValueError,aggregate,inputs[::-1])
        inputs[0]["data"]["fair"]["mode_pilot"]+=1
        self.assertRaises(ValueError,aggregate,inputs)

    def test_limits(self):
        z=json.loads((HERE/"pilot_totals.json").read_text())
        self.assertIsNone(z["untrusted"]["ceiling"])
        self.assertEqual(z["untrusted"]["counts"]["bad"],1280)
        self.assertEqual(z["fair"]["counts"]["proxy"],0)
        self.assertGreater(z["positive"]["savings_units_100"]["20"],0)
        self.assertLess(z["positive"]["savings_units_100"]["25"],0)
        self.assertLess(z["shift"]["savings_units_100"]["1"],0)
        self.assertLess(z["opposite"]["draws_saved"],0)

    def test_small(self):
        v=run("44"*32,2,2)
        self.assertEqual(v["data"]["fair"]["paid"],1280)
        self.assertRaises(ValueError,run,"ee"*32,5)
        self.assertRaises(ValueError,run,"ee"*31,2)
