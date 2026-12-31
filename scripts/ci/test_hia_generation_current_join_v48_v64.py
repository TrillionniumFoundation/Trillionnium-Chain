#!/usr/bin/env python3
"""Refusal controls for the current V48 evidence join; no native execution is simulated."""
from __future__ import annotations

import ast
import copy
import io
import inspect
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import join_generation_current_consumers_v48_v64 as join
import test_hia_generation_current_consumers_v48_v64 as contexts

class CurrentGraphAdmissionReached(RuntimeError):
    """Synthetic command data stops before genuine current graph admission."""



def groups():
    complete = contexts.synthetic_contexts()
    for name, _, mode in join.runner.CONTEXTS:
        for kind, suite in complete[name]["suites"].items():
            suite.update(ignored_registry=["retained::ignored"],
                         features=contexts.feature_closure(mode, kind),
                         original_test_profile={"test": True, "debug_assertions": True,
                             "overflow_checks": True, "debuginfo": 2, "opt_level": "3" if kind == "node" else "0"})
    result = {}
    for group, short in join.GROUP_KEYS.items():
        requested = [name for name, _, _ in join.runner.contexts_for_group(group)]
        report = {"schema": join.runner.REPORT_SCHEMA, "status": join.runner.GROUP_SUCCESS,
            "execution_scope": join.runner.execution_scope.declared_scope(),
            "group": group, "context_selection": None,
            "output_root": "/tmp/gc48-123-1-" + short + "/current", "expected_head": "a" * 40,
            "requested_contexts": requested, "requested_contexts_qualified": True,
            "source_and_registry_intervals_unchanged": True, **{name: False for name in join.FALSE_FLAGS},
            "contexts": {name: copy.deepcopy(complete[name]) for name in requested}}
        result[group] = {"report": report, **{name: {"control_data_only": True}
                            for name in ("registry", "extra", "metadata", "tools")}}
    return result


class GroupAdmission(unittest.TestCase):
    def test_only_the_current_v48_v64_preparation_pair_is_admitted(self):
        graph = {"schema": "trnm.generation-current-producer-graph.v48-v64",
                 "workspace_members": 30, "registry_packages": 162, "data_fixture_only": True}
        prepared = {"status": "PASS", "schema": "trnm.hia-public-exact-ci-inputs.current-v48-v64",
                    "source_unchanged": True, "expected_head": "a" * 40, "root": "/actual/source",
                    "rust_commit": join.inputs.RUST, "producer_graph": graph, "workspace_members": 30}
        self.assertIs(join.admit_prepared(prepared, "a" * 40, "/actual/source", graph), prepared)
        self.assertIn("admit_prepared(prepared, head, root, graph)", inspect.getsource(join.validate_group))
        for version in range(1, 9):
            with self.subTest(version=version), self.assertRaises(ValueError):
                join.admit_prepared({**prepared, "schema": "trnm.hia-public-exact-ci-inputs.v" + str(version)},
                                    "a" * 40, "/actual/source", graph)
        for key, value in (("status", "FAIL"), ("source_unchanged", 1), ("source_unchanged", "true"),
                           ("root", "/other/source"), ("expected_head", "b" * 40),
                           ("rust_commit", "b" * 40), ("workspace_members", True)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                join.admit_prepared({**prepared, key: value}, "a" * 40, "/actual/source", graph)
        for key in prepared:
            changed = {name: value for name, value in prepared.items() if name != key}
            with self.subTest(missing=key), self.assertRaises(ValueError):
                join.admit_prepared(changed, "a" * 40, "/actual/source", graph)

    def test_only_the_exact_five_groups_cover_thirty_one_unique_contexts(self):
        value = groups()
        for group, short in join.GROUP_KEYS.items():
            join.admit_group(value[group]["report"], group, "a" * 40, "gc48-123-1-" + short)
        self.assertEqual(len(join.merge_groups(value)), 31)
        self.assertEqual(sum(len(item["report"]["contexts"]) for item in value.values()), 35)
        self.assertEqual(len(join.runner.contexts_for_group("part-a")), 7)
        self.assertEqual(len(join.runner.contexts_for_group("part-e")), 7)

    def test_failed_incomplete_or_globally_promoted_groups_are_refused(self):
        report = groups()["part-a"]["report"]
        changes = {"status": ("FAIL", join.runner.SUCCESS, None), "group": ("all", "part-e"),
                   "expected_head": ("b" * 40,), "output_root": ("/tmp/foreign/current",)}
        for key, values in changes.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    join.admit_group({**report, key: value}, "part-a", "a" * 40, "gc48-123-1-a")
        for missing in report["requested_contexts"]:
            changed = copy.deepcopy(report)
            del changed["contexts"][missing]
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                join.admit_group(changed, "part-a", "a" * 40, "gc48-123-1-a")

    def test_individual_context_observations_cannot_be_promoted_to_a_group(self):
        report = groups()["part-a"]["report"]
        for key, value in (("status", join.runner.CONTEXT_SUCCESS),
                           ("group", "context-observation"),
                           ("context_selection", "selfhost-payment"),
                           ("context_selection", "current-default"),
                           ("context_selection", False), ("context_selection", 0)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                join.admit_group({**report, key: value}, "part-a", "a" * 40, "gc48-123-1-a")
        del report["context_selection"]
        with self.assertRaises(ValueError):
            join.admit_group(report, "part-a", "a" * 40, "gc48-123-1-a")

    def test_final_boolean_flags_require_literal_values_and_fields(self):
        report = groups()["part-a"]["report"]
        for key in (*join.FALSE_FLAGS, "requested_contexts_qualified", "source_and_registry_intervals_unchanged"):
            for value in (None, "true", "false", 0, 1, 0.0, 1.0, [], {}):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    join.admit_group({**report, key: value}, "part-a", "a" * 40, "gc48-123-1-a")
            changed = dict(report)
            del changed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                join.admit_group(changed, "part-a", "a" * 40, "gc48-123-1-a")

    def test_a_missing_group_or_different_registry_tools_or_source_is_refused(self):
        value = groups()
        for missing in value:
            with self.assertRaises(ValueError):
                join.merge_groups({key: item for key, item in value.items() if key != missing})
        for key in ("registry", "extra", "metadata", "tools"):
            changed = groups()
            changed["part-e"][key]["changed"] = True
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "domains"):
                join.merge_groups(changed)

    def test_every_nontrivial_combination_requires_the_exact_singleton_registry_union(self):
        for mode, roles in join.runner.MODES.items():
            if len(roles) < 2:
                continue
            for kind in join.runner.PACKAGES:
                changed = groups()
                for backend in ("direct", "selfhost"):
                    owner = next(group for group in join.GROUP_KEYS if mode in join.runner.GROUPS[group])
                    suite = changed[owner]["report"]["contexts"][backend + "-" + mode]["suites"][kind]
                    suite["registry"].append("unreviewed::combined_only")
                    suite["registry"].sort()
                    suite["executed"]["registered"] += 1
                    suite["executed"]["passed"] += 1
                    suite["executed"]["tests"].append("unreviewed::combined_only")
                with self.subTest(mode=mode, kind=kind), self.assertRaisesRegex(ValueError, "singleton union"):
                    join.merge_groups(changed)

    def test_repeated_default_and_backend_observations_must_match(self):
        changed = groups()
        changed["part-e"]["report"]["contexts"]["current-default"]["suites"]["node"]["features"] = ["foreign"]
        with self.assertRaisesRegex(ValueError, "Repeated"):
            join.merge_groups(changed)
        changed = groups()
        changed["part-e"]["report"]["contexts"]["selfhost-verify-dispatch-payment-settlement"]["suites"]["node"]["registry"][0] = "other::test"
        with self.assertRaisesRegex(ValueError, "registries differ"):
            join.merge_groups(changed)

    def test_source_normalization_removes_only_the_checked_host_location(self):
        source = {"context": {"root": "/first", "head": "a" * 40, "tree": "b" * 40, "clean_worktree": True},
                  "all_active_sources_match_genuine_git_blobs": True,
                  "sources": {"source.rs": join.identity(b"actual-source-control")},
                  "git_bindings": {"source.rs": {"blob": "c" * 40, "mode": "100644"}}}
        other = copy.deepcopy(source)
        other["context"]["root"] = "/second"
        self.assertEqual(join.source_domain(source, "a" * 40, "/first"), join.source_domain(other, "a" * 40, "/second"))
        with self.assertRaises(ValueError):
            join.source_domain(source, "b" * 40, "/first")
        with self.assertRaises(ValueError):
            join.source_domain(source, "a" * 40, "/second")
        other["sources"]["source.rs"] = join.identity(b"changed")
        self.assertNotEqual(join.source_domain(source, "a" * 40, "/first"), join.source_domain(other, "a" * 40, "/second"))


class CompleteCoordinatorInvocationRosters(unittest.TestCase):
    """Path/record fixtures only; they contain no qualifying native artifacts."""

    def fixture(self, mode="payment"):
        class Evidence:
            stem = "gc48-123-1-a"
            absolute = join.ArchiveEvidence.absolute
        evidence = Evidence()
        evidence.files = {}
        directory = "current/control-context"
        paths, records = {}, {}
        for role in join.runner.selected_components(mode):
            spec = join.runner.COORDINATORS[role]
            records[role] = []
            for index, fingerprint in enumerate(("0001", "0002")):
                relative = ("debug/build/trnm-generation-prepare-boundary-" + fingerprint + "/out/"
                            + spec["directory"] + "/" + spec["receipt"])
                old, kept = directory + "/target/" + relative, directory + "/retained-target/" + relative
                paths[old] = kept
                evidence.files[kept] = join.identity(b"data-only-receipt-fixture")
                captured = directory + "/" + role + "-receipt-" + str(index) + ".json"
                evidence.files[captured] = join.identity(b"data-only-receipt-fixture")
                records[role].append({"receipt": {
                    "path": "/tmp/" + evidence.stem + "/" + old,
                    "retained": "/tmp/" + evidence.stem + "/" + captured}})
        return evidence, directory, paths, records

    def test_all_selected_objects_cover_the_same_complete_retained_invocation_set(self):
        for mode in join.runner.MODES:
            evidence, directory, paths, records = self.fixture(mode)
            before = copy.deepcopy((evidence.files, paths, records))
            roster = join.coordinator_receipt_roster(evidence, directory, paths, records, mode)
            self.assertEqual(set(roster), set(join.runner.selected_components(mode)))
            self.assertTrue(all(len(names) == 2 for names in roster.values()))
            self.assertEqual((evidence.files, paths, records), before)

    def test_a_still_nonempty_common_record_list_cannot_omit_an_actual_invocation(self):
        for role in join.runner.COMMON_COMPONENTS:
            evidence, directory, paths, records = self.fixture()
            records[role].pop()
            self.assertTrue(records[role])
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "exact retained Cargo receipt roster"):
                join.coordinator_receipt_roster(evidence, directory, paths, records, "payment")

    def test_extra_duplicate_or_reordered_records_are_refused(self):
        for role in join.runner.selected_components("payment"):
            for variation in ("extra", "reordered", "foreign"):
                evidence, directory, paths, records = self.fixture()
                if variation == "extra":
                    records[role].append(copy.deepcopy(records[role][0]))
                elif variation == "reordered":
                    records[role].reverse()
                else:
                    records[role][0]["receipt"]["path"] = "/tmp/foreign/current/target/receipt.json"
                with self.subTest(role=role, variation=variation), self.assertRaises(ValueError):
                    join.coordinator_receipt_roster(evidence, directory, paths, records, "payment")

    def test_actual_archive_receipts_cannot_be_omitted_from_the_target_manifest(self):
        for role in join.runner.COMMON_COMPONENTS:
            evidence, directory, paths, records = self.fixture()
            old = evidence.absolute(records[role][-1]["receipt"]["path"])
            del paths[old]
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "target manifest"):
                join.coordinator_receipt_roster(evidence, directory, paths, records, "payment")


    def test_common_receipts_from_different_actual_cargo_invocations_are_refused(self):
        for role in join.runner.COMMON_COMPONENTS:
            evidence, directory, paths, records = self.fixture()
            old = evidence.absolute(records[role][-1]["receipt"]["path"])
            kept = paths.pop(old)
            other_old = old.replace("-0002/", "-0003/")
            other_kept = kept.replace("-0002/", "-0003/")
            paths[other_old] = other_kept
            evidence.files[other_kept] = evidence.files.pop(kept)
            records[role][-1]["receipt"]["path"] = "/tmp/" + evidence.stem + "/" + other_old
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "different retained Cargo invocation cohorts"):
                join.coordinator_receipt_roster(evidence, directory, paths, records, "payment")

    def test_an_extra_or_completely_omitted_common_invocation_is_refused_even_if_reports_match(self):
        for role in join.runner.COMMON_COMPONENTS:
            for remove in (False, True):
                evidence, directory, paths, records = self.fixture()
                record = records[role][-1]
                old = evidence.absolute(record["receipt"]["path"])
                kept = paths[old]
                if remove:
                    del paths[old]
                    del evidence.files[kept]
                    del evidence.files[evidence.absolute(record["receipt"]["retained"])]
                    records[role].pop()
                else:
                    other_old, other_kept = old.replace("-0002/", "-0003/"), kept.replace("-0002/", "-0003/")
                    paths[other_old] = other_kept
                    evidence.files[other_kept] = evidence.files[kept]
                    captured = directory + "/" + role + "-receipt-2.json"
                    evidence.files[captured] = evidence.files[kept]
                    records[role].append({"receipt": {
                        "path": "/tmp/" + evidence.stem + "/" + other_old,
                        "retained": "/tmp/" + evidence.stem + "/" + captured}})
                with self.subTest(role=role, remove=remove), self.assertRaisesRegex(ValueError, "different retained Cargo invocation cohorts"):
                    join.coordinator_receipt_roster(evidence, directory, paths, records, "payment")

    def test_unselected_or_default_native_receipts_are_refused(self):
        for mode, role in (("default", "checkpoint"), ("payment", "verify")):
            evidence, directory, paths, records = self.fixture(mode)
            spec = join.runner.COORDINATORS[role]
            extra = (directory + "/retained-target/debug/build/trnm-generation-prepare-boundary-0001/out/"
                     + spec["directory"] + "/" + spec["receipt"])
            evidence.files[extra] = join.identity(b"unselected-data-only-receipt")
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, "omitted or added"):
                join.coordinator_receipt_roster(evidence, directory, paths, records, mode)

    def test_missing_or_redirected_per_invocation_receipt_copy_is_refused(self):
        for remove in (False, True):
            evidence, directory, paths, records = self.fixture()
            record = records["checkpoint"][0]
            if remove:
                del evidence.files[evidence.absolute(record["receipt"]["retained"])]
            else:
                record["receipt"]["retained"] = records["checkpoint"][1]["receipt"]["retained"]
            with self.subTest(remove=remove), self.assertRaises(ValueError):
                join.coordinator_receipt_roster(evidence, directory, paths, records, "payment")

    def test_actual_group_validation_checks_the_roster_before_any_report_selected_readback(self):
        tree = ast.parse(inspect.getsource(join.validate_group))
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and ast.unparse(node.func) == "coordinator_receipt_roster"]
        loops = [node for node in ast.walk(tree) if isinstance(node, ast.For)
                 and ast.unparse(node.iter) == "runner.selected_components(mode)"]
        self.assertEqual((len(calls), len(loops)), (1, 1))
        self.assertEqual([ast.unparse(arg) for arg in calls[0].args],
                         ["evidence", "directory", "paths", "row['coordinator_readback']", "mode"])
        self.assertLess(calls[0].lineno, loops[0].lineno)


class ArchiveAndCommandAdmission(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="v42-join-controls-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.stem = "gc48-123-1-a"
        self.serial = 0

    def archive(self, payloads, *, extra=(), inventory_change=None):
        self.serial += 1
        path = self.root / ("control-" + str(self.serial) + ".tar.gz")
        inventory = {name: {"kind": "file", **join.identity(raw)} for name, raw in payloads.items()}
        if inventory_change:
            inventory_change(inventory)
        rows = [(self.stem + "/" + name, raw) for name, raw in payloads.items()]
        rows.append((self.stem + "/artifact-members.json", json.dumps(inventory).encode()))
        with tarfile.open(path, "w:gz") as archive:
            for name, raw in rows:
                item = tarfile.TarInfo(name)
                item.size = len(raw)
                archive.addfile(item, io.BytesIO(raw))
            for name, kind, raw in extra:
                item = tarfile.TarInfo(name)
                item.type = kind
                if kind == tarfile.SYMTYPE:
                    item.linkname = "/outside/evidence"
                else:
                    item.size = len(raw)
                archive.addfile(item, io.BytesIO(raw) if item.size else None)
        Path(str(path) + ".sha256").write_text(join.runner.ordinary(path)["sha256"] + "  " + path.name + "\n")
        return path

    def test_regular_data_is_read_without_extracting_any_archive_path(self):
        path = self.archive({"current/result.json": b'{"control_data_only":true}'})
        checked = join.ArchiveEvidence(path, self.stem)
        self.assertEqual(checked.json("current/result.json"), {"control_data_only": True})
        self.assertFalse((self.root / self.stem).exists())
        self.assertEqual(checked.absolute("/tmp/" + self.stem + "/current/result.json"), "current/result.json")
        for foreign in ("/outside/evidence", "/tmp/" + self.stem + "/../other", "current/result.json"):
            with self.assertRaises(ValueError):
                checked.absolute(foreign)

    def test_inventory_sidecar_and_raw_stream_mutations_are_refused(self):
        path = self.archive({"current/result.json": b"{}"}, inventory_change=lambda value: value.clear())
        with self.assertRaisesRegex(ValueError, "inventory"):
            join.ArchiveEvidence(path, self.stem)
        path = self.archive({"current/result.json": b"{}"})
        Path(str(path) + ".sha256").write_text("0" * 64 + "  " + path.name + "\n")
        with self.assertRaisesRegex(ValueError, "sidecar"):
            join.ArchiveEvidence(path, self.stem)

    def test_final_reader_source_archive_or_python_interval_invalidates_prior_claims(self):
        path = self.archive({"current/result.json": b"{}"})
        archive = join.ArchiveEvidence(path, self.stem)
        python = self.root / "inert-reader-identity"
        python.write_bytes(b"control only, never executed")
        python_before = {"path": str(python), **join.runner.ordinary(python)}
        before = {"source_control_only": {"reader.py": join.identity(b"reviewed-reader")}}
        def claimed():
            return {"status": join.runner.SUCCESS, "source_and_registry_intervals_unchanged": False,
                    "current_complete_active_libraries_qualified": True,
                    "current_verify_dispatch_payment_settlement_composition_qualified": True}
        for changed in ({"source_control_only": {}}, None):
            result = claimed()
            with patch.object(join.inputs, "source_snapshot", return_value=changed):
                join.finish_intervals(result, "a" * 40, self.root, before, {"control": archive}, python_before)
            self.assertEqual(result["status"], "FAIL")
            self.assertIs(result["current_complete_active_libraries_qualified"], False)
            self.assertIs(result["current_verify_dispatch_payment_settlement_composition_qualified"], False)
        python.write_bytes(b"changed reader binary")
        result = claimed()
        with patch.object(join.inputs, "source_snapshot", return_value=before):
            join.finish_intervals(result, "a" * 40, self.root, before, {"control": archive}, python_before)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("Python changed", result["interval_failure"])
        path.write_bytes(path.read_bytes() + b"changed archive")
        result = claimed()
        join.finish_intervals(result, "a" * 40, self.root, None, {"control": archive}, None)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("archive changed", result["interval_failure"])
        result = claimed()
        join.finish_intervals(result, "a" * 40, self.root, None, {}, None)
        self.assertEqual(result["status"], "FAIL")
        self.assertIs(result["source_and_registry_intervals_unchanged"], False)

    def test_duplicate_foreign_escaping_and_linked_archive_members_are_refused(self):
        for name, kind in ((self.stem + "/current/result.json", tarfile.REGTYPE),
                           ("other/result.json", tarfile.REGTYPE), (self.stem + "/../other.json", tarfile.REGTYPE),
                           (self.stem + "/linked", tarfile.SYMTYPE)):
            path = self.archive({"current/result.json": b"{}"}, extra=[(name, kind, b"{}")])
            with self.subTest(name=name), self.assertRaises(ValueError):
                join.ArchiveEvidence(path, self.stem)

    def test_unique_json_rejects_duplicates_and_nonfinite_numbers(self):
        for raw in (b'{"status":"FAIL","status":"PASS"}', b'{"value":NaN}', b'{"value":Infinity}'):
            with self.assertRaises(ValueError):
                join.unique_json(raw)

    def test_a_coherently_rehashed_fake_elf_is_still_refused_by_actual_machine_reader(self):
        name = "current/control/retained-target/debug/deps/inert"
        path = self.archive({name: b"this is inert data, not an ELF"})
        checked = join.ArchiveEvidence(path, self.stem)
        with self.assertRaises(ValueError):
            checked.replay_images({name: {"mode": "payment", "objects": []}})
        with self.assertRaisesRegex(ValueError, "missing"):
            checked.replay_images({name + "-missing": {"mode": "default", "objects": []}})

    def test_raw_command_requires_success_exact_arguments_and_unchanged_actual_tool(self):
        prefix = "current/control/commands/execute/"
        stdout, stderr = b"control: ordinary raw text", b""
        tool = join.identity(b"inert executable identity")
        row = {"argv": ["/captured/executable", "--test-threads=1", "--format", "pretty"], "cwd": "/captured/source",
               "exit_code": 0, "timed_out": False, "tool_before": tool, "tool_after": tool,
               "stdout": join.identity(stdout), "stderr": join.identity(stderr)}
        def evidence(value):
            path = self.archive({prefix + "command.json": json.dumps(value).encode(),
                                 prefix + "stdout.raw": stdout, prefix + "stderr.raw": stderr})
            return join.ArchiveEvidence(path, self.stem)
        self.assertEqual(join.command(evidence(row), "current/control", "execute", row["argv"], row["cwd"], tool), stdout)
        for key, value in (("exit_code", 1), ("exit_code", False), ("exit_code", "0"), ("timed_out", 0),
                           ("timed_out", True), ("argv", row["argv"] + ["selected::test"]), ("cwd", "/other"),
                           ("tool_after", join.identity(b"changed")), ("stdout", join.identity(b"changed"))):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                join.command(evidence({**row, key: value}), "current/control", "execute", row["argv"], row["cwd"], tool)

    def test_recovery_case_records_need_the_actual_pinned_native_driver_command(self):
        root, tool = "/producer", join.identity(b"inert Python identity")
        report = {"native_build_python": {"path": "/tools/python3", **tool}}
        prepared = {"env": {"HIA_NATIVE_COMPILER": "/inputs/compiler/E3.elf",
                            "HIA_NATIVE_COMPILER_SHA256": join.inputs.COMPILER}}
        argv = ["/tools/python3", "-B", root + "/hia/platform/generation_recovery_digests_v47/qualify.py",
                "--output", "/tmp/" + self.stem + "/current/recovery-digests-component",
                "--compiler", "/inputs/compiler/E3.elf", "--compiler-sha256", join.inputs.COMPILER]
        output = {"status": "ACTUAL_NATIVE_DIGESTS_REFERENCE_AND_MACHINE_READBACK_PASS",
                  "native_calls_per_backend": 1961, "original_rust_executed": False}
        prefix = "current/commands/fresh-recovery-digests-both-backends/"
        def evidence(changes=None, result=None):
            stdout, stderr = json.dumps(output if result is None else result).encode(), b""
            row = {"argv": argv, "cwd": root, "exit_code": 0, "timed_out": False,
                   "tool_before": tool, "tool_after": tool, "stdout": join.identity(stdout),
                   "stderr": join.identity(stderr), **(changes or {})}
            return join.ArchiveEvidence(self.archive({prefix + "command.json": json.dumps(row).encode(),
                prefix + "stdout.raw": stdout, prefix + "stderr.raw": stderr}), self.stem)
        join.recovery_component_command(evidence(), report, prepared, root)
        for change in ({"exit_code": 1}, {"exit_code": False}, {"timed_out": True},
                       {"argv": [*argv, "--source-only"]}, {"tool_after": join.identity(b"changed")}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                join.recovery_component_command(evidence(change), report, prepared, root)
        for invalid in ({**output, "native_calls_per_backend": 1961.0},
                        {**output, "status": "RUNNING"}, {**output, "original_rust_executed": True}):
            with self.subTest(output=invalid), self.assertRaises(ValueError):
                join.recovery_component_command(evidence(result=invalid), report, prepared, root)
        self.assertIn("recovery_component_command(evidence, report, prepared, root)", inspect.getsource(join.validate_group))

    def compiler_evidence(self, *, raw_change=None, receipt_change=None, extra_dep_info=False):
        directory, root = "current/control", "/producer"
        old = directory + "/target/debug/deps/control.d"
        kept = directory + "/retained-target/debug/deps/control.d"
        names = ["formal/fixture.json", "trillionnium/crates/control/src/lib.rs",
                 "trillionnium/crates/control/src/quoted file.rs"]
        source = {"sources": {name: join.identity(("inert control input: " + name).encode()) for name in names[1:]}}
        extra = {names[0]: {**join.identity(b"inert fixture"), "blob": "a" * 40, "mode": "100644"}}
        raw = ("/tmp/" + self.stem + "/" + old[:-2] + ": /producer/" + names[1] + " \\\n"
               " crates/control/src/quoted\\ file.rs ../formal/fixture.json /outside/registry/source.rs\n"
               "/producer/" + names[1] + ":\n# env-dep:CONTROL=/producer/uncompiled.rs\n").encode()
        if raw_change:
            raw = raw_change(raw)
        record = {"path": "/tmp/" + self.stem + "/" + old, **join.identity(raw), "source_inputs": names}
        compiled = {"schema": "trnm.v32.actual-compiled-source-inputs.v1", "dep_infos": [record],
                    "source_inputs": {**source["sources"], names[0]: {key: extra[names[0]][key]
                        for key in ("bytes", "sha256")}}, "extra_inputs": [names[0]],
                    "all_actual_checkout_inputs_admitted": True}
        if receipt_change:
            receipt_change(compiled)
        payloads = {kept: raw}
        if extra_dep_info:
            payloads[directory + "/retained-target/debug/deps/omitted.d"] = raw
        evidence = join.ArchiveEvidence(self.archive(payloads), self.stem)
        return evidence, directory, {old: kept}, compiled, source, extra, root

    def metadata_evidence(self, *, controls_change=None, command_change=None, metadata_change=None):
        root, cargo = "/producer", {"path": "/tool/cargo", **join.identity(b"inert Cargo identity")}
        graph = {"baseline_commit": "b" * 40, "baseline_document_identities_sha256": "c" * 64,
                 "workspace_members": 30, "registry_packages": 162}
        source = {"sources": {"scripts/ci/test_hia_exact_ci_inputs_current_v48_v64.py": join.identity(b"inert control source")}}
        controls = {"schema": "trnm.current-v48-v64.cargo-document-controls.v1", "status": "PASS", **graph,
                    "tests_run": 1, "failures": 0, "errors": 0, "input_provenance": "actual-git-baseline",
                    "actual_cargo_metadata_executed": True, "native_consumer_executed": False,
                    "public_qualified": False, "input_domain_controls": next(iter(source["sources"].values())),
                    "actual_native_feature_resolves": {}, "actual_metadata_commands": {}}
        payloads = {}
        packages = [(kind, package) for kind, package in join.runner.PACKAGES.items()]
        for mode in join.runner.MODES:
            label = "default" if mode == "default" else "native-" + mode
            metadata = {"packages": [{"id": name, "name": name, "source": None} for _, name in packages],
                        "resolve": {"nodes": [{"id": name, "features": contexts.feature_closure(mode, kind)}
                                               for kind, name in packages]},
                        "workspace_members": [name for _, name in packages], "workspace_default_members": [],
                        "workspace_root": root + "/trillionnium", "target_directory": root + "/target", "version": 1}
            if metadata_change:
                metadata_change(mode, metadata)
            raw, stderr = json.dumps(metadata).encode(), b""
            argv = [cargo["path"], "metadata", "--locked", "--offline", "--format-version=1"]
            if mode != "default":
                argv += ["--no-default-features"]
            argv += ["--manifest-path", root + "/trillionnium/Cargo.toml"]
            if mode != "default":
                argv += ["--features", ",".join("trnm-pon-node/" + join.runner.FEATURES[role]
                                                for role in join.runner.selected(mode))]
            tool = {key: cargo[key] for key in ("bytes", "sha256")}
            row = {"argv": argv, "cwd": root + "/trillionnium", "exit_code": 0, "timed_out": False,
                   "tool_before": tool, "tool_after": tool, "stdout": join.identity(raw), "stderr": join.identity(stderr)}
            if command_change:
                command_change(mode, row)
            streams = {"command.json": json.dumps(row).encode(), "stdout.raw": raw, "stderr.raw": stderr}
            for name, content in streams.items():
                payloads["current/actual-cargo-metadata/commands/" + label + "/" + name] = content
            controls["actual_metadata_commands"][label] = {name: join.identity(content) for name, content in streams.items()}
            if mode != "default":
                controls["actual_native_feature_resolves"][mode] = {"metadata": join.identity(raw),
                    "features": {name: sorted(contexts.feature_closure(mode, kind)) for kind, name in packages},
                    "actual_command": label}
        if controls_change:
            controls_change(controls)
        payloads["current/graph-controls.json"] = json.dumps(controls).encode()
        payloads["inputs/inputs.json"] = json.dumps({
            "env": {"CARGO_HOME": "/synthetic/cargo-home"},
            "producer_metadata": {"data_fixture_only": True},
        }).encode()
        return join.ArchiveEvidence(self.archive(payloads), self.stem), root, cargo, source, graph

    def test_sixteen_data_commands_reach_but_do_not_pass_current_graph_admission(self):
        arguments = self.metadata_evidence()
        with patch.object(join.current_graph, "validate_normalized_default",
                          side_effect=CurrentGraphAdmissionReached) as gate:
            with self.assertRaises(CurrentGraphAdmissionReached):
                join.metadata_controls(*arguments)
            gate.assert_called_once()
        self.assertEqual(sum(name.endswith("/command.json") for name in arguments[0].files), 16)
        self.assertIn("metadata_controls(evidence, root, cargo, source, graph)", inspect.getsource(join.validate_group))

    def test_partial_inert_command_data_cannot_pass_genuine_current_graph(self):
        with self.assertRaises(ValueError):
            join.metadata_controls(*self.metadata_evidence())

    def test_failed_missing_or_coerced_metadata_observations_are_refused(self):
        def missing_command(value):
            del value["actual_metadata_commands"]["native-payment"]
        def missing_profile(value):
            del value["actual_native_feature_resolves"]["verify-settlement"]
        changes = [missing_command, missing_profile]
        for key, value in (("status", "FAIL"), ("actual_cargo_metadata_executed", 1),
                           ("actual_cargo_metadata_executed", "true"), ("native_consumer_executed", True),
                           ("failures", False), ("errors", 1), ("public_qualified", 0)):
            changes.append(lambda row, key=key, value=value: row.update({key: value}))
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                join.metadata_controls(*self.metadata_evidence(controls_change=change))

    def test_coherently_rehashed_wrong_metadata_command_or_features_are_refused(self):
        def failed(mode, row):
            if mode == "payment":
                row["exit_code"] = 1
        def redirected(mode, row):
            if mode == "payment":
                row["argv"][-1] = "trnm-pon-node/hia-generation-dispatch-native"
        for change in (failed, redirected):
            with self.subTest(change=change.__name__), self.assertRaises(ValueError):
                join.metadata_controls(*self.metadata_evidence(command_change=change))
        def missing_feature(mode, row):
            if mode == "payment":
                row["resolve"]["nodes"][0]["features"].pop()
        def changed_package(mode, row):
            if mode == "settlement":
                row["packages"][0]["source"] = "registry+unadmitted"
        for change in (missing_feature, changed_package):
            with self.subTest(change=change.__name__), self.assertRaises(ValueError):
                join.metadata_controls(*self.metadata_evidence(metadata_change=change))

    def test_retained_dependency_bytes_reconstruct_exact_checkout_and_fixture_union(self):
        args = self.compiler_evidence()
        observed = join.compiled_dependencies(*args)
        self.assertEqual(observed, {"dep_info_files": 1,
                                    "source_inputs": sorted(args[3]["source_inputs"])})
        self.assertIn("compiled_dependencies(evidence, directory, paths, compiled, source, extra, root)",
                      inspect.getsource(join.validate_group))

    def test_actual_retained_payment_dep_info_reconstructs_all_twenty_five_inputs(self):
        fixture = join.runner.CI_ROOT / "fixtures/generation-current-consumers-v41-depinfo"
        provenance_raw = (fixture / "provenance.json").read_bytes()
        self.assertEqual(join.identity(provenance_raw)["sha256"],
                         "0721d8d7adc18f3822f422036960086bbb690c07f881d1967f60fcead050f8de")
        provenance = json.loads(provenance_raw)
        raw = (fixture / "m12-payment.dep-info.raw").read_bytes()
        self.assertEqual(join.identity(raw), {"bytes": 5961,
            "sha256": "f08fd98107c8afd9b889c9dd9abf583d3334e687332ef70b9145a95440fc89f1"})
        self.assertEqual(join.identity(raw), provenance["dep_info"])
        self.assertIs(provenance["native_consumer_qualified"], False)
        directory = "current/control"
        old, kept = directory + "/target/debug/deps/actual.d", directory + "/retained-target/debug/deps/actual.d"
        sources = provenance["source_inputs"]
        record = {"path": "/tmp/" + self.stem + "/" + old, **join.identity(raw), "source_inputs": sorted(sources)}
        compiled = {"schema": "trnm.v32.actual-compiled-source-inputs.v1", "dep_infos": [record],
                    "source_inputs": sources, "extra_inputs": [], "all_actual_checkout_inputs_admitted": True}
        evidence = join.ArchiveEvidence(self.archive({kept: raw}), self.stem)
        observed = join.compiled_dependencies(evidence, directory, {old: kept}, compiled,
            {"sources": sources}, {}, provenance["original_checkout"])
        self.assertEqual(observed, {"dep_info_files": 1, "source_inputs": sorted(sources)})
        self.assertEqual(len(observed["source_inputs"]), 25)

    def test_empty_missing_or_additional_declared_compiler_sources_are_refused(self):
        def empty(value):
            value["source_inputs"].clear()
        def missing(value):
            del value["source_inputs"]["trillionnium/crates/control/src/lib.rs"]
        def added(value):
            value["source_inputs"]["trillionnium/uncompiled.rs"] = join.identity(b"uncompiled control")
        for change in (empty, missing, added):
            with self.subTest(change=change.__name__), self.assertRaises(ValueError):
                join.compiled_dependencies(*self.compiler_evidence(receipt_change=change))

    def test_per_file_and_fixture_declarations_cannot_omit_actual_dependencies(self):
        def missing_per_file(value):
            value["dep_infos"][0]["source_inputs"].pop()
        def missing_extra(value):
            value["extra_inputs"].clear()
        def wrong_identity(value):
            value["source_inputs"]["formal/fixture.json"] = join.identity(b"changed fixture control")
        for change in (missing_per_file, missing_extra, wrong_identity):
            with self.subTest(change=change.__name__), self.assertRaises(ValueError):
                join.compiled_dependencies(*self.compiler_evidence(receipt_change=change))

    def test_actual_dep_info_with_unadmitted_checkout_path_is_refused_after_rehashing(self):
        changed = self.compiler_evidence(raw_change=lambda raw: raw + b"/producer/unadmitted.rs:\n")
        with self.assertRaisesRegex(ValueError, "unadmitted checkout input"):
            join.compiled_dependencies(*changed)

    def test_dep_info_file_roster_must_match_both_receipt_and_retained_archive(self):
        args = self.compiler_evidence(extra_dep_info=True)
        with self.assertRaisesRegex(ValueError, "manifest omitted"):
            join.compiled_dependencies(*args)
        args[2]["current/control/target/debug/deps/omitted.d"] = "current/control/retained-target/debug/deps/omitted.d"
        with self.assertRaisesRegex(ValueError, "omitted from the receipt"):
            join.compiled_dependencies(*args)
        args = self.compiler_evidence(receipt_change=lambda value: value["dep_infos"].append(value["dep_infos"][0]))
        with self.assertRaisesRegex(ValueError, "repeated"):
            join.compiled_dependencies(*args)


if __name__ == "__main__":
    unittest.main()
