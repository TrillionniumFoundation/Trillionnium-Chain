"""Exercise the split, arithmetic, fixed criteria and two-owner observations."""
from copy import deepcopy
import json
import unittest

import extra
from fit import HERE, design, dump, manifest, plan
from verify import readback, verify_round


class Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fit = extra.locked()
        cls.records = HERE / "observations"
        cls.detail = json.loads((HERE / "extra.json").read_bytes())
        cls.counts = cls.detail["counts"]
        cls.chain = readback(cls.fit, cls.records)

    def test_complete_split(self):
        _, _, _, split = extra.later_data()
        self.assertEqual(split, self.detail["panel"])
        self.assertEqual([split[k] for k in ("base_names", "rows", "name_overlap", "source_overlap")],
                         [576, 2304, 0, 0])

    def test_signed_windows(self):
        raw, (a, b) = manifest()
        self.assertEqual([len(a), len(b)], [18, 18])
        self.assertEqual([w["tasks_root"] for w in json.loads(raw)["windows"]], self.fit["roots"])
        self.assertEqual(self.fit["eligible"], list(design.ARMS))
        self.assertEqual({self.fit["models"][name]["score"] for name in design.ARMS}, {666666})

    def test_incremental_independent(self):
        _, (a, b) = manifest()
        # Simulate the original history without the intermediate normalization.
        combined, cost = plan.fit(a * 12 + (a + b) * 6, 432)
        cold, costs = plan.fit(a + b, 216)
        self.assertEqual(combined, cold)
        models = self.fit["models"]
        self.assertEqual(cost, models["parent"]["corrections"] + models["continue"]["corrections"])
        self.assertEqual(costs, models["replay"]["corrections"])
        self.assertEqual(models["continue"]["model"], models["replay"]["model"])

    def test_distinct_versions(self):
        refs = self.chain["successor_releases"]
        self.assertEqual(len(set(refs.values())), 3)
        self.assertEqual(refs["replay"], refs["continue"])
        self.assertEqual(self.chain["trials"], 8)
        self.assertEqual(self.chain["reopened_pairs"], 16)

    def test_parent_links(self):
        row = json.loads((self.records / "trial-0.json").read_bytes())
        old, child = row["rounds"]
        parent = self.fit["models"]["parent"]
        new = self.fit["models"][row["strategy"]]
        author = bytes.fromhex(plan.evo.vector()["author"])
        args = (new, old["release"], self.fit["roots"][1], old["end_tip"], author)
        verify_round(1, child, *args)
        self.assertNotEqual(parent["artifact"], new["artifact"])
        wrong = deepcopy(child)
        wrong["parent"] = old["parent"]
        with self.assertRaises(ValueError):
            verify_round(1, wrong, *args)
        wrong = deepcopy(child)
        wrong["observations"][1][-1] = True
        with self.assertRaises(ValueError):
            verify_round(1, wrong, *args)

    def test_partition_totals(self):
        for arm in self.counts.values():
            for domain in arm.values():
                total = [0, 0, 0]
                for cell in domain["shifts"].values():
                    self.assertEqual([sum(v) for v in zip(*cell["by_class"])], cell["all"])
                    total = [x + y for x, y in zip(total, cell["all"])]
                self.assertEqual(total, domain["all"])

    def test_retention_veto(self):
        candidate = self.detail["candidate_metrics"]["masked"]
        self.assertEqual(candidate["B_net"], 670)
        self.assertGreater(min(candidate["B_beats_control_by"].values()), 0)
        self.assertEqual(candidate["regressions"], [["A", "aligned", 0, 96], ["B", "previous", 0, 96]])
        self.assertFalse(candidate["accuracy_conditions"])

    def test_benchmark(self):
        for domain in ("A", "B"):
            self.assertEqual(self.counts["literal"][domain]["all"][0], 1152)
            self.assertEqual(self.counts["constant"][domain]["all"][0], 384)
        self.assertTrue(extra.metrics(self.counts, "literal")["accuracy_conditions"])
        self.assertFalse(extra.metrics(self.counts, "literal")["beats_rule"])

    def test_paired_consistency(self):
        for key, arms in self.counts.items():
            for d, group in arms.items():
                correct, wins, losses = group["all"]
                self.assertEqual(correct - wins + losses, self.counts["parent"][d]["all"][0])
                self.assertTrue(0 <= group["any_comment_change"] <= 288)
            if key in design.ARMS:
                self.assertEqual(extra.metrics(self.counts, key), self.detail["candidate_metrics"][key])

    def test_documented_totals(self):
        lines = [s for s in (HERE / "README.md").read_text().splitlines() if s.startswith("| ")]
        records = [line for line in lines if "/" in line and not line.startswith("| Procedure")]
        names = ["parent", *design.ARMS, "constant", "literal"]
        self.assertEqual(len(records), len(names))
        for name, line in zip(names, records):
            fields = line.split("|")[2:-1]
            observed = [int(v.replace(",", "")) for entry in fields for v in entry.split("/")]
            a, b = (self.counts[name][k] for k in ("A", "B"))
            self.assertEqual(observed, a["all"] + b["all"] + [a["any_comment_change"], b["any_comment_change"]])

    def test_saved_identity(self):
        summary = json.loads((HERE / "summary.json").read_bytes())
        self.assertEqual(summary["detail_digest"], extra.sha(dump(self.detail).encode()))
        self.assertEqual(summary["native"], self.chain)
        self.assertIsNone(summary["independent_gain"])
        self.assertTrue(all(v["both_confirmed"] and not v["pass_panel"]
                            for v in summary["decisions"].values()))


if __name__ == "__main__":
    unittest.main()
