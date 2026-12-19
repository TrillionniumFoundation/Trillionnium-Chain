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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/ci"))

import hia_current_profile_v42 as profiles
from hia.platform.release_unsigned_current_graph_v5 import contract


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class ReleaseCurrentSourceControls(unittest.TestCase):
    def test_retained_v3_and_v4_sources_remain_byte_frozen(self):
        self.assertEqual(contract.retained_sources(ROOT), {**contract.RETAINED_V3, **contract.RETAINED_V4})
        self.assertEqual(identity((ROOT / "scripts/ci/hia_release_unsigned_full_v2.py").read_bytes()),
                         {"bytes": 25810, "sha256": "9b17a0cc71b9ed2b958e11b9cad6cb649fc6e4d081a47b7ce05edf40e1e5173f"})

    def test_all_current_sources_follow_the_explicit_complete_relation(self):
        relation = profiles.source_relation("release-unsigned-current-v5", ROOT)
        self.assertEqual(relation["current_schema"], "trnm.hia-current-profile.release-unsigned-current-v5.v42")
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
        self.assertEqual(stages("scripts/ci/run_current_profile_v42_release_unsigned_current_v5.py"),
                         stages("scripts/ci/hia_release_unsigned_full_v4.py"))
        self.assertEqual(stages(contract.NEW_PLATFORM + "/current.py"),
                         stages("hia/platform/release_unsigned_current_graph_v4/current.py"))

    def test_actual_tracked_reader_admits_only_current_v42_documents(self):
        head = subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
        reader = contract.current_input_reader(ROOT, head)
        graph, authority = contract.producer_graph(ROOT, head, reader)
        self.assertEqual(graph["schema"], contract.GRAPH_SCHEMA)
        self.assertEqual((graph["workspace_members"], graph["registry_packages"]), (29, 162))
        self.assertEqual(Path(authority.__file__).resolve(), ROOT / "scripts/ci/hia_exact_ci_graph_v42.py")
        self.assertIs(graph["runtime_equivalence_claimed"], False)

    def test_new_current_reports_do_not_use_an_old_release_namespace(self):
        current = (ROOT / contract.NEW_PLATFORM / "current.py").read_text()
        self.assertIn("trnm.release-unsigned-actual-current-crate.v5", current)
        self.assertIn("trnm.release-unsigned-actual-current-comparison.v5", current)
        for version in (3, 4):
            self.assertNotIn("trnm.release-unsigned-actual-current-crate.v" + str(version), current)
        self.assertEqual(contract.SCHEMA, "trnm.release-unsigned-current-graph-domains.v5")


class ReleaseMetadataControls(unittest.TestCase):
    def setUp(self):
        self.graph = {"schema": contract.GRAPH_SCHEMA, "workspace_members": 29, "registry_packages": 162}
        self.observed = {"schema": "trnm.generation-settlement-default-metadata.v42", "workspace_members": 29,
                         "active_registry_packages": 157, "native_feature_default_enabled": False}

    def test_the_new_exact_graph_metadata_pair_is_accepted_as_data_only(self):
        self.assertEqual(contract.validate_current_metadata_report(self.graph, self.observed)["input_schema"],
                         "trnm.hia-public-exact-ci-inputs.v8")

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
