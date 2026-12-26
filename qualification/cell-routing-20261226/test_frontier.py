import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import frontier as f


class Tests(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["PUBLIC_ROSTER"])

    def test_rebuilt(self):
        data = f.frontier(self.root)
        self.assertEqual(data, json.loads(Path("frontier.json").read_bytes()))
        v = data["envelope"]
        self.assertEqual((v["witness"], v["gain_per_loss"], v["gain_per_work"]),
                         (23, "40", "5/6692"))
        self.assertEqual(data["patch"]["full_gain"], 115)

    def test_gain_conflict(self):
        s = f.read(self.root, "scale_results")
        g = s["pairs"]
        g["folds"][1]["pair_table"][20] += 1
        with self.assertRaisesRegex(ValueError, "pair arithmetic"):
            f.verify_scale(g, s["denominators"])

    def test_endpoint(self):
        s = f.read(self.root, "scale_results")
        s["equal"]["curve"][29]["hit_sum"] -= 1
        with self.assertRaisesRegex(ValueError, "balanced endpoints"):
            f.verify_scale(s["equal"], s["denominators"])

    def test_edits(self):
        s = f.read(self.root, "scale_results")
        p = [f.read(self.root, k) for k in ("patch_results1", "patch_results2")]
        for a in p:
            a["fold_deltas"][0]["full"][0] += 1
        with self.assertRaisesRegex(ValueError, "marginal across"):
            f.verify_patch(p, s["pairs"]["folds"])

    def test_envelope_guard(self):
        d = dict(rule=[0, 0], singles=[-1, 4], other=[0, 1])
        with self.assertRaisesRegex(ValueError, "owner bound"):
            f.certificate(d, [4, 4], dict(singles=12, other=4))
        d["other"] = [-1, 2]
        with self.assertRaisesRegex(ValueError, "work bound"):
            f.certificate(d, [4, 4], dict(singles=12, other=3))

    def test_change_file(self):
        with TemporaryDirectory() as root:
            k = "pointer_results"
            (Path(root)/(k+".json")).write_bytes((self.root/(k+".json")).read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError, "pinned input"):
                f.read(Path(root), k)


if __name__ == "__main__":
    unittest.main()
