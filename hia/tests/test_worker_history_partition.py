"""Discovery and refusal controls for exact retained Worker guard execution."""
from __future__ import annotations

import copy
import hashlib
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest import mock

from hia.tests import worker_audit_verified_fourteenth_parent as retained
from hia.tests import worker_history_partition_v1 as adapter
from hia.tools import component_partition as partition

ROOT = Path(__file__).resolve().parents[2]


class WorkerHistoryPartitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original, cls.provider_capture = adapter.original_module(ROOT)
        raw, _ = adapter.regular(ROOT, adapter.TRANSITION, adapter.TRANSITION_PIN)
        cls.transition = adapter.strict_json(raw)

    def cases(self, kind="path_format"):
        return adapter.expand_verified_suite(retained.VerifiedFourteenthSuite(ROOT, kind))

    def malformed_report_base(self):
        # Used only after deliberate mutations that must fail; never an execution receipt.
        names = self.cases()[0].family.names
        return names, {"run": len(names), "passed": list(names),
                       **{key: 0 for key in adapter.RESULT_FIELDS[2:]}}

    def test_discovery_exposes_115_exact_ids_without_executing(self):
        with mock.patch.object(adapter, "execute_original",
                               side_effect=AssertionError("discovery executed a guard")) as execute:
            suites = [retained.VerifiedFourteenthSuite(ROOT, kind) for kind in self.original.KINDS]
            cases = list(partition.flatten(unittest.TestSuite(suites)))
        execute.assert_not_called()
        expected = [name for kind in self.original.KINDS
                    for name in adapter.roster(ROOT, kind, self.original)[0]]
        self.assertEqual(len(cases), 115)
        self.assertEqual(len({case.id() for case in cases}), 115)
        self.assertEqual(sorted(case.id() for case in cases), sorted(expected))
        self.assertEqual(len({id(case.family) for case in cases}), 10)
        self.assertTrue(all(case.family.report is None and not case.family.attempted for case in cases))

    def test_discovery_does_not_reuse_success_across_fresh_suites(self):
        first, second = self.cases(), self.cases()
        self.assertIsNot(first[0].family, second[0].family)
        self.assertEqual([case.id() for case in first], [case.id() for case in second])
        self.assertTrue(all(case.family.report is None and not case.family.attempted
                            for case in (*first, *second)))

    def test_unknown_and_spoofed_opaque_suites_are_refused(self):
        class Unknown(unittest.TestSuite):
            def countTestCases(self):
                raise AssertionError("unknown count executed")

            def run(self, result, debug=False):
                raise AssertionError("unknown runner executed")
        spoof = type("VerifiedFourteenthSuite", (unittest.TestSuite,),
                     {"__module__": adapter.PROVIDER_MODULE})
        for suite in (Unknown(), Unknown([unittest.FunctionTestCase(lambda: None)]), spoof()):
            with self.subTest(suite=type(suite).__name__), self.assertRaises(ValueError):
                list(partition.flatten(suite))

    def test_verified_suite_rejects_behavior_overrides(self):
        mutations = (
            lambda suite: setattr(suite, "run", lambda result: result),
            lambda suite: setattr(suite, "countTestCases", lambda: 8),
            lambda suite: suite._tests.append(unittest.FunctionTestCase(lambda: None)),
            lambda suite: setattr(suite, "_removed_tests", 1),
            lambda suite: setattr(suite, "kind", "unreviewed"),
            lambda suite: setattr(suite, "root", ROOT.parent),
        )
        for index, mutate in enumerate(mutations):
            suite = retained.VerifiedFourteenthSuite(ROOT, "path_format")
            mutate(suite)
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                adapter.expand_verified_suite(suite)
        with mock.patch.object(retained.VerifiedFourteenthSuite, "run",
                               new=lambda self, result, debug=False: result):
            with self.assertRaises(ValueError):
                adapter.expand_verified_suite(retained.VerifiedFourteenthSuite(ROOT, "path_format"))

    def test_failed_import_cannot_disappear(self):
        suite = unittest.TestLoader().loadTestsFromName(
            "hia.tests.no_such_worker_history_module_for_negative_control")
        with self.assertRaisesRegex(ValueError, "Failed test import"):
            list(partition.flatten(suite))

    def test_regular_suite_and_case_counts_match_actual_ids(self):
        class WrongCount(unittest.TestCase):
            def runTest(self):
                raise AssertionError("denominator control must not execute")

            def countTestCases(self):
                return 2
        with self.assertRaises(ValueError):
            list(partition.flatten(unittest.TestSuite([WrongCount()])))
        suite = unittest.TestSuite([unittest.FunctionTestCase(lambda: None)])
        suite.countTestCases = lambda: 2
        with self.assertRaises(ValueError):
            list(partition.flatten(suite))
        self.assertEqual(list(partition.flatten(unittest.TestSuite())), [])

    def test_result_roster_refuses_missing_duplicate_foreign_or_malformed_ids(self):
        names, base = self.malformed_report_base()
        changes = (
            lambda value: value["passed"].pop(),
            lambda value: value["passed"].append(value["passed"][0]),
            lambda value: value["passed"].__setitem__(0, "hia.tests.unknown.Test.test_unknown"),
            lambda value: value["passed"].__setitem__(0, None),
            lambda value: value.__setitem__("passed", tuple(value["passed"])),
            lambda value: value.__setitem__("run", True),
            lambda value: value.__setitem__("run", float(len(names))),
            lambda value: value.__setitem__("run", len(names) - 1),
            lambda value: value.__setitem__("extra", 0),
            lambda value: value.pop("errors"),
        )
        for index, change in enumerate(changes):
            value = copy.deepcopy(base)
            change(value)
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                adapter.validate_report(value, names)

    def test_result_refuses_every_failure_skip_and_noninteger_counter(self):
        names, base = self.malformed_report_base()
        for field in adapter.RESULT_FIELDS[2:]:
            for invalid in (1, True, False, 0.0, "0", None):
                value = copy.deepcopy(base)
                value[field] = invalid
                with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                    adapter.validate_report(value, names)

    def test_failed_family_attempts_once_without_publishing_success(self):
        cases = self.cases()
        with mock.patch.object(adapter, "execute_original",
                               side_effect=RuntimeError("retained runner failed")) as execute:
            for case in cases[:2]:
                with self.assertRaisesRegex(RuntimeError, "retained runner failed"):
                    case.runTest()
        self.assertEqual(execute.call_count, 1)
        self.assertTrue(cases[0].family.attempted)
        self.assertIsNone(cases[0].family.report)
        self.assertIsInstance(cases[0].family.error, RuntimeError)

    def test_unknown_identity_never_launches_family(self):
        family = self.cases()[0].family
        with mock.patch.object(adapter, "execute_original",
                               side_effect=AssertionError("unknown identity launched")) as execute:
            with self.assertRaises(ValueError):
                family.require_real_success("hia.tests.unknown.Test.test_unknown")
        execute.assert_not_called()
        self.assertFalse(family.attempted)
        self.assertIsNone(family.report)

    def test_finite_inverses_restore_the_exact_genuine_leaf(self):
        legacy = self.original.projection.leaf_integration.contract(ROOT)
        self.assertEqual(set(self.transition["sources"]), set(adapter.SOURCE_NAMES))
        self.assertEqual(self.transition["leaf_commit"], adapter.LEAF_COMMIT)
        self.assertEqual(self.transition["leaf_tree"], adapter.LEAF_TREE)
        for name, row in self.transition["sources"].items():
            pin = (row["current"]["bytes"], row["current"]["sha256"])
            current, before = adapter.regular(ROOT, name, pin)
            leaf = adapter.current_to_leaf(name, current, row)
            self.assertEqual(adapter.identity(leaf), row["leaf"])
            self.assertEqual(row["leaf"], legacy["sources"][name]["current"])
            self.assertNotEqual(leaf, current)
            self.assertEqual(adapter.regular(ROOT, name, pin), (current, before))

    def test_changed_source_is_refused_even_with_rehashed_current_identity(self):
        for name, row in self.transition["sources"].items():
            raw = (ROOT / name).read_bytes()
            with self.assertRaises(ValueError):
                adapter.current_to_leaf(name, raw + b"\n", row)
            changed = copy.deepcopy(row)
            changed["current"] = adapter.identity(raw + b"\n")
            with self.assertRaises(ValueError):
                adapter.current_to_leaf(name, raw + b"\n", changed)
            with self.assertRaises(ValueError):
                adapter.current_to_leaf("hia/unreviewed.rs", raw, row)

    def test_inverse_regions_and_full_leaf_identity_are_strict(self):
        name = adapter.SOURCE_NAMES[0]
        raw = (ROOT / name).read_bytes()
        row = self.transition["sources"][name]
        changes = (
            lambda value: value["leaf"].__setitem__("sha256", "0" * 64),
            lambda value: value.__setitem__("leaf_git_blob", "0" * 40),
            lambda value: value["inverse"][0].__setitem__("start", True),
            lambda value: value["inverse"][0].__setitem__("start", value["inverse"][0]["start"] + 1),
            lambda value: value["inverse"][0].__setitem__("stop", value["inverse"][0]["stop"] + 1),
            lambda value: value["inverse"][0].__setitem__("current", "unreviewed"),
            lambda value: value["inverse"][0].__setitem__("leaf", "unreviewed"),
            lambda value: value["inverse"].append(copy.deepcopy(value["inverse"][0])),
            lambda value: value["inverse"].pop(),
            lambda value: value.__setitem__("inverse", []),
            lambda value: value.__setitem__("extra", 0),
            lambda value: value["current"].__setitem__("bytes", True),
        )
        for index, change in enumerate(changes):
            value = copy.deepcopy(row)
            change(value)
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                adapter.current_to_leaf(name, raw, value)

    def test_transition_authority_refuses_ambiguous_json_and_changed_content(self):
        for raw in (b'{"a":1,"a":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                adapter.strict_json(raw)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            target = root / adapter.TRANSITION
            target.parent.mkdir(parents=True)
            target.write_bytes((ROOT / adapter.TRANSITION).read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                adapter.regular(root, adapter.TRANSITION, adapter.TRANSITION_PIN)

    def test_sources_refuse_aliases_nonfiles_and_escaped_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            target = root / "target.py"
            raw = b"retained source\n"
            target.write_bytes(raw)
            expected = (len(raw), hashlib.sha256(raw).hexdigest())
            link = root / "link.py"
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                adapter.regular(root, "link.py", expected)
            link.unlink()
            os.link(target, link)
            with self.assertRaises(ValueError):
                adapter.regular(root, "target.py", expected)
            link.unlink()
            target.unlink()
            target.mkdir()
            with self.assertRaises(ValueError):
                adapter.regular(root, "target.py", expected)
            with self.assertRaises(ValueError):
                adapter.regular(root, "../target.py", expected)

    def test_source_interval_binds_bytes_mode_inode_and_roster(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            path = root / "source.py"
            raw = b"retained source\n"
            path.write_bytes(raw)
            os.chmod(path, 0o644)
            reader = types.SimpleNamespace(
                fixture_sources=lambda where: {p.name: p.read_bytes() for p in sorted(where.glob("*.py"))})
            captured = adapter.material_snapshot(root, reader)
            path.write_bytes(raw + b"\n")
            with self.assertRaises(ValueError):
                adapter.require_material_interval(root, reader, captured)
            path.write_bytes(raw)
            captured = adapter.material_snapshot(root, reader)
            os.chmod(path, 0o600)
            with self.assertRaises(ValueError):
                adapter.require_material_interval(root, reader, captured)
            captured = adapter.material_snapshot(root, reader)
            replacement = root / "replacement"
            replacement.write_bytes(raw)
            os.chmod(replacement, 0o600)
            replacement.replace(path)
            with self.assertRaises(ValueError):
                adapter.require_material_interval(root, reader, captured)
            captured = adapter.material_snapshot(root, reader)
            (root / "extra.py").write_bytes(raw)
            with self.assertRaises(ValueError):
                adapter.require_material_interval(root, reader, captured)

    def test_changed_provider_or_test_fails_before_execution(self):
        reference = self.cases()[0].family
        for changed_name in (adapter.PROVIDER, reference.source_name):
            with self.subTest(source=changed_name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                for name in (adapter.PROVIDER, reference.source_name):
                    target = root / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes((ROOT / name).read_bytes())
                provider_capture = adapter.regular(root, adapter.PROVIDER, adapter.PROVIDER_PIN)
                source_pin = self.original.ACTIVE_TESTS[reference.source_name.rsplit("/", 1)[1]]
                source_capture = adapter.regular(root, reference.source_name, source_pin)
                family = adapter._Family(root, "path_format", self.original, provider_capture,
                                         reference.names, reference.source_name, source_capture)
                target = root / changed_name
                target.write_bytes(target.read_bytes() + b"\n")
                with mock.patch.object(adapter, "execute_original",
                                       side_effect=AssertionError("changed source launched")) as execute:
                    with self.assertRaises(ValueError):
                        family.require_real_success(reference.names[0])
                execute.assert_not_called()
                self.assertIsNone(family.report)

    def test_original_pins_and_whole_module_worker_assignment_remain_exact(self):
        self.assertEqual(adapter.regular(ROOT, adapter.PROVIDER, adapter.PROVIDER_PIN),
                         self.provider_capture)
        total = 0
        for kind, (filename, count) in self.original.KINDS.items():
            names, relative, captured = adapter.roster(ROOT, kind, self.original)
            self.assertEqual(len(names), count)
            self.assertEqual(adapter.regular(ROOT, relative, self.original.ACTIVE_TESTS[filename]),
                             captured)
            self.assertEqual({partition.group_for(name, partition.SNAPSHOT_PLAN) for name in names},
                             {"general-worker"})
            total += count
        self.assertEqual(total, 115)


    def test_static_source_recovery_keeps_actual_original_module_names(self):
        from hia.tests import worker_history_roster_v1 as static
        with mock.patch("builtins.exec", side_effect=AssertionError("static roster executed source")):
            families, captured = static.derive_rosters(ROOT, adapter.regular)
        self.assertEqual(len(captured), 19)
        self.assertEqual(sum(row["count"] for row in families.values()), 115)
        self.assertEqual(len({name for row in families.values() for name in row["names"]}), 115)
        for kind, row in families.items():
            self.assertEqual(row["module_prefix"], static.FAMILIES[kind][2])
            self.assertTrue(all(name.startswith(row["module_prefix"] + ".") for name in row["names"]))
            self.assertEqual(adapter.roster(ROOT, kind, self.original)[0], row["names"])
            self.assertTrue(row["exact_inverse_chain"])
        self.assertEqual(families["original"]["terminal_source"],
                         {"bytes": 40432, "sha256":
                          "f023a04b0635226230555c318e3376c1e4ffcbdf96a2947429461db1636b14ee"})

    def test_literal_tables_refuse_execution_ambiguity_and_forward_names(self):
        from hia.tests import worker_history_roster_v1 as static
        invalid = (
            b"A = __import__('os').getpid()",
            b"A = dict(x=1)",
            b"A = [x for x in ()]",
            b"A = {'x': 1, 'x': 2}",
            b"A = {**{'x': 1}}",
            b"A = 1\nA = 2",
            b"A = FUTURE\nFUTURE = 1",
        )
        for raw in invalid:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                static.literal_constants(raw, ("A",))
        values = static.literal_constants(b"A = b'kept'\nB = {'hook': (A, b'')}", ("A", "B"))
        self.assertEqual(values["B"], {"hook": (b"kept", b"")})

    def test_every_static_history_source_and_roster_extent_is_pinned(self):
        from hia.tests import worker_history_roster_v1 as static
        captured = {name: adapter.regular(ROOT, name, pin)[0]
                    for name, pin in static.SOURCE_PINS.items()}
        for name in captured:
            changed = dict(captured)
            changed[name] += b"\n"
            with self.subTest(source=name), self.assertRaises(ValueError):
                static.recover(tuple(sorted(changed.items())))
        for changed in (
            tuple(sorted(captured.items()))[:-1],
            (*tuple(sorted(captured.items())), ("hia/tests/foreign.py", b"")),
            (*tuple(sorted(captured.items())), next(iter(sorted(captured.items())))),
        ):
            with self.assertRaises(ValueError):
                static.recover(changed)

    def test_static_hook_boundaries_and_complete_parent_pin_are_required(self):
        from hia.tests import worker_history_roster_v1 as static
        raw, active, parent = b"beforeHOOKafter", b"HOOK", b"OLD"
        expected = static.identity(b"beforeOLDafter")
        cases = (
            (raw + b"x", active, parent, expected),
            (raw, b"absent", parent, expected),
            (raw + active, active, parent, expected),
            (raw, active, parent + b"x", expected),
            (raw, active, parent, (expected[0], "0" * 64)),
            (raw, b"", parent, expected),
        )
        for values in cases:
            with self.subTest(values=values), self.assertRaises(ValueError):
                static.inverse(*values, "negative hook fixture")

    def test_terminal_ast_refuses_hidden_discovery_or_identity_behavior(self):
        from hia.tests import worker_history_roster_v1 as static
        basic = "class Guard(unittest.TestCase):\n    def test_a(self): pass\n"
        invalid = (
            (basic + "def load_tests(loader, tests, pattern): pass\n", 1),
            (basic + "    def id(self): return 'foreign'\n", 1),
            ("@decorate\n" + basic, 1),
            (basic.replace("    def test_a", "    @decorate\n    def test_a"), 1),
            (basic + "    def test_a(self): pass\n", 1),
            (basic.replace("def test_a", "async def test_a"), 1),
            (basic.replace("unittest.TestCase", "OtherCase"), 1),
            (basic, 2),
        )
        for raw, count in invalid:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                static.terminal_names(raw, "hia.tests.fixture", count)

    def test_historical_partition_routes_only_exact_original_module_boundaries(self):
        from hia.tests import worker_history_roster_v1 as static
        families, _ = static.derive_rosters(ROOT, adapter.regular)
        self.assertEqual(len(static.HISTORICAL_PARTITION_MODULES), 8)
        for kind, row in families.items():
            for name in row["names"]:
                route = static.historical_partition_identity(name)
                expected = "hia.tests." + row["source_filename"].removesuffix(".py") + "." + name.split(".", 3)[3]
                self.assertEqual(route, expected if kind in static.TERMINAL_MODULES else None)
                for plan in partition.PLANS:
                    self.assertEqual(partition.group_for(name, plan), partition.group_for(expected, plan))
        for prefix in static.HISTORICAL_PARTITION_MODULES:
            for name in (prefix + "_future.Case.test_a", prefix + ".nested.Future.Case.test_a"):
                if "_future." in name:
                    self.assertIsNone(static.historical_partition_identity(name))
        self.assertIsNone(static.historical_partition_identity("hia.tests.unreviewed.Case.test_a"))

    def test_static_discovery_checks_full_read_interval_even_when_cached(self):
        from hia.tests import worker_history_roster_v1 as static
        static.derive_rosters(ROOT, adapter.regular)
        changed = sorted(static.SOURCE_PINS)[0]
        counts = {}
        def reader(root, name, pin):
            counts[name] = counts.get(name, 0) + 1
            raw, stamp = adapter.regular(root, name, pin)
            return (raw + b"\n", stamp) if name == changed and counts[name] == 2 else (raw, stamp)
        with self.assertRaisesRegex(ValueError, "source interval changed"):
            static.derive_rosters(ROOT, reader)


    def test_component_owner_retains_complete_git_source_and_only_two_expressions_change(self):
        from hia.tests import worker_history_roster_v1 as static
        original, _ = adapter.regular(ROOT, static.COMPONENT_ORIGINAL, static.COMPONENT_ORIGINAL_PIN)
        blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original,
                            usedforsecurity=False).hexdigest()
        self.assertEqual(blob, static.COMPONENT_ORIGINAL_BLOB)
        current = (ROOT / "hia/tests/test_component_partition.py").read_bytes()
        self.assertEqual(current, static.current_component_test_source(ROOT))
        for before, after in static.COMPONENT_TEST_EDITS:
            self.assertEqual(original.count(before), 1)
            self.assertEqual(current.count(after), 1)
            self.assertNotIn(before, current)

    def test_component_owner_inventory_refuses_duplicate_missing_and_wrong_family_ids(self):
        from hia.tests import worker_history_roster_v1 as static
        families, _ = static.derive_rosters(ROOT, adapter.regular)
        names = sorted(name for row in families.values() for name in row["names"])
        self.assertEqual(static.worker_owner_identifiers(ROOT, names), names)
        self.assertEqual(static.worker_owner_entry_modules(ROOT, names),
                         {row["source_filename"].removesuffix(".py") for row in families.values()})
        changed = list(names)
        changed[0] = "hia.tests.verified_sixth_parent_audit_guards.ForeignCase.test_foreign"
        for invalid in (names[:-1], names + names[:1], changed, names + [None]):
            for check in (static.worker_owner_identifiers, static.worker_owner_entry_modules):
                with self.subTest(check=check.__name__), self.assertRaises(ValueError):
                    check(ROOT, invalid)

    def test_component_owner_mapping_is_the_exact_eight_pinned_families(self):
        from hia.tests import worker_history_roster_v1 as static
        families, _ = static.derive_rosters(ROOT, adapter.regular)
        names = sorted(name for row in families.values() for name in row["names"])
        original = dict(static.HISTORICAL_PARTITION_MODULES)
        first = sorted(original)[0]
        invalid = (
            {**original, first: "hia.tests.test_worker_retry_main_original"},
            {key: value for key, value in original.items() if key != first},
            {**original, first + "_future": original[first]},
        )
        for mapping in invalid:
            with mock.patch.object(static, "HISTORICAL_PARTITION_MODULES", mapping):
                with self.assertRaisesRegex(ValueError, "family-to-entry mapping differs"):
                    static.worker_owner_identifiers(ROOT, names)
                with self.assertRaises(ValueError):
                    static.worker_owner_entry_modules(ROOT, names)

    def test_component_owner_does_not_claim_an_unknown_historical_prefix(self):
        from hia.tests import worker_history_roster_v1 as static
        families, _ = static.derive_rosters(ROOT, adapter.regular)
        names = sorted(name for row in families.values() for name in row["names"])
        unknown = "hia.tests.verified_sixth_parent_audit_guards_future.Guard.test_original"
        self.assertIsNone(static.historical_partition_identity(unknown))
        self.assertEqual(static.worker_owner_identifiers(ROOT, names + [unknown]), names)
        with self.assertRaisesRegex(ValueError, "unknown historical prefix"):
            static.worker_owner_entry_modules(ROOT, names + [unknown])


if __name__ == "__main__":
    unittest.main()
