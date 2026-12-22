"""Independent validator controls; synthetic fixtures are never execution proof.

No Cargo, compiler, Worker executable or qualification run is started here.
Temporary Git objects and labelled archive bytes exercise provenance parsers;
the complete composition driver separately requires actual runtime evidence.
"""
from copy import deepcopy
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zlib

from hia.platform.worker_decisions import qualify_clock_composition_v3 as composed


REFERENCE_SCHEMA = "trnm.worker-decisions-complete-retry-markdown-audit-consumer-qualification.v5"
FEATURES = ("worker-decisions-candidate", "worker-task-state-candidate")
POLICY = "trnm_worker_adapter_retry_policy_hia_v1"
DECISION_SYMBOLS = (
    "trnm_worker_model_output_hia_v1",
    "trnm_worker_assigned_eligibility_hia_v1",
    POLICY,
    "trnm_worker_workflow_templates_hia_v1",
    "trnm_worker_adapter_error_truncate_hia_v2",
    "trnm_worker_ack_flush_verdict_hia_v1",
    "trnm_worker_adapter_terminal_strip_hia_v1",
    "trnm_worker_adapter_retry_config_hia_v2",
    "trnm_worker_adapter_attempt_transition_hia_v1",
    "trnm_worker_audit_reputation_hia_v1",
    "trnm_worker_llm_attempt_transition_hia_v1",
    "trnm_worker_audit_table_tokens_hia_v1",
    "trnm_worker_audit_cell_fragment_hia_v1",
    "trnm_worker_audit_reputation_fragment_hia_v1",
)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def decision_rows():
    return [{"symbol": symbol, "code": identity(("synthetic parser owner " + symbol).encode())}
            for symbol in DECISION_SYMBOLS]


def clock_rows():
    observations = []
    for request in composed.clock_observer.vectors():
        value = ({"kind": "value", "millis": str(max(
            0, request["seconds"] * 1000 + request["nanoseconds"] // 1000000))}
            if request["mode"] == 1 else
            {"kind": "panic", "payload": "synthetic parser panic " + str(request["errno"])})
        observations.append({"request": request, "observation": value,
                             "clock_gettime_calls": 1, "command_directory": "synthetic-not-executed"})
    return {"status": "PASS", "inputs_unchanged": True, "actual_crate_root_function": "now_ms",
            "observations": observations, "synthetic_parser_fixture": True}


def audit_metadata(mode):
    counts = {"mixed": (193, 184), "all-excluded": (9, 0), "empty": (0, 0), "oversized": (4, 3)}
    scenarios = {name: {"input_records": total, "selected_records": selected}
                 for name, (total, selected) in counts.items()}
    scenarios["oversized"]["oversized"] = {"maximum_selected_text_cell_bytes": (1 << 20) + 9,
                                           "markdown_bytes": (2 << 20) + 9,
                                           "header_occurrences": 1}
    worker = identity(b"synthetic Worker identity; never executed")
    return {"schema": "trnm.worker-decisions-audit-cli.v2", "mode": mode, "invocations": 8,
            "worker_before": worker, "worker_after": deepcopy(worker), "scenarios": scenarios}


def control_cases():
    return ({"ordinary-missing-" + symbol for symbol in DECISION_SYMBOLS if symbol != POLICY}
            | {"ordinary-complete-markdown-text-drift-" + symbol for symbol in DECISION_SYMBOLS[-3:]}
            | {"unit-test-missing-retained-policy", "ordinary-complete-llm-text-drift",
               "optional-retained-policy-text-drift", "ordinary-executable-mapping-drift",
               "default-forbids-" + POLICY,
               "default-forbids-trnm_worker_llm_attempt_transition_hia_v1", "unknown-artifact-role"})


def reference_fixture():
    frozen = json.loads((Path(composed.__file__).parent / "composition_five_entry_roster.json").read_bytes())
    groups = {
        "retry_comparisons_in_both_profiles": composed.single.RETRY_TESTS,
        "diagnostic_comparisons_in_both_profiles": composed.single.TRUNCATION_TESTS,
        "terminal_comparisons_in_both_profiles": composed.single.TERMINAL_TESTS,
        "clock_comparisons_in_both_profiles": composed.single.CLOCK_TESTS,
        "numeric_comparisons_in_both_profiles": composed.single.NUMERIC_TESTS,
        "journal_directory_sync_tests_in_both_profiles": composed.single.JOURNAL_TESTS,
    }
    selected = {name: set(names) for name, names in frozen["suites"].items()}
    selected["trnm-worker-agent"].update(composed.single.ADDED_TESTS, *groups.values())
    modes = {}
    for mode in ("default", "selfhost"):
        suites = {}
        for name, values in selected.items():
            names = values - composed.single.ADDED_TESTS if mode == "default" else values
            suites[name] = {"roster": sorted(names), "filtered": False, "execution": {
                "status": "PASS", "complete_roster_executed": True, "passed": len(names),
                "failed": 0, "exit_code": 0, "timed_out": False}}
        modes[mode] = {"status": "PASS", "selected_profiles": {} if mode == "default" else {
            "TRNM_WORKER_DECISIONS_PROFILE": "selfhost"}, "strict_clippy": {"status": "PASS"},
            "suites": suites, "clock_observations": clock_rows(),
            "audit_cli_observations": audit_metadata(mode)}
    report = {"schema": REFERENCE_SCHEMA, "status": "PASS", "source_unchanged": True,
              "native_artifacts_unchanged": True, "clock_inputs_unchanged": True,
              "all_six_full_suites_executed": True, "locked_cargo_commands": True,
              "fmt": {"status": "PASS"}, "commands": [{"exit_code": 0, "timed_out": False}],
              "modes": modes, "synthetic_parser_fixture": True,
              "selected_added_tests": sorted(composed.single.ADDED_TESTS),
              "complete_original_worker_journal": composed.single.journal_binding(),
              "entry_role_controls": {"schema": "trnm.worker-decisions-entry-roles.v2", "status": "PASS",
                  "inputs_unchanged": True, "mutated_images_executed": False,
                  "refusals": [{"case": case, "status": "PASS"} for case in sorted(control_cases())]}}
    report.update({field: sorted(names) for field, names in groups.items()})
    report["clock_comparison"] = composed.clock_observer.compare(modes)
    return report


class TemporaryGitObjects:
    """A disposable object database; no staging or Git commit command is used."""
    def __init__(self, root):
        self.root = root
        subprocess.run(["git", "init", "--quiet", str(root)], check=True,
                       capture_output=True, timeout=10)

    def object(self, kind, content):
        raw = kind.encode() + b" " + str(len(content)).encode() + b"\0" + content
        oid = sha1(raw, usedforsecurity=False).hexdigest()
        path = self.root / ".git" / "objects" / oid[:2] / oid[2:]
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(zlib.compress(raw))
        return oid

    def snapshot(self, contents, *, mode=b"100644"):
        blob = self.object("blob", contents)
        tree = self.object("tree", mode + b" source.txt\0" + bytes.fromhex(blob))
        body = ("tree " + tree + "\nauthor Parser Fixture <fixture@localhost> 0 +0000\n"
                "committer Parser Fixture <fixture@localhost> 0 +0000\n\n"
                "Synthetic provenance parser fixture, never publication evidence.\n").encode()
        return self.object("commit", body), blob, tree


class CompleteClockFormalReference(unittest.TestCase):
    def test_only_complete_v5_formal_observations_supply_the_selected_rosters(self):
        report = reference_fixture()
        self.assertEqual(composed.REFERENCE_SCHEMA, REFERENCE_SCHEMA)
        self.assertEqual(len(report["selected_added_tests"]), 13)
        self.assertEqual(len(control_cases()), 23)
        self.assertEqual(composed.reference_rosters(report), {
            name: row["roster"] for name, row in report["modes"]["selfhost"]["suites"].items()})
        edits = (
            lambda row: row.update(schema=REFERENCE_SCHEMA.replace(".v5", ".v4")),
            lambda row: row.update(status="FAIL"),
            lambda row: row.update(source_unchanged=False),
            lambda row: row.update(all_six_full_suites_executed=False),
            lambda row: row["commands"][0].update(exit_code=1),
            lambda row: row["commands"][0].update(timed_out=True),
            lambda row: row["modes"]["default"]["strict_clippy"].update(status="FAIL"),
            lambda row: row["modes"]["selfhost"]["selected_profiles"].update(
                TRNM_WORKER_TASK_STATE_PROFILE="selfhost"),
            lambda row: row["modes"]["selfhost"]["suites"]["trnm-worker-agent"].update(filtered=True),
            lambda row: row["selected_added_tests"].pop(),
        )
        for index, edit in enumerate(edits):
            changed = deepcopy(report)
            edit(changed)
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                composed.reference_rosters(changed)

    def test_consistently_reduced_rosters_cannot_hide_removed_retained_tests(self):
        report = reference_fixture()
        protected = set(report["selected_added_tests"])
        for key, value in report.items():
            if key.endswith("_in_both_profiles"):
                protected.update(value)
        for name in ("trnm-worker-agent", "flush_bounded_runtime", "private_submit_stdio"):
            changed = deepcopy(report)
            baseline = changed["modes"]["default"]["suites"][name]["roster"]
            removed = next(case for case in baseline if case not in protected)
            for mode in changed["modes"].values():
                row = mode["suites"][name]
                row["roster"].remove(removed)
                row["execution"]["passed"] -= 1
            with self.subTest(suite=name), self.assertRaisesRegex(ValueError, "removed a frozen fifth test"):
                composed.reference_rosters(changed)


    def test_formal_clock_audit_and_artifact_control_rosters_cannot_be_reduced(self):
        report = reference_fixture()
        edits = (
            lambda row: row["modes"]["default"]["clock_observations"]["observations"].pop(),
            lambda row: row["modes"]["selfhost"]["clock_observations"]["observations"][0].update(
                clock_gettime_calls=2),
            lambda row: row["modes"]["selfhost"]["audit_cli_observations"].update(invocations=6),
            lambda row: row["modes"]["default"]["audit_cli_observations"]["scenarios"].pop("oversized"),
            lambda row: row["modes"]["selfhost"]["audit_cli_observations"]["scenarios"]["oversized"][
                "oversized"].update(header_occurrences=2),
            lambda row: row["entry_role_controls"]["refusals"].pop(),
            lambda row: row["entry_role_controls"]["refusals"][0].update(case="unrelated-control"),
            lambda row: row["entry_role_controls"]["refusals"][0].update(status="FAIL"),
            lambda row: row["entry_role_controls"].update(mutated_images_executed=True),
        )
        for index, edit in enumerate(edits):
            changed = deepcopy(report)
            edit(changed)
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                composed.reference_rosters(changed)
        for key in report:
            if key.endswith("_in_both_profiles"):
                changed = deepcopy(report)
                changed[key].pop()
                with self.subTest(comparison=key), self.assertRaises(ValueError):
                    composed.reference_rosters(changed)

    def test_composed_clock_compares_every_request_and_observation_to_both_profiles(self):
        actual = clock_rows()
        formal = {mode: clock_rows() for mode in ("default", "selfhost")}
        self.assertEqual(composed.compare_clock_reference(actual, formal)["actual_composed_cases"], 52)
        edits = (
            lambda row: row["observations"].pop(),
            lambda row: row["observations"].reverse(),
            lambda row: row["observations"][0].update(clock_gettime_calls=0),
            lambda row: row["observations"][-1]["observation"].update(payload="different panic"),
        )
        for edit in edits:
            changed = deepcopy(actual)
            edit(changed)
            with self.assertRaises(ValueError):
                composed.compare_clock_reference(changed, formal)
        changed = deepcopy(formal)
        changed["default"]["observations"][0]["observation"]["millis"] = "different value"
        with self.assertRaises(ValueError):
            composed.compare_clock_reference(actual, changed)


class CompleteClockSourceBindings(unittest.TestCase):
    def test_exact_before_after_current_and_committed_closures_are_required(self):
        good = {"src/owner.rs": identity(b"original source\n"),
                "Cargo.lock": identity(b"locked fixture\n")}
        composed.validate_source_bindings(good, deepcopy(good), deepcopy(good), deepcopy(good),
                                          required=("src/owner.rs", "Cargo.lock"))
        for slot in range(4):
            for mutation in ("changed", "omitted", "added"):
                rows = [deepcopy(good) for _ in range(4)]
                if mutation == "changed":
                    rows[slot]["src/owner.rs"] = identity(b"altered source\n")
                elif mutation == "omitted":
                    rows[slot].pop("src/owner.rs")
                else:
                    rows[slot]["unrecorded.rs"] = identity(b"extra\n")
                with self.subTest(slot=slot, mutation=mutation), self.assertRaises(ValueError):
                    composed.validate_source_bindings(*rows, required=("src/owner.rs", "Cargo.lock"))

    def test_matching_reduced_or_noncanonical_maps_do_not_certify_sources(self):
        item = identity(b"source fixture")
        for bad in ({}, {"Cargo.lock": item}, {"/source.rs": item}, {"../source.rs": item},
                    {"src/../source.rs": item}, {"src//source.rs": item}, {"./source.rs": item}):
            with self.subTest(names=list(bad)), self.assertRaises(ValueError):
                composed.validate_source_bindings(bad, bad, bad, bad, required=("source.rs",))
        for bad_name in ("/source.rs", "../source.rs", "src/../source.rs", "src//source.rs", "./source.rs"):
            bad = {bad_name: item}
            with self.subTest(canonical_name=bad_name), self.assertRaises(ValueError):
                composed.validate_source_bindings(bad, bad, bad, bad)


    def test_real_git_blob_identity_is_bound_to_the_exact_commit(self):
        with tempfile.TemporaryDirectory(prefix="trnm-v3-git-parser-") as directory:
            repo = TemporaryGitObjects(Path(directory))
            source = b"original committed source\n"
            commit, blob, tree = repo.snapshot(source)
            changed_commit, _, _ = repo.snapshot(b"different committed source\n")
            expected = {"source.txt": identity(source)}
            actual = composed.git_source_identities(repo.root, commit, tuple(expected))
            self.assertEqual(actual, expected)
            changed = composed.git_source_identities(repo.root, changed_commit, tuple(expected))
            self.assertNotEqual(changed, expected)
            with self.assertRaises(ValueError):
                composed.validate_source_bindings(expected, expected, expected, changed)
            for invalid in ("HEAD", commit[:12], commit.upper(), "0" * 40, blob, tree):
                with self.subTest(commit=invalid), self.assertRaises(ValueError):
                    composed.git_source_identities(repo.root, invalid, tuple(expected))

    def test_git_replace_refs_and_symlink_blob_modes_cannot_change_source_identity(self):
        with tempfile.TemporaryDirectory(prefix="trnm-v3-git-mode-") as directory:
            repo = TemporaryGitObjects(Path(directory))
            source = b"immutable source\n"
            commit, _, _ = repo.snapshot(source)
            replaced, _, _ = repo.snapshot(b"replacement source\n")
            replace = repo.root / ".git" / "refs" / "replace" / commit
            replace.parent.mkdir(parents=True)
            replace.write_text(replaced + "\n")
            self.assertEqual(composed.git_source_identities(repo.root, commit, ("source.txt",)),
                             {"source.txt": identity(source)})
            linked, _, _ = repo.snapshot(b"target.txt", mode=b"120000")
            with self.assertRaises(ValueError):
                composed.git_source_identities(repo.root, linked, ("source.txt",))


def archive_fixture():
    directory = composed.native.BOUNDARY / "native"
    decisions = json.loads((directory / composed.native.PUBLICATION[0]).read_bytes())
    clock = json.loads((directory / composed.clock_native.PUBLICATION[0]).read_bytes())
    native_inputs = {name: identity((directory / name).read_bytes())
                     for name in composed.native.PUBLICATION}
    native_inputs["libtrnm_worker_decisions_hia.a"] = deepcopy(decisions["archive"])
    native_inputs.update({row["object_name"]: deepcopy(row["object"]) for row in decisions["objects"]})
    clock_inputs = {name: identity((directory / name).read_bytes())
                    for name in composed.clock_native.PUBLICATION}
    clock_inputs[composed.clock_native.ARCHIVE_NAME] = deepcopy(clock["archive"])
    clock_inputs["owner/build.json"] = deepcopy(clock["owner_build"])
    clock_inputs.update({row["object_name"]: deepcopy(row["object"]) for row in clock["objects"]})
    sources = deepcopy(decisions["sources"])
    for name, row in clock["sources"].items():
        if name in sources and sources[name] != row:
            raise AssertionError("Published parser fixture source maps disagree: " + name)
        sources[name] = deepcopy(row)
    for publication, inputs in ((composed.native.PUBLICATION, native_inputs),
                                (composed.clock_native.PUBLICATION, clock_inputs)):
        for name in publication:
            sources[(directory / name).relative_to(composed.ROOT).as_posix()] = deepcopy(inputs[name])
    return [decisions, native_inputs, deepcopy(native_inputs), clock,
            clock_inputs, deepcopy(clock_inputs), sources]


class CompleteClockArchiveBindings(unittest.TestCase):
    def test_current_publication_cross_binds_all_fourteen_members_and_clock_sources(self):
        fixture = archive_fixture()
        self.assertEqual(len(fixture[0]["objects"]), 14)
        self.assertEqual({row["symbol"] for row in fixture[0]["objects"]}, set(DECISION_SYMBOLS))
        observed = composed.validate_archive_bindings(*fixture)
        self.assertEqual(observed["decisions_archive"], fixture[0]["archive"])
        self.assertEqual(observed["clock_archive"], fixture[3]["archive"])


    def test_missing_policy_changed_archives_and_unbound_publications_are_rejected(self):
        original = archive_fixture()
        edits = (
            lambda rows: rows[0]["objects"].pop(2),
            lambda rows: rows[1].pop("adapter_retry_policy.o"),
            lambda rows: rows[2].update({"libtrnm_worker_decisions_hia.a": identity(b"changed archive")}),
            lambda rows: rows[1].update({"unrecorded.o": identity(b"extra object")}),
            lambda rows: rows[0].update(archive=identity(b"different manifest archive")),
            lambda rows: rows[3]["objects"].pop(),
            lambda rows: rows[4].update({composed.clock_native.ARCHIVE_NAME: identity(b"changed clock")}),
            lambda rows: rows[5].update({"owner/build.json": identity(b"changed owner receipt")}),
            lambda rows: rows[6].pop(next(iter(rows[0]["sources"]))),
            lambda rows: rows[6].pop((composed.native.BOUNDARY / "native" /
                                      composed.native.PUBLICATION[2]).relative_to(composed.ROOT).as_posix()),
        )
        for index, edit in enumerate(edits):
            changed = deepcopy(original)
            edit(changed)
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                composed.validate_archive_bindings(*changed)
        changed = deepcopy(original)
        changed[0]["objects"] = [row for row in changed[0]["objects"] if row["symbol"] != POLICY]
        for rows in (changed[1], changed[2]):
            rows.pop("adapter_retry_policy.o")
        with self.assertRaisesRegex(ValueError, "fourteen exact archive owners"):
            composed.validate_archive_bindings(*changed)


class CompleteClockArtifactRoles(unittest.TestCase):
    def test_ordinary_thirteen_and_unit_fourteen_have_distinct_policy_requirements(self):
        self.assertEqual(len(DECISION_SYMBOLS), 14)
        self.assertEqual(set(DECISION_SYMBOLS), {row[2] for row in composed.native.ENTRIES})
        full = decision_rows()
        ordinary = [row for row in full if row["symbol"] != POLICY]
        self.assertEqual(len(ordinary), 13)
        composed.validate_decision_roster(ordinary, artifact_role="ordinary")
        composed.validate_decision_roster(full, artifact_role="ordinary")
        composed.validate_decision_roster(full, artifact_role="unit-test")
        with self.assertRaises(ValueError):
            composed.validate_decision_roster(ordinary, artifact_role="unit-test")
        with self.assertRaises(ValueError):
            composed.validate_decision_roster(full, artifact_role="integration")

    def test_each_required_owner_unknown_symbols_and_duplicates_are_rejected(self):
        full = decision_rows()
        for missing in DECISION_SYMBOLS:
            rows = [row for row in full if row["symbol"] != missing]
            with self.subTest(missing=missing, role="unit-test"), self.assertRaises(ValueError):
                composed.validate_decision_roster(rows, artifact_role="unit-test")
            if missing != POLICY:
                with self.subTest(missing=missing, role="ordinary"), self.assertRaises(ValueError):
                    composed.validate_decision_roster(rows, artifact_role="ordinary")
        for rows in (full + [deepcopy(full[0])],
                     full + [{"symbol": "undeclared_owner", "code": identity(b"extra")}]):
            with self.assertRaises(ValueError):
                composed.validate_decision_roster(rows, artifact_role="ordinary")


class CompleteClockCargoEvidence(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-v3-cargo-parser-")
        self.addCleanup(temporary.cleanup)
        self.target = Path(temporary.name).resolve()
        self.out = self.target / "boundary-out"
        self.agent_out = self.target / "agent-out"
        self.out.mkdir()
        self.agent_out.mkdir()
        raw = {"decisions": b"synthetic archive parser fixture: fourteen decisions",
               "state": b"synthetic archive parser fixture: one state",
               "clock": b"synthetic archive parser fixture: two clock owners"}
        names = {
            "decisions": "libtrnm_worker_decisions_hia_" + identity(raw["decisions"])["sha256"][:16] + ".a",
            "state": "libtrnm_worker_task_state_hia.a",
            "clock": "libtrnm_worker_clock_hia_" + identity(raw["clock"])["sha256"][:16] + ".a",
        }
        self.contents = {names[role]: value for role, value in raw.items()}
        self.archives = {name: identity(value) for name, value in self.contents.items()}
        for name, value in self.contents.items():
            (self.out / name).write_bytes(value)
        self.package_ids = {"trnm-worker-agent": "synthetic-agent",
                            "trnm-worker-task-state-boundary": "synthetic-boundary"}
        self.events = [
            {"reason": "build-script-executed", "package_id": "synthetic-agent",
             "cfgs": ["worker_decisions_hia", "worker_task_state_hia", "worker_log_consumer_tests"],
             "out_dir": str(self.agent_out), "linked_libs": [], "linked_paths": []},
            {"reason": "build-script-executed", "package_id": "synthetic-boundary",
             "cfgs": ["worker_decisions_hia", "worker_task_state_hia", "worker_clock_hia"],
             "out_dir": str(self.out),
             "linked_libs": ["static=" + name[3:-2] for name in self.archives],
             "linked_paths": ["native=" + str(self.out)] * 3},
        ]

    def inspect(self, events=None, archives=None):
        return composed.selection_guard(self.events if events is None else events, self.package_ids,
                                        self.target, self.archives if archives is None else archives)

    def test_all_owner_cfgs_and_only_the_three_bound_archives_are_required(self):
        observed = self.inspect()
        self.assertEqual(observed["trnm-worker-task-state-boundary"]["staged_archives"], self.archives)
        for row_index, row in enumerate(self.events):
            for cfg in row["cfgs"]:
                events = deepcopy(self.events)
                events[row_index]["cfgs"].remove(cfg)
                with self.subTest(package=row_index, missing=cfg), self.assertRaises(ValueError):
                    self.inspect(events)
        for remove in self.archives:
            declarations = {name: value for name, value in self.archives.items() if name != remove}
            with self.subTest(missing_archive=remove), self.assertRaises(ValueError):
                self.inspect(archives=declarations)
        for edit in (
            lambda rows: rows.append(deepcopy(rows[1])),
            lambda rows: rows[1]["linked_libs"].pop(),
            lambda rows: rows[1]["linked_libs"].append("static=unreviewed"),
            lambda rows: rows[1]["linked_paths"].append("native=/elsewhere"),
            lambda rows: rows[0]["linked_libs"].append("static=unreviewed"),
        ):
            events = deepcopy(self.events)
            edit(events)
            with self.assertRaises(ValueError):
                self.inspect(events)


    def test_existing_staged_archive_tampering_and_wrong_content_names_are_rejected(self):
        for name, raw in self.contents.items():
            (self.out / name).write_bytes(raw + b" changed after staging")
            with self.subTest(tampered=name), self.assertRaises(ValueError):
                self.inspect()
            (self.out / name).write_bytes(raw)
        for prefix in ("libtrnm_worker_decisions_hia_", "libtrnm_worker_clock_hia_"):
            name = next(name for name in self.archives if name.startswith(prefix))
            for wrong in (prefix + "0" * 16 + ".a", prefix.rstrip("_") + ".a"):
                declarations = dict(self.archives)
                declarations[wrong] = declarations.pop(name)
                with self.subTest(wrong_name=wrong), self.assertRaises(ValueError):
                    self.inspect(archives=declarations)
        outside = deepcopy(self.events)
        outside[1]["out_dir"] = str(self.target.parent)
        with self.assertRaises(ValueError):
            self.inspect(outside)

    def artifact(self, *, tests=False, name="trnm-worker-agent"):
        binary = self.target / (name + ("-test" if tests else "-dev"))
        binary.write_bytes(b"synthetic metadata fixture; never executable")
        source = composed.AGENT / ("src/main.rs" if name == "trnm-worker-agent"
                                   else "tests/" + name + ".rs")
        return {"reason": "compiler-artifact", "package_id": "synthetic-agent",
                "manifest_path": str(composed.AGENT / "Cargo.toml"),
                "profile": {"test": tests}, "features": list(FEATURES),
                "target": {"name": name, "src_path": str(source),
                           "kind": ["bin"] if name == "trnm-worker-agent" else ["test"]},
                "executable": str(binary)}

    def test_compiler_artifact_requires_both_features_and_actual_target_role(self):
        self.assertEqual(tuple(composed.FEATURES), FEATURES)
        for tests, name in ((False, "trnm-worker-agent"), (True, "trnm-worker-agent"),
                            (True, "flush_bounded_runtime"), (True, "private_submit_stdio")):
            event = self.artifact(tests=tests, name=name)
            composed.artifact_guard(event, tests=tests, target=self.target)
            mutations = (
                lambda row: row["features"].pop(),
                lambda row: row["features"].append("undeclared-feature"),
                lambda row: row["features"].append(row["features"][0]),
                lambda row: row["profile"].update(test=not tests),
                lambda row: row["target"].update(kind=["lib"]),
                lambda row: row["target"].update(src_path="/unrelated/main.rs"),
                lambda row: row.update(manifest_path="/unrelated/Cargo.toml"),
                lambda row: row["target"].update(name="unrelated-target"),
            )
            for index, edit in enumerate(mutations):
                changed = deepcopy(event)
                edit(changed)
                with self.subTest(tests=tests, name=name, mutation=index), self.assertRaises(ValueError):
                    composed.artifact_guard(changed, tests=tests, target=self.target)


def audit_files_fixture(directory, mode):
    """Labelled parser bytes with real deterministic ingress; no Worker is run."""
    directory.mkdir()
    observed = audit_metadata(mode)
    observed["directory"] = str(directory)
    for name, (rows, expected) in composed.audit_cli.fixtures().items():
        private = directory / name
        private.mkdir()
        ingress = composed.audit_cli.encode(rows)
        exports = b"".join((json.dumps({"request_id": request, "task_id": task, "status": status},
                                      ensure_ascii=False) + "\n").encode()
                           for request, task, status in expected)
        index = json.dumps({"total_records": len(expected)}).encode()
        markdown = b"| synthetic parser fixture, never CLI evidence |\n"
        markdown += (b"x" * ((2 << 20) + 1) + b"\n") if name == "oversized" else b"fixture row\n"
        raw = {"ingress.jsonl": ingress, "export.jsonl": exports, "export.md": markdown,
               "export.jsonl.index.json": index, "export.md.index.json": index}
        for filename, value in raw.items():
            (private / filename).write_bytes(value)
        row = observed["scenarios"][name]
        row.update(input=identity(ingress), input_after=identity(ingress),
                   commands={"jsonl": "synthetic-not-executed", "md": "synthetic-not-executed"},
                   artifacts={filename: identity(value) for filename, value in raw.items()
                              if filename != "ingress.jsonl"})
        if name == "oversized":
            row["oversized"] = {"maximum_selected_text_cell_bytes": max(len(row[0].encode()) for row in expected),
                                "markdown_bytes": len(markdown), "header_occurrences": 1}
    return observed


class CompleteClockAuditEvidence(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-v3-audit-parser-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.formal = {mode: audit_files_fixture(self.directory / mode, mode)
                       for mode in ("default", "selfhost")}
        self.actual = audit_files_fixture(self.directory / "composed", "selfhost")

    def test_full_outputs_are_reopened_and_compared_with_each_formal_profile(self):
        result = composed.compare_audit_reference(self.actual, self.formal)
        self.assertEqual(result["actual_composed_cli_processes"], 8)
        self.assertEqual(set(result["scenarios"]), {"mixed", "all-excluded", "empty", "oversized"})
        for profile in ("actual", "default", "selfhost"):
            observed = self.actual if profile == "actual" else self.formal[profile]
            path = Path(observed["directory"]) / "mixed/export.md"
            before = path.read_bytes()
            path.write_bytes(before + b"altered full output\n")
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                composed.compare_audit_reference(self.actual, self.formal)
            # Updating a claimed digest must not hide different complete bytes.
            observed["scenarios"]["mixed"]["artifacts"]["export.md"] = identity(path.read_bytes())
            with self.subTest(updated_identity=profile), self.assertRaisesRegex(ValueError, "full input or output bytes"):
                composed.compare_audit_reference(self.actual, self.formal)
            path.write_bytes(before)
            observed["scenarios"]["mixed"]["artifacts"]["export.md"] = identity(before)


    def test_unchanged_claims_cannot_hide_changed_ingress_or_duplicate_large_header(self):
        journal = Path(self.actual["directory"]) / "mixed/ingress.jsonl"
        before = journal.read_bytes()
        journal.write_bytes(before + b"\n")
        row = self.actual["scenarios"]["mixed"]
        row["input"] = row["input_after"] = identity(journal.read_bytes())
        with self.assertRaisesRegex(ValueError, "complete input or artifact identity changed"):
            composed.compare_audit_reference(self.actual, self.formal)
        journal.write_bytes(before)
        row["input"] = row["input_after"] = identity(before)
        markdown = Path(self.actual["directory"]) / "oversized/export.md"
        original = markdown.read_bytes()
        duplicate = original.split(b"\n", 1)[0] + b"\n" + original
        markdown.write_bytes(duplicate)
        row = self.actual["scenarios"]["oversized"]
        row["artifacts"]["export.md"] = identity(duplicate)
        row["oversized"]["markdown_bytes"] = len(duplicate)
        with self.assertRaisesRegex(ValueError, "oversized audit metadata differs"):
            composed.compare_audit_reference(self.actual, self.formal)


class CompleteClockRefusalControls(unittest.TestCase):
    def test_only_the_exact_target_diagnostic_satisfies_a_negative_control(self):
        diagnostic = "target integrity refusal"

        def fail(message, kind=ValueError):
            def operation():
                raise kind(message)
            return operation

        result = composed.expect_refusal("target", fail(diagnostic), diagnostic)
        self.assertEqual(result["status"], "PASS")
        for operation in (lambda: None, fail("unrelated filesystem error"),
                          fail("not the target: " + diagnostic), fail(diagnostic + " extra")):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                composed.expect_refusal("target", operation, diagnostic)
        for kind in (TypeError, RuntimeError, KeyError):
            with self.subTest(kind=kind.__name__), self.assertRaises((ValueError, kind)):
                composed.expect_refusal("target", fail(diagnostic, kind), diagnostic)


if __name__ == "__main__":
    unittest.main()
