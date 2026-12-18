#!/usr/bin/env python3
"""Controls for the explicit V5 source derivation; none is a native receipt."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.release_unsigned_current_graph_v5 import contract as c


def stage_calls(raw):
    tree = ast.parse(raw)
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == "stage"]
    return [ast.dump(node, include_attributes=False) for node in sorted(calls, key=lambda node: node.lineno)]


class ReleaseV5Controls(unittest.TestCase):
    def test_complete_historical_sources_are_byte_frozen(self):
        self.assertEqual(c.verify_retained_sources(ROOT), c.RETAINED_V4)
        self.assertEqual(c.retained_sources(ROOT), c.RETAINED_V3)
        self.assertEqual(c.CURRENT_INPUTS_IDENTITY, c.compat.V41_READER_IDENTITY)

    def test_every_derivation_has_an_exact_complete_inverse(self):
        for name in c.BASE_PATHS:
            raw = c.derived_source(name)
            compile(raw, str(ROOT / c.BASE_PATHS[name]), "exec", dont_inherit=True)
            restored = raw.decode("utf-8")
            for before, after, count in reversed(c.DERIVATIONS[name]):
                self.assertEqual(restored.count(after), count)
                restored = restored.replace(after, before)
            self.assertEqual(restored.encode(), c.retained_bytes(name))

    def test_complete_original_commands_and_deadlines_are_unchanged(self):
        for name, original in (("driver", "scripts/ci/hia_release_unsigned_full_v3.py"),
                               ("current", "hia/platform/release_unsigned_full_v3/current.py")):
            self.assertEqual(stage_calls(c.derived_source(name)), stage_calls((ROOT / original).read_bytes()))
        raw = c.derived_source("current")
        for fragment in (b'current_calls=12, current_selfhost_matches=12',
                         b'current_direct_matches=5, direct_cases_outside_unchanged_extent=7',
                         b'commands == 29', b'"timeout_seconds"] == 900',
                         b'"tests_modified": False, "test_filter_used": False'):
            self.assertIn(fragment, raw)

    def test_actual_current_graph_uses_the_v41_authority(self):
        head = subprocess.check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"],
                                       cwd=ROOT, stderr=subprocess.PIPE, timeout=30).decode().strip()
        reader = c.current_input_reader(ROOT, head)
        graph, authority = c.producer_graph(ROOT, head, reader)
        self.assertEqual(graph["schema"], c.GRAPH_SCHEMA)
        self.assertEqual((graph["workspace_members"], graph["registry_packages"]), (29, 162))
        self.assertEqual(Path(authority.__file__), ROOT / "scripts/ci/hia_exact_ci_graph_v41.py")
        self.assertIs(graph["runtime_equivalence_claimed"], False)

    def test_only_the_exact_v7_v41_header_pair_is_admitted(self):
        for schema, profile in c.compat.PROFILES.items():
            graph = {"schema": schema, "workspace_members": 29, "registry_packages": 162}
            prepared = {"schema": profile["input_schema"], "producer_graph": graph, "workspace_members": 29}
            if schema == c.GRAPH_SCHEMA:
                self.assertEqual(c.require_current_pair(prepared, graph)["input_schema"], c.INPUT_SCHEMA)
            else:
                with self.assertRaises(ValueError):
                    c.require_current_pair(prepared, graph)
            other = {**prepared, "schema": "trnm.hia-public-exact-ci-inputs.v1"}
            with self.assertRaises(ValueError):
                c.require_current_pair(other, graph)

    def test_metadata_domain_cannot_relabel_an_older_graph(self):
        for schema, profile in c.compat.PROFILES.items():
            graph = {"schema": schema, "workspace_members": 29, "registry_packages": 162}
            observation = {"schema": profile["metadata_schema"], "workspace_members": 29,
                           "active_registry_packages": 157, "native_feature_default_enabled": False}
            if schema == c.GRAPH_SCHEMA:
                self.assertEqual(c.validate_current_metadata_report(graph, observation)["input_schema"], c.INPUT_SCHEMA)
                with self.assertRaises(ValueError):
                    c.validate_current_metadata_report(graph, {**observation, "native_feature_default_enabled": True})
            else:
                with self.assertRaises(ValueError):
                    c.validate_current_metadata_report(graph, observation)

    def test_actual_entry_modules_load_in_the_new_namespace(self):
        from hia.platform.release_unsigned_current_graph_v5 import current
        self.assertEqual(Path(current.__file__), ROOT / c.V5_PLATFORM / "current.py")
        self.assertEqual(current.build_and_test.__module__, current.__name__)
        loaded = runpy.run_path(str(ROOT / "scripts/ci/hia_release_unsigned_full_v5.py"),
                                run_name="release_v5_source_control")
        self.assertEqual(loaded["ROOT"], ROOT)
        self.assertIs(loaded["current"], current)
        self.assertTrue(callable(loaded["qualify"]))

    def test_new_launchers_are_exact_bytes(self):
        self.assertEqual((ROOT / c.V5_PLATFORM / "current.py").read_bytes(), c.launcher("current"))
        self.assertEqual((ROOT / "scripts/ci/hia_release_unsigned_full_v5.py").read_bytes(), c.launcher("driver"))

    def test_original_metadata_raw_reader_remains_complete(self):
        # Positive source-control data only; no Cargo execution is claimed.
        cargo = Path(sys.executable).resolve(strict=True)
        data = {"source_control_fixture": True, "packages": [], "workspace_members": []}
        raw = (json.dumps(data, sort_keys=True) + "\n").encode()
        with tempfile.TemporaryDirectory(prefix="ru5-") as temporary:
            output = Path(temporary).resolve(strict=True)
            directory = output / "commands/complete-locked-metadata"
            directory.mkdir(parents=True)
            (directory / "stdout.raw").write_bytes(raw)
            (directory / "stderr.raw").write_bytes(b"")
            c.save(directory / "command.json", {
                "argv": [str(cargo), "metadata", "--locked", "--offline", "--format-version=1",
                         "--manifest-path", str(ROOT / "trillionnium/Cargo.toml")],
                "cwd": str(ROOT / "trillionnium"), "exit_code": 0, "timed_out": False,
                "timeout_seconds": 60, "tool_before": c.identity(cargo), "tool_after": c.identity(cargo),
                "stdout": c.bytes_identity(raw), "stderr": c.bytes_identity(b"")})
            self.assertEqual(c.metadata_command_snapshot(ROOT, output, cargo, data),
                             {name: c.identity(directory / name) for name in ("command.json", "stdout.raw", "stderr.raw")})

    def test_workflow_keeps_all_original_controls_and_pinned_sources(self):
        text = (ROOT / ".github/workflows/release-unsigned-current-graph-v5.yml").read_text()
        for value in ("timeout-minutes: 240", "contents: read", "cancel-in-progress: false",
                      "ref: " + c.V4_CONTROL_HEAD, "ref: " + c.DONOR,
                      "ref: f33d8da316de8fdf27b504371f1a5310997ff548",
                      'unsigned-v4-controls/scripts/ci/test_hia_release_unsigned_full_v4.py" -v',
                      "scripts/ci/test_hia_release_unsigned_full_v5.py -v",
                      "scripts/ci/test_hia_exact_ci_graph_v41.py -v",
                      "scripts/ci/hia_exact_ci_inputs_v41.py prepare",
                      "scripts/ci/hia_release_unsigned_full_v5.py", "if: always()"):
            self.assertIn(value, text)


if __name__ == "__main__":
    unittest.main()
