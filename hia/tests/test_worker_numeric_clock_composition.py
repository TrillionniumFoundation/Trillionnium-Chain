"""Source and evidence-parser controls; synthetic rows are never execution proof.

Actual ELF mutations, original full suites, 25 CLI processes and 52 clock calls
are independently required by qualify_clock_composition_v2's execution path.
"""
import ast
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_decisions import qualify_clock_composition_v2 as composed
from hia.platform.worker_decisions import qualify_clock_composition as retained_verifier
from hia.tests import worker_clock_composition_context as original
from hia.tools import component_partition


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
        | composed.single.TRUNCATION_TESTS | composed.single.TERMINAL_TESTS | composed.single.CLOCK_TESTS
        | composed.single.NUMERIC_TESTS | composed.single.JOURNAL_TESTS)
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
              "modes": modes, "synthetic_parser_fixture": True,
              "numeric_comparisons_in_both_profiles": sorted(composed.single.NUMERIC_TESTS),
              "journal_directory_sync_tests_in_both_profiles": sorted(composed.single.JOURNAL_TESTS),
              "complete_original_worker_journal": composed.single.journal_binding()}
    report["clock_comparison"] = composed.clock_observer.compare(modes)
    return report


class WorkerNumericClockCompositionSources(unittest.TestCase):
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


    def test_retained_eighth_verifier_refuses_the_current_numeric_profile(self):
        self.assertEqual(composed.identity(Path(retained_verifier.__file__).read_bytes()),
                         original.ORIGINAL_VERIFIER_IDENTITY)
        with self.assertRaisesRegex(ValueError, "exact seven pure decision owners"):
            retained_verifier.frozen_inputs()
        with self.assertRaisesRegex(ValueError, "complete actual published clock qualification"):
            retained_verifier.reference_rosters(reference_fixture())

    def test_all_three_actual_numeric_comparisons_are_required_in_both_profiles(self):
        self.assertEqual(len(composed.single.NUMERIC_TESTS), 3)
        report = reference_fixture()
        missing = sorted(composed.single.NUMERIC_TESTS)[0]
        for mode in report["modes"].values():
            row = mode["suites"]["trnm-worker-agent"]
            row["roster"].remove(missing)
            row["execution"]["passed"] -= 1
        with self.assertRaisesRegex(ValueError, "numeric configuration comparisons are missing"):
            composed.reference_rosters(report)
        report = reference_fixture()
        report["numeric_comparisons_in_both_profiles"].pop()
        with self.assertRaisesRegex(ValueError, "omitted an actual numeric"):
            composed.reference_rosters(report)


    def test_all_three_directory_sync_regressions_are_required_in_both_profiles(self):
        self.assertEqual(len(composed.single.JOURNAL_TESTS), 3)
        for missing in sorted(composed.single.JOURNAL_TESTS):
            with self.subTest(missing=missing):
                report = reference_fixture()
                for mode in report["modes"].values():
                    row = mode["suites"]["trnm-worker-agent"]
                    row["roster"].remove(missing)
                    row["execution"]["passed"] -= 1
                with self.assertRaisesRegex(ValueError, "task identity directory sync regressions are missing"):
                    composed.reference_rosters(report)
        report = reference_fixture()
        report["journal_directory_sync_tests_in_both_profiles"].pop()
        with self.assertRaisesRegex(ValueError, "omitted an actual task identity directory sync"):
            composed.reference_rosters(report)

    def test_reference_requires_the_exact_current_and_original_journal_binding(self):
        mutations = (
            lambda b: b["input"].update(sha256="0" * 64),
            lambda b: b["original"].update(sha256="0" * 64),
            lambda b: b["reader"].update(sha256="0" * 64),
            lambda b: b["unchanged_prefix"].update(sha256="0" * 64),
            lambda b: b.update(projection_applied=False),
            lambda b: b.update(only_declared_complete_source_versions=False),
        )
        for index, mutate in enumerate(mutations):
            with self.subTest(change=index):
                report = reference_fixture()
                mutate(report["complete_original_worker_journal"])
                with self.assertRaisesRegex(ValueError, "journal current/original source binding differs"):
                    composed.reference_rosters(report)
        report = reference_fixture()
        del report["complete_original_worker_journal"]
        with self.assertRaisesRegex(ValueError, "journal current/original source binding differs"):
            composed.reference_rosters(report)

    def test_both_native_source_maps_bind_the_journal_and_exact_projection_reader(self):
        composed.native.pinned_toolchain()
        binding = composed.single.journal_binding()
        self.assertTrue(binding["projection_applied"])
        for source_map in (composed.native.source_map(), composed.clock_native.source_map()):
            for field in ("input", "reader"):
                row = binding[field]
                self.assertEqual(source_map[row["path"]],
                                 {key: row[key] for key in ("bytes", "sha256")})


class WorkerNumericClockCompositionCargoEvents(unittest.TestCase):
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
        actual = "libtrnm_worker_decisions_hia_498786a57ffe7652.a"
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


class WorkerClockCompositionContextControls(unittest.TestCase):
    def test_original_entry_preserves_the_two_classes_and_all_nine_method_ids(self):
        tree = ast.parse((composed.ROOT / original.ORIGINAL_TEST).read_bytes())
        classes = {node.name: tuple(child.name for child in node.body
                       if isinstance(child, ast.FunctionDef) and child.name.startswith("test_"))
                   for node in tree.body if isinstance(node, ast.ClassDef)}
        self.assertEqual(classes, original.CASES)
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                for method in node.body:
                    if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"):
                        self.assertEqual(len(method.body), 1)
                        self.assertEqual(ast.unparse(method.body[0]), "original.run_retained_case(self.id())")

    def test_retained_result_requires_one_exact_original_case_and_no_skip(self):
        case = original.CASE_IDS[0]
        method = case.rsplit(".", 1)[1]
        raw = (method + " (" + case + ") ... ok\n\n"
               "----------------------------------------------------------------------\n"
               "Ran 1 test in 0.123s\n\nOK\n").encode()
        self.assertEqual(original.validate_case_result(case, b"", raw, 0)["tests_run"], 1)
        changes = (
            (raw.replace(b"Ran 1 test", b"Ran 2 tests"), 0, False),
            (raw.replace(b"... ok", b"... skipped 'not executed'"), 0, False),
            (raw.replace(case.encode(), original.CASE_IDS[1].encode()), 0, False),
            (raw + b"unexpected success\n", 0, False),
            (raw, 1, False), (raw, 0, True),
        )
        for data, code, timed_out in changes:
            with self.subTest(code=code, timed_out=timed_out, stderr=data):
                with self.assertRaises(ValueError):
                    original.validate_case_result(case, b"", data, code, timed_out)
        with self.assertRaisesRegex(ValueError, "Unknown retained"):
            original.validate_case_result(case + "_different", b"", raw, 0)

    def test_changed_published_artifacts_are_refused_before_source_extraction(self):
        with tempfile.TemporaryDirectory(prefix="trnm-clock-context-artifacts-") as tmp:
            root = Path(tmp).resolve()
            folder = root / original.PACKAGE
            folder.mkdir(parents=True)
            for name in original.ARTIFACTS:
                (folder / name).write_bytes(b"synthetic changed publication")
            with self.assertRaisesRegex(ValueError, "artifact identity differs"):
                original.package_inputs(root)
            self.assertFalse((root / "chain").exists())

    def test_source_verification_refuses_bytes_modes_unrecorded_paths_and_aliases(self):
        with tempfile.TemporaryDirectory(prefix="trnm-clock-context-source-") as tmp:
            root = Path(tmp).resolve() / "chain"
            root.mkdir()
            path = root / "source.py"
            raw = b"retained source fixture\n"
            path.write_bytes(raw)
            path.chmod(0o444)
            root.chmod(0o555)
            expected = {"source.py": {**original.identity(raw), "mode": 0o444}}
            before = original.verify_sources(root, expected)
            self.assertEqual(before, original.verify_sources(root, expected))
            path.chmod(0o644)
            with self.assertRaisesRegex(ValueError, "snapshot changed"):
                original.verify_sources(root, expected)
            path.write_bytes(raw + b"changed")
            path.chmod(0o444)
            with self.assertRaisesRegex(ValueError, "snapshot changed"):
                original.verify_sources(root, expected)
            path.chmod(0o644)
            path.write_bytes(raw)
            path.chmod(0o444)
            root.chmod(0o755)
            extra = root / "unrecorded"
            extra.mkdir()
            extra.chmod(0o555)
            root.chmod(0o555)
            with self.assertRaisesRegex(ValueError, "unrecorded path"):
                original.verify_sources(root, expected)
            root.chmod(0o755)
            extra.rmdir()
            alias = root / "alias.py"
            os.link(path, alias)
            root.chmod(0o555)
            with self.assertRaisesRegex(ValueError, "aliased"):
                original.verify_sources(root, expected)
            root.chmod(0o755)
            alias.unlink()
            path.chmod(0o644)

    def test_current_and_retained_test_ids_belong_to_the_actual_worker_partition(self):
        plan = component_partition.source_bound_plan(composed.ROOT, None)
        loader = unittest.defaultTestLoader
        ids = list(original.CASE_IDS)
        for cls in (WorkerNumericClockCompositionSources, WorkerNumericClockCompositionCargoEvents,
                    WorkerClockCompositionContextControls):
            ids.extend(__name__ + "." + cls.__name__ + "." + name
                       for name in loader.getTestCaseNames(cls))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual({component_partition.group_for(case, plan) for case in ids}, {"general-worker"})


if __name__ == "__main__":
    unittest.main()
