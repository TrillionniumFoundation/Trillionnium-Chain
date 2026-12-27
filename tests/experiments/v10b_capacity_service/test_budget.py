"""Confirm phase reference and distinguish interrupted growth from a pass."""
import unittest
from boundary import HERE,report,interrupted,capacity,read


class Budget(unittest.TestCase):
    def test_scopes(self):
        obj=report()
        self.assertEqual(obj["global_qualification"],"HOLD_NO_GO")
        self.assertEqual(obj["success_scope"],"463 only")
        self.assertFalse(obj["growth"]["eligibility"])
        self.assertEqual(obj["growth"]["marker"]["active_accounts"],49156)
        self.assertEqual(obj["growth"]["marker"]["height"],192)
        self.assertEqual(obj["quarter_core_preallocated"]["peak_bytes"],972050432)
        self.assertEqual([x["share"] for x in obj["sensitivity"]],[0.50938748,0.64516001])

    def test_durations(self):
        data=capacity(read(HERE/"preallocated.json"))
        phases=data["phase_brackets"]
        self.assertEqual(sum(r["calls"]for r in phases.values()),109)
        self.assertEqual(phases["validator_admit"]["calls"],20)
        self.assertLess(data["original"]["unassigned_seconds"],1)
        self.assertEqual(data["samples"],219)
        self.assertLess(data["cpu_fraction"],0.251)

    def test_log_hashes(self):
        for file,run in [("interrupted.json",interrupted),("preallocated.json",capacity)]:
            data=read(HERE/file)
            data["checked"]["sha256"]="unavailable"
            with self.assertRaises(ValueError):
                run(data)

    def test_separate_exit(self):
        data=read(HERE/"interrupted.json")
        data["result"]["exit"]=0
        with self.assertRaises(ValueError):
            interrupted(data)

    def test_service_binding(self):
        for file,run in [("interrupted.json",interrupted),("preallocated.json",capacity)]:
            data=read(HERE/file)
            data["result"]["limits"]["cpu.max"]="100000 100000"
            with self.assertRaises(ValueError):
                run(data)

    def test_distinct_trajectories(self):
        with self.assertRaises(ValueError):
            interrupted(read(HERE/"preallocated.json"))
        with self.assertRaises(ValueError):
            capacity(read(HERE/"interrupted.json"))


if __name__=="__main__":
    unittest.main()
