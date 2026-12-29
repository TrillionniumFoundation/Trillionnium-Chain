"""Offline checks using small synthetic placements and an independent exhaustive search."""

from contextlib import redirect_stdout
from fractions import Fraction
from io import StringIO
from itertools import combinations, product
import json
from math import ceil
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

module = runpy.run_path(str(Path(__file__).with_name("share_schedule.py")))
solve = module["solve"]


def example(rows, live=7, control=0, rates=(7, 11, 13), starts=(1, 5, 2), domains="abc"):
    return {
        "links": [
            {"domain": name, "bytes_per_second": rate, "start_ns": start}
            for name, rate, start in zip(domains, rates, starts)
        ],
        "stripes": [
            {"placed": placed, "cached": cached, "share_bytes": size}
            for placed, cached, size in rows
        ],
        "live": live,
        "control_bytes": control,
    }


def oracle(data):
    def roles(mask):
        return {j for j in range(3) if mask & 2**j}

    choices = []
    for row in data["stripes"]:
        cache = roles(row["cached"])
        fresh = (roles(data["live"]) & roles(row["placed"])) - cache
        choices.append(list(combinations(sorted(fresh), max(0, 2 - len(cache)))))
    missing = [i for i, variants in enumerate(choices) if not variants]
    if missing:
        return missing, None

    best = None
    for selected in product(*choices):
        used = set().union(*selected)
        path = [sum(2**j for j in group) for group in selected]
        wires, times, requests, loads = [], [], [], []
        for j, link in enumerate(data["links"]):
            slots = [k for k, group in enumerate(selected) if j in group]
            requests.append(sum(2**k for k in slots))
            loads.append(sum(data["stripes"][k]["share_bytes"] for k in slots))
            wires.append(loads[-1] + (data["control_bytes"] if slots else 0))
            duration = ceil(Fraction(10**9 * wires[-1], link["bytes_per_second"]))
            times.append(link["start_ns"] + duration if slots else 0)
        candidate = (max(times), len(used), path, requests, sum(wires), loads, times)
        if best is None or candidate[:3] < best[:3]:
            best = candidate
    return [], best


class ScheduleTests(unittest.TestCase):
    def compare(self, data):
        old = json.dumps(data)
        out = solve(data)
        self.assertEqual(json.dumps(data), old)
        missing, answer = oracle(data)
        self.assertEqual(out["missing_stripes"], missing)
        self.assertEqual(out["feasible"], not missing)
        if answer is None:
            self.assertIsNone(out["finish_ns"])
            self.assertIsNone(out["logical_bytes"])
            self.assertEqual(out["role_requests"], [0, 0, 0])
            self.assertEqual(out["stripe_roles"], [])
            return
        self.assertEqual(
            (
                out["finish_ns"],
                sum(bool(m) for m in out["role_requests"]),
                out["stripe_roles"],
                out["role_requests"],
                out["logical_bytes"],
                out["role_payload_bytes"],
                out["role_finish_ns"],
            ),
            answer,
        )

    def test_all_single_stripe_masks(self):
        for placed, cached, live in product(range(8), repeat=3):
            self.compare(example([(placed, cached, 17)], live=live, control=3))

    def test_multi_stripe_combinations(self):
        patterns = [(7, 0, 17), (7, 1, 3), (5, 2, 7), (3, 0, 2), (0, 6, 19)]
        for rows in product(patterns, repeat=3):
            for live, cost in product((3, 5, 7), (0, 13)):
                self.compare(example(rows, live, cost))

    def test_unavailable_roles_with_local_shares(self):
        out = solve(example([(0, 3, 5), (7, 7, 8)], live=0, control=100))
        self.assertEqual(out["stripe_roles"], [0, 0])
        self.assertEqual(out["role_finish_ns"], [0, 0, 0])
        self.assertEqual(out["logical_bytes"], 0)
        self.assertFalse(out["placement"]["all_online"])
        self.assertFalse(out["placement"]["current"])
        self.compare(example([(7, 1, 4), (0, 2, 8), (3, 3, 9), (4, 0, 3)], live=1))

    def test_domain_grouping(self):
        data = example([(7, 0, 5)], domains=("north", "north", "south"))
        placement = solve(data)["placement"]
        self.assertTrue(placement["current"])
        self.assertEqual(placement["without_domain"], {"north": False, "south": True})
        self.assertFalse(placement["survives_one_domain"])
        data = example([(7, 4, 5)], live=3)
        placement = solve(data)["placement"]
        self.assertTrue(placement["survives_one_domain"])
        self.assertEqual(placement["live_without_domain"], {"a": False, "b": False, "c": True})
        self.assertEqual(placement, solve(example([(7, 0, 5)], live=3))["placement"])

    def test_ties(self):
        for rows, expected in [
            ([(7, 0, 3), (6, 0, 3)], [6, 6]),
            ([(7, 0, 3)] * 3, [3, 5, 6]),
        ]:
            data = example(rows, rates=(10**9,) * 3, starts=(0,) * 3)
            self.compare(data)
            self.assertEqual(solve(data)["stripe_roles"], expected)

    def test_batched_control_changes_winner(self):
        data = example([(7, 0, 2)] * 3, rates=(10**9, 10**9, 800_000_000), starts=(0,) * 3)
        self.assertEqual(solve(data)["finish_ns"], 5)
        data["control_bytes"] = 8
        self.compare(data)
        out = solve(data)
        self.assertEqual(out["finish_ns"], 14)
        self.assertEqual(out["role_requests"], [7, 7, 0])
        self.assertEqual(out["logical_bytes"], 28)

    def test_exact_ceiling_and_ten_stripes(self):
        self.compare(example([(7, 1, 2**61 + 17), (7, 4, 9)], control=23))
        data = example([(7, 0, 3)] * 10, rates=(10**9,) * 3, starts=(0,) * 3)
        out = solve(data)
        self.assertEqual(out["finish_ns"], 21)
        self.assertEqual(sum(out["role_payload_bytes"]), 60)
        self.assertEqual(sum(mask.bit_count() for mask in out["role_requests"]), 20)

    def test_local_json_entry(self):
        data = example([(7, 1, 12), (5, 0, 8)])
        result = StringIO()
        content = patch.object(Path, "read_text", return_value=json.dumps(data))
        with content, redirect_stdout(result):
            module["main"](["example.json"])
        self.assertEqual(json.loads(result.getvalue()), solve(data))


if __name__ == "__main__":
    unittest.main()
