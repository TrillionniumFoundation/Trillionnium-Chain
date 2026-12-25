import json
import unittest

from summarize import analyze, HERE, read


class Replay(unittest.TestCase):
    def test_archive(self):
        report = read()
        self.assertEqual(report["connections"], 2080)
        self.assertEqual(report["total_response_bytes"], 34097440)

    def test_missing_and_mixed(self):
        roster = json.loads((HERE / "roster.json").read_bytes())
        obs = list(map(json.loads, (HERE / "trial1.jsonl").read_text().splitlines()))
        for records in (obs[1:], obs[::-1], [obs[2], *obs[1:]]):
            with self.assertRaises(ValueError):
                analyze(roster, records)
        for change in (dict(connections=True), dict(cold_equal=1), dict(received=16384),
                       dict(served=0), dict(target=obs[2]["target"]), dict(elapsed_us=-1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                analyze(roster, [{**obs[0], **change}, *obs[1:]])


if __name__ == "__main__":
    unittest.main()
