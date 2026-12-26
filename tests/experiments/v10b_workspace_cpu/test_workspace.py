"""Receipt consistency, selection and scope regression checks."""
import unittest
import replay as r


class Workspace(unittest.TestCase):
    def setUp(self):
        self.w,self.s,self.g = [r.c.read(r.HERE/(n+".json")) for n in ("workspace","semantics","scale")]

    def test_projection(self):
        self.assertEqual(r.summary(),r.c.read(r.HERE/"summary.json"))

    def test_workflow_profile(self):
        self.w["build"]["m06_dependency"]["debuginfo"] = 0
        self.assertRaises(ValueError,r.build,self.w)

    def test_flags(self):
        self.w["build"]["environment"]["CARGO_PROFILE_TEST_DEBUG"] = "0"
        self.assertRaises(ValueError,r.build,self.w)

    def test_missing_selected_result(self):
        self.s["tests"].pop()
        self.assertRaises(ValueError,r.semantic,self.s)

    def test_not_a_hosted_result(self):
        self.w["hosted"] = True
        self.assertRaises(ValueError,r.build,self.w)

    def test_earlier_refusal_retained(self):
        self.w["early_refusal"]["registry"] = 0
        self.assertRaises(ValueError,r.build,self.w)

    def test_different_filtered_roster(self):
        self.s["tests"][3]["log"] = self.s["tests"][4]["log"]
        self.assertRaises(ValueError,r.semantic,self.s)

    def test_cpu_exit(self):
        self.w["cpu"][1]["codes"][0] = 1
        self.assertRaises(ValueError,r.cpu,self.w["cpu"])

    def test_complementary_record(self):
        self.g["run"]["codes"][2] = 1
        self.assertRaises(ValueError,r.growth,self.g)

    def test_measurement_and_effect_are_distinct(self):
        self.g["observation"]["throughput_qualified"] = True
        self.assertRaises(ValueError,r.growth,self.g)

    def test_scale_cohort_order(self):
        self.g["observation"]["cohorts"].reverse()
        self.assertRaises(ValueError,r.growth,self.g)

    def test_median_interval(self):
        self.g["observation"]["cohorts"][8]["admission_median_interval_ns"][0] += 1
        self.assertRaises(ValueError,r.growth,self.g)

    def test_counts(self):
        self.g["observation"]["returned_native_stages"] -= 1
        self.assertRaises(ValueError,r.growth,self.g)


if __name__ == "__main__":
    unittest.main()
