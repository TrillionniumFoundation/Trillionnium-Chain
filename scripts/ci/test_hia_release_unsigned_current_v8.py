#!/usr/bin/env python3
"""Synthetic source-domain refusal controls only; no Cargo/native qualification."""
from __future__ import annotations

import ast
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.release_unsigned_current_graph_v8 import contract as c

_bridge_spec = importlib.util.spec_from_file_location(
    "v8_source_controls_bridge", ROOT / "scripts/ci/hia_release_unsigned_legacy_reference_v8.py")
bridge = importlib.util.module_from_spec(_bridge_spec)
_bridge_spec.loader.exec_module(bridge)


class SeparateHistoricalSources(unittest.TestCase):
    def setUp(self):
        self.policy = c.source_policy(ROOT)
        self.historical = {
            "sources": copy.deepcopy(self.policy["historical_legacy_files"]),
            "git_bindings": {name: {"mode": "100644", "blob": "b" * 40}
                             for name in self.policy["historical_legacy_files"]},
        }
        self.current = copy.deepcopy(self.historical)
        for name, row in self.policy["current_separate_helpers"].items():
            self.current["sources"][name] = copy.deepcopy(row)
            self.current["git_bindings"][name] = {"mode": "100644", "blob": "c" * 40}

    def validate(self):
        return c.validate_legacy_helpers(self.current, self.historical, self.policy)

    def test_explicit_roles_keep_all_historical_helpers_and_two_current_helpers(self):
        result = self.validate()
        self.assertEqual(set(result), set(c.frozen.LEGACY_FILES))
        self.assertEqual(len(result), 23)
        for name in c.SPLIT_HELPERS:
            self.assertNotEqual(result[name]["current"], result[name]["historical"])
            self.assertFalse(result[name]["current_relabelled_as_historical"])

    def test_current_bytes_cannot_replace_the_actual_historical_oracle(self):
        for name in c.SPLIT_HELPERS:
            with self.subTest(helper=name):
                self.setUp()
                self.historical["sources"][name] = copy.deepcopy(self.current["sources"][name])
                with self.assertRaisesRegex(ValueError, "Actual historical helper"):
                    self.validate()

    def test_old_bytes_cannot_claim_the_current_helper_role(self):
        for name in c.SPLIT_HELPERS:
            with self.subTest(helper=name):
                self.setUp()
                self.current["sources"][name] = copy.deepcopy(self.historical["sources"][name])
                with self.assertRaisesRegex(ValueError, "Separately bound current helper"):
                    self.validate()

    def test_each_current_helper_requires_its_own_exact_identity(self):
        names = sorted(c.SPLIT_HELPERS)
        self.current["sources"][names[0]] = copy.deepcopy(self.current["sources"][names[1]])
        with self.assertRaisesRegex(ValueError, "Separately bound current helper"):
            self.validate()

    def test_an_unexpected_third_shared_helper_change_is_refused(self):
        name = "hia/platform/release_unsigned_full_v1/observe.py"
        self.current["sources"][name]["bytes"] += 1
        with self.assertRaisesRegex(ValueError, "Unchanged shared helper"):
            self.validate()

    def test_a_shared_helper_git_mode_change_is_refused(self):
        name = "hia/platform/release_unsigned_full_v1/fixtures.py"
        self.current["git_bindings"][name]["mode"] = "100755"
        with self.assertRaisesRegex(ValueError, "Unchanged shared helper"):
            self.validate()

    def test_missing_historical_or_current_binding_is_not_a_skip(self):
        name = "hia/platform/release_unsigned_full_v1/build.py"
        del self.historical["git_bindings"][name]
        with self.assertRaisesRegex(ValueError, "Actual historical helper"):
            self.validate()
        self.setUp()
        del self.current["git_bindings"][name]
        with self.assertRaisesRegex(ValueError, "Current helper is missing"):
            self.validate()

    def test_roster_reduction_does_not_reduce_the_original_obligation(self):
        del self.policy["historical_legacy_files"][c.frozen.LEGACY_FILES[0]]
        with self.assertRaisesRegex(ValueError, "rosters must be complete"):
            self.validate()

    def test_an_extra_legacy_roster_entry_does_not_expand_the_contract(self):
        self.policy["historical_legacy_files"]["unreviewed.py"] = {"bytes": 1, "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "rosters must be complete"):
            self.validate()

    def test_policy_bytes_cannot_silently_change_with_equivalent_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / c.POLICY
            path.parent.mkdir(parents=True)
            path.write_bytes((ROOT / c.POLICY).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "policy bytes changed"):
                c.source_policy(root)


class SourceRootsAndIntervals(unittest.TestCase):
    def test_current_and_donor_roots_or_captured_roles_cannot_be_exchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root, donor = Path(directory) / "current", Path(directory) / "donor"
            root.mkdir()
            donor.mkdir()
            head = "a" * 40
            current = {"context": {"root": str(root), "head": head}}
            historical = {"context": {"root": str(donor), "head": c.DONOR}}
            c.validate_domain_roles(root, donor, head, current, historical)
            with self.assertRaisesRegex(ValueError, "roles or actual roots"):
                c.validate_domain_roles(donor, root, head, current, historical)
            with self.assertRaisesRegex(ValueError, "roles or actual roots"):
                c.validate_domain_roles(donor, root, head, historical, current)

    def test_equal_or_nested_source_roots_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            donor = root / "nested"
            donor.mkdir()
            for left, right in ((root, root), (root, donor), (donor, root)):
                with self.subTest(left=left, right=right):
                    with self.assertRaisesRegex(ValueError, "separate real roots"):
                        c.validate_domain_roles(left, right, "a" * 40, {}, {})

    def test_a_loaded_historical_module_cannot_claim_another_import_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            actual, foreign = root / "actual.py", root / "foreign.py"
            foreign.write_text("VALUE = 1\n")
            actual.write_text("__file__ = " + repr(str(foreign)) + "\n")
            with self.assertRaisesRegex(ValueError, "resolved to another file"):
                bridge.load_exact("v8_synthetic_wrong_origin", actual, bridge.identity(actual))

    def test_bridge_source_and_historical_raw_files_remain_bound_through_readback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            donor = root / "donor"
            donor.mkdir()
            source = root / "bridge.py"
            source.write_bytes(b"bridge-original\n")
            original = donor / "helper.py"
            original.write_bytes(b"historical-original\n")
            own_id = bridge.identity(source)
            pins = {"helper.py": bridge.identity(original)}
            before = {"sources": copy.deepcopy(pins)}
            bridge.check_source_interval(before, before, source, own_id, donor, pins)
            for path in (source, original):
                raw = path.read_bytes()
                path.write_bytes(raw + b"changed")
                with self.subTest(path=path):
                    with self.assertRaisesRegex(ValueError, "source or bridge changed"):
                        bridge.check_source_interval(before, before, source, own_id, donor, pins)
                path.write_bytes(raw)
            changed = copy.deepcopy(before)
            changed["sources"]["helper.py"]["bytes"] += 1
            with self.assertRaisesRegex(ValueError, "source or bridge changed"):
                bridge.check_source_interval(before, changed, source, own_id, donor, pins)

    def test_every_retained_bridge_receipt_refuses_post_observation_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            label = "source-control"
            command = output / "commands" / ("historical-reference-snapshot-" + label)
            command.mkdir(parents=True)
            paths = (*c.bridge_paths(output, label), *(command / name for name in (
                "command.json", "stdout.raw", "stderr.raw")))
            for path in paths:
                path.write_bytes(b"original raw evidence\n")
            expected = c.reference_bridge_snapshot(output, label)
            c.verify_reference_bridge_interval(output, label, expected)
            for path in paths:
                raw = path.read_bytes()
                path.write_bytes(raw + b"changed")
                with self.subTest(path=path):
                    with self.assertRaisesRegex(ValueError, "bridge evidence changed"):
                        c.verify_reference_bridge_interval(output, label, expected)
                path.write_bytes(raw)


class CurrentSourceRoute(unittest.TestCase):
    def setUp(self):
        self.names = tuple(c.OWN_FILES)
        self.captured = {name: {"bytes": i + 1, "sha256": format(i, "064x")}
                         for i, name in enumerate(self.names)}
        self.current = {
            "sources": copy.deepcopy(self.captured),
            "git_bindings": {name: {"mode": "100644", "blob": "a" * 40}
                             for name in self.names},
        }

    def test_complete_separate_route_is_required_in_the_current_git_domain(self):
        c.validate_current_route_sources(self.current, self.names, self.captured)
        for name in c.ROUTE_FILES:
            with self.subTest(source=name):
                self.setUp()
                del self.current["git_bindings"][name]
                with self.assertRaisesRegex(ValueError, "complete current Git domain"):
                    c.validate_current_route_sources(self.current, self.names, self.captured)

    def test_missing_extra_or_changed_route_sources_are_refused(self):
        for name in c.ROUTE_FILES:
            with self.subTest(source=name):
                self.setUp()
                del self.captured[name]
                with self.assertRaisesRegex(ValueError, "required source"):
                    c.validate_current_route_sources(self.current, self.names, self.captured)
        self.setUp()
        self.captured["unexpected.py"] = {"bytes": 1, "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "required source"):
            c.validate_current_route_sources(self.current, self.names, self.captured)
        self.setUp()
        self.captured[c.CURRENT_ROUTE]["bytes"] += 1
        with self.assertRaisesRegex(ValueError, "complete current Git domain"):
            c.validate_current_route_sources(self.current, self.names, self.captured)

    def test_route_catalog_cannot_omit_or_duplicate_a_required_file(self):
        for names in (self.names[1:], (*self.names, self.names[0])):
            with self.subTest(names=names):
                with self.assertRaisesRegex(ValueError, "required source"):
                    c.validate_current_route_sources(self.current, names, self.captured)


class RetainedExecutionObligations(unittest.TestCase):
    def test_old_current_functions_only_change_their_new_receipt_namespaces(self):
        old_root = Path(c.previous.__file__).resolve().parents[3]
        old = (old_root / "hia/platform/release_unsigned_current_graph_v7/current.py").read_text()
        new = (ROOT / c.NEW_PLATFORM / "current.py").read_text()
        new = new.replace("actual-current-crate.v8", "actual-current-crate.v7").replace(
            "actual-current-comparison.v8", "actual-current-comparison.v7")
        old_functions = {node.name: ast.dump(node, include_attributes=False)
                         for node in ast.parse(old).body if isinstance(node, ast.FunctionDef)}
        new_functions = {node.name: ast.dump(node, include_attributes=False)
                         for node in ast.parse(new).body if isinstance(node, ast.FunctionDef)}
        self.assertEqual({name: new_functions[name] for name in old_functions}, old_functions)
        self.assertEqual(set(new_functions) - set(old_functions), {"quality", "quality_snapshot"})

    def test_every_original_driver_stage_keeps_its_original_deadline(self):
        old_root = Path(c.previous.__file__).resolve().parents[3]
        old = old_root / "scripts/ci/run_current_profile_v49_release_unsigned_current_v7.py"
        new = ROOT / "scripts/ci/hia_release_unsigned_current_v8.py"

        def deadlines(path):
            return {
                ast.dump(node.args[0], include_attributes=False): ast.literal_eval(node.args[2])
                for node in ast.walk(ast.parse(path.read_text()))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "stage" and len(node.args) >= 3
                and isinstance(node.args[2], ast.Constant)
            }

        self.assertEqual(deadlines(old), deadlines(new))


if __name__ == "__main__":
    unittest.main()
