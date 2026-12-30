"""Collection and execution controls for exact historical Worker methods.

The small protocol fixtures below are negative controls only. The complete
115-method qualification is run separately with all original source gates.
"""
import ast
from contextlib import contextmanager
from hashlib import sha256
import io
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from hia.tests import worker_audit_verified_fourteenth_parent as history
from hia.tools import component_partition as partition
from hia.tools import worker_suite


class HistoricalWorkerCollection(unittest.TestCase):
    def result(self):
        return unittest.TextTestRunner(stream=io.StringIO(), verbosity=0,
                                       resultclass=partition.ObservedResult)._makeResult()

    @contextmanager
    def protocol_fixture(self, methods, *, timeout=5, cleanup_error=False, setup=""):
        module = "hia.tests.test_worker_audit_original"
        source = ("import unittest\nimport time\nfrom pathlib import Path\n"
                  "class Fixture(unittest.TestCase):\n" + setup + methods)
        rows = []
        for node in ast.parse(source).body[-1].body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
                rows.append({"source_id": module + ".Fixture." + node.name,
                             "class": "Fixture", "method": node.name,
                             "body_sha256": sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()})
        rows.sort(key=lambda row: row["source_id"])
        state = {"closed": False, "bodies": []}

        @contextmanager
        def view(root, kind):
            with tempfile.TemporaryDirectory(prefix="trnm-historical-protocol-control-") as name:
                fixture = Path(name)
                state["fixture"] = fixture
                test = fixture / "hia/tests/test_worker_audit_original.py"
                test.parent.mkdir(parents=True)
                test.write_text(source)
                (fixture / "verified-fourteenth-current-source.json").write_text(
                    '{"schema":"synthetic-protocol-negative-control"}\\n'.replace('\\n', '\n'))
                try:
                    yield fixture
                finally:
                    try:
                        marker = fixture / "bodies.txt"
                        state["bodies"] = marker.read_text().splitlines() if marker.exists() else []
                        if test.read_text() != source:
                            raise ValueError("deliberate fixture source change refused")
                        if cleanup_error:
                            raise ValueError("deliberate cleanup refusal")
                    finally:
                        state["closed"] = True

        family = history._FamilyExecution(Path("/unused-protocol-control"), "original", rows, timeout)
        cases = [history._RemoteHistoricalCase(family, row) for row in rows]
        with patch.object(history, "_parent_view", view):
            try:
                yield family, cases, state
            finally:
                family.close()

    def test_all_115_original_methods_are_collected_without_running_a_body(self):
        observed = []
        for kind, (filename, count) in history.KINDS.items():
            loader = unittest.TestLoader()
            suite = loader.loadTestsFromName("hia.tests." + filename.removesuffix(".py"))
            self.assertEqual(loader.errors, [])
            cases = list(partition.flatten(suite))
            self.assertEqual(len(cases), count)
            self.assertEqual(suite.countTestCases(), count)
            expected = [row["source_id"] for row in history.source_cases(history.ROOT, kind)]
            self.assertEqual([case.id() for case in cases], expected)
            self.assertTrue(all(type(case).__module__ == "hia.tests." + filename.removesuffix(".py")
                                for case in cases))
            self.assertIsNone(suite.family.process)
            self.assertIsNone(suite.family.view)
            observed.extend(expected)
        self.assertEqual(len(observed), 115)
        self.assertEqual(len(set(observed)), 115)

    def test_opaque_suite_and_partial_or_reordered_guarded_selection_refuse(self):
        class Opaque(unittest.TestSuite):
            def countTestCases(self):
                return 1
        with self.assertRaisesRegex(ValueError, "hides tests"):
            list(partition.flatten(Opaque()))
        suite = history.VerifiedFourteenthSuite(history.ROOT, "path_format")
        ids = [case.id() for case in partition.flatten(suite)]
        for selected in (ids[:-1], list(reversed(ids)), ids + ids[:1]):
            with self.subTest(selected=selected), self.assertRaises(ValueError):
                partition.select_cases(suite, selected)
        self.assertIsNone(suite.family.process)
        selected = partition.select_cases(suite, ids)
        self.assertEqual(list(selected), [suite])

    def test_worker_reload_calls_module_hook_and_keeps_original_guard(self):
        name = "hia.tests.worker_collection_control_module"
        module = types.ModuleType(name)
        exec("""
import unittest
events = []
inside = False
class Original(unittest.TestCase):
    def test_a(self):
        self.assertTrue(inside)
        events.append("body-a")
    def test_b(self):
        self.assertTrue(inside)
        events.append("body-b")
class Guard(unittest.TestSuite):
    def run(self, result, debug=False):
        global inside
        events.append("enter")
        inside = True
        try:
            return super().run(result, debug)
        finally:
            inside = False
            events.append("leave")
def load_tests(loader, standard, pattern):
    events.append("load_tests")
    return Guard([standard])
""", module.__dict__)
        ids = [name + ".Original.test_a", name + ".Original.test_b"]
        with patch.dict(sys.modules, {name: module}), \
                patch.object(sys.modules["hia.tests"], "worker_collection_control_module", module, create=True):
            selected = worker_suite.load_selected_suite(name, ids)
            self.assertEqual(module.events, ["load_tests"])
            result = self.result()
            selected.run(result)
            self.assertTrue(result.wasSuccessful(), result.errors)
            self.assertEqual(result.started_tests, ids)
            self.assertEqual(result.finished_tests, ids)
            self.assertEqual(module.events, ["load_tests", "enter", "body-a", "body-b", "leave"])
            self.assertFalse(module.inside)
            with self.assertRaisesRegex(ValueError, "split or reorder"):
                worker_suite.load_selected_suite(name, ids[:1])

    def test_each_case_drives_one_actual_body_and_preserves_successful_subtests(self):
        methods = """
    def test_a(self):
        with open("bodies.txt", "a") as stream:
            stream.write("a\\n")
        with self.subTest(case="first"):
            self.assertEqual(1, 1)
    def test_b(self):
        with open("bodies.txt", "a") as stream:
            stream.write("b\\n")
"""
        with self.protocol_fixture(methods) as (family, cases, state):
            result = self.result()
            cases[0].run(result)
            self.assertEqual((state["fixture"] / "bodies.txt").read_text(), "a\n")
            self.assertEqual(result.testsRun, 1)
            self.assertEqual(family.position, 1)
            self.assertFalse(family.complete)
            deadline = family.deadline
            cases[1].run(result)
            family.finalize(result)
            self.assertEqual(family.deadline, deadline)
            self.assertTrue(result.wasSuccessful(), result.errors)
            self.assertEqual(state["bodies"], ["a", "b"])
            self.assertEqual(result.started_tests, [case.id() for case in cases])
            self.assertEqual(result.finished_tests, [case.id() for case in cases])
            self.assertTrue(family.complete)
            self.assertTrue(state["closed"])
            self.assertFalse(state["fixture"].exists())
            self.assertIsNotNone(family.process.poll())

    def test_reordered_and_repeated_invocations_cannot_reuse_a_pass(self):
        methods = """
    def test_a(self):
        with open("bodies.txt", "a") as stream:
            stream.write("a\\n")
    def test_b(self):
        with open("bodies.txt", "a") as stream:
            stream.write("b\\n")
"""
        with self.protocol_fixture(methods) as (family, cases, state):
            result = self.result()
            cases[1].run(result)
            self.assertFalse(result.wasSuccessful())
            self.assertEqual(result.testsRun, 0)
            self.assertIsNone(family.process)
        with self.protocol_fixture(methods) as (family, cases, state):
            result = self.result()
            cases[0].run(result)
            cases[0].run(result)
            family.finalize(result)
            self.assertFalse(result.wasSuccessful())
            self.assertEqual(result.testsRun, 1)
            self.assertEqual(state["bodies"], ["a"])
            self.assertFalse(family.complete)
            self.assertTrue(state["closed"])

    def test_failure_error_and_skip_keep_actual_method_attribution_and_fail_family(self):
        methods = """
    def test_a_failure(self):
        self.fail("deliberate original assertion")
    def test_b_error(self):
        raise RuntimeError("deliberate original exception")
    def test_c_skip(self):
        self.skipTest("deliberate original skip")
"""
        with self.protocol_fixture(methods) as (family, cases, state):
            result = self.result()
            unittest.TestSuite(cases).run(result)
            family.finalize(result)
            ids = [case.id() for case in cases]
            self.assertFalse(result.wasSuccessful())
            self.assertEqual(result.testsRun, 3)
            self.assertEqual(result.started_tests, ids)
            self.assertEqual(result.finished_tests, ids)
            self.assertEqual(result.failures[0][0].id(), ids[0])
            self.assertIn("deliberate original assertion", result.failures[0][1])
            self.assertTrue(any(test.id() == ids[1] and "deliberate original exception" in detail
                                for test, detail in result.errors))
            self.assertEqual([(test.id(), reason) for test, reason in result.skipped],
                             [(ids[2], "deliberate original skip")])
            self.assertFalse(family.complete)
            self.assertTrue(state["closed"])

    def test_class_fixture_error_does_not_invent_method_starts_or_finishes(self):
        setup = """
    @classmethod
    def setUpClass(cls):
        raise RuntimeError("deliberate original class fixture error")
"""
        with self.protocol_fixture("    def test_a(self):\n        self.fail('unreachable')\n",
                                   setup=setup) as (family, cases, state):
            result = self.result()
            cases[0].run(result)
            family.finalize(result)
            self.assertFalse(result.wasSuccessful())
            self.assertEqual(result.testsRun, 0)
            self.assertEqual(result.started_tests, [])
            self.assertEqual(result.finished_tests, [])
            self.assertTrue(any("deliberate original class fixture error" in detail
                                for _, detail in result.errors))
            self.assertTrue(state["closed"])

    def test_timeout_uses_one_family_deadline_and_never_invents_the_missing_finish(self):
        methods = """
    def test_a(self):
        time.sleep(0.3)
    def test_b(self):
        time.sleep(0.3)
"""
        with self.protocol_fixture(methods, timeout=0.5) as (family, cases, state):
            result = self.result()
            cases[0].run(result)
            deadline = family.deadline
            cases[1].run(result)
            family.finalize(result)
            self.assertEqual(family.deadline, deadline)
            self.assertFalse(result.wasSuccessful())
            self.assertLess(len(result.finished_tests), len(result.started_tests))
            self.assertFalse(family.complete)
            self.assertTrue(state["closed"])
            self.assertFalse(state["fixture"].exists())
            self.assertIsNotNone(family.process.poll())

    def test_missing_or_duplicate_child_events_cannot_claim_completion(self):
        methods = "    def test_a(self):\n        self.assertTrue(True)\n"
        variants = [
            history.CHILD.replace('self.event("stop", test)', 'emit("done", report={})'),
            history.CHILD.replace('self.event("start", test)',
                                  'self.event("start", test); self.event("start", test)'),
        ]
        for child in variants:
            with self.subTest(child=sha256(child.encode()).hexdigest()):
                with self.protocol_fixture(methods) as (family, cases, state):
                    with patch.object(history, "CHILD", child):
                        result = self.result()
                        cases[0].run(result)
                        family.finalize(result)
                    self.assertFalse(result.wasSuccessful())
                    self.assertFalse(family.complete)
                    self.assertLess(len(result.finished_tests), len(result.started_tests))
                    self.assertTrue(state["closed"])

    def test_original_fixture_change_and_cleanup_failure_cannot_become_a_pass(self):
        fixtures = [
            ("    def test_a(self):\n        Path(__file__).write_text('changed\\n')\n", False),
            ("    def test_a(self):\n        self.assertTrue(True)\n", True),
        ]
        for methods, cleanup_error in fixtures:
            with self.subTest(cleanup_error=cleanup_error):
                with self.protocol_fixture(methods, cleanup_error=cleanup_error) as (family, cases, state):
                    result = self.result()
                    cases[0].run(result)
                    family.finalize(result)
                    self.assertFalse(result.wasSuccessful())
                    self.assertFalse(family.complete)
                    self.assertTrue(state["closed"])
                    self.assertFalse(state["fixture"].exists())
                    self.assertEqual(result.started_tests, [cases[0].id()])
                    self.assertEqual(result.finished_tests, [cases[0].id()])

    def test_existing_arm_inverse_recovers_only_exact_git_leaf_inputs(self):
        from hia.tests import worker_audit_arm_source_view_v1 as current
        transition = current.arm.contract(history.ROOT)
        leaf = history.projection.leaf_integration.contract(history.ROOT)
        for name, row in transition["sources"].items():
            raw = history.projection.read_regular(history.ROOT / name)
            old = current.arm.inverse(name, raw, transition)
            self.assertEqual(current.arm.identity(old), leaf["sources"][name]["current"])
            self.assertEqual(old, current.git(history.ROOT, "show",
                                             current.arm.PREDECESSOR + ":" + name))
            for changed in (old, raw + b"\n", raw[:-1]):
                with self.subTest(name=name, bytes=len(changed)), self.assertRaises(ValueError):
                    current.arm.inverse(name, changed, transition)

    def test_current_view_mutation_refuses_without_mutating_physical_source(self):
        from hia.tests import worker_audit_arm_source_view_v1 as current
        transition = current.arm.contract(history.ROOT)
        before = {name: history.projection.read_regular(history.ROOT / name)
                  for name in transition["sources"]}
        with self.assertRaisesRegex(ValueError, "owned Worker leaf source view changed"):
            with current.current_view(history.ROOT) as view:
                path = view / next(iter(before))
                path.write_bytes(path.read_bytes() + b"\n")
        self.assertFalse(view.exists())
        self.assertEqual(before, {name: history.projection.read_regular(history.ROOT / name)
                                  for name in before})
