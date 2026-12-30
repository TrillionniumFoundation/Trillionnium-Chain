"""Finite data controls and a separate genuine committed-current admission."""
from __future__ import annotations
import copy
import inspect
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import shutil
import unittest

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "hia/platform/worker_proc_children_aarch64_main_v1/"
path = ROOT / PREFIX / "publish.py"
spec = importlib.util.spec_from_file_location("_actual_main_child_publication", path)
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
CURRENT_ADMISSION_COMPLETED = False

def source_fixture_root():
    value = os.environ.get("TRNM_HIA_CHILD_CURRENT_FIXTURE_ROOT")
    if value:
        if "--data-only" not in sys.argv:
            raise ValueError("external source data fixture is forbidden for current qualification")
        root = Path(value)
        if not root.is_absolute() or root.resolve(strict=True) != root:
            raise ValueError("canonical explicit data-only fixture")
        return root
    return ROOT

def actual_caller_bytes():
    raw, _ = p.read(source_fixture_root() / p.CALLER)
    if p.identity(raw) != p.CURRENT_CALLERS[p.CALLER]:
        raise ValueError("caller data differs from the exact reviewed composition")
    return raw

def serialize_roster(value):
    return ("\n".join(key + " = " + repr(item) for key, item in value.items()) + "\n").encode()

class DataControls(unittest.TestCase):
    def roster_fixture(self, value=None, raw=None):
        folder = Path(tempfile.mkdtemp(prefix="trnm-combined-child-data-"))
        self.addCleanup(shutil.rmtree, folder)
        path = folder / "source_roster.py"
        path.write_bytes(raw if raw is not None else serialize_roster(p.ROSTER if value is None else value))
        path.chmod(0o644)
        return path

    def refused_roster(self, modify):
        value = copy.deepcopy(p.ROSTER)
        modify(value)
        with self.assertRaises((ValueError, TypeError, SyntaxError)):
            p.read_roster(self.roster_fixture(value))

    def test_01_complete_old_and_current_roster(self):
        value, raw, state = p.read_roster(ROOT / PREFIX / "source_roster.py")
        self.assertEqual(value["SOURCES"], p.SOURCES)
        self.assertEqual(len(p.SOURCES), 346)
        self.assertTrue(set(p.RETAINED_SOURCES) <= set(p.SOURCES))
        self.assertTrue(set(p.OWN) <= set(p.SOURCES))
        self.assertFalse(set(p.OUTPUTS) & set(p.SOURCES))
        self.assertEqual(raw, p.ROSTER_BYTES)
        self.assertEqual(state["mode"], 0o644)

        # Exercise the exact ordinary-suite reader and bind its expected count
        # to every real data and committed method in this source file.
        import ast
        import re
        qualifier_path = ROOT / PREFIX / "qualify.py"
        qualifier_raw, _ = p.read(qualifier_path)
        qualifier_tree = ast.parse(qualifier_raw, filename=str(qualifier_path))
        counts = [call.args[2].value
                  for call in ast.walk(qualifier_tree)
                  if isinstance(call, ast.Call)
                  and isinstance(call.func, ast.Name)
                  and call.func.id == "unittest_complete"
                  and len(call.args) == 3
                  and isinstance(call.args[1], ast.Constant)
                  and call.args[1].value == "main-source-controls"
                  and isinstance(call.args[2], ast.Constant)]
        suite_tree = ast.parse(Path(__file__).read_bytes(), filename=__file__)
        methods = {node.name: [item.name for item in node.body
                              if isinstance(item, ast.FunctionDef)
                              and item.name.startswith("test_")]
                   for node in suite_tree.body
                   if isinstance(node, ast.ClassDef)
                   and node.name in ("DataControls", "GenuineCurrentAdmission")}
        self.assertEqual({name: len(value) for name, value in methods.items()},
                         {"DataControls": 24, "GenuineCurrentAdmission": 1})
        self.assertEqual(counts, [sum(map(len, methods.values()))])
        helpers = [node for node in qualifier_tree.body
                   if isinstance(node, ast.FunctionDef)
                   and node.name in ("need", "unittest_complete")]
        self.assertEqual({node.name for node in helpers},
                         {"need", "unittest_complete"})
        scope = {"publish": p, "re": re}
        exec(compile(ast.Module(body=helpers, type_ignores=[]),
                     str(qualifier_path), "exec", dont_inherit=True), scope)
        with tempfile.TemporaryDirectory(prefix="trnm-main-child-count-") as temporary:
            output = Path(temporary)
            stream = output / "main-source-controls.stderr.raw"
            stream.write_bytes(b"Ran 25 tests in 0.001s\n\nOK\n")
            stream.chmod(0o644)
            scope["unittest_complete"](output, "main-source-controls", counts[0])
            for count in (23, 24, 26):
                stream.write_bytes(("Ran " + str(count)
                                    + " tests in 0.001s\n\nOK\n").encode())
                with self.subTest(reported_count=count), self.assertRaises(ValueError):
                    scope["unittest_complete"](output, "main-source-controls", counts[0])
            stream.write_bytes(b"Ran 25 tests in 0.001s\n\nOK (skipped=1)\n")
            with self.assertRaises(ValueError):
                scope["unittest_complete"](output, "main-source-controls", counts[0])

    def test_02_actual_loader_has_complete_literal_scope(self):
        raw, _ = p.read(ROOT / p.LOADER)
        self.assertEqual(p.loader_sources(raw), p.SOURCES)

    def test_03_actual_composed_caller_retains_scan_and_ownership(self):
        value = p.task_directory_caller_contract(actual_caller_bytes())
        self.assertEqual(value, {"original_child_scan_sha256": p.CHILD_SCAN_SHA256,
                                  "original_ownership_sha256": p.OWNERSHIP_SHA256})

    def test_04_changed_selected_child_scan_is_refused(self):
        raw = actual_caller_bytes()
        old = b"children.extend(super::super::native_proc_children::parse(&bytes)?);"
        self.assertEqual(raw.count(old), 1)
        with self.assertRaises(ValueError):
            p.task_directory_caller_contract(raw.replace(old, b"children.extend(Vec::<u32>::new());", 1))

    def test_05_changed_ownership_function_is_refused(self):
        raw = actual_caller_bytes()
        old = b"fn retry_malformed_proc_numbers("
        self.assertEqual(raw.count(old), 1)
        with self.assertRaises(ValueError):
            p.task_directory_caller_contract(raw.replace(old, b"fn altered_retry_malformed_proc_numbers(", 1))

    def test_06_duplicate_roster_assignment_is_refused(self):
        with self.assertRaises(ValueError):
            p.read_roster(self.roster_fixture(raw=p.ROSTER_BYTES + b"\nFROZEN = False\n"))

    def test_07_executable_roster_statement_is_refused(self):
        with self.assertRaises(ValueError):
            p.read_roster(self.roster_fixture(raw=p.ROSTER_BYTES + b"\nimport os\n"))

    def test_08_reordered_source_names_are_refused(self):
        self.refused_roster(lambda v: v.__setitem__("SOURCES", tuple(reversed(v["SOURCES"]))))

    def test_09_missing_retained_source_is_refused(self):
        def modify(value):
            name = p.RETAINED_SOURCES[0]
            value["SOURCES"] = tuple(n for n in value["SOURCES"] if n != name)
            value["SOURCE_MODES"].pop(name)
        self.refused_roster(modify)

    def test_10_unknown_loader_source_is_refused(self):
        raw, _ = p.read(ROOT / p.LOADER)
        old = json.dumps(p.SOURCES[0]).encode()
        self.assertEqual(raw.count(old), 1)
        with self.assertRaises(ValueError):
            p.loader_sources(raw.replace(old, b'"unknown-current-source.py"', 1))

    def test_11_boolean_source_mode_is_refused(self):
        self.refused_roster(lambda v: v["SOURCE_MODES"].__setitem__(p.SOURCES[0], True))

    def test_12_undeclared_private_source_mode_is_refused(self):
        self.refused_roster(lambda v: v["SOURCE_MODES"].__setitem__(p.SOURCES[0], 0o640))

    def test_13_missing_source_permission_is_refused(self):
        self.refused_roster(lambda v: v["SOURCE_MODES"].pop(p.SOURCES[0]))

    def test_14_duplicate_nested_literal_key_is_refused(self):
        raw = serialize_roster(p.ROSTER)
        old = "SOURCE_EPOCH = " + repr(p.SOURCE_EPOCH)
        new = "SOURCE_EPOCH = {'bytes': " + str(p.SOURCE_EPOCH["bytes"]) + ", 'bytes': " + str(p.SOURCE_EPOCH["bytes"]) + ", 'sha256': " + repr(p.SOURCE_EPOCH["sha256"]) + "}"
        self.assertEqual(raw.count(old.encode()), 1)
        with self.assertRaises(ValueError):
            p.read_roster(self.roster_fixture(raw=raw.replace(old.encode(), new.encode(), 1)))

    def test_15_missing_finite_caller_identity_is_refused(self):
        self.refused_roster(lambda v: v["CURRENT_CALLERS"].pop(p.CALLER))

    def test_16_boolean_source_epoch_length_is_refused(self):
        self.refused_roster(lambda v: v["SOURCE_EPOCH"].__setitem__("bytes", True))

    def test_17_changed_literal_current_caller_pin_is_refused(self):
        raw, _ = p.read(ROOT / p.LOADER)
        old = p.CURRENT_CALLERS[p.CALLER]["sha256"].encode()
        self.assertEqual(raw.count(old), 1)
        with self.assertRaises(ValueError):
            p.loader_sources(raw.replace(old, b"0" * 64, 1))

    def test_18_actual_source_symlink_is_refused(self):
        path = self.roster_fixture()
        alias = path.with_name("alias.py")
        alias.symlink_to(path.name)
        with self.assertRaises(ValueError):
            p.read(alias)

    def test_19_actual_source_hardlink_is_refused(self):
        path = self.roster_fixture()
        os.link(path, path.with_name("second-link.py"))
        with self.assertRaises(ValueError):
            p.read(path)

    def test_20_same_inode_byte_restore_changes_physical_identity(self):
        path = self.roster_fixture()
        raw, before = p.read(path)
        with path.open("r+b") as stream:
            stream.write(raw + b"\n"); stream.flush(); os.fsync(stream.fileno())
            stream.seek(0); stream.write(raw); stream.truncate(); stream.flush(); os.fsync(stream.fileno())
        after_raw, after = p.read(path)
        self.assertEqual(raw, after_raw)
        self.assertEqual(before["physical"]["st_ino"], after["physical"]["st_ino"])
        self.assertNotEqual(before["physical"], after["physical"])

    def test_22_predecessor_is_required_keyword_on_all_public_entries(self):
        for function in (p.snapshot, p.build, p.verify_existing):
            parameter = inspect.signature(function).parameters["predecessor_root"]
            self.assertEqual(parameter.kind, inspect.Parameter.KEYWORD_ONLY)
            self.assertIs(parameter.default, inspect.Parameter.empty)

    def test_23_missing_previous_combined_source_is_refused(self):
        def modify(value):
            name = p.PREVIOUS_OWN[2]
            self.assertNotIn(name, p.RETAINED_SOURCES)
            value["SOURCES"] = tuple(n for n in value["SOURCES"] if n != name)
            value["SOURCE_MODES"].pop(name)
        self.refused_roster(modify)


    def test_24_genuine_K_partial_inverse_is_still_refused(self):
        raw = actual_caller_bytes()
        relation = p.TASK_DIRECTORY_INVERSE[0]
        for edit in reversed(relation["edits"]):
            self.assertEqual(raw.count(edit["new"].encode()), 1)
            raw = raw.replace(edit["new"].encode(), edit["old"].encode(), 1)
        self.assertEqual(p.identity(raw), relation["prior"])
        with self.assertRaises(ValueError):
            p.caller_contract(raw)
        with self.assertRaises(ValueError):
            p.task_directory_caller_contract(raw)

    def test_25_unchanged_old_guard_refuses_new_K_owner(self):
        raw = actual_caller_bytes()
        self.assertEqual(p.identity(raw), p.K_TASK_DIRECTORY_CALLER)
        with self.assertRaises(ValueError):
            p.caller_contract(raw)

class GenuineCurrentAdmission(unittest.TestCase):
    def test_21_real_current_eleven_root_contract_and_original_s_guard(self):
        global CURRENT_ADMISSION_COMPLETED
        names = ("baseline_root", "source_parent_root", "incoming_root", "publication_parent_root",
                 "subreaper_root", "bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root")
        roots = {name: Path(os.environ["TRNM_HIA_MAIN_" + name.upper()]) for name in names}
        head = p.git(ROOT, "rev-parse", "HEAD^{commit}").decode().strip()
        value = p.snapshot(ROOT, head, **roots)
        self.assertTrue(value["source_contract"]["source_contract"]["committed_source_verified"] is True)
        self.assertTrue(value["retained_s"]["original_result"]["committed_outputs_verified"] is True)
        self.assertTrue(value["source_contract"]["source_contract"]["genuine_predecessor_verified"] is True)
        self.assertEqual(value["predecessor_view"]["head"], p.PREDECESSOR_HEAD)
        self.assertEqual(value["predecessor_view"]["tree"], p.PREDECESSOR_TREE)
        p.unchanged(ROOT, head, value)
        CURRENT_ADMISSION_COMPLETED = True

if __name__ == "__main__":
    data_only = "--data-only" in sys.argv
    if data_only:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(DataControls)
    else:
        if os.environ.get("TRNM_HIA_CHILD_CURRENT_FIXTURE_ROOT"):
            raise ValueError("external fixture is forbidden for genuine current admission")
        suite = unittest.TestSuite((
            unittest.defaultTestLoader.loadTestsFromTestCase(DataControls),
            unittest.defaultTestLoader.loadTestsFromTestCase(GenuineCurrentAdmission)))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    row = {"schema": "trnm.main-child-source-controls.v1", "status": "PASS" if result.wasSuccessful() else "FAIL",
           "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
           "skipped": len(result.skipped), "data_only": data_only,
           "actual_current_admission_executed": CURRENT_ADMISSION_COMPLETED,
           "native_execution_qualified": False, "ordinary_execution_qualified": False}
    destination = os.environ.get("TRNM_HIA_MAIN_CONTROL_REPORT")
    if destination:
        target = Path(destination)
        if not target.is_absolute() or target.parent.resolve(strict=True) != target.parent:
            raise ValueError("canonical external control report")
        with target.open("xb") as stream:
            stream.write((json.dumps(row, sort_keys=True, indent=2) + "\n").encode())
    print(json.dumps(row), flush=True)
    raise SystemExit(0 if result.wasSuccessful() and not result.skipped else 1)
