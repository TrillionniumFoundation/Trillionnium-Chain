"""Offline exact, equality and stage-gate tests for the development profile comparison."""
from copy import deepcopy
import unittest
import json

from pair_engine import HERE, ORDER, profile_change, vp
import engine_witness
import release_box
import holdout
import owner_check
import verify_refusals
from verify_engine import gate, identity, medium_observation, proof, restore
import probe_engine


def load(folder, arm):
    meta = vp.v.prior.packed(folder / f"{arm}-receipt.json")
    raw = restore(folder, arm)
    return vp.case(folder.name + "_native", raw, meta)["joining"]


class Profile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.small = HERE / "recheck/smoke"
        data = vp.v.prior.decode((cls.small / "profiles.z64").read_bytes())
        cls.inv = json.loads(data)
        cls.inventory = cls.inv["inventories"]
        cls.native = json.loads(data)["native"]
        cls.original = load(cls.small, "base")
        cls.comparison = load(HERE / "smoke", "base")

    def test_smoke_refusals(self):
        for repeat in (False, True):
            with self.assertRaisesRegex(ValueError, "sampled RSS"):
                proof("smoke", repeat=repeat)
        data = verify_refusals.readback()
        self.assertEqual(holdout.compact(data), (HERE / "refusals.json").read_bytes())
        for key in ("initial", "reversed"):
            self.assertEqual(data[key]["per_arm_counts"]["callbacks"], 39616)
            self.assertEqual(data[key]["runs"]["opt"]["delivered"], 10240)
            self.assertFalse(data[key]["runs"]["opt"]["original_case_pass"])

    def test_gate_boundary(self):
        def data(owner, cpu):
            return dict(phases_ns=dict(admission=owner-1, activation=1), process_cpu_ns=cpu)
        control = data(100, 100)
        self.assertEqual(gate(control, data(95, 98)), dict(owner_5pct=True, cpu_3pct=False))
        self.assertEqual(gate(control, data(96, 97)), dict(owner_5pct=False, cpu_3pct=True))
        self.assertFalse(any(gate(control, data(96, 98)).values()))

    def test_profiles(self):
        for name, setting, value in (("rusqlite", "debug_assertions", False),
                                     ("serde_core", "overflow_checks", False),
                                     ("serde_json", "opt_level", "3"),
                                     ("libsqlite3_sys", "opt_level", "0"),
                                     ("trnm_pon_node", "opt_level", "2"),
                                     ("itoa", "opt_level", "3")):
            with self.subTest(package=name):
                other = deepcopy(self.inventory["opt"])
                target = next(x for x in other if x[1] == name)
                target[-1][setting] = value
                with self.assertRaises(ValueError):
                    profile_change(self.inventory["base"], other)

    def test_changed_features(self):
        other = deepcopy(self.inventory["opt"])
        next(x for x in other if x[1] == "rusqlite")[3].pop()
        with self.assertRaises(ValueError):
            profile_change(self.inventory["base"], other)

    def test_owner(self):
        result = vp.v.prior.packed(HERE / "owner.json")
        owner_check.verify(result, self.inv)
        bad = deepcopy(result)
        bad["runs"]["opt"]["stdout"] = "[]"
        with self.assertRaisesRegex(ValueError, "seven commits"):
            owner_check.verify(bad, self.inv)

    def test_layout_required(self):
        for key in ("cfgs", "linked_libs", "env"):
            other = deepcopy(self.native)
            other["opt"]["fence"][key] = []
            with self.assertRaisesRegex(ValueError, "original build qualification"):
                engine_witness.review(other, vp.a.previous.valid)

    def test_bundled_object(self):
        for name in ("archive_object", "rlib_object"):
            other = deepcopy(self.native)
            other["opt"][name] = other["base"][name]
            with self.assertRaisesRegex(ValueError, "rlib contains exact object"):
                engine_witness.review(other, vp.a.previous.valid)

    def test_same_options(self):
        bad = deepcopy(self.native)
        bad["opt"]["runtime"]["options"].pop()
        with self.assertRaises(ValueError):
            engine_witness.review(bad, vp.a.previous.valid)
        bad = deepcopy(self.native)
        bad["opt"]["other"]["libtrnm_sqlite_layout_witness.a"] = "1" * 64
        with self.assertRaises(ValueError):
            engine_witness.review(bad, vp.a.previous.valid)

    def test_interval_bound(self):
        self.assertEqual(release_box.finite(), {"boxes_and_service": 648, "traces": 2048})
        self.assertEqual(release_box.finish([8, 2, 5, 15], [1, 2, 3]), [9, 11, 18])

    def test_pair(self):
        m = vp.v.prior.packed(self.small / "medium.json")
        self.assertGreater(medium_observation(m, "smoke"), 0)
        for field, value in (("filesystem", "disk"), ("order", ORDER["smoke"]),
                             ("runs", m["runs"][:1])):
            with self.assertRaises(ValueError):
                medium_observation({**m, field: value}, "smoke")

    def test_trace_equivalence(self):
        identity(self.original, self.comparison)
        changed = deepcopy(self.comparison)
        changed["tail"]["meters"][0][0][2] += 1
        with self.assertRaises(ValueError):
            identity(self.original, changed)
        changed = deepcopy(self.comparison)
        changed["tail"]["trace"][6][16][0][3] = not changed["tail"]["trace"][6][16][0][3]
        with self.assertRaises(ValueError):
            identity(self.original, changed)

    def test_original_memory_rule(self):
        x = deepcopy(self.original)
        x["tail"]["meters"][0][2] = x["tail"]["peak"] + 1
        with self.assertRaisesRegex(ValueError, "sampled RSS"):
            vp.series(x, 1)

    def test_cancel_retry(self):
        answers = probe_engine.verify(HERE / "probe")
        broken = deepcopy(answers)
        broken[1]["retry_sizes"].pop()
        with self.assertRaises(ValueError):
            probe_engine.validate(broken, self.original)
        broken = deepcopy(answers)
        broken[1]["answer"] = broken[0]["answer"]
        with self.assertRaises(ValueError):
            probe_engine.validate(broken, self.original)

    def test_dense_stays_blocked(self):
        with self.assertRaisesRegex(ValueError, "sampled RSS"):
            proof("dense")
        for module in (release_box, holdout):
            with self.assertRaisesRegex(ValueError, "sampled RSS"):
                module.report()


if __name__ == "__main__":
    unittest.main()
