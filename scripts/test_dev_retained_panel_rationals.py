"""External rational admission, before any panel command or ledger mutation."""
import copy
from fractions import Fraction
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dev_retained_panel_ledger as join
from dev_clustered_usefulness import LocalEvidenceLedger, pair, unpair


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def external_spec():
    return dict(cost_cap=pair(1), cost_weight=pair(1), net_margin=pair(0),
        minimum_clusters=1, maximum_clusters=20,
        sampling_rule_sha256=digest("synthetic sampling rule"),
        complete_cost_rule_sha256=digest("synthetic cost rule"),
        members=[dict(root="/unused-native-panel", external_complete_cost_bounds=None)])


class RetainedPanelRationalTests(unittest.TestCase):
    def test_canonical_exact_boundary_and_negative_numerator(self):
        bound = 10**12
        for value in (Fraction(0), Fraction(1), Fraction(-1), Fraction(bound),
                      Fraction(-bound), Fraction(1, bound), Fraction(bound - 1, bound)):
            with self.subTest(value=value):
                self.assertEqual(join.external_fraction(pair(value)), value)
        self.assertEqual(join.interval([pair(0), pair(Fraction(1, 2))], 1).upper,
                         Fraction(1, 2))

    def test_malformed_and_ambiguous_pairs_are_rejected(self):
        invalid = (None, True, 1, "1", {"0": "1", "1": "1"}, ("1", "1"),
                   [], ["1"], ["1", "1", "ignored"], [True, "1"], [1, "1"],
                   ["1", False], ["1", 1], ["", "1"], ["1", ""],
                   ["0x1", "1"], ["+1", "1"], ["1", "+1"],
                   ["1", "-1"], ["-1", "-1"], ["1", "0"],
                   ["01", "1"], ["1", "01"], ["A", "1"], ["-0", "1"],
                   ["2", "4"], ["0", "2"], [" 1", "1"], ["1_0", "1"],
                   [format(10**12 + 1, "x"), "1"], ["1", format(10**12 + 1, "x")])
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "JOIN_RATIONAL_"):
                    join.external_fraction(value)
        # A once-accepted trailing field cannot be silently discarded in costs.
        with self.assertRaisesRegex(ValueError, "JOIN_RATIONAL_PAIR"):
            join.interval([["0", "1"], ["1", "1", "ignored"]], Fraction(1))

    def test_oversized_cancelling_components_refuse_before_int_conversion(self):
        huge = "f" * 16384
        # The actual int parser must not receive either enormous input, even
        # though their quotient would reduce to the small allowed value one.
        with patch.object(join, "int", side_effect=AssertionError("parsed oversized integer"), create=True):
            with self.assertRaisesRegex(ValueError, "JOIN_RATIONAL_BOUND"):
                join.external_fraction([huge, huge])

    def test_large_internal_exact_capital_encoding_is_unchanged(self):
        capital = Fraction(3, 2)**20000
        self.assertEqual(unpair(pair(capital)), capital)

    def test_invalid_specs_never_dispatch_or_mutate_either_ledger(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            binary = root / "hash-only-elf-fixture"
            # A hash-reader fixture only; it has no executable bit and is never run.
            binary.write_bytes(b"\x7fELFhash-only-rational-admission-control")
            binary_pin = join.file_digest(binary)
            allocation = dict(schema=join.ALLOCATION_SCHEMA,
                declared_owner_scope_sha256=digest("synthetic owner"),
                allocation_id_sha256=digest("synthetic allocation"),
                alpha=pair(Fraction(1, 40)))
            namespace = root / "v2"
            v2_path = Path(join.create_mixture_namespace(namespace, allocation)["ledger"])
            v1_path = root / "v1.sqlite3"
            LocalEvidenceLedger.create(v1_path).close()
            costs = dict(parent=[pair(0), pair(1)], candidate=[pair(0), pair(1)],
                         declared_source_sha256=digest("conditional costs"))
            original = dict(cost_cap=pair(1), cost_weight=pair(1), net_margin=pair(0),
                minimum_clusters=1, maximum_clusters=20,
                sampling_rule_sha256=digest("synthetic sampling rule"),
                complete_cost_rule_sha256=digest("synthetic cost rule"),
                members=[dict(root=str(root / "never-dispatched-a"),
                              external_complete_cost_bounds=copy.deepcopy(costs)),
                         dict(root=str(root / "never-dispatched-b"),
                              external_complete_cost_bounds=copy.deepcopy(costs))])
            malformed = []
            for field in ("cost_cap", "cost_weight", "net_margin"):
                value = copy.deepcopy(original)
                value[field] = ["1", "1", "ignored"]
                malformed.append((field, value))
            for arm in ("parent", "candidate"):
                value = copy.deepcopy(original)
                value["members"][1]["external_complete_cost_bounds"][arm][1] = ["f" * 16384] * 2
                malformed.append((arm + "-second-member", value))
            for profile, ledger_path, mixture_root in (("v1", v1_path, None), ("v2", v2_path, namespace)):
                before = ledger_path.read_bytes()
                for index, (name, spec) in enumerate(malformed):
                    with self.subTest(profile=profile, case=name):
                        run = root / (profile + "-run-" + str(index))
                        with patch.object(join, "command") as command, patch.object(join, "describe") as describe:
                            with self.assertRaisesRegex(ValueError, "JOIN_RATIONAL_"):
                                join.enroll(ledger_path, run, binary, binary_pin, spec,
                                            mixture_root=mixture_root)
                        command.assert_not_called()
                        describe.assert_not_called()
                        self.assertFalse(run.exists())
                        self.assertEqual(ledger_path.read_bytes(), before)

    def test_invalid_allocation_never_creates_namespace(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "never-created"
            base = dict(schema=join.ALLOCATION_SCHEMA,
                declared_owner_scope_sha256=digest("synthetic owner"),
                allocation_id_sha256=digest("synthetic allocation"))
            for value in (["1", "28", "ignored"], [True, "28"], ["f" * 16384] * 2,
                          ["2", "50"], ["-1", "-28"]):
                with self.subTest(lengths=[len(x) if type(x) is str else type(x).__name__ for x in value]):
                    with self.assertRaisesRegex(ValueError, "JOIN_RISK_ALPHA"):
                        join.create_mixture_namespace(root, dict(base, alpha=value))
                    self.assertFalse(root.exists())

    def assert_spec_rejected_before_io(self, value):
        with patch.object(join, "file_digest") as binary, \
             patch.object(join, "mixture_namespace") as namespace, \
             patch.object(join, "command") as command:
            with self.assertRaises(ValueError):
                join.enroll(Path("/unused-ledger"), Path("/unused-run"),
                            Path("/unused-binary"), digest("unused binary"), value,
                            mixture_root=Path("/unused-namespace"))
        binary.assert_not_called()
        namespace.assert_not_called()
        command.assert_not_called()

    def test_malformed_spec_and_member_fields_refuse_before_io(self):
        self.assertEqual(join.checked_spec(external_spec()), (Fraction(1), Fraction(1), Fraction(0)))
        invalid = [None, True, [], dict(external_spec(), ignored=True)]
        missing = external_spec()
        del missing["cost_cap"]
        invalid.append(missing)
        for member in (None, "not-an-object", {"external_complete_cost_bounds": None},
                       {"root": "/unused"},
                       {"root": "/unused", "external_complete_cost_bounds": None, "ignored": True}):
            value = external_spec()
            value["members"].append(member)
            invalid.append(value)
        for root in (None, True, 7, "relative", "", "/nul\0path"):
            value = external_spec()
            value["members"].append(dict(root=root, external_complete_cost_bounds=None))
            invalid.append(value)
        for index, value in enumerate(invalid):
            with self.subTest(case=index):
                self.assert_spec_rejected_before_io(value)

    def test_invalid_numeric_terms_refuse_before_io(self):
        for field, value in (("cost_cap", pair(0)), ("cost_weight", pair(-1)),
                             ("net_margin", pair(-1)), ("net_margin", pair(2)),
                             ("minimum_clusters", True), ("maximum_clusters", True),
                             ("minimum_clusters", 0), ("maximum_clusters", 0),
                             ("maximum_clusters", join.MAX_CLUSTERS + 1)):
            with self.subTest(field=field, value=value):
                self.assert_spec_rejected_before_io(dict(external_spec(), **{field: value}))


if __name__ == "__main__":
    unittest.main()
