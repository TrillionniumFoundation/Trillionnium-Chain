"""Finite archive-binding tests; no product or native code runs.

The recovered Cargo event is retained byte for byte. Tests map only declared
filesystem paths into temporary targets. A separate read-only replay reviews
the actual unchanged a04 paths, complete raw build output and linked archive.
"""
from __future__ import annotations
import ast
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import types
from unittest import mock
import uuid

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PREFIX = "hia/platform/node_init_build_inputs_v1/"
CURRENT = PREFIX + "qualify.py"
LEGACY = "hia/platform/node_init_cleanup_v1/qualify.py"
HEX = "trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex"
SOURCE = Path(os.environ.get("TRNM_NODE_BUILD_INPUT_FIXTURE_ROOT", ROOT)).resolve()
LEGACY_PIN = {"bytes": 26036, "sha256": "2a67df0d19c7c2ae396a85b9dd26bbd783b390c0971115f2db83478f896acb3c"}
ARCHIVE_PIN = {"bytes": 47426, "sha256": "ef3f0b0168dd3ec047c1a57d0f7acb2eb01bd9e454c6a173f230f0591cecd0f4"}
ACTUAL_EVENT_RAW = b'{"reason":"build-script-executed","package_id":"path+file:///home/qian-qi/trnm-node-init-complete-inputs-c48d-a04/worktree/trillionnium/crates/trnm-sqlite-io-boundary#0.1.0","linked_libs":["static=trnm_node_init_io_hia_ef3f0b0168dd3ec0","static=trnm_sqlite_layout_witness"],"linked_paths":["native=/home/qian-qi/trnm-node-init-complete-inputs-c48d-a04/preparation-v2-native-output/targets/selected/ordinary/debug/build/trnm-sqlite-io-boundary-42c381cc6ec115f2/out","native=/home/qian-qi/trnm-node-init-complete-inputs-c48d-a04/preparation-v2-native-output/targets/selected/ordinary/debug/build/trnm-sqlite-io-boundary-42c381cc6ec115f2/out"],"cfgs":["node_init_io_hia","trnm_sqlite_layout_witness"],"env":[["TRNM_SQLITE3_BUILD_FENCE","sqlite-3.54.1-normal-native-linux-layout-v4"],["TRNM_SQLITE3_AMALGAMATION_SHA256","0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52"]],"out_dir":"/home/qian-qi/trnm-node-init-complete-inputs-c48d-a04/preparation-v2-native-output/targets/selected/ordinary/debug/build/trnm-sqlite-io-boundary-42c381cc6ec115f2/out"}'
ACTUAL_EVENT_SHA256 = "cf6094ebe316421d24cd16a0a4d624083f5e9030e0bfb02484a05f630e9453bf"
ACTUAL_STDOUT = {"bytes": 139553, "sha256": "ee968a559d5cc1c2861eece8184c6fb91f7c4a63bd3bf5f9c42c003bf6800fa0"}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load(path, prefix):
    spec = importlib.util.spec_from_file_location(prefix + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TEMPLATE = load(ROOT / PREFIX / "build_inputs.py", "_current_input_policy_")


class UniqueArchivePathTests(unittest.TestCase):
    def setUp(self):
        guard = mock.patch("subprocess.Popen", side_effect=AssertionError(
            "process creation forbidden in archive-binding source tests"))
        guard.start()
        self.addCleanup(guard.stop)
        self.temporary = tempfile.TemporaryDirectory(prefix="node-archive-path-test-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "checkout"
        self.root.mkdir()
        names = set(TEMPLATE.FROZEN_FILES) | {TEMPLATE.BUILD, TEMPLATE.C_INPUT,
                                             TEMPLATE.MANIFEST, HEX}
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((SOURCE / name).read_bytes())
        for name in TEMPLATE.POLICY_FILES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / name).read_bytes())
        self.policy = load(self.root / PREFIX / "build_inputs.py", "_case_input_policy_")
        old_path = list(sys.path)
        try:
            # Isolate module namespaces, never functions or guards. Import the
            # full checked-in qualifier with its actual exact old helpers.
            with mock.patch.dict(sys.modules):
                sys.modules["build_inputs"] = self.policy
                for name in ("node_init_elf", "qualification_common", "store_original"):
                    sys.modules.pop(name, None)
                self.runner = load(self.root / CURRENT, "_unique_path_qualifier_")
        finally:
            sys.path[:] = old_path
        self.archive = bytes.fromhex((self.root / HEX).read_text())
        self.assertEqual(identity(self.archive), ARCHIVE_PIN)
        self.assertEqual(identity((self.root / LEGACY).read_bytes()), LEGACY_PIN)
        self.assertEqual(hashlib.sha256(ACTUAL_EVENT_RAW).hexdigest(), ACTUAL_EVENT_SHA256)
        self.target = self.base / "target"
        self.out = self.target / "build" / "boundary" / "out"
        self.out.mkdir(parents=True)
        self.artifact = self.out / ("lib" + self.runner.LIBRARY + ".a")
        self.artifact.write_bytes(self.archive)
        self.row = json.loads(ACTUAL_EVENT_RAW)
        self.original_row = copy.deepcopy(self.row)
        self.row["out_dir"] = str(self.out)
        self.row["linked_paths"] = ["native=" + str(self.out)
                                    for _ in self.original_row["linked_paths"]]
        self.metadata = {"boundary": self.row["package_id"]}
        lines = ["cargo:rustc-link-search=native=" + str(self.out),
                 "cargo:rustc-link-lib=static=" + self.runner.LIBRARY,
                 "cargo:metadata=node_init_io=selfhost", "cargo:rustc-cfg=node_init_io_hia",
                 "cargo:rustc-link-lib=static=trnm_sqlite_layout_witness",
                 "cargo:rustc-link-search=native=" + str(self.out),
                 "cargo:rustc-cfg=trnm_sqlite_layout_witness"]
        self.build_output = ("\n".join(lines) + "\n").encode()
        (self.out.parent / "output").write_bytes(self.build_output)
        self.evidence = self.base / "evidence"
        self.evidence.mkdir()

    def bind(self, mode="selected", rows=None):
        return self.runner.build_binding([self.row] if rows is None else rows,
                                         self.metadata, mode, self.target,
                                         self.archive, self.evidence)

    def test_recovered_duplicate_directory_identifies_one_archive_without_changing_event(self):
        self.assertEqual(len(self.original_row["linked_paths"]), 2)
        self.assertEqual(self.original_row["linked_paths"][0], self.original_row["linked_paths"][1])
        before = copy.deepcopy(self.row)
        record = self.bind()
        self.assertEqual(self.row, before)
        self.assertEqual(record["event"], before)
        self.assertEqual(len(record["event"]["linked_paths"]), 2)
        self.assertEqual(record["archive"]["path"], str(self.artifact))
        self.assertEqual(Path(record["archive"]["captured_path"]).read_bytes(), self.archive)
        self.assertEqual(Path(record["captured_output"]).read_bytes(), self.build_output)

    def test_one_path_still_accepts_exact_archive(self):
        self.row["linked_paths"] = self.row["linked_paths"][:1]
        self.assertEqual(self.bind()["archive"]["sha256"], ARCHIVE_PIN["sha256"])

    def test_two_distinct_paths_with_identical_bytes_are_refused(self):
        other = self.target / "another-build" / "out"
        other.mkdir(parents=True)
        (other / self.artifact.name).write_bytes(self.archive)
        self.row["linked_paths"] = ["native=" + str(self.out), "native=" + str(other)]
        with self.assertRaisesRegex(ValueError, "archive path is missing or duplicated"):
            self.bind()

    def test_missing_archive_is_refused(self):
        self.artifact.unlink()
        with self.assertRaisesRegex(ValueError, "archive path is missing or duplicated"):
            self.bind()

    def test_changed_archive_bytes_are_refused(self):
        self.artifact.write_bytes(self.archive[:-1] + bytes([self.archive[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "actual linked archive differs"):
            self.bind()

    def test_symlink_archive_is_refused(self):
        self.artifact.unlink()
        actual = self.base / "archive-copy.a"
        actual.write_bytes(self.archive)
        self.artifact.symlink_to(actual)
        with self.assertRaises(ValueError):
            self.bind()

    def test_hardlink_archive_is_refused(self):
        os.link(self.artifact, self.base / "second-link.a")
        with self.assertRaises(ValueError):
            self.bind()

    def test_symlink_search_directory_is_refused(self):
        alias = self.target / "linked-out"
        alias.symlink_to(self.out, target_is_directory=True)
        self.row["linked_paths"] = ["native=" + str(alias)]
        with self.assertRaisesRegex(ValueError, "search path leaves dedicated target"):
            self.bind()

    def test_search_directory_outside_target_is_refused(self):
        outside = self.base / "outside"
        outside.mkdir()
        (outside / self.artifact.name).write_bytes(self.archive)
        self.row["linked_paths"] = ["native=" + str(outside)]
        with self.assertRaisesRegex(ValueError, "search path leaves dedicated target"):
            self.bind()

    def test_duplicate_build_script_receipts_are_still_refused(self):
        with self.assertRaisesRegex(ValueError, "build-script receipt is absent or duplicated"):
            self.bind(rows=[self.row, copy.deepcopy(self.row)])

    def test_different_selected_library_is_still_refused(self):
        self.row["linked_libs"][0] += "_different"
        with self.assertRaisesRegex(ValueError, "cfg or native library differs"):
            self.bind()

    def test_default_c_witness_does_not_gain_hia_selection(self):
        self.row["cfgs"] = ["trnm_sqlite_layout_witness"]
        self.row["linked_libs"] = ["static=trnm_sqlite_layout_witness"]
        raw = ("cargo:rustc-cfg=trnm_sqlite_layout_witness\n"
               "cargo:rustc-link-lib=static=trnm_sqlite_layout_witness\n").encode()
        (self.out.parent / "output").write_bytes(raw)
        record = self.bind("default")
        self.assertIs(record["native_selection_absent"], True)
        self.assertNotIn("archive", record)

    def test_preimported_legacy_helper_names_are_refused(self):
        for name in ("node_init_elf", "qualification_common", "store_original"):
            with self.subTest(module=name):
                prior_path = list(sys.path)
                try:
                    with mock.patch.dict(sys.modules):
                        sys.modules["build_inputs"] = self.policy
                        for helper in ("node_init_elf", "qualification_common", "store_original"):
                            sys.modules.pop(helper, None)
                        foreign = types.ModuleType(name)
                        foreign.__file__ = "/foreign/" + name + ".py"
                        sys.modules[name] = foreign
                        with self.assertRaisesRegex(self.policy.PolicyError, "already imported"):
                            load(self.root / CURRENT, "_refused_import_qualifier_")
                finally:
                    sys.path[:] = prior_path

    def test_old_execution_functions_and_every_command_call_are_byte_semantic_equals(self):
        old = ast.parse((self.root / LEGACY).read_bytes())
        new = ast.parse((self.root / CURRENT).read_bytes())
        funcs = lambda tree: {node.name: ast.dump(node, include_attributes=False)
                             for node in tree.body if isinstance(node, ast.FunctionDef)}
        old_functions, new_functions = funcs(old), funcs(new)
        self.assertEqual(set(old_functions), set(new_functions))
        self.assertEqual(set(old_functions), {"tool_snapshot", "git_snapshot", "build_binding",
                         "mutation_controls", "cargo_environment", "execute_mode", "store_snapshot",
                         "comparable_store", "cli_argv", "execute_cli", "require_interval", "qualify", "main"})
        for name in set(old_functions) - {"build_binding", "qualify"}:
            self.assertEqual(old_functions[name], new_functions[name], name)
        def calls(tree):
            return [ast.dump(node, include_attributes=False) for node in ast.walk(tree)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "commands"
                    and node.func.attr == "run"]
        self.assertEqual(calls(old), calls(new))
        self.assertEqual(self.runner.SCHEMA, "trnm.node-init.build-input-initialization-qualification.v1")
        self.assertEqual(self.runner.QUALIFIER_PATH, CURRENT)
        self.assertIn(CURRENT, self.runner._BOOTSTRAP_SOURCES)
        self.assertIn("hia/tests/test_node_init_build_inputs_qualifier_v1.py",
                      self.runner._BOOTSTRAP_SOURCES)


if __name__ == "__main__":
    unittest.main()
