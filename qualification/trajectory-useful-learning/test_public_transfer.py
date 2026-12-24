"""Offline independent checks of the five-panel post-selection audit."""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import public_transfer_run as audit
from public_transfer_run import HERE, Q, data, stats


class Reconstruction(unittest.TestCase):
    def test_exact_fit_and_rounding(self):
        self.assertEqual(stats.solve([[4, 1], [1, 4]], [[13, 7], [7, 13]]), [[3, 1], [1, 3]])
        self.assertEqual(stats.solve([[2]], [[1, -3]]), [[0], [-2]])
        for a, b in (([], []), ([[0]], [[1, 1]]), ([[1]], [[9*Q, 1]]),
                     ([[2, 1], [0, 2]], [[1, 2], [3, 4]]), ([[1]], [[True, 2]])):
            with self.assertRaises(ValueError):
                stats.solve(a, b)

    def test_span_is_not_a_hash_table(self):
        rows = [(1, 0, 1), (0, 1, 1), (2, 0, 2)]
        basis = stats.basis(rows)
        self.assertEqual(len(basis), 2)
        for v in product(range(-2, 3), repeat=3):
            inside = not any(stats.reduce_row(v, basis))
            self.assertEqual(inside, v[0]+v[1] == v[2])
        self.assertFalse(any(stats.reduce_row((1,1,2), basis)))
        self.assertNotIn((1,1,2), rows)

    def test_assistant_visible_projection(self):
        user = dict(role="user")
        agent = dict(role="assistant", tool_calls=[{"name":"get_item"}])
        private = [dict(role="user", tool_calls=[{"name":"check_private"}]),
                   dict(role="tool", requestor="user")]
        tail = [agent, dict(role="tool", requestor="assistant"), dict(role="assistant")]
        def rows(messages):
            return list(data.visible(dict(messages=messages), True))
        a = rows([user, *tail])
        self.assertEqual(a, rows([user, *private, *tail]))
        self.assertEqual([b for _, b in a], [1, 0])
        self.assertEqual([x[0] for x, _ in a], [0, 1])
        self.assertTrue(all(len(x) == 65 and x[-1] == 1 for x, _ in a))
        self.assertEqual(a[0][0], rows([user, dict(role="assistant")])[0][0])
        with self.assertRaises(ValueError):
            rows([user, dict(role="tool", requestor="unknown")])

    def test_archive_and_repeated_trial_rejected(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/"fake.json"
            path.write_bytes(data.canonical(dict(simulations=[dict(task_id=0, trial=0)]*2)))
            with self.assertRaisesRegex(ValueError, "archive drift"):
                data.read(path, "airline", [])
            with self.assertRaisesRegex(ValueError, "replayed trial"):
                data.read(path, "airline", [audit.sha256(path.read_bytes()).hexdigest()])

    def test_tie_and_clipping(self):
        self.assertEqual(audit.metrics([(3, 3), (0, 2*Q), (0, -1)], [1, 1, 0]),
                         (F((Q-3)**2, 3*Q**2), F(2, 3), F(1, 3)))
        with self.assertRaises(ValueError):
            audit.metrics([], [])

    def test_integer_threshold_equality_and_best_case(self):
        self.assertEqual(stats.first_block([F(400)]*8, 20, 10), 2)
        self.assertIsNone(stats.first_block([F(400)]*8, 20, 1))
        self.assertIsNone(stats.first_block([F(1)]*8, 20, 10))
        for t in (0, -5000):
            for family in stats.FAMILIES:
                size = stats.best_case(t, family)
                n = size["mixture_minimum"]
                alpha = F(1, 20*family)
                self.assertTrue(stats.v3.exact_above({10**6:n}, t, alpha))
                self.assertFalse(stats.v3.exact_above({10**6:n-1}, t, alpha))
                self.assertGreaterEqual(n, size["null_atom_lower_bound"])

    def test_mean_versus_mixture_and_adverse_replacement(self):
        m = stats.diagnostic([F(0)]*38, -5000, 65324)
        self.assertEqual(m["blocks_within_single_cap"]["20"], 43)
        self.assertEqual(m["replacements_to_lose_strict_mean_margin"], 1)
        self.assertTrue(m["worst_one_mean_ppm"] < -5000)
        self.assertFalse(m["exceeds_400"])
        n = stats.diagnostic([F(-1,3), F(1,3)], 0, 128)
        self.assertEqual((n["rounded_mean_ppm"], n["mean_ppm"]), (-.5, 0))
        self.assertTrue(n["no_growing_component"])
        self.assertEqual(n["deletions_losing_strict_mean_margin"], 1)


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = json.loads((HERE/"public_transfer_results.json").read_bytes())

    def test_pins_and_scope(self):
        v = self.v
        self.assertEqual((v["plan"], v["protocol_sha256"]), (audit.PLAN, audit.PROTOCOL))
        self.assertEqual(audit.sha256((HERE/"public_transfer_protocol.md").read_bytes()).hexdigest(), audit.PROTOCOL)
        self.assertEqual((v["upstream"], v["tree"]), (data.UPSTREAM, data.TREE))
        self.assertEqual(v["hepta_files"]["transfer_domain/recursive/integer_results.json"], data.SUMMARY)
        self.assertEqual(v["replay"], audit.previous.BINS["replay"])
        self.assertEqual(len(v["source_pins"]), 8)
        for name, expected in v["source_pins"].items():
            self.assertEqual(audit.sha256((HERE/name).read_bytes()).hexdigest(), expected)
        for key, expected in audit.previous.scope("exposed_tasks_postselection_and_wrong_endpoint").items():
            if key != "schema":
                self.assertEqual(v[key], expected)
        self.assertIs(v["receipt_issued"], False)
        self.assertEqual(v["historical_decision"], "Aborted")
        for name in ("additional_alpha_ppm", "new_attempts", "fresh_groups", "real_users"):
            self.assertEqual(v[name], 0)

    def test_inventory_and_pooling(self):
        x = self.v["exposed"]
        self.assertEqual(len(data.inventory()), 423)
        self.assertEqual(x["denied"], 423)
        self.assertEqual(x["version_locks"], [data.v1.LOCK, data.v2.LOCK, data.v3.LOCK])
        self.assertEqual((x["asset_count"], x["task_count"]), (9, 278))
        self.assertEqual((x["unique_test_tasks"], x["task_panel_positions"]), (93, 169))
        self.assertTrue(x["all_tasks_and_files_excluded"])
        self.assertEqual(self.v["match"]["native_q24_matches"], 40524)
        self.assertEqual(self.v["match"]["rank"], 45)
        for model, results in self.v["pooled"].items():
            for key in ("hit", "brier"):
                a, b = results["old"][key], results["telecom"][key]
                self.assertAlmostEqual(results["equal_task"][key], (55*a+38*b)/93)
                self.assertAlmostEqual(results["wrong_repeated_weight"][key], (55*a+114*b)/169)
            self.assertEqual(results["equal_task"]["weight_count"], 93)

    def test_diagnostic_and_original_crossings(self):
        v = self.v
        self.assertEqual(v["paired_task_capacity_upper_bound"], 65324)
        self.assertEqual(set(v["panels"]), set(data.SOURCE+data.AGENTS))
        for model, descriptive, diagnostic in (("span", 5, 0), ("soft", 3, 3)):
            p = v["policies"][model]
            self.assertEqual(p, audit.joint(v["panels"], model, 65324))
            self.assertEqual((p["upstream_passes"], p["diagnostic_crossings"]), (descriptive, diagnostic))
            for panel in v["panels"].values():
                for metric in ("hit_gain", "brier_gain"):
                    t = panel["models"][model][metric]
                    self.assertEqual(t["exceeds_400"], t["e_value"] > 400)
                    self.assertTrue(0 <= t["mean_ppm"]-t["rounded_mean_ppm"] < 1)
        self.assertEqual(v["policies"]["span"]["scenarios"]["20"]["total"], 4716)
        self.assertIsNone(v["policies"]["soft"]["scenarios"]["20"]["total"])
        self.assertEqual(v["panels"]["retail"]["models"]["span"]["soft_routes"], 0)
        h = v["panels"]["airline"]["models"]["span"]["hit_gain"]
        self.assertEqual(h["deletions_losing_strict_mean_margin"], 1)
        self.assertLess(h["minimum_delete_one_mean_ppm"], -5000)


if __name__ == "__main__":
    unittest.main()
