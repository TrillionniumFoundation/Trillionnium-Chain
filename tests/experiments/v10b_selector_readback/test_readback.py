import copy
import json
import unittest

from catalog import HERE, cases, rust_cases
from readback import EMPTY, OBS, check_target, join, load, report, split, status


class ReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.direct, cls.remote, cls.rust = load()
        cls.records = join(cls.rows, cls.direct, cls.remote, cls.rust)
        cls.result, cls.items = report(cls.rows, cls.records)

    def test_frozen(self):
        self.assertEqual(self.result, json.loads((HERE / 'summary.json').read_bytes()))
        self.assertEqual([x['index'] for x in self.items], list(range(638)))
        self.assertEqual(len({x[0].split('::')[0] for x in self.rows}), 110)
        self.assertEqual(len(split(self.rows)[1]), 273)

    def test_union_by_status(self):
        g = self.result['groups']
        for k in g['all']:
            self.assertEqual(g['all'][k], g['operations'][k] + g['profiles'][k] - g['overlap'][k])
            self.assertEqual(g['all'][k], g['python'][k] + g['rust'][k])
        self.assertEqual(g['all']['pass_group'], 600)
        self.assertEqual(g['all']['pass_body_only'], 25)
        self.assertEqual(g['all']['unobserved'], 6)
        self.assertEqual(sum(v for k, v in g['all'].items() if k != 'total'), 638)

    def test_unbound_operation(self):
        g = self.result['groups']
        self.assertEqual(sum(k.startswith('operation/') for k in g), 39)
        self.assertEqual(g['operation/' + EMPTY]['total'], 0)
        self.assertEqual(g['module/M16']['total'], 2)
        self.assertEqual(sum(0 < r['total'] == r['pass_group'] for k, r in g.items()
                             if k.startswith('operation/')), 13)

    def test_disjoint_outcomes(self):
        self.assertEqual(status([['a', 'ok', False]]), 'pass_body_only')
        self.assertEqual(status([['a', 'no_literal', False]]), 'unobserved')
        self.assertEqual(status([['a', 'ignored', True]]), 'ignored')
        self.assertEqual(status([['a', 'FAIL', False]]), 'failed')
        self.assertEqual(status([['a', 'ERROR', False]]), 'error')
        self.assertEqual(self.items[135]['status'], 'failed')
        self.assertEqual(self.items[610]['status'], 'failed')
        self.assertEqual(self.items[168]['status'], 'unobserved')
        self.assertEqual(len(self.result['group_pass_and_other_outcome']), 10)
        self.assertEqual(len(self.result['group_pass_and_failed_group']), 25)

    def test_selected_case_only(self):
        group = copy.deepcopy(self.remote)
        group[OBS]['result'] = 'OK'
        group[OBS]['observed'] = {'test_artifacts.Mock.test_only': 'ok'}
        self.assertEqual(join(self.rows, self.direct, group, self.rust), self.records)
        self.assertEqual(sum(o['sqlite_warnings'] for o in self.direct.values()), 100)

    def test_unit_identity(self):
        check_target('trillionnium/crates/a-b/src/x/tests/c.rs', 'a_b-00', 'lib.rs')
        check_target('trillionnium/crates/a-b/tests/c.rs', 'c-01', 'c.rs')
        with self.assertRaises(ValueError):
            check_target('trillionnium/crates/a-b/tests/c.rs', 'a_b-00', 'lib.rs')

    def test_parent_summary(self):
        t = ('Running unittests src/lib.rs (target/debug/deps/a_b-00)\n'
             'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 3 filtered out\n'
             'test a::b ... ok\n'
             'test result: FAILED. 3 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out\n')
        unit = rust_cases(t, {'b': 11})['a_b-00']
        self.assertEqual(unit['summary'], ['FAILED', 3, 1, 0, 0, 0])
        self.assertEqual(unit['hits'], [[11, 'a::b', 'ok']])

    def test_python_continuation(self):
        s = 'test_a (mod.Class.test_a) ... '
        warning = ('file.py:1: ResourceWarning: unclosed database in <sqlite3.Connection object at 0x17>\n'
                   'ResourceWarning: Enable tracemalloc to get the object allocation traceback\n')
        self.assertEqual(cases(s + warning + 'ok\n'), {'mod.Class.test_a': 'ok'})
        self.assertEqual(cases(s + 'unknown line\nok\n'), {})
        self.assertEqual(cases('setUpClass (mod.Class) ... ERROR\n'), {})


if __name__ == '__main__':
    unittest.main()
