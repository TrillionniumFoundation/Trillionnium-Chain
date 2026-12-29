from copy import deepcopy
import json
import unittest

from label_check import PARTITIONS,audit,compatible,get
from task_label import result


class Signals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = get("task_labels.json")
        cls.metrics = get("label_results.json")

    def test_independent(self):
        self.assertEqual(877,len(PARTITIONS))
        self.assertEqual(json.loads(json.dumps(result())),self.data)
        self.assertEqual(audit(self.data),self.metrics)

    def test_common_full_supply_separates_every_pair(self):
        for e in (0,1):
            for require in (False,True):
                self.assertEqual(set(compatible(e,require,15)),{1<<j for j in range(7)})
                self.assertIn(127,compatible(e,require,0))
        self.assertTrue(all(item["messages"]==7 and item["bits"]==3
                            for item in self.metrics["cases"]))

    def test_silent_errors(self):
        ledgers = [p for c in self.metrics["cases"] if c["strict"] for p in c["ledgers"]]
        self.assertEqual(len(ledgers),8)
        for p in ledgers:
            self.assertEqual(p["zero_gap_wrong"],2)
            self.assertEqual(p["max_gap"],56)
            self.assertGreater(p["decoded_wrong"],p["zero_gap_wrong"])
            self.assertLessEqual(p["decoded_wrong"]+p["no_decoder"],p["wrong_labels"])
            self.assertEqual(p["withdrawals"],2583)

    def test_signal_corruption(self):
        for mut in (
            lambda x:x.update(active=True),
            lambda x:x["records"].pop(),
            lambda x:x["records"][0].update(fees=[True]),
            lambda x:x["records"][0].update(messages=6),
            lambda x:x["records"][0]["counts"][5].__setitem__(0,1),
            lambda x:x["records"][0]["groups"][1].__setitem__(0,2),
            lambda x:x["records"][0]["plans"][0][0][0][0].__setitem__(1,7),
            lambda x:x["records"][0]["plans"][0][0][0][1][0][1].__setitem__(0,True),
            lambda x:x["records"][0]["plans"][0][0][0][1][0][1].__setitem__(0,1)):
            doc = deepcopy(self.data)
            mut(doc)
            with self.assertRaises(ValueError):
                audit(doc)


if __name__=="__main__":
    unittest.main()
