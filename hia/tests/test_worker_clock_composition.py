"""Source and evidence-parser controls; synthetic rows are never execution proof.

Actual ELF mutations, original full suites, 25 CLI processes and 52 clock calls
are independently required by qualify_clock_composition's execution path.
"""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_decisions import qualify_clock_composition as composed


def clock_rows():
    rows = []
    for request in composed.clock_observer.vectors():
        if request["mode"] == 1:
            millis = max(0, request["seconds"] * 1000 + request["nanoseconds"] // 1000000)
            observation = {"kind": "value", "millis": str(millis)}
        else:
            observation = {"kind": "panic", "payload": "synthetic parser fixture " + str(request["errno"])}
        rows.append({"request": request, "observation": observation, "clock_gettime_calls": 1,
                     "command_directory": "synthetic-not-executed"})
    return {"status": "PASS", "inputs_unchanged": True, "actual_crate_root_function": "now_ms",
            "observations": rows, "synthetic_parser_fixture": True}


def reference_fixture():
    old = composed.legacy.baseline_rosters()["suites"]
    selected = {name: set(names) for name, names in old.items()}
    selected["trnm-worker-agent"].update(composed.single.ADDED_TESTS | composed.single.RETRY_TESTS
        | composed.single.TRUNCATION_TESTS | composed.single.TERMINAL_TESTS | composed.single.CLOCK_TESTS)
    modes = {}
    for mode in ("default", "selfhost"):
        suites = {}
        for name, names in selected.items():
            names = set(names)
            if mode == "default" and name == "trnm-worker-agent":
                names -= composed.single.ADDED_TESTS
            suites[name] = {"roster": sorted(names), "filtered": False, "execution": {
                "status": "PASS", "complete_roster_executed": True, "passed": len(names),
                "failed": 0, "exit_code": 0, "timed_out": False}}
        modes[mode] = {"status": "PASS", "selected_profiles": {} if mode == "default" else {
            composed.single.PROFILE: "selfhost"}, "strict_clippy": {"status": "PASS"},
            "suites": suites, "clock_observations": clock_rows()}
    report = {"schema": composed.REFERENCE_SCHEMA, "status": "PASS", "source_unchanged": True,
              "native_artifacts_unchanged": True, "clock_inputs_unchanged": True,
              "all_six_full_suites_executed": True, "locked_cargo_commands": True,
              "fmt": {"status": "PASS"}, "commands": [{"exit_code": 0, "timed_out": False}],
              "modes": modes, "synthetic_parser_fixture": True}
    report["clock_comparison"] = composed.clock_observer.compare(modes)
    return report


class WorkerClockCompositionSources(unittest.TestCase):
    def test_retained_fifth_roster_verifier_and_cli_sources_are_unchanged(self):
        old = composed.frozen_inputs()
        self.assertEqual({name: len(names) for name, names in old["suites"].items()},
                         {"trnm-worker-agent": 402, "flush_bounded_runtime": 5, "private_submit_stdio": 5})
        self.assertEqual(composed.FEATURES, ("worker-decisions-candidate", "worker-task-state-candidate"))
        self.assertEqual(composed.PROFILES, {"TRNM_WORKER_DECISIONS_PROFILE": "selfhost",
                                            "TRNM_WORKER_TASK_STATE_PROFILE": "selfhost"})

    def test_reference_structure_retains_the_complete_fifth_roster(self):
        report = reference_fixture()
        actual = composed.reference_rosters(report)
        self.assertEqual(actual, {name: row["roster"]
            for name, row in report["modes"]["selfhost"]["suites"].items()})
        old = composed.legacy.baseline_rosters()["suites"]["trnm-worker-agent"]
        removed = next(name for name in old if name not in composed.single.ADDED_TESTS
                       and name not in composed.single.RETRY_TESTS
                       and name not in composed.single.TRUNCATION_TESTS)
        for mode in report["modes"].values():
            row = mode["suites"]["trnm-worker-agent"]
            row["roster"].remove(removed)
            row["execution"]["passed"] -= 1
        with self.assertRaisesRegex(ValueError, "removed a frozen fifth test"):
            composed.reference_rosters(report)

    def test_reference_refuses_partial_failed_filtered_or_inconsistent_execution(self):
        mutations = (
            lambda r: r.update(status="FAIL"),
            lambda r: r.update(clock_inputs_unchanged=False),
            lambda r: r["commands"][0].update(exit_code=1),
            lambda r: r["commands"][0].update(timed_out=True),
            lambda r: r["fmt"].update(status="FAIL"),
            lambda r: r["modes"]["default"]["strict_clippy"].update(status="FAIL"),
            lambda r: r["modes"]["selfhost"]["selected_profiles"].update(TRNM_WORKER_TASK_STATE_PROFILE="selfhost"),
            lambda r: r["modes"]["selfhost"]["suites"]["trnm-worker-agent"].update(filtered=True),
            lambda r: r["modes"]["default"]["suites"]["trnm-worker-agent"]["execution"].update(passed=1),
            lambda r: r["modes"]["selfhost"]["suites"]["private_submit_stdio"]["execution"].update(
                complete_roster_executed=False),
        )
        for index, change in enumerate(mutations):
            with self.subTest(change=index):
                report = reference_fixture()
                change(report)
                with self.assertRaises(ValueError):
                    composed.reference_rosters(report)

    def test_reference_clock_roster_requires_every_input_and_exact_single_acquisition(self):
        mutations = (
            lambda rows: rows.pop(),
            lambda rows: rows.reverse(),
            lambda rows: rows[0].update(clock_gettime_calls=2),
            lambda rows: rows[0]["observation"].update(millis="different"),
        )
        for index, change in enumerate(mutations):
            with self.subTest(change=index):
                report = reference_fixture()
                change(report["modes"]["selfhost"]["clock_observations"]["observations"])
                with self.assertRaises(ValueError):
                    composed.reference_rosters(report)

    def test_composed_clock_must_equal_both_formal_profiles_for_all_fifty_two_inputs(self):
        actual = clock_rows()
        old = {mode: clock_rows() for mode in ("default", "selfhost")}
        self.assertEqual(composed.compare_clock_reference(actual, old)["actual_composed_cases"], 52)
        mutations = (
            lambda r: r["observations"].pop(),
            lambda r: r["observations"][0].update(clock_gettime_calls=0),
            lambda r: r["observations"][-1]["observation"].update(payload="another panic"),
            lambda r: r["observations"][1]["request"].update(nanoseconds=17),
        )
        for index, change in enumerate(mutations):
            with self.subTest(change=index):
                different = deepcopy(actual)
                change(different)
                with self.assertRaises(ValueError):
                    composed.compare_clock_reference(different, old)


class WorkerClockCompositionCargoEvents(unittest.TestCase):
    """Only the event/file integrity parser is isolated here, using labelled bytes."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="trnm-clock-compose-control-")
        self.addCleanup(self.tmp.cleanup)
        self.target = Path(self.tmp.name).resolve()
        self.out = self.target / "boundary-out"
        self.agent_out = self.target / "agent-out"
        self.out.mkdir()
        self.agent_out.mkdir()
        names = [composed.DECISIONS_LINK_NAME, "libtrnm_worker_task_state_hia.a",
            "libtrnm_worker_clock_hia_" + composed.CLOCK_ARCHIVE["sha256"][:16] + ".a"]
        self.contents = {name: ("synthetic archive parser fixture: " + name).encode() for name in names}
        for name, raw in self.contents.items():
            (self.out / name).write_bytes(raw)
        self.archives = {name: composed.identity(raw) for name, raw in self.contents.items()}
        self.package_ids = {"trnm-worker-agent": "synthetic-agent", "trnm-worker-task-state-boundary": "synthetic-boundary"}
        self.events = [
            {"reason": "build-script-executed", "package_id": "synthetic-agent",
             "cfgs": ["worker_decisions_hia", "worker_task_state_hia", "worker_log_consumer_tests"],
             "out_dir": str(self.agent_out), "linked_libs": [], "linked_paths": []},
            {"reason": "build-script-executed", "package_id": "synthetic-boundary",
             "cfgs": ["worker_decisions_hia", "worker_task_state_hia", "worker_clock_hia"],
             "out_dir": str(self.out), "linked_libs": ["static=" + name[3:-2] for name in names],
             "linked_paths": ["native=" + str(self.out)] * 3},
        ]

    def inspect(self, events=None, archives=None):
        return composed.selection_guard(self.events if events is None else events, self.package_ids,
                                        self.target, self.archives if archives is None else archives)

    def test_exact_three_archives_and_cfgs_are_required_in_actual_package_events(self):
        self.assertEqual(self.inspect()["trnm-worker-task-state-boundary"]["staged_archives"], self.archives)
        mutations = (
            lambda events: events[0]["cfgs"].remove("worker_task_state_hia"),
            lambda events: events[1]["cfgs"].remove("worker_clock_hia"),
            lambda events: events[1]["cfgs"].remove("worker_decisions_hia"),
            lambda events: events[0]["cfgs"].append("worker_clock_hia"),
            lambda events: events.append(deepcopy(events[1])),
            lambda events: events[1]["linked_libs"].pop(),
            lambda events: events[1]["linked_libs"].append("static=undeclared"),
            lambda events: events[1]["linked_paths"].append("native=/elsewhere"),
            lambda events: events[0]["linked_libs"].append("static=undeclared"),
        )
        for index, change in enumerate(mutations):
            with self.subTest(change=index):
                events = deepcopy(self.events)
                change(events)
                with self.assertRaises(ValueError):
                    self.inspect(events)

    def test_decisions_refuses_legacy_or_another_identity_link_name(self):
        actual = "libtrnm_worker_decisions_hia_6a2b9f3411ebfd74.a"
        self.assertEqual(composed.DECISIONS_LINK_NAME, actual)
        for wrong in ("libtrnm_worker_decisions_hia.a",
                      "libtrnm_worker_decisions_hia_0000000000000000.a"):
            with self.subTest(wrong=wrong):
                declarations = dict(self.archives)
                declarations[wrong] = declarations.pop(actual)
                with self.assertRaisesRegex(ValueError, "archive declaration roster"):
                    self.inspect(archives=declarations)
                events = deepcopy(self.events)
                links = events[1]["linked_libs"]
                links[links.index("static=" + actual[3:-2])] = "static=" + wrong[3:-2]
                with self.assertRaisesRegex(ValueError, "three declared archives"):
                    self.inspect(events)

    def test_clock_cannot_be_omitted_from_the_declared_archive_set(self):
        only_pure_and_state = {name: value for name, value in self.archives.items() if "worker_clock" not in name}
        with self.assertRaisesRegex(ValueError, "archive declaration roster"):
            self.inspect(archives=only_pure_and_state)

    def test_staged_archive_bytes_and_private_output_path_are_bound(self):
        name = next(name for name in self.archives if "worker_clock" in name)
        (self.out / name).write_bytes(self.contents[name] + b"changed")
        with self.assertRaisesRegex(ValueError, "archives differ"):
            self.inspect()
        (self.out / name).write_bytes(self.contents[name])
        events = deepcopy(self.events)
        events[1]["out_dir"] = str(self.target.parent)
        with self.assertRaisesRegex(ValueError, "escaped"):
            self.inspect(events)


if __name__ == "__main__":
    unittest.main()
