from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest


SPEC = spec_from_file_location("paired_comparison", Path(__file__).with_name("observe.py"))
obs = module_from_spec(SPEC)
SPEC.loader.exec_module(obs)


class ModelComparison(unittest.TestCase):
    def setUp(self):
        self.a, self.b = map(obs.load, obs.CASES)

    def test_reference(self):
        report = obs.observe(self.a, self.b)
        self.assertEqual(report["correct"], [3, 1, 1, 2])
        self.assertEqual(report["adopted_vs_reused"], dict(wins=1, losses=0, ties=3))
        self.assertEqual(report["adopted_vs_retained"], dict(wins=1, losses=2, ties=1))
        self.assertTrue(report["adopted_constant"])
        self.assertFalse(report["adopted_next_correct"])
        self.assertTrue(report["retained_next_correct"])
        self.assertEqual(report["original_plan_matches_public"], [False, False])
        self.assertFalse(report["production_activation"])

    def test_missing_prompt(self):
        self.b[0]["evaluation"].pop()
        with self.assertRaisesRegex(ValueError, "task count"):
            obs.observe(self.a, self.b)

    def test_score_tie(self):
        self.a[1]["evaluations"][0]["rows"][0]["scores_q32"] = [0, 0]
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            obs.observe(self.a, self.b)

    def test_unpaired_input(self):
        self.b[1]["evaluations"][1]["rows"][1]["encoded_input_id"] = "other"
        with self.assertRaisesRegex(ValueError, "pairing"):
            obs.observe(self.a, self.b)

    def test_different_logits(self):
        self.a[1]["evaluations"][1]["rows"][2]["logits_sha256"] = "other"
        with self.assertRaisesRegex(ValueError, "shared model"):
            obs.observe(self.a, self.b)

    def test_different_parent_bytes(self):
        self.b[0]["parent"]["file_sha256"] = "other"
        with self.assertRaisesRegex(ValueError, "common model"):
            obs.observe(self.a, self.b)

    def test_different_scope(self):
        self.a[2]["production_activation"] = True
        with self.assertRaisesRegex(ValueError, "scope"):
            obs.observe(self.a, self.b)


if __name__ == "__main__":
    unittest.main()
