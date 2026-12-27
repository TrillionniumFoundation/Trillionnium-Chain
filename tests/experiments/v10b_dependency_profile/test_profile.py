"""Offline exact, equality and stage-gate tests for the development profile comparison."""
from copy import deepcopy
import unittest
import json

from pair_profile import HERE, ORDER, profile_change, vp
from verify_profile import gate, identity, medium_observation, proof, restore
import cancel_probe


def load(folder, arm):
    meta = vp.v.prior.packed(folder / f"{arm}-receipt.json")
    raw = restore(folder, arm)
    return vp.case(folder.name + "_native", raw, meta)["joining"]


class Profile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.small = HERE / "smoke"
        data = vp.v.prior.decode((cls.small / "profiles.z64").read_bytes())
        cls.inventory = json.loads(data)["inventories"]
        cls.original = load(cls.small, "base")
        cls.optimized = load(cls.small, "opt")

    def test_smoke(self):
        result = proof("smoke")
        self.assertEqual(result["counts"]["callbacks"], 39616)
        self.assertEqual(result["optimized"]["confirmations"], 10240)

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
                                     ("libsqlite3_sys", "opt_level", "3"),
                                     ("trnm_pon_node", "opt_level", "2"),
                                     ("itoa", "opt_level", "0")):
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

    def test_pair(self):
        m = vp.v.prior.packed(self.small / "medium.json")
        self.assertGreater(medium_observation(m, "smoke"), 0)
        for field, value in (("filesystem", "disk"), ("order", ORDER["dense"]),
                             ("runs", m["runs"][:1])):
            with self.assertRaises(ValueError):
                medium_observation({**m, field: value}, "smoke")

    def test_trace_equivalence(self):
        identity(self.original, self.optimized)
        changed = deepcopy(self.optimized)
        changed["tail"]["meters"][0][0][2] += 1
        with self.assertRaises(ValueError):
            identity(self.original, changed)
        changed = deepcopy(self.optimized)
        changed["tail"]["trace"][6][16][0][3] = not changed["tail"]["trace"][6][16][0][3]
        with self.assertRaises(ValueError):
            identity(self.original, changed)

    def test_original_memory_rule(self):
        x = deepcopy(self.original)
        x["tail"]["meters"][0][2] = x["tail"]["peak"] + 1
        with self.assertRaisesRegex(ValueError, "sampled RSS"):
            vp.series(x, 1)

    def test_cancel_retry(self):
        answers = cancel_probe.verify(HERE / "probe")
        broken = deepcopy(answers)
        broken[1]["retry_sizes"].pop()
        with self.assertRaises(ValueError):
            cancel_probe.validate(broken, self.original)
        broken = deepcopy(answers)
        broken[1]["answer"] = broken[0]["answer"]
        with self.assertRaises(ValueError):
            cancel_probe.validate(broken, self.original)

    def test_dense_stopped(self):
        with self.assertRaisesRegex(ValueError, "smoke prerequisite"):
            proof("dense")
        self.assertFalse((HERE / "dense").exists())


if __name__ == "__main__":
    unittest.main()
