#!/usr/bin/env python3
"""Source, domain and retained-command controls; no native qualification occurs."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/ci"))

import hia_current_profile_v42 as profiles
from hia.platform.release_unsigned_current_graph_v49 import contract


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class ReleaseCurrentSourceControls(unittest.TestCase):
    def test_retained_v3_and_v4_sources_remain_byte_frozen(self):
        self.assertEqual(contract.retained_sources(ROOT), {
            **contract.RETAINED_V3, **contract.RETAINED_V4, **contract.RETAINED_V6, **contract.RETAINED_PUBLIC_V5})
        self.assertEqual(identity((ROOT / "scripts/ci/hia_release_unsigned_full_v2.py").read_bytes()),
                         {"bytes": 25810, "sha256": "9b17a0cc71b9ed2b958e11b9cad6cb649fc6e4d081a47b7ce05edf40e1e5173f"})

    def test_all_current_sources_follow_the_explicit_complete_relation(self):
        relation = profiles.source_relation("release-unsigned-current-v6", ROOT)
        self.assertEqual(relation["current_schema"], "trnm.hia-current-profile.release-unsigned-current-v6.v49")
        mapping = json.loads((ROOT / profiles.RELATIONS).read_bytes())
        for name in (contract.NEW_PLATFORM + "/contract.py", contract.NEW_PLATFORM + "/current.py"):
            row = mapping["components"][name]
            self.assertEqual(profiles.transform((ROOT / row["retained_driver"]).read_bytes(), row),
                             (ROOT / name).read_bytes())

    def test_every_original_native_stage_and_deadline_is_preserved(self):
        def stages(name):
            tree = ast.parse((ROOT / name).read_bytes())
            return [ast.dump(node, include_attributes=False) for node in ast.walk(tree)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "stage"]
        self.assertEqual(stages("scripts/ci/run_current_profile_v49_release_unsigned_current_v6.py"),
                         stages("scripts/ci/hia_release_unsigned_full_v4.py"))
        self.assertEqual(stages(contract.NEW_PLATFORM + "/current.py"),
                         stages("hia/platform/release_unsigned_current_graph_v4/current.py"))

    def test_actual_tracked_reader_admits_only_current_v49_documents(self):
        head = subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
        reader = contract.current_input_reader(ROOT, head)
        graph, authority = contract.producer_graph(ROOT, head, reader)
        self.assertEqual(graph["schema"], contract.GRAPH_SCHEMA)
        self.assertEqual((graph["workspace_members"], graph["registry_packages"]), (29, 162))
        self.assertEqual(Path(authority.__file__).resolve(), ROOT / "scripts/ci/hia_exact_ci_graph_v49.py")
        self.assertIs(graph["runtime_equivalence_claimed"], False)

    def test_new_current_reports_do_not_use_an_old_release_namespace(self):
        current = (ROOT / contract.NEW_PLATFORM / "current.py").read_text()
        literals = {node.value for node in ast.walk(ast.parse(current))
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)}
        self.assertIn("trnm.release-unsigned-actual-current-crate.v49", literals)
        self.assertIn("trnm.release-unsigned-actual-current-comparison.v49", literals)
        for version in (3, 4, 5, 6):
            self.assertNotIn("trnm.release-unsigned-actual-current-crate.v" + str(version), literals)
            self.assertNotIn("trnm.release-unsigned-actual-current-comparison.v" + str(version), literals)
        self.assertEqual(contract.SCHEMA, "trnm.release-unsigned-current-graph-domains.v49")


class ReleaseNamespaceMigrationControls(unittest.TestCase):
    def test_public_v5_sources_and_archive_are_exact_genuine_dca_bytes(self):
        for name, expected in contract.RETAINED_PUBLIC_V5.items():
            original = name.replace(".github/workflow-history/exact-source-v1/", ".github/workflows/")
            raw = subprocess.check_output(["git", "--no-replace-objects", "show",
                contract.PUBLIC_V5_HEAD + ":" + original], cwd=ROOT)
            with self.subTest(name=name):
                self.assertEqual((ROOT / name).read_bytes(), raw)
                self.assertEqual(identity(raw), expected)
        self.assertTrue(set(contract.RETAINED_PUBLIC_V5) <= set(contract.OWN_FILES))

    def test_public_v5_retained_workflow_guard_still_refuses_current_wrapper(self):
        from hia.platform.release_unsigned_current_graph_v5 import contract as public
        with self.assertRaisesRegex(ValueError, "An unchanged complete V4 source differs: .github/workflows/"):
            public.verify_retained_sources(ROOT)
        self.assertEqual(public.INPUT_SCHEMA, "trnm.hia-public-exact-ci-inputs.v7")
        self.assertEqual(public.GRAPH_SCHEMA, "trnm.generation-payment-producer-graph.v41")

    def test_genuine_dca_graph_passes_v41_and_actual_current_graph_is_refused(self):
        import hia_exact_ci_graph_v41 as previous
        import hia_exact_ci_graph_v49 as actual
        def documents(head):
            def raw(name):
                return subprocess.check_output(["git", "--no-replace-objects", "show", head + ":" + name], cwd=ROOT)
            result = {name: raw(name) for name in (actual.WORKSPACE, actual.LOCK)}
            for member in actual.parsed(result[actual.WORKSPACE])["workspace"]["members"]:
                name = "trillionnium/" + member + "/Cargo.toml"
                result[name] = raw(name)
            return result
        baseline = documents(actual.BASE_COMMIT)
        historical = documents(contract.PUBLIC_V5_HEAD)
        current = {name: (ROOT / name).read_bytes() for name in baseline}
        self.assertEqual(previous.validate_documents(baseline, historical)["schema"], previous.SCHEMA)
        self.assertEqual(actual.validate_documents(baseline, current)["schema"], actual.SCHEMA)
        with self.assertRaisesRegex(ValueError,
                "V41 producer graph: unrelated producer bytes changed: trillionnium/crates/trnm-worker-agent/Cargo.toml"):
            previous.validate_documents(baseline, current)
        with self.assertRaisesRegex(ValueError, "change extends beyond the reviewed feature"):
            actual.validate_documents(baseline, historical)

    def test_public_v5_full_native_stages_equal_the_current_v6_stages(self):
        from hia.platform.release_unsigned_current_graph_v5 import contract as public
        def stages(raw):
            return [ast.dump(node, include_attributes=False) for node in ast.walk(ast.parse(raw))
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "stage"]
        for name, path in (("driver", "scripts/ci/run_current_profile_v49_release_unsigned_current_v6.py"),
                           ("current", contract.NEW_PLATFORM + "/current.py")):
            with self.subTest(name=name):
                self.assertEqual(stages(public.derived_source(name)), stages((ROOT / path).read_bytes()))

    def test_complete_prior_current_sources_are_preserved_before_namespace_edits(self):
        mapping = json.loads((ROOT / profiles.RELATIONS).read_bytes())
        for name, expected in profiles.RELEASE_V6_BASES.items():
            group = "profiles" if name == "release-unsigned-current-v6" else "components"
            current_name = {previous: current for current, previous in
                profiles.RELEASE_V49_COMPONENT_PREDECESSORS.items()}.get(name, name)
            row = mapping[group][current_name]
            retained = (ROOT / row["retained_driver"]).read_bytes()
            previous = profiles.release_v6_base(current_name, retained, row)
            self.assertEqual(identity(previous), expected["base_identity"])
            if group == "profiles":
                self.assertEqual((ROOT / expected["previous_path"]).read_bytes(), previous)

    def test_prior_source_extension_missing_coerced_or_redefined_is_refused(self):
        mapping = json.loads((ROOT / profiles.RELATIONS).read_bytes())
        for name in profiles.RELEASE_V6_BASES:
            group = "profiles" if name == "release-unsigned-current-v6" else "components"
            current_name = {previous: current for current, previous in
                profiles.RELEASE_V49_COMPONENT_PREDECESSORS.items()}.get(name, name)
            row = mapping[group][current_name]
            retained = (ROOT / row["retained_driver"]).read_bytes()
            for key, value in (("base_edit_count", 0), ("base_edit_count", True),
                               ("base_edit_count", float(row["release_v6_extension"]["base_edit_count"])),
                               ("previous_path", "another/source.py"),
                               ("base_identity", {"bytes": 1, "sha256": "0" * 64})):
                changed = copy.deepcopy(row)
                changed["release_v6_extension"][key] = value
                with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                    profiles.release_v6_base(current_name, retained, changed)
            for value in (None, {}, "true", 1):
                with self.assertRaises(ValueError):
                    profiles.release_v6_base(current_name, retained, {**row, "release_v6_extension": value})

    def test_public_source_changes_are_refused_by_current_interval(self):
        actual = contract.identity
        for name in contract.RETAINED_PUBLIC_V5:
            def changed(path):
                return {"bytes": 0, "sha256": "0" * 64} if Path(path) == ROOT / name else actual(path)
            with self.subTest(name=name), patch.object(contract, "identity", side_effect=changed):
                with self.assertRaisesRegex(ValueError, "Unchanged retained Release source differs"):
                    contract.retained_sources(ROOT)

    def test_public_release_obligation_is_separate_and_keeps_genuine_v4_controls(self):
        import hia_current_workflow_v42 as routing
        import hia_workflow_source_scope_v42 as historical
        catalog = routing.reviewed_catalog(ROOT)
        row = catalog["workflows"][-1]
        self.assertEqual(row["path"], routing.RELEASE_V5_WORKFLOW)
        self.assertEqual(row["historical_head"], contract.PUBLIC_V5_HEAD)
        self.assertEqual(row["historical_blob"], "94f1aad08ef7cdab34f9cf9477d1e937bc84f195")
        old = historical.jobs((ROOT / row["path"]).read_bytes())
        self.assertNotIn("  push:", old[0])
        self.assertIn("EXPECTED_HEAD: " + contract.PUBLIC_V5_HEAD, next(iter(old[1].values())))
        jobs = historical.jobs((ROOT / routing.WORKFLOW).read_bytes())[1]
        for name in ("current-release-unsigned-current-graph-v4", "complete-release-unsigned-v2",
                     "current-release-unsigned-current-graph-v5"):
            self.assertIn("scripts/ci/run_current_profile_v49_release_unsigned_current_v6.py", jobs[name])
        current = jobs["current-release-unsigned-current-graph-v5"]
        for required in ("61e9e73113653c23fc53e6dba5e8bd68a1a08577", "d7624f818394c5d365f5d610dbd125396aa3cf7d",
                         '"$GITHUB_WORKSPACE/unsigned-v4-controls/scripts/ci/test_hia_release_unsigned_full_v4.py" -v',
                         "scripts/ci/test_hia_release_unsigned_current_v49.py -v",
                         "scripts/ci/hia_exact_ci_inputs_v49.py prepare", "scripts/ci/hia_exact_ci_inputs_v49.py archive",
                         "timeout-minutes: 240"):
            self.assertIn(required, current)


class ReleaseMetadataControls(unittest.TestCase):
    def setUp(self):
        self.graph = {"schema": contract.GRAPH_SCHEMA, "workspace_members": 29, "registry_packages": 162}
        self.observed = {"schema": "trnm.worker-decisions-source-default-metadata.v49", "workspace_members": 29,
                         "active_registry_packages": 157, "native_feature_default_enabled": False}

    def test_the_new_exact_graph_metadata_pair_is_accepted_as_data_only(self):
        self.assertEqual(contract.validate_current_metadata_report(self.graph, self.observed)["input_schema"],
                         "trnm.hia-public-exact-ci-inputs.v9")

    def test_even_consistent_retained_graph_pairs_are_refused(self):
        for schema, row in contract.compat.PROFILES.items():
            if schema == contract.GRAPH_SCHEMA:
                continue
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                contract.validate_current_metadata_report({**self.graph, "schema": schema},
                    {**self.observed, "schema": row["metadata_schema"]})

    def test_cross_namespace_missing_and_coerced_metadata_is_refused(self):
        for key, values in (("schema", ("trnm.generation-payment-default-metadata.v41", None)),
                            ("workspace_members", (28, 29.0, "29", True)),
                            ("active_registry_packages", (162, 157.0, "157", True)),
                            ("native_feature_default_enabled", (True, 0, "false", None))):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.validate_current_metadata_report(self.graph, {**self.observed, key: value})
            changed = dict(self.observed)
            del changed[key]
            with self.assertRaises(ValueError):
                contract.validate_current_metadata_report(self.graph, changed)

    def test_metadata_readback_binds_actual_command_and_raw_bytes(self):
        tool = Path(sys.executable).resolve(strict=True)
        metadata = {"fixture_only": True, "packages": [], "workspace_members": []}
        raw = json.dumps(metadata).encode()
        with tempfile.TemporaryDirectory(prefix="release-v5-source-control-") as temporary:
            output = Path(temporary)
            directory = output / "commands/complete-locked-metadata"
            directory.mkdir(parents=True)
            (directory / "stdout.raw").write_bytes(raw)
            (directory / "stderr.raw").write_bytes(b"")
            command = {"argv": [str(tool), "metadata", "--locked", "--offline", "--format-version=1",
                                 "--manifest-path", str(ROOT / "trillionnium/Cargo.toml")],
                       "cwd": str(ROOT / "trillionnium"), "exit_code": 0, "timed_out": False,
                       "timeout_seconds": 60, "tool_before": contract.identity(tool),
                       "tool_after": contract.identity(tool), "stdout": identity(raw), "stderr": identity(b"")}
            contract.save(directory / "command.json", command)
            self.assertEqual(set(contract.metadata_command_snapshot(ROOT, output, tool, metadata)),
                             {"command.json", "stdout.raw", "stderr.raw"})
            for key, value in (("exit_code", 1), ("exit_code", False), ("exit_code", "0"),
                               ("timed_out", 0), ("timed_out", "false"), ("cwd", "/another/source"),
                               ("stdout", identity(b"changed raw metadata"))):
                contract.save(directory / "command.json", {**command, key: value})
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    contract.metadata_command_snapshot(ROOT, output, tool, metadata)


if __name__ == "__main__":
    unittest.main()
