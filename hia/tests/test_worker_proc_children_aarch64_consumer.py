"""Actual Git/file controls for the explicit AArch64 ordinary child publication."""
from __future__ import annotations
import ast
import os
from pathlib import Path
import subprocess
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "hia/platform/worker_proc_children_aarch64_consumer_v1/"

def module(path, name):
    value = types.ModuleType(name)
    value.__file__ = str(path)
    value.__package__ = ""
    exec(compile(path.read_bytes(), str(path), "exec", dont_inherit=True), value.__dict__)
    return value

def ast_function(raw, name):
    nodes = [n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name == name]
    if len(nodes) != 1:
        raise AssertionError("exact function required: " + name)
    return ast.dump(nodes[0], include_attributes=False)

def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch", "-C", str(root),
                             *args], capture_output=True, env=env, timeout=30)
    if result.returncode:
        raise AssertionError((args, result.returncode, result.stdout, result.stderr))
    return result.stdout

class CurrentSourceControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prototype = module(ROOT / PREFIX / "publish.py", "_arm_child_candidate_controls")
        reference = Path(os.environ.get("TRNM_ARM_CHILD_TEST_REFERENCE_ROOT", str(ROOT))).resolve(strict=True)
        selector = os.environ.get("TRNM_ARM_CHILD_TEST_SELECTOR_ROOT")
        selector = Path(selector).resolve(strict=True) if selector else None
        cls.content = {}
        for name in cls.prototype.SOURCES:
            if selector is not None and name in (cls.prototype.CRATE + "build.rs", cls.prototype.LOADER):
                path = selector / name
            else:
                path = ROOT / name if (ROOT / name).is_file() else reference / name
            if path.is_symlink() or path.resolve(strict=True) != path or path.stat().st_nlink != 1:
                raise AssertionError("single actual source fixture input required: " + str(path))
            cls.content[name] = path.read_bytes()
        archive_path = os.environ.get("TRNM_ARM_CHILD_TEST_ARCHIVE")
        if archive_path:
            p = Path(archive_path)
            if p.is_symlink() or p.resolve(strict=True) != p or p.stat().st_nlink != 1:
                raise AssertionError("single actual retained archive fixture required")
            cls.archive = p.read_bytes()
        else:
            cls.archive = bytes.fromhex((ROOT / cls.prototype.HEX).read_text())
        cls.prototype.inspect_archive(cls.archive)
        cls.temp_base = Path(os.environ.get("TRNM_ARM_CHILD_TEST_TMP", "/var/tmp"))
        if cls.temp_base.resolve(strict=True) != cls.temp_base:
            raise AssertionError("canonical existing test scratch directory required")

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-arm-child-publication-", dir=self.temp_base)
        self.root = Path(self.temporary.name) / "source"
        self.root.mkdir()
        for name, raw in self.content.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(0o644)
        sources = {name: self.prototype.identity(raw) for name, raw in self.content.items()}
        self.original_manifest = self.prototype.manifest_bytes(sources, self.archive)
        for name, raw in ((self.prototype.MANIFEST, self.original_manifest),
                          (self.prototype.HEX, self.archive.hex().encode())):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
            p.chmod(0o644)
        git(self.root, "init", "-q", "-b", "feature/chain-hia-arm-child-source-control")
        self.commit()
        self.pub = module(self.root / PREFIX / "publish.py", "_actual_committed_arm_child_control")

    def tearDown(self):
        self.temporary.cleanup()

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "-c", "user.name=HIA Source Qualification", "-c",
            "user.email=hia-source-qualification@invalid", "commit", "-q", "-m", "Actual source fixture")
        self.head = git(self.root, "rev-parse", "HEAD").decode().strip()

    def reject(self, text=None):
        with self.assertRaisesRegex((ValueError, FileNotFoundError), text or "."):
            self.pub.verify_existing(self.root, self.head)

    def test_complete_real_commit_54_sources_and_two_outputs(self):
        result = self.pub.verify_existing(self.root, self.head)
        self.assertEqual((len(result["sources"]), len(result["outputs"])), (54, 2))
        self.assertIs(result["committed_sources_verified"], True)
        self.assertIs(result["committed_outputs_verified"], True)
        self.assertIs(result["native_execution_repeated_by_this_verifier"], False)
        self.assertIs(result["ordinary_worker_execution_claimed"], False)
        self.assertEqual(result["head"], self.head)
        self.assertEqual(result["native"]["borrowed_symbol"],
                         "trnm_worker_proc_children_borrowed_aarch64_v1")

    def test_wrong_actual_head_rejected(self):
        with self.assertRaisesRegex(ValueError, "expected HEAD"):
            self.pub.verify_existing(self.root, "0" * 40)

    def test_uncommitted_inside_source_cannot_fall_back(self):
        path = self.root / PREFIX / "CONTRACT.md"
        path.write_bytes(path.read_bytes() + b"\n")
        self.reject("clean checkout")

    def test_committed_changed_source_rejected_by_existing_manifest(self):
        path = self.root / PREFIX / "CONTRACT.md"
        path.write_bytes(path.read_bytes() + b"\n")
        self.commit()
        self.reject("current source/archive publication")

    def test_committed_selector_change_rejected_even_with_rebound_manifest(self):
        name = self.pub.LOADER
        (self.root / name).write_bytes((self.root / name).read_bytes() + b"\n")
        source = {n: self.pub.identity((self.root / n).read_bytes()) for n in self.pub.SOURCES}
        (self.root / self.pub.MANIFEST).write_bytes(self.pub.manifest_bytes(source, self.archive))
        self.commit()
        self.reject("reviewed selector")

    def test_committed_old_loader_change_rejected(self):
        name = self.pub.CRATE + "build_worker_proc_children.rs"
        (self.root / name).write_bytes((self.root / name).read_bytes() + b"\n")
        self.commit()
        self.reject("retained binding changed")

    def test_mode_0600_does_not_count_as_current_0644(self):
        (self.root / PREFIX / "CONTRACT.md").chmod(0o600)
        self.reject("non-executable source bytes/mode")

    def test_executable_class_change_is_rejected(self):
        (self.root / PREFIX / "CONTRACT.md").chmod(0o755)
        self.commit()
        self.reject("non-executable source bytes/mode")

    def test_hardlinked_source_is_rejected(self):
        os.link(self.root / PREFIX / "CONTRACT.md", Path(self.temporary.name) / "alias")
        self.reject("single regular source")

    def test_symlinked_source_is_rejected(self):
        p = self.root / PREFIX / "CONTRACT.md"
        moved = Path(self.temporary.name) / "foreign"
        p.rename(moved)
        p.symlink_to(moved)
        self.reject()

    def test_missing_source_is_rejected(self):
        (self.root / PREFIX / "CONTRACT.md").unlink()
        self.reject()

    def test_untracked_source_is_rejected(self):
        (self.root / "unlisted-current-source.py").write_text("pass\n")
        self.reject("clean checkout")

    def test_actual_foreign_git_environment_is_ignored(self):
        with mock.patch.dict(os.environ, {"GIT_DIR": str(Path(self.temporary.name) / "absent"),
                                         "GIT_WORK_TREE": "/this/is/not/the/current/root",
                                         "GIT_INDEX_FILE": "/this/is/not/the/current/index"}):
            result = self.pub.verify_existing(self.root, self.head)
        self.assertEqual(result["head"], self.head)

    def test_source_changed_then_restored_is_not_the_same_interval(self):
        view, entries, captured = self.pub.snapshot(self.root, self.head)
        p = self.root / PREFIX / "CONTRACT.md"
        raw = p.read_bytes()
        p.write_bytes(raw + b"\n")
        p.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "physical interval"):
            self.pub.unchanged(self.root, self.head, view, entries, captured)

    def test_manifest_duplicate_missing_or_extra_row_is_rejected(self):
        rows = self.original_manifest.splitlines(keepends=True)
        for changed in (b"".join(rows[:-1]), b"".join(rows[:-1] + [rows[-2]]),
                        self.original_manifest + b"unexpected\n"):
            with self.subTest(manifest=self.pub.identity(changed)):
                (self.root / self.pub.MANIFEST).write_bytes(changed)
                self.commit()
                self.reject("current source/archive publication")

    def test_noncanonical_hex_and_manifest_are_rejected(self):
        for value in (self.archive.hex().upper().encode(), self.archive.hex().encode() + b"\n"):
            with self.subTest(hex=self.pub.identity(value)):
                (self.root / self.pub.HEX).write_bytes(value)
                self.commit()
                self.reject("canonical complete archive hex")
        (self.root / self.pub.HEX).write_bytes(self.archive.hex().encode())
        (self.root / self.pub.MANIFEST).write_bytes(self.original_manifest.replace(b"\n", b"\r\n"))
        self.commit()
        self.reject("current source/archive publication")

    def test_changed_archive_cannot_self_rebind_its_qualified_identity(self):
        altered = bytearray(self.archive)
        altered[-1] ^= 1
        row = self.pub.identity(altered)
        wanted = f"archive {self.pub.ARCHIVE['bytes']} {self.pub.ARCHIVE['sha256']}\n".encode()
        replacement = f"archive {row['bytes']} {row['sha256']}\n".encode()
        (self.root / self.pub.HEX).write_bytes(altered.hex().encode())
        (self.root / self.pub.MANIFEST).write_bytes(self.original_manifest.replace(wanted, replacement))
        self.commit()
        self.reject("qualified complete AArch64 archive")

    def test_bool_and_extra_fields_are_not_source_identities(self):
        source = {n: self.pub.identity(raw) for n, raw in self.content.items()}
        first = self.pub.SOURCES[0]
        for bad in ({"bytes": True, "sha256": source[first]["sha256"]},
                    {**source[first], "extra": 0}, {"bytes": 1.0, "sha256": source[first]["sha256"]}):
            with self.subTest(identity=bad):
                changed = dict(source)
                changed[first] = bad
                with self.assertRaisesRegex(ValueError, "typed source identity"):
                    self.pub.manifest_bytes(changed, self.archive)

    def test_literal_loader_roster_cannot_omit_duplicate_or_include_output(self):
        raw = self.content[self.pub.LOADER]
        first, second = self.pub.SOURCES[0].encode(), self.pub.SOURCES[1].encode()
        for changed in (raw.replace(first, second), raw.replace(first, self.pub.MANIFEST.encode()),
                        raw.replace(b'"' + first + b'",', b"", 1)):
            with self.subTest(loader=self.pub.identity(changed)):
                with self.assertRaisesRegex(ValueError, "54-input"):
                    self.pub.loader_sources(changed)

    def test_source_output_dag_and_literal_roster_are_exact(self):
        self.assertEqual(self.pub.loader_sources(self.content[self.pub.LOADER]), self.pub.SOURCES)
        self.assertEqual(tuple(sorted(self.pub.SOURCES)), self.pub.SOURCES)
        self.assertFalse(set(self.pub.SOURCES).intersection(self.pub.OUTPUTS))
        self.assertEqual(len(self.original_manifest.splitlines()), 57)

    def test_original_caller_contract_and_seven_helper_asts_are_retained(self):
        original = self.content["hia/platform/worker_proc_children_consumer_v1/publish.py"]
        current = self.content[PREFIX + "publish.py"]
        self.assertEqual(ast_function(original, "caller_contract"), ast_function(current, "caller_contract"))
        original = self.content["hia/platform/worker_proc_children_consumer_v1/qualify.py"]
        current = self.content[PREFIX + "qualify.py"]
        for name in ("rust_observations", "environment", "artifact_identity", "cargo_identity",
                     "anyhow_inputs", "command_runner", "unittest_complete"):
            with self.subTest(helper=name):
                self.assertEqual(ast_function(original, name), ast_function(current, name))

    def test_outside_root_cannot_claim_committed_current_publisher(self):
        with self.assertRaisesRegex(ValueError, "actual committed current path"):
            self.pub.verify_existing(Path(self.temporary.name), self.head)

    def test_full_two_member_archive_and_both_real_object_identities(self):
        result = self.pub.inspect_archive(self.archive)
        self.assertEqual(tuple(result["members"]), ("child-arm.o", "child-abi.o"))
        self.assertEqual(result["archive"], self.pub.ARCHIVE)
        self.assertEqual(result["members"], self.pub.MEMBERS)
        self.assertEqual(result["target"], "aarch64-unknown-linux-gnu")

    def test_qualifier_has_full_two_configs_and_strict_elf_binding(self):
        raw = self.content[PREFIX + "qualify.py"]
        tree = ast.parse(raw)
        run = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run")
        loops = [n for n in ast.walk(run) if isinstance(n, ast.For)
                 and isinstance(n.target, ast.Name) and n.target.id == "selected"]
        self.assertEqual(len(loops), 1)
        self.assertEqual(ast.literal_eval(loops[0].iter), (False, True))
        strings = {n.value for n in ast.walk(run) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertTrue({"test", "clippy", "--all-targets", "-D", "warnings", "aarch64-direct"} <= strings)
        image = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "ordinary_binary")
        calls = {n.func.attr for n in ast.walk(image) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        self.assertTrue({"bind_child_step", "bind_adapter", "executable_policy"} <= calls)
        self.assertIn("materialized_source_state", raw.decode())
        self.assertIn('"retained_x64_44_reexecuted": False', raw.decode())


    def test_full_tests_reject_ignored_filtered_and_measured_methods(self):
        import re
        tree = ast.parse(self.content[PREFIX + "qualify.py"])
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run")
        loop = next(n for n in ast.walk(function) if isinstance(n, ast.For)
                    and isinstance(n.target, ast.Name) and n.target.id == "selected")
        start = next(i for i, n in enumerate(loop.body)
                     if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                     and n.targets[0].id == "execution")
        actual_guard = ast.Module(body=loop.body[start:start + 3], type_ignores=[])
        self.assertIsInstance(actual_guard.body[-1], ast.Expr)
        helpers = ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef)
                                 and n.name in ("need", "rust_observations")], type_ignores=[])
        namespace = {"re": re}
        exec(compile(helpers, "actual-current-helpers", "exec"), namespace)
        for changed in (None, "ignored", "filtered", "measured"):
            counters = {"ignored": 0, "filtered": 0, "measured": 0}
            if changed is not None:
                counters[changed] = 1
            raw = ("test retained::example ... ok\n"
                   f"test result: ok. 1 passed; 0 failed; {counters['ignored']} ignored; "
                   f"{counters['measured']} measured; {counters['filtered']} filtered out;\n").encode()
            actual, _, _ = namespace["rust_observations"](raw)
            report = {"commands": [{"rust_execution": actual}], "ordinary_test_counts": {}}
            scope = {**namespace, "report": report, "label": "selected"}
            with self.subTest(changed=changed):
                if changed is None:
                    exec(compile(actual_guard, "actual-current-run-guard", "exec"), scope)
                else:
                    with self.assertRaisesRegex(ValueError, "may not ignore, filter, or measure"):
                        exec(compile(actual_guard, "actual-current-run-guard", "exec"), scope)
                self.assertEqual(report["ordinary_test_counts"]["selected"], actual)

if __name__ == "__main__":
    unittest.main(verbosity=2)
