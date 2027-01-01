#!/usr/bin/env python3
"""Finite source/graph refusals; these tests do not grant metadata or native qualification."""
from __future__ import annotations
import ast
import copy
import json
from pathlib import Path
import unittest
from unittest import mock
import hia_oracle_public_v65_relation_v1 as current
import hia_oracle_observed_relation_v1 as original
import hia_oracle_public_v65_complete_relation_v2 as final_relation
import hia_oracle_public_v65_complete_sources_v2 as complete

ROOT = Path(__file__).resolve().parents[2]


class CompletePublicOracleGraphRelation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public, cls.public_graphs = current.public_inputs(
            (ROOT / current.PUBLIC_AUTHORITY).read_bytes(), (ROOT / current.PUBLIC_ARCHIVE).read_bytes())
        cls.oracle = original.load_relation((ROOT / original.RELATION).read_bytes())
        cls.old = original.read_retained_graphs((ROOT / original.ARCHIVE).read_bytes(), cls.oracle)
        cls.expected = current.expected_graphs(cls.old, cls.oracle, cls.public_graphs)
        cls.explicit = current.expected_explicit_graphs(cls.expected)

    def test_all_twenty_and_sixteen_complete_graphs_keep_public_features(self):
        self.assertEqual(set(self.expected), original.TWENTY)
        self.assertEqual(set(self.explicit), original.PAIRS)
        for key, graph in self.expected.items():
            family, mode = key.split("_") if key in original.FOUR else ("workspace", "default")
            selected = current.PUBLIC_FEATURES if family == "workspace" else {
                "trnm-mempool": current.PUBLIC_FEATURES["trnm-mempool"]}
            for name, (feature, definition) in selected.items():
                package = original.one(graph["packages"], "name", name, "public package")
                self.assertEqual(package["features"][feature], definition)
            current.compare_normalized(graph, self.expected, key)
        for label, graph in self.explicit.items():
            current.compare_normalized(graph, self.explicit, label)

    def test_all_twenty_public_and_oracle_finite_transforms_commute(self):
        for key in sorted(original.TWENTY):
            family, mode = key.split("_") if key in original.FOUR else ("workspace", "default")
            inverse_order = current.add_public_features(
                original.expected_current_graph(self.old[key], family, mode), family, mode)
            self.assertEqual(current.canonical(inverse_order), current.canonical(self.expected[key]))

    def test_actual_four_predecessors_are_complete_identical_original_graphs(self):
        for key in original.FOUR:
            self.assertEqual(current.canonical(self.old[key]),
                             current.canonical(self.public_graphs["old_" + key]))

    def test_each_public_feature_cannot_be_removed_from_complete_current_graph(self):
        for name, (feature, _) in current.PUBLIC_FEATURES.items():
            value = copy.deepcopy(self.expected["workspace_all"])
            original.one(value["packages"], "name", name, "package")["features"].pop(feature)
            with self.assertRaises(ValueError):
                current.compare_normalized(value, self.expected, "workspace_all")

    def test_original_oracle_feature_cannot_be_removed(self):
        value = copy.deepcopy(self.expected["workspace_all"])
        original.one(value["packages"], "id", original.ORACLE, "Oracle")["features"].pop(original.FEATURE)
        with self.assertRaises(ValueError):
            current.compare_normalized(value, self.expected, "workspace_all")

    def test_unrelated_package_version_source_and_edge_changes_are_rejected(self):
        for field in ("version", "source"):
            value = copy.deepcopy(self.expected["workspace_default"])
            value["packages"][0][field] = "unreviewed"
            with self.assertRaises(ValueError):
                current.compare_normalized(value, self.expected, "workspace_default")
        value = copy.deepcopy(self.expected["workspace_default"])
        value["resolve"]["nodes"][0]["dependencies"].append("unreviewed:edge")
        with self.assertRaises(ValueError):
            current.compare_normalized(value, self.expected, "workspace_default")

    def test_changed_complete_public_archive_and_authority_are_rejected(self):
        authority = (ROOT / current.PUBLIC_AUTHORITY).read_bytes()
        archive = (ROOT / current.PUBLIC_ARCHIVE).read_bytes()
        for a, b in ((authority + b"\n", archive), (authority, archive + b"\0")):
            with self.assertRaises(ValueError):
                current.public_inputs(a, b)

    def test_explicit_selected_oracle_dependency_kind_must_remain_complete(self):
        value = copy.deepcopy(self.explicit["default"])
        node = original.one(value["resolve"]["nodes"], "id", original.ORACLE, "Oracle node")
        dep = original.one(node["deps"], "pkg", original.SHA2, "sha2 dependency")
        dep["dep_kinds"] = [row for row in dep["dep_kinds"] if row["kind"] != "build"]
        with self.assertRaises(ValueError):
            current.compare_normalized(value, self.explicit, "default")

    def test_unreviewed_relation_does_not_become_an_admission(self):
        with mock.patch.object(current, "RELATION_PIN", None):
            with self.assertRaises(ValueError):
                current.load_relation(b"{}")

    def test_original_metadata_command_and_stream_methods_are_unchanged(self):
        names = ("original_command_plan", "command_plan", "run_command",
                 "metadata_observations", "readback_metadata_observations",
                 "actual_command_readback")
        old = (ROOT / original.RUNNER).read_text()
        new = (ROOT / current.RUNNER).read_text()
        def methods(text):
            return {node.name: ast.get_source_segment(text, node)
                    for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}
        a, b = methods(old), methods(new)
        for name in names:
            self.assertEqual(a[name], b[name], name)
        self.assertIn("'timeout_seconds':120", a["original_command_plan"])
        self.assertIn("'timeout_seconds':60", a["original_command_plan"])


class ExactRegistryRelation(unittest.TestCase):
    def fixtures(self):
        before = {"native_foundations": [{"id": "retained", "mode": "same"}],
                  "whole_chain_native": False, "production_activation": False, "other": {"keep": [1, 2]}}
        public = copy.deepcopy(before)
        public["native_foundations"].append({"id": "public-new", "data": "retained"})
        after = copy.deepcopy(before)
        after["native_foundations"].append({"id": "oracle/observed-outcome-callable-v1",
                                           "node_integration_complete": False,
                                           "retirement_accepted": False, "witnesses": ["complete"]})
        return public, before, after

    def apply(self, rows):
        return current.merged_registry(*(current.canonical(value) for value in rows))

    def test_only_exact_oracle_addition_is_appended_to_complete_public_registry(self):
        public, before, after = self.fixtures()
        wanted = copy.deepcopy(public)
        wanted["native_foundations"].append(after["native_foundations"][-1])
        self.assertEqual(self.apply((public, before, after)), wanted)
        self.assertEqual(public["native_foundations"], wanted["native_foundations"][:-1])

    def test_duplicate_oracle_and_changed_original_foundation_are_rejected(self):
        for kind in ("duplicate", "old-row"):
            public, before, after = self.fixtures()
            if kind == "duplicate":
                public["native_foundations"].append(after["native_foundations"][-1])
            else:
                after["native_foundations"][0]["mode"] = "changed"
            with self.assertRaises(ValueError):
                self.apply((public, before, after))

    def test_extra_oracle_source_field_and_activation_flags_are_rejected(self):
        for kind in ("extra", "activation", "retirement", "whole"):
            public, before, after = self.fixtures()
            if kind == "extra":
                after["unexpected"] = True
            elif kind == "activation":
                after["native_foundations"][-1]["node_integration_complete"] = True
            elif kind == "retirement":
                after["native_foundations"][-1]["retirement_accepted"] = True
            else:
                public["whole_chain_native"] = True
            with self.assertRaises(ValueError):
                self.apply((public, before, after))


class CompleteSourceDomainRelation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public, _ = current.public_inputs(
            (ROOT / current.PUBLIC_AUTHORITY).read_bytes(), (ROOT / current.PUBLIC_ARCHIVE).read_bytes())
        cls.oracle = original.load_relation((ROOT / original.RELATION).read_bytes())

    def fixture(self):
        # Synthetic successor identities exercise the pure selector only. They
        # are never installed or represented as actual current source evidence.
        maps = copy.deepcopy(self.public["source_maps"]["current"])
        modes = copy.deepcopy(self.public["source_modes"]["current"])
        for name, row in self.oracle["oracle_existing_changes"].items():
            if name == current.REGISTRY:
                continue
            for field in row["fields"]:
                maps[field][name] = copy.deepcopy(row["after"])
            modes[name] = 0o644
        maps["oracle_observed_additions"] = copy.deepcopy(self.oracle["oracle_additions"])
        modes.update({name: 0o644 for name in self.oracle["oracle_additions"]})
        before = current.flatten(maps)
        overrides = {}
        for name in sorted({current.REGISTRY, *current.BUILDERS, current.WORKER_ROUTE}):
            value = current.source_identity(("test fixture only: " + name).encode())
            kind = ("registry" if name == current.REGISTRY else "worker_route"
                    if name == current.WORKER_ROUTE else "builder_migration_pin")
            overrides[name] = {"kind": kind, "before": before[name], "after": value}
            for field in maps:
                if name in maps[field]:
                    maps[field][name] = value
            modes[name] = 0o644
        additions = {name: current.source_identity(("test source fixture only: " + name).encode())
                     for name in sorted(current.WORKER_ADDITIONS)}
        maps["worker_subreaper_current_additions"] = additions
        modes.update({name: 0o644 for name in additions})
        return {"current_source_maps": maps, "current_source_modes": modes,
                "source_counts": {field: len(rows) for field, rows in maps.items()},
                "production_source_count": len(current.flatten(maps)), "overrides": overrides,
                "native_successor": {"module": current.WORKER_MODULE, "new_sources": additions,
                    "roster": sorted(set(self.public["native_input_roster"]["worker_subreaper_current_v2"]) | set(additions)),
                    "outputs": self.public["native_input_roster"]["worker_subreaper_publications"]}}

    def validate(self, value):
        return current.validate_source_maps(value, self.public, self.oracle)

    def test_original_841_and_oracle_16_are_all_retained_in_complete_selector(self):
        value = self.fixture()
        maps, modes = self.validate(value)
        self.assertEqual(len(current.flatten(maps)), 872)
        self.assertEqual(set(modes), set(current.flatten(maps)))
        self.assertEqual(set(self.public["source_maps"]["current"]["documents"]),
                         set(maps["documents"]))

    def test_whole_predecessor_source_identity_cannot_be_replaced(self):
        value = self.fixture()
        value["overrides"][current.REGISTRY]["before"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            self.validate(value)

    def test_unrelated_component_and_archive_cannot_be_permitted_as_overrides(self):
        for name in (current.COMPONENTS, "trillionnium/crates/trnm-worker-agent/native/worker_pidfd_archive.hex"):
            value = self.fixture()
            before = current.flatten(value["current_source_maps"]).get(name)
            value["overrides"][name] = {"kind": "unreviewed", "before": before,
                                       "after": current.source_identity(b"foreign")}
            with self.assertRaises(ValueError):
                self.validate(value)

    def test_complete_source_map_and_full_mode_are_required(self):
        for kind in ("missing", "mode", "duplicate", "count"):
            value = self.fixture()
            if kind == "missing":
                value["current_source_maps"]["documents"].pop(next(iter(value["current_source_maps"]["documents"])))
            elif kind == "mode":
                value["current_source_modes"][current.REGISTRY] = 0o600
            elif kind == "duplicate":
                name, row = next(iter(value["current_source_maps"]["documents"].items()))
                value["current_source_maps"]["extra"][name] = row
            else:
                value["production_source_count"] += 1
            with self.assertRaises(ValueError):
                self.validate(value)

    def test_native_successor_must_keep_every_old_input_and_exact_two_outputs(self):
        for kind in ("input", "output", "module"):
            value = self.fixture()
            if kind == "input":
                value["native_successor"]["roster"].pop()
            elif kind == "output":
                value["native_successor"]["outputs"] = value["native_successor"]["outputs"][:-1]
            else:
                value["native_successor"]["module"] = "hia.platform.worker_subreaper_current_v2.publish"
            with self.assertRaises(ValueError):
                self.validate(value)

    def test_new_native_source_cannot_escape_reviewed_namespace(self):
        value = self.fixture()
        value["native_successor"]["new_sources"]["scripts/ci/foreign.py"] = current.source_identity(b"foreign")
        with self.assertRaises(ValueError):
            self.validate(value)

    def test_exact_identity_does_not_authorize_wrong_override_role(self):
        value = self.fixture()
        value["overrides"][current.REGISTRY]["kind"] = "builder_migration_pin"
        with self.assertRaises(ValueError):
            self.validate(value)

    def test_original_final_relation_refuses_duplicate_json_fields(self):
        raw = b'{"schema":1,"schema":2}'
        with mock.patch.object(current, "RELATION_PIN", current.identity(raw)):
            with self.assertRaises(ValueError):
                current.load_relation(raw)


class ExactCurrentWorkerRoute(unittest.TestCase):
    def test_complete_original_import_is_the_only_route_edit(self):
        for raw in (b"from hia.tools import worker_subreaper_current_route_v2 as owner\nx = 7\n",
                    b"from hia.tools.worker_subreaper_current_route_v2 import run\nx = 7\n"):
            after = current.worker_route_successor(raw)
            self.assertEqual(after.replace(b"_route_v3", b"_route_v2"), raw)
            self.assertTrue(after.endswith(b"x = 7\n"))

    def test_duplicate_missing_and_string_only_route_tokens_are_rejected(self):
        for raw in (b"owner = 3\n", b'x = "worker_subreaper_current_route_v2"\n',
                    b"from hia.tools import worker_subreaper_current_route_v2\n"
                    b"from hia.tools import worker_subreaper_current_route_v2 as other\n"):
            with self.assertRaises(ValueError):
                current.worker_route_successor(raw)


class CompleteFinalSourceV2(unittest.TestCase):
    def test_unbound_new_relation_cannot_be_admitted(self):
        with mock.patch.object(final_relation, "RELATION_PIN", None):
            with self.assertRaises(ValueError):
                final_relation.load_relation(b"{}")

    def test_every_exact_static_inverse_roundtrips_complete_current_bytes(self):
        for name in complete.STATIC_EXISTING:
            raw = (ROOT / name).read_bytes()
            old = complete.static_inverse(name, raw)
            for operation in complete.STATIC_PACKET["hook_operations"][name]:
                self.assertEqual(old.count(operation["old"].encode()), operation["count"])
                old = old.replace(operation["old"].encode(), operation["new"].encode())
            self.assertEqual(old, raw)

    def test_same_domain_with_extra_bytes_is_not_a_static_successor(self):
        for name in complete.STATIC_EXISTING:
            with self.assertRaises(ValueError):
                complete.static_inverse(name, (ROOT / name).read_bytes() + b"\n")

    def test_unknown_source_has_no_finite_static_projection(self):
        with self.assertRaises(ValueError):
            complete.static_inverse("scripts/ci/foreign.py", b"unchanged")

    def test_whole_actual_relation_preserves_original_872_validator(self):
        doc = final_relation.load_relation((ROOT / final_relation.RELATION).read_bytes())
        public, _ = current.public_inputs((ROOT / current.PUBLIC_AUTHORITY).read_bytes(),
                                           (ROOT / current.PUBLIC_ARCHIVE).read_bytes())
        oracle_doc = original.load_relation((ROOT / original.RELATION).read_bytes())
        projected, _ = current.validate_source_maps(doc["retained_projection"], public, oracle_doc)
        actual, _ = final_relation.validate_source_maps(doc, public, oracle_doc)
        self.assertEqual(len(current.flatten(projected)), 872)
        self.assertGreater(len(current.flatten(actual)), 872)
        self.assertFalse(doc["retained_projection_is_current_source"])
        self.assertFalse(doc["current_native_qualification"])

    def test_product_union_keeps_all_122_and_shared_pidfd_three(self):
        doc = final_relation.load_relation((ROOT / final_relation.RELATION).read_bytes())
        rosters = doc["native_output_rosters"]
        primary = [set(names) for key, names in rosters.items() if key != "pidfd"]
        self.assertEqual(sum(map(len, primary)), 122)
        self.assertEqual(len(set.union(*primary)), 122)
        self.assertEqual(set(rosters["pidfd"]), set(complete.PIDFD_OUTPUTS))
        self.assertTrue(set(rosters["pidfd"]) <= set(rosters["x64"]))

    def test_missing_output_or_reader_source_is_refused(self):
        original_doc = final_relation.load_relation((ROOT / final_relation.RELATION).read_bytes())
        public, _ = current.public_inputs((ROOT / current.PUBLIC_AUTHORITY).read_bytes(),
                                           (ROOT / current.PUBLIC_ARCHIVE).read_bytes())
        oracle_doc = original.load_relation((ROOT / original.RELATION).read_bytes())
        for kind in ("output", "reader_source", "mode"):
            doc = copy.deepcopy(original_doc)
            if kind == "output":
                doc["native_output_rosters"]["x64"].pop()
            elif kind == "reader_source":
                doc["reader_source_paths"].pop()
            else:
                name = next(iter(doc["current_source_modes"]))
                doc["current_source_modes"][name] = 0o600
            with self.assertRaises(ValueError):
                final_relation.validate_source_maps(doc, public, oracle_doc)

    def test_original_helpers_and_five_source_only_static_files_do_not_self_bind(self):
        doc = final_relation.load_relation((ROOT / final_relation.RELATION).read_bytes())
        actual = current.flatten(doc["current_source_maps"])
        self.assertFalse(set(final_relation.IMPLEMENTATION_PATHS).intersection(actual))
        self.assertFalse(set(final_relation.IMPLEMENTATION_PATHS).intersection(doc["reader_source_paths"]))
        self.assertEqual(len(final_relation.IMPLEMENTATION_PATHS), 6)
        self.assertEqual(len(complete.STATIC_FILES), 35)
        self.assertEqual(set(complete.STATIC_FILES), complete.STATIC_EXISTING | complete.STATIC_ADDITIONS)



if __name__ == "__main__":
    unittest.main()
