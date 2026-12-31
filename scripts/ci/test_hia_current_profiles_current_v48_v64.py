#!/usr/bin/env python3
"""Actual V64 additive sources and strict current-pair controls; no native claim."""
from __future__ import annotations
import ast
import copy
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/ci"))
import hia_current_profiles_current_v48_v64 as current
import hia_current_profiles_workflow_current_v48_v64 as workflow

def git(*args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "--no-replace-objects", *args],
        cwd=ROOT, env=env, stderr=subprocess.PIPE, timeout=60)

def calls(path, name):
    return [ast.dump(n, include_attributes=False)
        for n in ast.walk(ast.parse((ROOT / path).read_bytes()))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name]

def deadlines(path):
    return sorted(ast.dump(n.value, include_attributes=False)
        for n in ast.walk(ast.parse((ROOT / path).read_bytes()))
        if isinstance(n, ast.keyword) and n.arg in ("timeout", "timeout_seconds"))


WORKER_GRAPH_CURRENT = "hia/platform/worker_current_graph_v64/graph.py"
WORKER_GRAPH_ADDED_FUNCTIONS = {
    "source_identity", "source_file_identity", "source_authority_call",
    "admit_reference_observation", "validate_metadata_observation"}

def timed_call_records(raw):
    records = []
    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.scope = []
        def visit_FunctionDef(self, node):
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()
        visit_AsyncFunctionDef = visit_FunctionDef
        def visit_ClassDef(self, node):
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()
        def visit_Call(self, node):
            if any(k.arg in ("timeout", "timeout_seconds") for k in node.keywords):
                records.append((".".join(self.scope),
                                ast.dump(node, include_attributes=False)))
            self.generic_visit(node)
    Visitor().visit(ast.parse(raw))
    return sorted(records)

def require_exact_worker_source_authority_budget(before, after):
    """Keep every retained timed call and admit one exact producer Python call."""
    old_tree, new_tree = ast.parse(before), ast.parse(after)
    old = {n.name: n for n in old_tree.body if isinstance(n, ast.FunctionDef)}
    new = {n.name: n for n in new_tree.body if isinstance(n, ast.FunctionDef)}
    def require(value, message):
        if not value:
            raise ValueError("Worker source-authority budget: " + message)
    require(set(old) <= set(new) and set(new) - set(old) == WORKER_GRAPH_ADDED_FUNCTIONS,
            "function additions differ from the five reviewed source helpers")
    expected_call = ast.parse(
        "subprocess.run(argv, input=raw, cwd=root, env=env, "
        "stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)",
        mode="eval").body
    expected = ("source_authority_call", ast.dump(expected_call, include_attributes=False))
    actual = timed_call_records(after)
    require(actual == sorted([*timed_call_records(before), expected]),
            "a retained timed call changed or an extra timed call was added")
    owner = new["source_authority_call"]
    def assignment(name):
        values = [n.value for n in ast.walk(owner) if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
        require(len(values) == 1, "source command assignment is absent or duplicated: " + name)
        return values[0]
    expected_argv = ast.parse(
        '[str(Path(sys.executable).resolve(strict=True)), "-B", "-c", SOURCE_AUTHORITY_PROGRAM]',
        mode="eval").body
    require(ast.dump(assignment("argv"), include_attributes=False)
            == ast.dump(expected_argv, include_attributes=False),
            "the added command is not the reviewed producer Python program")
    expected_env = ast.parse(
        '{"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "PYTHONNOUSERSITE": "1", '
        '"GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", '
        '"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}',
        mode="eval").body
    require(ast.dump(assignment("env"), include_attributes=False)
            == ast.dump(expected_env, include_attributes=False),
            "the source command environment differs")
    observation = assignment("observation")
    require(isinstance(observation, ast.Dict), "source command observation is not a dictionary")
    fields = {k.value: v for k, v in zip(observation.keys, observation.values)
              if isinstance(k, ast.Constant) and type(k.value) is str}
    require("timeout_seconds" in fields
            and ast.dump(fields["timeout_seconds"], include_attributes=False)
                == ast.dump(ast.Constant(value=60), include_attributes=False),
            "source command observation no longer records the exact 60 second budget")
    for name in ("native_execution_qualified", "module_root_rewritten"):
        require(name in fields and isinstance(fields[name], ast.Constant)
                and fields[name].value is False, "source-only scope changed: " + name)
    return {"retained_timed_calls": timed_call_records(before),
            "added_timed_call": expected, "timeout_seconds": 60,
            "native_execution_qualified": False}

class CompleteSourceRelations(unittest.TestCase):
    def test_all_twenty_four_profiles_and_eight_components_have_full_source_relations(self):
        value = current.reviewed_relations(ROOT, require_complete=True)
        self.assertEqual((len(value["profiles"]), len(value["components"])), (24, 8))
        self.assertEqual(value["pending_profile_ids"], [])
        self.assertIs(value["complete_profile_roster"], True)
        catalog = current.strict_json((ROOT / current.CATALOG).read_bytes())
        expected = set(catalog["profiles"]) - {"current-consumers-v42"}
        self.assertEqual(len(expected), 25)
        self.assertEqual(set(value["profiles"]) | {current.SEPARATE_PUBLIC_PROFILE["id"]}, expected)
        for name, row in value["profiles"].items():
            with self.subTest(profile=name):
                self.assertEqual(current.source_relation(name, ROOT), row)
                sources = current.source_files(name, ROOT)
                self.assertEqual(len(sources), len(set(sources)))
                self.assertTrue(set(current.previous.source_files(name, ROOT)) <= set(sources))
                self.assertTrue(set(current.COMMON_SOURCES) <= set(sources))
                self.assertTrue({row["current_driver"], *row["component_relations"],
                                 *row["extra_source_files"]} <= set(sources))
                for path in sources:
                    current.regular(ROOT, path)

    def test_original_deadlines_and_release_native_stage_calls_are_preserved(self):
        value = current.reviewed_relations(ROOT, require_complete=True)
        for name, row in {**value["profiles"], **value["components"]}.items():
            if row["current_driver"].endswith(".py"):
                with self.subTest(source=name):
                    if row["current_driver"] == WORKER_GRAPH_CURRENT:
                        before = (ROOT / row["retained_driver"]).read_bytes()
                        after = (ROOT / row["current_driver"]).read_bytes()
                        require_exact_worker_source_authority_budget(before, after)
                        self.assertEqual(deadlines(row["current_driver"]),
                            sorted([*deadlines(row["retained_driver"]), "Constant(value=60)"]))
                    else:
                        self.assertEqual(deadlines(row["retained_driver"]), deadlines(row["current_driver"]))
        row = value["profiles"]["release-unsigned-current-v6"]
        for relation in (row, *(value["components"][n] for n in row["component_relations"])):
            self.assertEqual(calls(relation["retained_driver"], "stage"),
                             calls(relation["current_driver"], "stage"))

    def test_added_worker_source_authority_budget_is_exact_and_bounded(self):
        value = current.reviewed_relations(ROOT, require_complete=True)
        row = value["components"][WORKER_GRAPH_CURRENT]
        before = (ROOT / row["retained_driver"]).read_bytes()
        after = (ROOT / row["current_driver"]).read_bytes()
        observed = require_exact_worker_source_authority_budget(before, after)
        self.assertEqual(observed["timeout_seconds"], 60)
        self.assertIs(observed["native_execution_qualified"], False)
        variants = (
            ("new-budget-changed", b"stderr=subprocess.PIPE, timeout=60)", b"stderr=subprocess.PIPE, timeout=61)"),
            ("new-budget-float", b"stderr=subprocess.PIPE, timeout=60)", b"stderr=subprocess.PIPE, timeout=60.0)"),
            ("new-budget-removed", b"stderr=subprocess.PIPE, timeout=60)", b"stderr=subprocess.PIPE)"),
            ("source-program-replaced", b'"-B", "-c", SOURCE_AUTHORITY_PROGRAM]', b'"-B", "-c", "print(1)"]'),
            ("source-environment-changed", b'"GIT_NO_LAZY_FETCH": "1"', b'"GIT_NO_LAZY_FETCH": "0"'),
            ("retained-git-budget-changed", b"stderr=subprocess.PIPE, timeout=30)", b"stderr=subprocess.PIPE, timeout=31)"),
            ("reported-budget-changed", b'"timeout_seconds": 60', b'"timeout_seconds": 61'),
            ("source-promoted-to-native", b'"native_execution_qualified": False', b'"native_execution_qualified": True'),
        )
        for label, old, new in variants:
            self.assertEqual(after.count(old), 1, label)
            with self.subTest(mutation=label), self.assertRaisesRegex(ValueError, "Worker source-authority budget"):
                require_exact_worker_source_authority_budget(before, after.replace(old, new, 1))
        foreign = after + b'\ndef unreviewed_timed_command():\n    subprocess.run(["cargo"], timeout=60)\n'
        with self.assertRaisesRegex(ValueError, "Worker source-authority budget"):
            require_exact_worker_source_authority_budget(before, foreign)

    def test_actual_tracked_reader_admits_the_complete_current_graph(self):
        head = git("rev-parse", "HEAD").decode().strip()
        reader = current.compat.load_reader(ROOT, head)
        graph, authority = reader.producer_graph(ROOT, head)
        self.assertEqual(graph["schema"], current.GRAPH_SCHEMA)
        self.assertEqual((graph["workspace_members"], graph["registry_packages"]), (30, 162))
        self.assertIs(graph["runtime_equivalence_claimed"], False)
        self.assertEqual(Path(authority.__file__).resolve(), ROOT / "scripts/ci/hia_current_cargo_graph_v48_v64.py")
        self.assertEqual(current.identity((ROOT / current.compat.CURRENT_INPUTS).read_bytes()),
                         current.compat.CURRENT_READER_IDENTITY)

    def test_changed_driver_and_public_permission_bits_are_refused(self):
        profile = "generation-native-current-v14"
        path = current.reviewed_relations(ROOT)["profiles"][profile]["current_driver"]
        original = current.regular
        def changed(root, name):
            raw, mode = original(root, name)
            return (raw + b"\n# unreviewed\n", mode) if name == path else (raw, mode)
        with patch.object(current, "regular", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "exact relation"):
                current.source_relation(profile, ROOT)
        public = next(iter(current.FROZEN_PUBLIC))
        def wrong_mode(root, name):
            raw, mode = original(root, name)
            return (raw, stat.S_IFREG | 0o755) if name == public else (raw, mode)
        current.verify_previous(ROOT)
        with patch.object(current, "regular", side_effect=wrong_mode):
            with self.assertRaisesRegex(ValueError, "separately published"):
                current.verify_previous(ROOT)

    def test_incomplete_extra_or_promoted_relation_rosters_are_refused(self):
        original = current.regular
        baseline = current.reviewed_relations(ROOT)
        variants = []
        bad = copy.deepcopy(baseline); del bad["profiles"]["generation-native-current-v14"]; variants.append(bad)
        bad = copy.deepcopy(baseline); bad["historical_execution_qualifies_current"] = True; variants.append(bad)
        bad = copy.deepcopy(baseline); bad["receipt_projection_used"] = 0; variants.append(bad)
        bad = copy.deepcopy(baseline); bad["pending_profile_ids"] = ["generation-native-current-v14"]; variants.append(bad)
        bad = copy.deepcopy(baseline); bad["complete_profile_roster"] = 1; variants.append(bad)
        bad = copy.deepcopy(baseline); bad["components"]["unreferenced.py"] = {}; variants.append(bad)
        for value in variants:
            def changed(root, name):
                raw, mode = original(root, name)
                return (json.dumps(value).encode(), mode) if name == current.RELATIONS else (raw, mode)
            with self.subTest(value=value["pending_profile_ids"]), patch.object(current, "regular", side_effect=changed):
                with self.assertRaises(ValueError):
                    current.reviewed_relations(ROOT, require_complete=True)

class CompleteWorkflowRelations(unittest.TestCase):
    def test_full_job_denominator_and_three_frozen_workflows_remain(self):
        value = workflow.validate(ROOT, actual_git=True)
        self.assertEqual((value["current_native_jobs"], value["current_native_profiles"]), (26, 24))
        self.assertEqual((value["separate_public_native_jobs"], value["original_native_jobs"]), (1, 27))
        self.assertEqual(value["separate_current_consumer_contexts"], 31)
        self.assertIs(value["historical_results_qualify_current"], False)
        self.assertIs(value["native_execution_performed"], False)
        workflow.retained.validate(ROOT, actual_git=True)
        workflow.verify_frozen_workflows(ROOT)

    def test_native_deadlines_donor_checkouts_and_complete_historical_placement(self):
        raw = (ROOT / workflow.WORKFLOW).read_bytes()
        self.assertEqual(raw, workflow.current_workflow(ROOT))
        _, jobs = workflow.retained.historical.jobs(raw)
        _, old = workflow.retained.historical.jobs((ROOT / workflow.retained.WORKFLOW).read_bytes())
        roster = workflow.native_job_roster(ROOT)
        self.assertEqual(set(jobs) - {workflow.SOURCE_JOB}, set(roster))
        for name, body in jobs.items():
            with self.subTest(job=name):
                workflow.validate_checkout_placement(body)
                self.assertIn("          path: chain\n", body)
                if name in roster:
                    self.assertEqual(workflow.native_deadlines(body), workflow.native_deadlines(old[name]))
                    self.assertEqual(workflow.donor_checkouts(body), workflow.donor_checkouts(old[name]))

    def test_native_entry_dependency_or_deadline_loss_is_refused(self):
        original = current.regular
        raw = (ROOT / workflow.WORKFLOW).read_bytes()
        for old, new in ((b"    timeout-minutes: 180\n", b"    timeout-minutes: 181\n"),
            (b"    needs: " + workflow.SOURCE_JOB.encode() + b"\n", b""),
            (b"scripts/ci/run_current_profile_v48_v64_generation_native_current_v14.py",
             b"scripts/ci/run_current_profile_v42_generation_native_current_v14.py")):
            self.assertIn(old, raw)
            def changed(root, name):
                data, mode = original(root, name)
                return (raw.replace(old, new, 1), mode) if name == workflow.WORKFLOW else (data, mode)
            with self.subTest(old=old), patch.object(current, "regular", side_effect=changed):
                with self.assertRaises(ValueError):
                    workflow.validate(ROOT)

class CurrentPairControls(unittest.TestCase):
    def setUp(self):
        self.summary = {"sha256": "a" * 64, "local_resolved_features": {"data_fixture_only": []}}
        graph = {"schema": current.GRAPH_SCHEMA, "workspace_members": 30, "registry_packages": 162,
                 "current_graph_summaries": {"workspace_default": self.summary}}
        metadata = {"schema": "trnm.generation-current-default-metadata.v48-v64",
            "workspace_members": 30, "active_registry_packages": 157, "packages": 187, "local_targets": 481,
            "native_feature_default_enabled": False, "normalized_graph": {"sha256": "a" * 64},
            "local_resolved_features": {"data_fixture_only": []}}
        self.receipt = {"schema": current.INPUT_SCHEMA, "workspace_members": 30,
                        "producer_graph": graph, "producer_metadata": metadata}

    def test_exact_current_pair_is_boundary_data_only(self):
        self.assertIs(current.admit_pair(self.receipt), self.receipt)

    def test_count_coercions_missing_counts_and_changed_totals_are_refused(self):
        for section, values in (("", {"workspace_members": 30}),
            ("producer_graph", {"workspace_members": 30, "registry_packages": 162}),
            ("producer_metadata", {"workspace_members": 30, "active_registry_packages": 157,
                                   "packages": 187, "local_targets": 481})):
            for key, count in values.items():
                for value in (float(count), str(count), True, False, None, count - 1, count + 1):
                    wrong = copy.deepcopy(self.receipt)
                    (wrong[section] if section else wrong)[key] = value
                    with self.subTest(section=section, key=key, value=value), self.assertRaises(ValueError):
                        current.admit_pair(wrong)
                wrong = copy.deepcopy(self.receipt)
                del (wrong[section] if section else wrong)[key]
                with self.subTest(section=section, missing=key), self.assertRaises(ValueError):
                    current.admit_pair(wrong)

    def test_old_namespaces_normalized_graph_and_features_cannot_be_relabelled(self):
        for schema in ("trnm.generation-settlement-producer-graph.v42",
                       "trnm.generation-current-producer-graph.v48-v63"):
            wrong = copy.deepcopy(self.receipt); wrong["producer_graph"]["schema"] = schema
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                current.admit_pair(wrong)
        wrong = copy.deepcopy(self.receipt); wrong["schema"] = "trnm.hia-public-exact-ci-inputs.v8"
        with self.assertRaises(ValueError):
            current.admit_pair(wrong)
        for key, value in (("native_feature_default_enabled", 0), ("native_feature_default_enabled", True),
            ("normalized_graph", {"sha256": "b" * 64}), ("normalized_graph", {}),
            ("local_resolved_features", {})):
            wrong = copy.deepcopy(self.receipt); wrong["producer_metadata"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                current.admit_pair(wrong)

    def test_duplicate_nonfinite_and_ambiguous_source_relations_are_refused(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                current.strict_json(raw)
        before, after = b"old = 1\nalready = 1\n", b"already = 1\nalready = 1\n"
        row = {"retained_identity": current.identity(before), "current_identity": current.identity(after),
               "edits": [{"old": "old", "new": "already", "occurrences": 1}]}
        with self.assertRaisesRegex(ValueError, "Ambiguous current profile inverse"):
            current.transform(before, row)

class CurrentCompleteArchiveCaptureControls(unittest.TestCase):
    def actual_inputs(self):
        head = git("rev-parse", "HEAD").decode().strip()
        captured = {name: current.tracked(ROOT, head, name)
                    for name in workflow.source_names(ROOT)}
        actual = current.compat.load_reader(ROOT, head).source_snapshot(ROOT, head)
        return head, captured, actual

    def test_actual_thirty_five_archive_capture_preserves_complete_current_sources(self):
        head, captured, actual = self.actual_inputs()
        original = copy.deepcopy(actual)
        value = workflow.capture_current_route_archives(ROOT, head, captured, actual)
        self.assertEqual(actual, original)
        self.assertEqual(value["schema"], workflow.CURRENT_ROUTE_ARCHIVE_SCHEMA)
        self.assertEqual(value["source_count"], 35)
        self.assertEqual(set(value["sources"]), set(workflow.CURRENT_ROUTE_ARCHIVE_INPUTS))
        self.assertEqual(set(captured) - set(actual["sources"]), set(value["sources"]))
        self.assertIs(value["all_archives_match_genuine_head"], True)
        self.assertIs(value["retained_capture_fields_modified"], False)
        for name, expected in workflow.CURRENT_ROUTE_ARCHIVE_INPUTS.items():
            self.assertEqual(value["sources"][name], {key: expected[key] for key in ("bytes", "sha256")})
            self.assertEqual(value["git_bindings"][name],
                             {"git_blob": expected["git_blob"], "git_mode": "100644"})
            self.assertEqual(value["physical_modes"][name], "0644")
        complete = workflow.snapshot(ROOT, head)
        self.assertEqual(complete["actual_complete_capture"], original)
        self.assertEqual(complete["retained_archive_capture"], value)
        self.assertEqual(complete["sources"],
                         {name: current.identity(raw) for name, raw in captured.items()})

    def test_archive_missing_extra_drift_mode_and_active_source_overlap_are_refused(self):
        head, captured, actual = self.actual_inputs()
        archived = next(iter(workflow.CURRENT_ROUTE_ARCHIVE_INPUTS))
        active = next(name for name in captured if name in actual["sources"])
        variants = []
        wrong = dict(captured);del wrong[archived]
        variants.append(("missing-archive", wrong, actual))
        wrong = dict(captured);wrong["hia/qualification/unreviewed/archive.txt"] = b"unreviewed"
        variants.append(("extra-archive", wrong, actual))
        wrong = dict(captured);wrong[archived] += b"\n"
        variants.append(("changed-archive", wrong, actual))
        wrong = copy.deepcopy(actual);wrong["sources"][archived] = current.identity(captured[archived])
        variants.append(("archive-overlap", captured, wrong))
        wrong = copy.deepcopy(actual);del wrong["sources"][active]
        variants.append(("missing-active", captured, wrong))
        wrong = copy.deepcopy(actual);wrong["sources"][active] = {"bytes": 1, "sha256": "0" * 64}
        variants.append(("changed-active", captured, wrong))
        for label, source_map, active_map in variants:
            with self.subTest(mutation=label), self.assertRaises(ValueError):
                workflow.capture_current_route_archives(ROOT, head, source_map, active_map)
        original = current.regular
        def wrong_mode(root, name):
            raw, mode = original(root, name)
            return (raw, stat.S_IFREG | 0o755) if name == archived else (raw, mode)
        with patch.object(current, "regular", side_effect=wrong_mode):
            with self.assertRaisesRegex(ValueError, "genuine HEAD bytes or mode"):
                workflow.capture_current_route_archives(ROOT, head, captured, actual)
        wrong = copy.deepcopy(workflow.CURRENT_ROUTE_ARCHIVE_INPUTS)
        wrong[archived]["sha256"] = "0" * 64
        with patch.object(workflow, "CURRENT_ROUTE_ARCHIVE_INPUTS", wrong):
            with self.assertRaisesRegex(ValueError, "genuine HEAD bytes or mode"):
                workflow.capture_current_route_archives(ROOT, head, captured, actual)

if __name__ == "__main__":
    unittest.main()
