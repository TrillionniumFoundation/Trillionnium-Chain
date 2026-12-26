import copy
import unittest

import analyze as a


class Readback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = a.read(a.RAW)

    def setUp(self):
        self.sample = copy.deepcopy(self.rows)

    def reject(self, error):
        with self.assertRaisesRegex(ValueError, error):
            a.analyze(self.sample)

    def test_roster(self):
        result, groups = a.analyze(self.sample)
        self.assertEqual(len(groups), 64)
        self.assertTrue(all(len(group) == 4 for group in groups.values()))
        self.assertEqual((result["reads"], result["announces"]), (256, 224))
        self.assertEqual(result["included_discovery_responses"], 448 * 6938)
        self.assertEqual(result["inferred_announce_requests"], 224 * 7228)

    def test_missing(self):
        self.sample.pop()
        self.reject("roster")

    def test_order(self):
        self.sample[49] = self.sample[48]
        self.reject("order")

    def test_manifest(self):
        self.sample[1]["manifest"] = self.sample[4]["manifest"]
        self.reject("manifest")

    def test_counted_twice(self):
        self.sample[1]["reads"][0][0][1] += 6938
        self.reject("total")

    def test_cached_lookup(self):
        self.sample[2]["reads"][1][1] = [0] * 4
        self.reject("lookup")

    def test_accounting(self):
        self.sample[2]["service"][0][1] -= 1
        self.reject("directory")

    def test_announce(self):
        self.sample[3]["announce"][2][0][1] += 1
        self.reject("announce")

    def test_duplicates(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            a.parse(b'{"reads":[],"reads":[]}')

    def test_counters(self):
        self.sample[1]["reads"][1][0][0] = True
        self.reject("counters")

    def test_no_timing_gate(self):
        self.sample[-1]["reads"][1][2] *= 2
        self.assertEqual(a.analyze(self.rows)[0], a.analyze(self.sample)[0])


if __name__ == "__main__":
    unittest.main()
