import copy
import json
import unittest

from summarize import HERE, check, summarize


class ReaderTests(unittest.TestCase):
    def test_archived(self):
        result = summarize(HERE/"data", True)
        self.assertEqual(result["original_node_packets"], 288)
        self.assertEqual(result["paired_trials"], 18)
        self.assertIs(result["service_throughput_measured"], False)
        self.assertIs(result["nodes_receive_compact"], False)
        self.assertEqual([r["per_session"] for r in result["private_socketpair"]], [1, 4, 16])

    def test_reject_incomplete_and_unpaired(self):
        row = json.loads((HERE/"data/measure1.jsonl").read_text().splitlines()[0])
        changes = [
            lambda r: r.update(same_state=False),
            lambda r: r["observations"].pop(),
            lambda r: r["observations"][0].update(identity=False),
            lambda r: r["observations"][0].update(sent_original=False),
            lambda r: r["observations"][0]["commands"].clear(),
            lambda r: r["observations"][1].update(packed_B=10),
            lambda r: r["grid"].pop(),
            lambda r: r["grid"][0].update(sessions=0),
            lambda r: r["grid"][0]["bytes"][0].pop(),
        ]
        for change in changes:
            altered = copy.deepcopy(row)
            change(altered)
            with self.assertRaises(ValueError):
                check(altered, 0)


if __name__ == "__main__":
    unittest.main()
