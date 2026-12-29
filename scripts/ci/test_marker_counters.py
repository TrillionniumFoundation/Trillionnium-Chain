"""Hand-checked examples and finite enumeration for monotonic counter brackets."""
from itertools import combinations_with_replacement, product
from pathlib import Path
import runpy
import unittest

api = runpy.run_path(str(Path(__file__).with_name("marker_counters.py")))
interval = api["interval"]


class CounterTest(unittest.TestCase):
    def test_single_read(self):
        calls = []

        def stamp():
            calls.append("clock")
            return len(calls)

        def text():
            calls.append("parent")
            return b"usage_usec 100\nuser_usec 60\nsystem_usec 40\nnr_periods 3\n"

        def cpu():
            calls.append("cpu")
            return 400

        data = api["capture"](text, cpu, stamp)
        self.assertEqual(calls, ["clock", "parent", "cpu", "clock"])
        self.assertEqual(data, [1, 4, dict(usage_usec=100, nr_periods=3, process_cpu_ns=400)])
        self.assertEqual(api["capture"](text, clock=stamp)[2], dict(usage_usec=100, nr_periods=3))

    def test_fixed(self):
        result = interval(api["example"](), "a", "b")
        self.assertEqual(result["elapsed_ns"], 400_000_000)
        self.assertEqual(result["deltas"]["usage_usec"]["delta"], [60000, 80000])
        self.assertEqual(result["deltas"]["process_cpu_ns"]["delta"], [42000000, 44000000])
        self.assertEqual(result["ratios"], dict(parent_displayed_cores=["3/20", "1/5"],
                                              process_displayed_cores=["21/200", "11/100"],
                                              throttle_count_per_period=["1/2", "2/3"]))
        self.assertIsNone(result["attributable_wait_ns"])

    def test_all_integral_placements(self):
        # Fill all unobserved marker readings for four ordered samples.
        ticks = [(0, 2), (4, 7), (8, 9), (12, 14)]
        pair = "usage_usec"
        for observed in combinations_with_replacement(range(6), 4):
            a, b, c, d = observed
            rows = [[lo, hi, {pair: n}] for (lo, hi), n in zip(ticks, observed)]
            got = api["single"](rows, pair, 3, 10)
            feasible = {y-x for x in range(a, b+1) for y in range(c, d+1)}
            low, high = got["delta"]
            self.assertEqual(feasible, set(range(low, high+1)))
        placements = list(product(*(range(lo, hi+1) for lo, hi in ticks)))
        for target, values in [
            ("outer_span_ns", [d-a for a, b, c, d in placements]),
            ("outer_extra_ns", [d-a-7 for a, b, c, d in placements]),
            ("inner_span_ns", [c-b for a, b, c, d in placements]),
            ("inner_shortfall_ns", [7-c+b for a, b, c, d in placements])]:
            self.assertEqual(got[target], [min(values), max(values)])

    def test_adjacent_and_equal_ticks(self):
        data = api["example"]()
        data["markers"].update(c=4_400_000, d=4_400_000)
        # No reading fits inside this short interval. Two readings enclose it.
        delta = interval(data, "a", "c")["deltas"]["usage_usec"]
        self.assertEqual((delta["status"], delta["delta"]), ("outer_only", [0, 10000]))
        self.assertEqual(interval(data, "c", "d")["status"], "unresolved_clock_tick")
        data["markers"]["a"] = 2_400_000
        self.assertEqual(interval(data, "a", "b")["deltas"]["usage_usec"]["status"], "unbracketed")

    def test_no_period_change(self):
        data = api["example"]()
        for _, _, fields in data["samples"]:
            fields["nr_periods"] = 7
            fields["nr_throttled"] = 2
        r = interval(data, "a", "b")
        self.assertEqual(r["deltas"]["nr_periods"]["delta"], [0, 0])
        self.assertIsNone(r["ratios"]["throttle_count_per_period"])

    def test_two_window_projection(self):
        start, end = 4_000_000, 404_000_000
        pages = [dict(history=[start+10, start+20, 10, 3], replay=[start+30, end, end-start-30, 147, True])]
        for i in range(6):
            t = end+10+i*100
            pages.append(dict(history=[t, t+10, 10, 3], replay=[t+20, t+90, 70, 10, True]))
        full = dict(window=4_000_000_000, last_submit=start, pages=pages,
                    final=[end+610, end+620, 10, 2, end+630], credited=True,
                    outer_wall=end+630-start, outer_cpu=235)
        last = dict(history=[end+10, 4_000_000_010, 4_000_000_000-end, 1])
        phase = dict(window=4_000_000_000, last_submit=start,
                     pages=[pages[0], last], final=None, credited=False,
                     outer_wall=4_000_000_000-start, outer_cpu=170)
        projection = dict(schema="native-confirmation-reader-clock-v1",
                          phases=[full, phase], report_sha256="1"*64)
        complete = api["from_projection"](projection, 0)
        self.assertEqual(interval(complete, "page_7", "confirmation_return")["elapsed_ns"], 20)
        self.assertEqual(interval(complete, "window_start", "confirmation_marker")["elapsed_ns"], end+630)
        sidecar = api["example"]()
        sidecar.update(phase=1, report_sha256=projection["report_sha256"], epoch_ns=1_000_000)
        for row in sidecar["samples"]:
            row[0] += sidecar["epoch_ns"]
            row[1] += sidecar["epoch_ns"]
        paired = api["from_projection"](projection, 1, sidecar)
        self.assertEqual(interval(paired, "submit_7", "page_1")["deltas"]["usage_usec"]["delta"], [60000, 80000])
        self.assertEqual(interval(paired, "submit_7", "confirmation_return")["status"], "missing_marker")
        self.assertEqual(interval(paired, "page_1", "page_3")["status"], "missing_marker")
        bare = api["from_projection"](projection, 1)
        self.assertEqual(interval(bare, "submit_7", "page_1")["deltas"]["usage_usec"]["status"], "absent")


if __name__ == "__main__":
    unittest.main()
