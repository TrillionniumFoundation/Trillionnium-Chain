"""Small exact games, durable trials and aggregates. No simulations required for unit tests."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from itertools import permutations, product
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import public_group as game
import public_group_inbox as inbox
import public_group_native as bench
import public_group_run as runner


@dataclass(frozen=True)
class Step:
    source: str
    sample: str
    teacher: str = "claude"
    success: bool = True
    parallel: bool = False
    x: tuple = (0,)*64
    y: int = 0


def example():
    keys = [str(i).zfill(2) for i in range(14)]
    rows = [Step(k, "e"+k) for k in keys[:-1]]
    rows.extend([Step(keys[0], "same_features"), Step(keys[2], "base", teacher="gpt")])
    return [("domain", keys, rows)]


class Games(unittest.TestCase):
    def test_unanimity_split_and_complement(self):
        # Two independent owners need both. The first may masquerade as two necessary partners.
        before = game.shares([0, 0, 0, 1])
        split = game.shares([0]*7+[1])
        self.assertEqual(before["signed"], (F(1,2),)*2)
        self.assertEqual(sum(split["unit"][1:]), F(2,3))
        self.assertEqual(sum(split["signed"]), 1)
        self.assertEqual((1-0)+(1-0), 2)

    def test_copy_and_merger_incentives(self):
        # Either owner suffices. Adding a redundant physical copy gives the copier 2/3.
        self.assertEqual(game.shares([0,1,1,1])["unit"], (F(1,2),)*2)
        self.assertEqual(sum(game.shares([0]+[1]*7)["unit"][:2]), F(2,3))
        # Each of two substitutes may work with the third. Merging raises their total.
        separate = game.shares([0,0,0,0,0,1,1,1])["signed"]
        joint = game.shares([0,0,0,1])["signed"]
        self.assertEqual((sum(separate[:2]), joint[0]), (F(1,3), F(1,2)))

    def test_zero_total_and_signed_interference(self):
        signed = game.shares([0,1,-1,0])
        self.assertEqual(signed["signed"], (1, -1))
        self.assertEqual(signed["unit"], (1, 0))
        self.assertEqual(signed["bounded"], (0, 0))
        self.assertEqual(game.shares([1,0,0,0])["unit"], (0, 0))

    def test_crosscheck_small_exact_games(self):
        for v in product((-1,0,1), repeat=4):
            s = game.shares(v)
            self.assertEqual(s["signed"][0], F(v[1]-v[0]+v[3]-v[2], 2))
            self.assertEqual(sum(s["signed"]), v[-1]-v[0])
            self.assertEqual(sum(s["bounded"]), max(0,v[-1]-v[0]))
        for v in product((0,1), repeat=8):
            signed = game.shares(v)["signed"]
            expected = [F()]*3
            for order in permutations(range(3)):
                m = 0
                for i in order:
                    expected[i] += F(v[m | (1<<i)]-v[m], 6)
                    m |= 1<<i
            self.assertEqual(signed, tuple(expected))

    def test_masks_and_order_effects(self):
        masks = game.design()
        self.assertEqual(len(masks), len(set(masks)))
        self.assertEqual(len(masks), 448)
        self.assertEqual(masks[:64], game.masks(game.GROUPS))
        for i in range(6):
            parts = game.partition(split=i)
            self.assertEqual(parts[-1] | parts[-2], game.GROUPS[i])
        for p in game.PAIRS:
            self.assertTrue(set(game.masks(game.partition(merge=p))) <= set(masks[:64]))
        linear = game.compare({m:F(m.bit_count(),12) for m in masks})
        self.assertEqual((linear["varying"], linear["deletion_excess_ppm"]), (0, 0))
        self.assertEqual(linear["split"]["unit"]["same"], 6)
        self.assertEqual(linear["merge"]["unit"]["same"], 15)
        joint = game.compare({m:int(m == game.FULL) for m in masks})
        self.assertEqual((joint["varying"], joint["deletion_excess_ppm"]), (6, 5000000))
        self.assertEqual(joint["split"]["signed"]["higher"], 6)
        self.assertEqual(joint["merge"]["signed"]["lower"], 15)

    def test_bounds_and_invalid_games(self):
        for values in ([], [False, 1], [0.0, 1], [0]*6, [0]*256):
            with self.assertRaises(ValueError):
                game.shares(values)
        for bad in ((1,1), (3,6), (1,), (True, game.FULL-1)):
            with self.assertRaises(ValueError):
                game.masks(bad)
        with self.assertRaises(ValueError):
            game.compare({0:F()})
        with self.assertRaises(ValueError):
            game.partition(split=0, merge=(1,2))


class Inbox(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.db = self.root/"db"
        self.cat = inbox.Catalogue(example(), "inventory")
        self.scope, self.all = self.cat.scope, self.cat.packets
        inbox.initialize(self.db, self.scope)

    def test_distinct_equal_features_and_replays(self):
        a = self.all[0]
        self.assertEqual(len(a.rows), 2)
        self.assertEqual(inbox.accept(self.db, self.cat, (a, a)), 1)
        self.assertEqual(inbox.accept(self.db, self.cat, (replace(a, rows=a.rows[::-1]),)), 0)
        with self.assertRaises(ValueError):
            inbox.accept(self.db, self.cat, (replace(a, rows=a.rows[:1]*2),))
        self.assertEqual(inbox.accept(self.db, self.cat, self.all), len(self.all)-1)
        self.assertTrue(inbox.ready(self.db, self.scope))

    def test_empty_slot_and_reassignment(self):
        self.assertFalse(self.all[-1].rows)
        inbox.accept(self.db, self.cat, self.all[:-1])
        with self.assertRaises(ValueError):
            inbox.ready(self.db, self.scope)
        with self.assertRaises(ValueError):
            inbox.accept(self.db, self.cat, (replace(self.all[-1], owner=0),))
        for i in range(6):
            self.assertEqual(self.all[i].owner, self.all[i+6].owner)
            self.assertNotEqual(self.cat.physical(self.all[i].source), self.cat.physical(self.all[i+6].source))
        self.assertEqual(inbox.accept(self.db, self.cat, self.all[-1:]), 1)

    def test_exercise_and_double_finish(self):
        claim, checks = runner.exercise(self.root, self.cat)
        self.assertEqual({v["distinct"] for v in checks["coverage"].values()}, {14})
        report = runner.finalize(self.root, claim, self.cat, {"x":0})
        self.assertEqual(report["first_completions"], 1)
        self.assertTrue(report["stale_copy_allowed_another_completion"])

    def test_rebound_history_and_withdrawal(self):
        other = inbox.Catalogue(example(), "other-history")
        with self.assertRaises(ValueError):
            inbox.accept(self.db, other, other.packets)
        self.assertEqual(inbox.accept(self.db, self.cat, self.all), len(self.all))
        self.assertTrue(inbox.ready(self.db, self.scope))
        inbox.withdraw(self.db, self.scope)
        with self.assertRaises(ValueError):
            inbox.complete(self.db, self.scope, inbox.digest("result"))
        with self.assertRaises(FileExistsError):
            inbox.initialize(self.db, self.scope)

    def test_malformed_inventory_and_progress(self):
        domain, keys, rows = example()[0]
        for dd in ((domain, keys, rows+rows[:1]), (domain, keys[::-1], rows),
                   (domain, keys, rows+[Step(keys[0], "unseen", success=False)])):
            with self.assertRaises(ValueError):
                inbox.Catalogue([dd], "history")
        with self.assertRaises(ValueError):
            inbox.accept(self.db, self.cat, (self.all[0],)*(inbox.MAX_SLOTS+1))
        db = sqlite3.connect(self.db)
        with db:
            db.execute("UPDATE run SET seen=?", (bytes([255])*14,))
        db.close()
        with self.assertRaises(ValueError):
            inbox.ready(self.db, self.scope)

    def test_order_independent_scope_and_history_binding(self):
        domain, keys, rows = example()[0]
        reordered = inbox.Catalogue([(domain, keys, rows[::-1])], "inventory")
        self.assertEqual(reordered.scope, self.scope)
        self.assertEqual(inbox.accept(self.db, self.cat, reordered.packets), len(keys))
        altered = inbox.Catalogue([(domain, keys, [*rows[:-1], replace(rows[-1], y=1)])], "inventory")
        self.assertNotEqual(altered.scope, self.scope)
        with self.assertRaises(ValueError):
            inbox.accept(self.db, altered, altered.packets)

    def test_no_used_scope_in_new_database(self):
        with self.assertRaises(ValueError):
            replace(self.scope, slots=True)
        with self.assertRaises(ValueError):
            inbox.complete(self.db, self.scope, "not a report")
        with self.assertRaises(ValueError):
            inbox.complete(self.db, self.scope, inbox.digest("premature"))
        self.db.unlink()
        with self.assertRaises(ValueError):
            inbox.accept(self.db, self.cat, self.all)
        self.assertFalse(self.db.exists())


class Saved(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((bench.HERE/"public_group_results.json").read_bytes())

    def test_boundaries(self):
        r = self.data
        self.assertEqual(r["plan"], game.PLAN)
        self.assertEqual(bench.cpu.digest(bench.HERE/"public_group_protocol.md"),
                         r["protocol_sha256"])
        self.assertEqual(r["protocol_sha256"], game.PROTOCOL)
        self.assertEqual(r["consumer"], bench.PROFILE)
        shadow = game.previous._sealed("public_shadow_results.json", bench.PROFILE)
        self.assertEqual(r["local_measurements"]["binary"]["shadow"], shadow["executable"])
        for k in bench.cpu.BINS:
            self.assertEqual(r["local_measurements"]["binary"][k], shadow["native_bins"][k])
        self.assertEqual(len(r["source_pins"]), 11)
        for name, digest in r["source_pins"].items():
            self.assertEqual(bench.cpu.digest(bench.HERE/name), digest)
        self.assertEqual(r["dimensions"], dict(base_rows=3283, incremental_rows=4442,
                         empty_added_slots=16, held_steps=2530, held_tasks=55, tasks=109))
        self.assertEqual((r["history_excluded"], len(runner.exposure.inventory())), (423,423))
        self.assertEqual(r["version_locks"], [runner.exposure.v1.LOCK,runner.exposure.v2.LOCK,
                                              runner.exposure.v3.LOCK])
        self.assertEqual(r["historical_decision"], "Aborted")
        self.assertIs(r["issued_receipt"], False)
        for field in ("real_users","fresh_groups","new_attempts","additional_alpha_ppm"):
            self.assertEqual(r[field], 0)
        self.assertEqual(r["costs"], dict.fromkeys(runner.observed.gate.COST_FIELDS))
        for field, expected in game.previous._scope().items():
            if field != "schema":
                self.assertEqual(r[field], expected)

    def test_counterexamples(self):
        for key, a, b, c in (("reference", 13357.44, -18825.285, 3),
                             ("candidate", 18181.269, 19586.076, 2)):
            layers = self.data["models"][key]
            overall = layers["joint_margin"]
            self.assertEqual((overall["gain_ppm"], overall["sum_deleted_ppm"]), (a,b))
            self.assertEqual(overall["split"]["bounded"]["higher"], c)
            self.assertEqual(overall["both_signs"], 6)
            for item in layers.values():
                self.assertEqual((item["exact_games"], item["orders"], item["varying"]), (22,720,6))
                self.assertAlmostEqual(item["full_ppm"]-item["base_ppm"],item["gain_ppm"],delta=.0011)
                self.assertEqual(item["bounded_assigned_ppm"],max(item["gain_ppm"],0))
                self.assertEqual(item["unit_assigned_ppm"], 1_000_000)
                self.assertGreaterEqual(item["positive_total_ppm"],item["bounded_assigned_ppm"])
                for summary, n in (("split",6),("merge",15)):
                    for s in item[summary].values():
                        self.assertEqual(s["higher"]+s["same"]+s["lower"], n)
                    for k in ("higher","same","lower"):
                        self.assertEqual(item[summary]["unit"][k], item[summary]["bounded"][k])
                d = item["second_differences"]
                self.assertEqual(d["higher"]+d["same"]+d["lower"],240)

    def test_native_costs_and_ledger(self):
        metrics = self.data["local_measurements"]
        for stage in ("canonical","extra_splits","prepare","shards","comparison"):
            row = metrics[stage]
            self.assertGreater(row["cpu_ns"],0)
            self.assertEqual(row["cpu_ns"],row["analyst_ns"]+row["children_us"]*1000)
            self.assertEqual(row["pipe_bytes"],row["stdin_bytes"]+row["stdout_bytes"])
        self.assertEqual(metrics["canonical"]["replay_calls"], 384)
        self.assertEqual(metrics["extra_splits"]["replay_calls"], 2304)
        self.assertEqual(metrics["shards"]["stat_rows"], 7725)
        self.assertEqual(metrics["consumer"]["logits"], 119493)
        self.assertEqual(metrics["consumer"]["rows"], 7590)
        control = self.data["delivery"]
        self.assertEqual([control[k] for k in ("processes","first_completions")], [2,1])
        self.assertEqual(sum(control["rejected"].values()),590)
        self.assertEqual({v["distinct"] for v in control["coverage"].values()}, {109})
        self.assertTrue(control["stale_copy_allowed_another_completion"])
        self.assertFalse(control["rollback_detected"])


if __name__ == "__main__":
    unittest.main()
