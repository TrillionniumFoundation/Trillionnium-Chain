"""Qualification bookkeeping controls; these never execute native code."""
import re
import unittest

import qualify_native_cell_task_computation_dev_v1 as qualification


class QualificationControls(unittest.TestCase):
    def test_exact_source_names_cover_all_four_retained_scopes(self):
        base = qualification.ROOT / 'trillionnium/crates/trnm-pon-node'
        for relative, prefix, wanted in (
            ('src/store/task_operation_v2/reconciliation/cell_task_computation/tests.rs', qualification.BRIDGE_PREFIX, qualification.BRIDGE),
            ('src/store/funding/tests.rs', qualification.FUNDING_PREFIX, qualification.FUNDING),
            ('tests/cell_native_v1.rs', '', qualification.CELL),
            ('tests/native_task_operation_v2.rs', '', qualification.TASK),
        ):
            raw = (base / relative).read_text()
            actual = re.findall(r'#\[test\]\s*fn\s+(\w+)', raw)
            self.assertEqual(len(actual), len(wanted))
            self.assertEqual({prefix + name for name in actual}, wanted)
            self.assertNotIn('#[ignore', raw)

    def test_listing_refuses_empty_duplicate_missing_or_wrong_count(self):
        self.assertEqual(qualification.roster('one: test\ntwo: test\n\n2 tests, 0 benchmarks\n'), {'one', 'two'})
        for text in ('\n0 tests, 0 benchmarks\n', 'one: test\none: test\n\n2 tests, 0 benchmarks\n',
                     'one: test\n\n2 tests, 0 benchmarks\n', 'one: test\n\n1 tests, 1 benchmarks\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                qualification.roster(text)

    def test_success_requires_every_case_and_exact_pass_ignore_filter_counts(self):
        prefix = 'test one ... ok\ntest two ... ok\n'
        summary = 'test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 13 filtered out\n'
        qualification.checked_results(prefix + summary, {'one', 'two'}, 13)
        for text in (summary, prefix.replace('two', 'one') + summary,
                     prefix + summary.replace('2 passed', '0 passed'),
                     prefix + summary.replace('0 ignored', '1 ignored'),
                     prefix + summary.replace('13 filtered', '12 filtered'),
                     prefix.replace('two ... ok', 'other ... ok') + summary,
                     prefix + summary + summary):
            with self.subTest(text=text), self.assertRaises(ValueError):
                qualification.checked_results(text, {'one', 'two'}, 13)


if __name__ == '__main__':
    unittest.main()
