import json
import unittest
from pathlib import Path

from verify import recount, unique, verify


class Accounting(unittest.TestCase):
    archive = Path(__file__).with_name("observed.json")

    def test_totals(self):
        obs = verify(self.archive)
        self.assertEqual((obs["cold"], obs["warm_recipes"], obs["warm_descriptors"],
                          obs["warm_fallback_recipes"]), (1105642, 39450, 36330, 52248))

    def test_conflicting_data(self):
        for changes in [dict(pn5_qualified=0), dict(live_operators=1), dict(publish_us=True),
                        dict(unchanged_payloads=65), dict(versions=[{}, {}])]:
            with self.subTest(changes=changes), self.assertRaises((ValueError, KeyError)):
                recount({**json.loads(self.archive.read_text()), **changes})
        with self.assertRaises(ValueError):
            unique([("a", 1), ("a", 2)])

    def test_nested(self):
        for key in ("target_tcx1", "repair_after_direct_miss_crs1", "verified_hits"):
            obs = json.loads(self.archive.read_text())
            obs["migration"][key] += 1
            with self.assertRaises(ValueError):
                recount(obs)
        obs = json.loads(self.archive.read_text())
        obs["versions"][1]["read_shard_bytes"] = obs["versions"][1]["one_block_bytes"] * 65
        with self.assertRaises(ValueError):
            recount(obs)


if __name__ == "__main__":
    unittest.main()
