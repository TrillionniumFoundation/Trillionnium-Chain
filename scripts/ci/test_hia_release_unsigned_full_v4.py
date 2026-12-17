#!/usr/bin/env python3
"""Source-only current graph and exact retained-code relation controls.

These tests do not run Cargo, native code, a donor capture or qualification.
--retained-root supports explicit uncommitted candidate review; normal CI uses
only the actual committed producer root.  No result is a native receipt.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest

CANDIDATE = Path(__file__).resolve().parents[2]
RETAINED = CANDIDATE
RELATIONS = json.loads('{"hia/platform/release_unsigned_current_graph_v4/current.py": {"edits": [{"new": "\\"\\"\\"Build complete V33-admitted current release and retain every V3 unsigned observation.\\"\\"\\"", "old": "\\"\\"\\"Build actual current release sources and compare complete unsigned projections.\\"\\"\\""}, {"new": "def build_and_test(root, output, metadata, env, stage, c, graph, authority):", "old": "def build_and_test(root, output, metadata, env, stage, c):"}, {"new": "    graph_admission = c.validate_current_metadata(root, graph, metadata, env, authority)\\n    rows = [r for r in metadata[\\"packages\\"] if r[\\"name\\"] == \\"trnm-release-bundle\\"]\\n    c.require(len(rows) == 1 and metadata[\\"workspace_root\\"] == str(workspace)\\n              and len(metadata[\\"workspace_members\\"]) == graph[\\"workspace_members\\"] == 29,\\n              \\"Complete independently admitted current release graph differs\\")", "old": "    rows = [r for r in metadata[\\"packages\\"] if r[\\"name\\"] == \\"trnm-release-bundle\\"]\\n    c.require(len(rows) == 1 and metadata[\\"workspace_root\\"] == str(workspace)\\n              and len(metadata[\\"workspace_members\\"]) == 28, \\"Actual current release graph differs\\")"}, {"new": "        \\"commands\\": {},\\n        \\"current_producer_graph\\": graph, \\"current_default_metadata_admission\\": graph_admission,\\n", "old": "        \\"commands\\": {},\\n"}, {"new": "              and report[\\"crate_features\\"] == [] and report[\\"default_features\\"] is False\\n              and report[\\"current_producer_graph\\"][\\"schema\\"] == c.GRAPH_SCHEMA\\n              and report[\\"current_default_metadata_admission\\"][\\"schema\\"] ==\\n                  \\"trnm.generation-local-mutation-default-metadata.v33\\"\\n              and report[\\"current_default_metadata_admission\\"][\\"workspace_members\\"] == 29,", "old": "              and report[\\"crate_features\\"] == [] and report[\\"default_features\\"] is False,"}, {"all": true, "count": 2, "new": "trnm.release-unsigned-actual-current-crate.v4", "old": "trnm.release-unsigned-actual-current-crate.v3"}, {"all": true, "count": 2, "new": "trnm.release-unsigned-actual-current-comparison.v4", "old": "trnm.release-unsigned-actual-current-comparison.v3"}, {"all": false, "count": 1, "new": "Build complete V33/V37-admitted current release", "old": "Build complete V33-admitted current release"}, {"all": false, "count": 1, "new": "              and c.validate_current_metadata_report(\\n                  report[\\"current_producer_graph\\"], report[\\"current_default_metadata_admission\\"]),", "old": "              and report[\\"current_producer_graph\\"][\\"schema\\"] == c.GRAPH_SCHEMA\\n              and report[\\"current_default_metadata_admission\\"][\\"schema\\"] ==\\n                  \\"trnm.generation-local-mutation-default-metadata.v33\\"\\n              and report[\\"current_default_metadata_admission\\"][\\"workspace_members\\"] == 29,"}], "original": "hia/platform/release_unsigned_full_v3/current.py", "original_identity": {"bytes": 18778, "sha256": "0d866cef2171d7021ec0e6f80e3b49c5b6b1ec14d416e80a816716f12007621d"}}, "scripts/ci/hia_release_unsigned_full_v4.py": {"edits": [{"new": "\\"\\"\\"Fresh unsigned source pair with complete V33 current Cargo admission and retained native suites.\\"\\"\\"", "old": "\\"\\"\\"Fresh unsigned HIA against independently built original and current Rust.\\"\\"\\""}, {"new": "import hashlib\\nimport types", "old": "import importlib.util"}, {"new": "from hia.platform.release_unsigned_current_graph_v4 import current", "old": "from hia.platform.release_unsigned_full_v3 import current"}, {"new": "original_suite_path = ROOT / \\"scripts/ci/hia_release_unsigned_full_v2.py\\"\\noriginal_suite_raw = original_suite_path.read_bytes()\\nif len(original_suite_raw) != 25810 or hashlib.sha256(original_suite_raw).hexdigest() != (\\n        \\"9b17a0cc71b9ed2b958e11b9cad6cb649fc6e4d081a47b7ce05edf40e1e5173f\\"):\\n    raise ValueError(\\"Unchanged original V2 suite source required\\")\\nv2_driver = types.ModuleType(\\"release_unsigned_v4_original_suite\\")\\nv2_driver.__file__ = str(original_suite_path)\\nv2_driver.__package__ = \\"\\"\\nexec(compile(original_suite_raw, str(original_suite_path), \\"exec\\", dont_inherit=True),\\n     v2_driver.__dict__)", "old": "spec = importlib.util.spec_from_file_location(\\n    \\"release_unsigned_v3_original_suite\\", ROOT / \\"scripts/ci/hia_release_unsigned_full_v2.py\\")\\nif spec is None or spec.loader is None:\\n    raise ValueError(\\"Actual retained V2 suite helper required\\")\\nv2_driver = importlib.util.module_from_spec(spec)\\nspec.loader.exec_module(v2_driver)"}, {"new": "    c = importlib.import_module(\\"hia.platform.release_unsigned_current_graph_v4.contract\\")", "old": "    c = importlib.import_module(\\"hia.platform.release_unsigned_full_v3.contract\\")"}, {"new": "              \\"V4 current graph contract came from another source\\")", "old": "              \\"V3 contract came from another source\\")"}, {"new": "\\"schema\\": \\"trnm.release-unsigned-current-graph-source-pair.v4\\"", "old": "\\"schema\\": \\"trnm.release-unsigned-current-source-pair.v3\\""}, {"new": "    admission_before = None\\n    current_reader = graph = graph_authority = metadata_command_before = None\\n", "old": "    admission_before = None\\n"}, {"new": "        c.save(output / \\"result.json\\", result)\\n        current_reader = c.current_input_reader(root)\\n        graph, graph_authority = c.producer_graph(root, args.expected_head, current_reader)\\n        result[\\"current_producer_graph\\"] = graph\\n        c.save(output / \\"current-producer-graph-before.json\\", graph)\\n        inputs_json = Path(args.inputs_json)", "old": "        c.save(output / \\"result.json\\", result)\\n        inputs_json = Path(args.inputs_json)"}, {"new": "            prepared, prepared_env = c.load_current_inputs(\\n                inputs_json, root, args.expected_head, current_reader, graph)", "old": "            prepared, prepared_env = helper.load_inputs(inputs_json, root, args.expected_head)"}, {"new": "result[\\"input_mode\\"] = \\"existing-current-v33-ci-receipt\\" if inputs_json else \\"explicit-existing-exact-tools\\"", "old": "result[\\"input_mode\\"] = \\"existing-original-ci-receipt\\" if inputs_json else \\"explicit-existing-exact-tools\\""}, {"new": "        metadata_command_before = c.metadata_command_snapshot(root, output, cargo, metadata)\\n        c.save(output / \\"current-metadata-command-before.json\\", metadata_command_before)\\n        registry_before = c.registry_snapshot(\\n            root, metadata, output / \\"registry\\", env, graph, graph_authority)", "old": "        registry_before = c.registry_snapshot(root, metadata, output / \\"registry\\", env)"}, {"new": "        current_before = current.build_and_test(\\n            root, output, metadata, env, stage, c, graph, graph_authority)", "old": "        current_before = current.build_and_test(root, output, metadata, env, stage, c)"}, {"new": "        after_admission = None\\n        after_graph = after_metadata_command = None\\n", "old": "        after_admission = None\\n"}, {"new": "                          \\"Executing V4 qualifier source changed\\")", "old": "                          \\"Executing v3 qualifier source changed\\")"}, {"new": "        if graph is not None and current_reader is not None:\\n            def unchanged_current_graph():\\n                reader = c.current_input_reader(root)\\n                after, authority = c.producer_graph(root, args.expected_head, reader)\\n                c.save(output / \\"current-producer-graph-after.json\\", after)\\n                c.require(after == graph, \\"Complete current V33 Cargo source graph changed\\")\\n                if metadata is not None and env is not None:\\n                    c.validate_current_metadata(root, after, metadata, env, authority)\\n                return c.identity(output / \\"current-producer-graph-after.json\\")\\n            after_graph = check(\\"complete-current-v33-graph\\", unchanged_current_graph)\\n\\n        if metadata_command_before is not None:\\n            def unchanged_current_metadata_command():\\n                after = c.metadata_command_snapshot(root, output, cargo, metadata)\\n                c.save(output / \\"current-metadata-command-after.json\\", after)\\n                c.require(after == metadata_command_before,\\n                          \\"Actual complete current metadata command or raw output changed\\")\\n                return after\\n            after_metadata_command = check(\\"complete-current-metadata-command\\", unchanged_current_metadata_command)\\n\\n        if prepared is not None and current_reader is not None:\\n", "old": "        if prepared is not None and helper is not None:\\n"}, {"new": "                after, after_env = c.load_current_inputs(\\n                    inputs_json, root, args.expected_head, current_reader, graph)", "old": "                after, after_env = helper.load_inputs(inputs_json, root, args.expected_head)"}, {"new": "\\"Current V33 CI preparation receipt or its source/tool/cache interval changed\\"", "old": "\\"Original CI preparation receipt or its source/tool/cache interval changed\\""}, {"new": "prepared_okay = check(\\"current-v33-prepared-inputs\\", unchanged_preparation)", "old": "prepared_okay = check(\\"original-prepared-inputs\\", unchanged_preparation)"}, {"new": "                after = c.registry_snapshot(\\n                    root, metadata, output / \\"registry\\", env, graph, graph_authority)", "old": "                after = c.registry_snapshot(root, metadata, output / \\"registry\\", env)"}, {"new": "\\"Current complete graph or locked source/archive interval changed\\"", "old": "\\"Original locked source/archive interval changed\\""}, {"new": "            after_domains is not None and after_admission is not None\\n            and after_graph is not None and metadata_command_before is not None\\n            and after_metadata_command == metadata_command_before\\n", "old": "            after_domains is not None and after_admission is not None\\n"}, {"new": "    c.require(Path(current.__file__).resolve(strict=True) == root / c.NEW_PLATFORM / \\"current.py\\",\\n              \\"V4 current builder came from another actual producer\\")\\n    output.mkdir(parents=True, mode=0o700)\\n", "old": "    output.mkdir(parents=True, mode=0o700)\\n"}, {"new": "if __name__ == \\"__main__\\":\\n    entry_path = ROOT / \\"scripts/ci/hia_exact_ci_python.py\\"\\n    entry_raw = entry_path.read_bytes()\\n    if len(entry_raw) != 3364 or hashlib.sha256(entry_raw).hexdigest() != (\\n            \\"4a2bd4620a56871c65199ff4e283a7b38f644f2ce60bb67011bd20dec7739fee\\"):\\n        raise ValueError(\\"Unchanged canonical Python entry source required\\")\\n    python_entry = types.ModuleType(\\"release_unsigned_v4_canonical_python\\")\\n    python_entry.__file__ = str(entry_path)\\n    python_entry.__package__ = \\"\\"\\n    exec(compile(entry_raw, str(entry_path), \\"exec\\", dont_inherit=True), python_entry.__dict__)\\n    python_entry.reexec_canonical_python()\\nfrom hia.platform.release_unsigned_current_graph_v4 import current", "old": "from hia.platform.release_unsigned_current_graph_v4 import current"}, {"all": true, "count": 2, "new": "c.current_input_reader(root, args.expected_head)", "old": "c.current_input_reader(root)"}, {"all": false, "count": 1, "new": "complete V33/V37 current Cargo admission", "old": "complete V33 current Cargo admission"}, {"all": false, "count": 1, "new": "existing-current-graph-ci-receipt", "old": "existing-current-v33-ci-receipt"}, {"all": false, "count": 1, "new": "Complete current Cargo source graph changed", "old": "Complete current V33 Cargo source graph changed"}, {"all": false, "count": 1, "new": "Current CI preparation receipt", "old": "Current V33 CI preparation receipt"}, {"all": false, "count": 1, "new": "complete-current-graph", "old": "complete-current-v33-graph"}, {"all": false, "count": 1, "new": "current-prepared-inputs", "old": "current-v33-prepared-inputs"}], "original": "scripts/ci/hia_release_unsigned_full_v3.py", "original_identity": {"bytes": 20982, "sha256": "ff855f8a9039e85364228e63bb4ba7888e508143df9aac03070caa5047c20f62"}}}')


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def source_contract():
    sys.path.insert(0, str(RETAINED))
    path = CANDIDATE / "hia/platform/release_unsigned_current_graph_v4/contract.py"
    module = types.ModuleType("trnm_release_v4_candidate_source_control")
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(path.read_bytes(), str(path), "exec", dont_inherit=True), module.__dict__)
    return module


class CurrentGraphSourceControls(unittest.TestCase):
    def test_exact_retained_full_source_relations(self):
        for name, relation in RELATIONS.items():
            with self.subTest(source=name):
                original = (RETAINED / relation["original"]).read_bytes()
                self.assertEqual(identity(original), relation["original_identity"])
                raw = (CANDIDATE / name).read_bytes()
                restored = raw.decode("utf-8")
                compile(raw, str(CANDIDATE / name), "exec", dont_inherit=True)
                for edit in reversed(relation["edits"]):
                    count = edit.get("count", 1)
                    self.assertEqual(restored.count(edit["new"]), count)
                    restored = restored.replace(edit["new"], edit["old"])
                self.assertEqual(restored.encode("utf-8"), original)
                self.assertEqual(ast.dump(ast.parse(restored), include_attributes=False),
                                 ast.dump(ast.parse(original), include_attributes=False))

    def test_complete_native_command_roster_and_deadlines_unchanged(self):
        def calls(path, name):
            tree = ast.parse(path.read_bytes())
            found = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Name) and node.func.id == name]
            return [ast.dump(node, include_attributes=False)
                    for node in sorted(found, key=lambda node: node.lineno)]
        self.assertEqual(
            calls(CANDIDATE / "scripts/ci/hia_release_unsigned_full_v4.py", "stage"),
            calls(RETAINED / "scripts/ci/hia_release_unsigned_full_v3.py", "stage"))
        self.assertEqual(
            calls(CANDIDATE / "hia/platform/release_unsigned_current_graph_v4/current.py", "stage"),
            calls(RETAINED / "hia/platform/release_unsigned_full_v3/current.py", "stage"))

    def test_actual_current_documents_and_unchanged_retained_sources(self):
        contract = source_contract()
        observed = contract.retained_sources(RETAINED)
        self.assertEqual(observed, contract.RETAINED_V3)
        self.assertEqual(identity((RETAINED / "scripts/ci/hia_exact_ci_python.py").read_bytes()),
                         {"bytes": 3364, "sha256":
                          "4a2bd4620a56871c65199ff4e283a7b38f644f2ce60bb67011bd20dec7739fee"})
        head = subprocess.check_output(
            ["git", "--no-replace-objects", "rev-parse", "HEAD"],
            cwd=RETAINED, stderr=subprocess.PIPE, timeout=30).decode().strip()
        reader = contract.current_input_reader(RETAINED, head)
        graph, authority = contract.producer_graph(RETAINED, head, reader)
        selected = contract.compat.profile(graph)
        self.assertEqual(graph["workspace_members"], 29)
        self.assertEqual(graph["registry_packages"], 162)
        if selected["input_schema"] == "trnm.hia-public-exact-ci-inputs.v3":
            self.assertEqual(graph["workspace_packages_added"], [])
        self.assertIs(graph["runtime_equivalence_claimed"], False)
        self.assertEqual(Path(authority.__file__).resolve(),
                         RETAINED / selected["authority"])

    def test_ordinary_metadata_command_readback_fixture(self):
        contract = source_contract()
        cargo = Path(sys.executable).resolve(strict=True)
        # Owned positive data fixture only. No Cargo process or native result exists.
        metadata = {"fixture_only": True, "packages": [], "workspace_members": []}
        raw = (json.dumps(metadata, sort_keys=True) + "\n").encode()
        with tempfile.TemporaryDirectory(prefix="trnm-release-v4-source-control-") as folder:
            output = Path(folder).resolve(strict=True)
            directory = output / "commands/complete-locked-metadata"
            directory.mkdir(parents=True)
            (directory / "stdout.raw").write_bytes(raw)
            (directory / "stderr.raw").write_bytes(b"")
            command = {
                "argv": [str(cargo), "metadata", "--locked", "--offline", "--format-version=1",
                         "--manifest-path", str(RETAINED / "trillionnium/Cargo.toml")],
                "cwd": str(RETAINED / "trillionnium"), "exit_code": 0, "timed_out": False,
                "timeout_seconds": 60, "seconds": 0.0,
                "tool_before": contract.identity(cargo), "tool_after": contract.identity(cargo),
                "stdout": identity(raw), "stderr": identity(b""),
            }
            contract.save(directory / "command.json", command)
            observed = contract.metadata_command_snapshot(RETAINED, output, cargo, metadata)
            self.assertEqual(observed, {name: contract.identity(directory / name)
                                       for name in ("command.json", "stdout.raw", "stderr.raw")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--retained-root", type=Path)
    selected, remaining = parser.parse_known_args()
    if selected.retained_root is not None:
        RETAINED = selected.retained_root.resolve(strict=True)
    unittest.main(argv=[sys.argv[0], *remaining])
