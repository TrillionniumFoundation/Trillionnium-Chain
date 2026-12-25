"""Recheck trial population, control identity and non-timing equivalence."""
from copy import deepcopy
import json
import unittest

from crossover import CTRL, pair
from socket_results import HERE, read, stable, summarize
from summarize import analyze, unique


def rows(name):
    return [json.loads(line, object_pairs_hook=unique) for line in (HERE / name).read_text().splitlines()]


class Compare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roster = json.loads((HERE / "../tcp/roster.json").read_text(), object_pairs_hook=unique)
        cls.capture = rows("paired.jsonl")

    def refuses(self, records):
        with self.assertRaises(ValueError):
            summarize(records, self.roster)

    def test_programs(self):
        body = (HERE.parents[3] / CTRL).read_bytes()
        old, new = pair(body)
        self.assertNotEqual(old, new)
        self.assertEqual(pair(old), pair(new))
        self.assertIn(body, (old, new))
        for other in (old+b" ", new+b" ", old+old):
            with self.assertRaises(ValueError):
                pair(other)

    def test_pilot(self):
        earlier, pilot = rows("resident2.jsonl"), rows("sc1.jsonl")
        for trial in (earlier, pilot):
            analyze(trial, self.roster)
        self.assertEqual(list(map(stable, earlier)), list(map(stable, pilot)))

    def test_archived_result(self):
        summary = read()
        self.assertEqual(summary["pairs"], 128)
        self.assertFalse(summary["production_activation"])
        for profile in ("persistent", "persistent_rarest"):
            for phase in ("cold", "update"):
                self.assertEqual(summary["profiles"][profile][phase]["faster"], 32)

    def test_assignment(self):
        self.refuses(self.capture[1:])
        self.refuses([self.capture[1], *self.capture[1:]])
        for patch in (dict(position=False), dict(position=1), dict(arm="nodelay")):
            self.refuses([{**self.capture[0], **patch}, *self.capture[1:]])

    def test_non_time_pair(self):
        pair_data = deepcopy(self.capture)
        pair_data[6]["observation"]["cold"]["response_bytes"] += 1
        self.refuses(pair_data)

    def test_fresh_timing_has_no_required_direction(self):
        data = deepcopy(self.capture)
        for record in data:
            record["observation"]["cold"]["us"] = 12
        summary = summarize(data, self.roster)
        self.assertEqual(summary["profiles"]["persistent"]["cold"]["median_ratio"], 1)


if __name__ == "__main__":
    unittest.main()
