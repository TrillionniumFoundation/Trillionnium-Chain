"""Ordinary synthetic parser/arithmetic controls, never native evidence."""
import copy
import importlib.util
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "storage_r9_idle_wait_analyze.py"
SPEC = importlib.util.spec_from_file_location("r9_idle_wait_analysis_under_test", SOURCE)
analysis = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analysis)


def ordinary_row(arm="P", mode="parallel_2_w64", phase="main"):
    applicable = mode != "window_w64"
    legacy = applicable and arm == "L"
    counts = dict.fromkeys(analysis.COUNTS, 0)
    if arm == "P":
        counts.update(idle_wait_calls=3, sleep_calls=1, guard_sleep_calls=1,
                      poll_calls=2, poll_ready_returns=1, poll_early_ready_returns=1,
                      poll_timeout_returns=1, ready_fd_events=1)
    elif arm == "S":
        counts.update(idle_wait_calls=2, sleep_calls=2)
    report = None
    if applicable and not legacy:
        report = {"schema": "trnm-bep52-idle-wait-observation-v1",
                  "wait_kind": analysis.KINDS[arm], "complete": True,
                  "legacy_no_progress_sleep_applicable": False,
                  "measurement_cost_subtracted": False,
                  "maximum_requested_wait_ns": 1_000_000,
                  "counts": counts, "wall_ns": 100, "thread_cpu_ns": 10,
                  "maximum_fds": 2 if mode == "parallel_2_w64" else 1}
    wrapped = {"schema": "trnm-bep52-idle-wait-arm-observation-v1",
               "arm": arm, "requested_wait_kind": analysis.KINDS[arm],
               "applicable": applicable, "legacy_no_progress_sleep_applicable": legacy,
               "legacy_sleep_measurement_present": legacy and phase == "main",
               "serialization_after_complete_transfer": True,
               "readiness_is_progress_or_received_bytes": False,
               "complete_declared_scope": True, "report": report}
    return {"mode": mode, "idle_wait_comparison": wrapped,
            "client_fetch_wall_ns": 200, "client_fetch_thread_cpu_ns": 30,
            "normal_batch_phase": {"client": {"phases": {
                "consumer_no_progress_sleep": {"calls": 2 if legacy else 0}}}}}


class WaitAccountingControls(unittest.TestCase):
    def test_all_original_control_and_valid_wait_arms(self):
        for arm in analysis.ARMS:
            for mode in analysis.MODES:
                for phase in ("main", "sensitivity"):
                    with self.subTest(arm=arm, mode=mode, phase=phase):
                        analysis.check_wait(ordinary_row(arm, mode, phase), arm, phase)

    def test_null_boolean_and_missing_counter_are_not_zero(self):
        for value in (None, True, -1):
            row = ordinary_row()
            row["idle_wait_comparison"]["report"]["counts"]["poll_calls"] = value
            with self.subTest(value=value), self.assertRaises((AssertionError, ValueError)):
                analysis.check_wait(row, "P", "main")
        row = ordinary_row()
        del row["idle_wait_comparison"]["report"]["counts"]["poll_calls"]
        with self.assertRaises(AssertionError):
            analysis.check_wait(row, "P", "main")

    def test_wrong_partitions_are_rejected(self):
        for field in ("idle_wait_calls", "poll_calls"):
            row = ordinary_row()
            row["idle_wait_comparison"]["report"]["counts"][field] += 1
            with self.subTest(field=field), self.assertRaises(AssertionError):
                analysis.check_wait(row, "P", "main")

    def test_guard_requires_an_original_ready_or_interrupted_slice(self):
        row = ordinary_row()
        row["idle_wait_comparison"]["report"]["counts"].update(
            idle_wait_calls=4, sleep_calls=2, guard_sleep_calls=2)
        with self.assertRaises(AssertionError):
            analysis.check_wait(row, "P", "main")

    def test_ready_is_bounded_by_real_descriptor_events(self):
        for events in (0, 3):
            row = ordinary_row()
            row["idle_wait_comparison"]["report"]["counts"]["ready_fd_events"] = events
            with self.subTest(events=events), self.assertRaises(AssertionError):
                analysis.check_wait(row, "P", "main")

    def test_staging_peer_bound_is_not_widened_to_global_eight(self):
        row = ordinary_row(mode="parallel_1_w64")
        row["idle_wait_comparison"]["report"]["maximum_fds"] = 2
        with self.assertRaises(AssertionError):
            analysis.check_wait(row, "P", "main")

    def test_sleep_arm_cannot_poll_and_readiness_cannot_add_unguarded_sleep(self):
        row = ordinary_row("S")
        row["idle_wait_comparison"]["report"]["counts"].update(
            idle_wait_calls=3, poll_calls=1, poll_timeout_returns=1)
        with self.assertRaises(AssertionError):
            analysis.check_wait(row, "S", "main")
        row = ordinary_row()
        row["idle_wait_comparison"]["report"]["counts"].update(idle_wait_calls=4, sleep_calls=2)
        with self.assertRaises(AssertionError):
            analysis.check_wait(row, "P", "main")

    def test_mislabelled_or_incomplete_reports_are_rejected(self):
        for field, value in (("wait_kind", analysis.KINDS["S"]), ("complete", False),
                             ("legacy_no_progress_sleep_applicable", True)):
            row = ordinary_row()
            row["idle_wait_comparison"]["report"][field] = value
            with self.subTest(field=field), self.assertRaises(AssertionError):
                analysis.check_wait(row, "P", "main")

    def test_new_path_cannot_hide_old_no_progress_sleep_calls(self):
        row = ordinary_row()
        row["normal_batch_phase"]["client"]["phases"]["consumer_no_progress_sleep"]["calls"] = 1
        with self.assertRaises(AssertionError):
            analysis.check_wait(row, "P", "main")

    def test_idle_scope_cannot_exceed_containing_fetch_scope(self):
        for field, value in (("wall_ns", 201), ("thread_cpu_ns", 31)):
            row = ordinary_row()
            row["idle_wait_comparison"]["report"][field] = value
            with self.subTest(field=field), self.assertRaises(AssertionError):
                analysis.check_wait(row, "P", "main")


class CohortAndDecisionControls(unittest.TestCase):
    def test_exact_slots_keep_same_binary_and_distinct_phase_flags(self):
        runs = analysis.expected_runs("/explicit/example-ELF")
        self.assertEqual(len(runs), 24)
        self.assertEqual(len({r["id"] for r in runs}), 24)
        self.assertEqual([r["arm"] for r in runs[:6]], ["L", "S", "P", "P", "S", "L"])
        for arm in analysis.ARMS:
            self.assertEqual(sum(r["arm"] == arm for r in runs), 8)
        for i, run in enumerate(runs):
            self.assertEqual(run["argv"][0], "/explicit/example-ELF")
            self.assertEqual("--normal-batch-phase-v1" in run["argv"], i < 18)

    def test_full_original_matrix_and_header_final_order(self):
        events = analysis.expected_events()
        self.assertEqual(len(events), 42)
        self.assertEqual(sum(e[0] == "observation" for e in events), 36)
        self.assertEqual(events[0], ("preregistered_limits", 8 << 20))
        self.assertEqual(events[19:21], [("source_final", 8 << 20, 0), ("source_final", 8 << 20, 1)])
        self.assertEqual(analysis.cases()[:6], [
            ("window_w64", False, 0), ("window_w64", True, 0),
            ("parallel_1_w64", True, 0), ("parallel_1_w64", False, 0),
            ("parallel_2_w64", False, 0), ("parallel_2_w64", True, 0)])

    def test_old_r8_schema_cannot_be_accepted_as_new_r9(self):
        old = [{"schema": "trnm-bep52-ready-scheduled-batch-phase-throughput-owned-v1"}] * 42
        run = analysis.expected_runs("/explicit/example-ELF")[0]
        with self.assertRaises(AssertionError):
            analysis.check_records(old, run, {})

    def test_original_source_owner_caps_are_not_tuned_to_selected_case(self):
        small = analysis.original_policy(8 << 20, 0)
        large = analysis.original_policy(32 << 20, 1)
        self.assertEqual(small["max_connections_per_arm"], 9)
        self.assertEqual(small["source_budget_on"]["max_chunk_loads"], 36)
        self.assertEqual(large["max_connections_per_arm"], 3)
        self.assertEqual(large["source_budget_on"]["max_chunk_loads"], 48)
        self.assertEqual(large["source_budget_on"]["max_thread_cpu_ns"], 10_000_000_000)

    def test_all_parallel_and_primary_ratios_remain_conjunctive(self):
        main = []
        for condition in analysis.CONDITIONS:
            main.append({"condition": list(condition), "primary": condition == analysis.PRIMARY,
                         "combined_ratios": {ratio: {"goodput_mib_s": 1.20, "cpu_ns_per_byte": 1.0}
                                             for ratio in ("P/L", "P/S", "S/L")},
                         "tail_limits": {} if condition[1] == "window_w64" else {
                             name: {"passed": True} for name in ("ready_to_store_start", "ready_to_store_return")}})
        gates = {"primary_goodput_P_over_L_at_least": 1.10,
                 "primary_goodput_P_over_S_at_least": 1.05,
                 "primary_cpu_per_verified_byte_P_over_L_at_most": 1.15,
                 "primary_cpu_per_verified_byte_P_over_S_at_most": 1.15,
                 "each_of_8_parallel_conditions_P_over_L_at_least": 0.95,
                 "each_of_8_parallel_conditions_P_over_S_at_least": 0.95}
        p = {"candidate_advance_gates": gates}
        sensitivity = copy.deepcopy(main)
        self.assertTrue(all(g["passed"] for g in analysis.numeric_gates(main, sensitivity, p).values()))
        nonprimary = next(r for r in main if r["condition"][1] == "parallel_1_w64")
        nonprimary["combined_ratios"]["P/S"]["goodput_mib_s"] = 0.94
        self.assertFalse(all(g["passed"] for g in analysis.numeric_gates(main, sensitivity, p).values()))
        sensitivity[-1]["combined_ratios"]["P/L"]["goodput_mib_s"] = 0.99
        checked = analysis.numeric_gates(main, sensitivity, p)
        self.assertFalse(checked["sensitivity-direction-P/L"]["passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
