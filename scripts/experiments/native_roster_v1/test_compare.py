import unittest

from compare import compare, observations, read
from reduce import identify
from scope import validate


class Verify(unittest.TestCase):
    def test_transitions(self):
        x = observations()
        self.assertEqual(x["targets"], dict(empty=56, none_ran=62, clear_clear=436, fail_clear=14,
                                            clear_fail=1, fail_fail=7))
        self.assertEqual(x["executed_cases"], dict(pass_pass=6329, pass_fail=1, fail_pass=33, fail_fail=9))
        self.assertEqual(x["case_markers"]["direct"], dict(PUBLIC_HOST_KERNEL_PARENT=8,
                                                          PUBLIC_HOST_PROCESS_CAPACITY=1,
                                                          Disconnected=1))
        self.assertEqual(x["case_markers"]["cargo"]["unclassified"], 29)
        self.assertEqual(x["totals"]["direct"]["ignored"], 92)
        self.assertEqual(x["totals"]["direct"]["nested_summaries"], 5)

    def test_roster_changes(self):
        for k in range(8):
            a, b, c = map(read, ("roster14read.jsonl", "independent14.jsonl", "names31.jsonl"))
            if k == 0:
                b[0]["path"] = b[1]["path"]
            elif k == 1:
                b[0]["index"] = 900
            elif k == 2:
                b[0]["sha256"] = b[1]["sha256"]
            elif k == 3:
                c[20]["direct"].clear()
            elif k == 4:
                c[0]["ignored"] = []
            elif k == 5:
                a[0]["passed"] += 1
            elif k == 6:
                b[0]["exit_code"] = 42
            else:
                c[20]["direct"][next(iter(c[20]["direct"]))].append("UNKNOWN")
            with self.subTest(k=k), self.assertRaises(ValueError):
                compare(a, b, c)

    def test_qualification(self):
        for k in range(6):
            data = read("scoped.json")
            if k == 0:
                data["commands"].pop()
            elif k == 1:
                data["commands"][1]["source_before_verified"] = False
            elif k == 2:
                data["hosted_ci"] = True
            elif k == 3:
                data["passed"]["task"][0] = "unexpected"
            elif k == 4:
                data["all_feature_graph"][1] -= 1
            else:
                data["commands"][5]["timed_out"] = True
            with self.subTest(k=k), self.assertRaises(ValueError):
                validate(data)

    def test_case_specific_marker(self):
        fixture = """running 4 tests
test a::bad ... FAILED
test b - should panic ... ok
test x ... ignored, separate
test y ... FAILED

failures:

---- a::bad stdout ----
PUBLIC_HOST_KERNEL_PARENT
---- y stdout ----
Disconnected

failures:
    a::bad
    y

test result: FAILED. 1 passed; 2 failed; 1 ignored; 0 measured; 0 filtered out;
"""
        counts, names, skipped, reasons = identify(fixture)
        self.assertEqual(counts["passed"], 1)
        self.assertEqual(names, {"a::bad", "b", "x", "y"})
        self.assertEqual(skipped, {"x"})
        self.assertEqual(reasons, {"a::bad": ["PUBLIC_HOST_KERNEL_PARENT"], "y": ["Disconnected"]})
        for changed in (fixture.replace("    y\n", ""), fixture.replace("2 failed", "1 failed"),
                        fixture.replace("test y", "test x"), fixture.split("test result:")[0]):
            with self.assertRaises(ValueError):
                identify(changed)


if __name__ == "__main__":
    unittest.main()
