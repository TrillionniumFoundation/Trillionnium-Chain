"""Offline consistency checks for the retained document, contract and fixture scopes."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import scope

HERE = Path(__file__).resolve().parent
S = json.loads((HERE/'scope.json').read_bytes())
A = json.loads((HERE/'authored.json').read_bytes())


class Inventory(unittest.TestCase):
    def test_pins(self):
        self.assertEqual((S['revision'], S['candidate_tree'], S['base'], A['revision']),
                         (scope.REV, scope.TREE, scope.BASE, scope.REV))
        self.assertEqual(S['files'], 42511)
        self.assertEqual(S['direct_inputs'], 697)
        self.assertEqual(S['plan']['path'], scope.PLAN)
        self.assertEqual(S['plan']['lines'], 15973)

    def test_docs(self):
        self.assertEqual(sum(S['by_extension'].values()), S['docs'])
        self.assertEqual(sum(S['sections'].values()), S['docs'])
        self.assertEqual(S['docs'], 490)
        self.assertEqual(S['by_extension']['.md'], 374)
        self.assertEqual(S['changes'], {'added':89, 'modified':14})
        self.assertEqual(S['prior_docs'] + 89 - len(S['removed']), S['docs'])
        self.assertEqual(S['removed'], [])
        self.assertEqual(S['inline_links'], {'local':2420, 'resolved':2420})
        self.assertEqual(S['missing_targets'], [])

    def test_delta(self):
        rows = S['delta']
        self.assertEqual(len(rows), 103)
        self.assertEqual(len({r[0] for r in rows}), len(rows))
        self.assertEqual(sum(r[0].endswith('.md') for r in rows), S['changed_markdown'])
        self.assertEqual(S['changed_markdown'], 49)
        self.assertEqual(scope.Counter(r[1] for r in rows), S['changes'])
        for path, flag, size, oid in rows:
            self.assertTrue(path.startswith('docs/'))
            self.assertGreater(size, 0)
            self.assertRegex(oid, '^[0-9a-f]{40}$')

    def test_categories(self):
        reg = S['registry']
        self.assertEqual(reg['profiles'], {'source-binding':25})
        self.assertEqual(reg['selector_files'], 110)
        self.assertEqual(reg['languages'], {'.rs':273,'.py':365})
        self.assertEqual(sum(reg['overlap'].values()), reg['selectors'])
        self.assertEqual(reg['overlap']['both'] + reg['overlap']['procedure_only'], 574)
        self.assertEqual(reg['overlap']['both'] + reg['overlap']['profile_only'], 315)
        self.assertEqual(reg['selectors'], 638)
        self.assertIs(reg['delivery']['production_activation'], False)

    def test_procedure_counts(self):
        reg = S['registry']
        rows = reg['modules']
        self.assertEqual(sorted(rows), ['M%02d'%i for i in range(18)])
        kinds = scope.Counter()
        for row in rows.values():
            self.assertEqual(row['procedures'], sum(row['kinds'].values()))
            kinds.update(row['kinds'])
            self.assertEqual(row['product_entrypoints'], 0)
            self.assertIs(row['integrated'], False)
            self.assertIs(row['accepted'], False)
        self.assertEqual(sum(kinds.values()), 39)
        self.assertEqual(kinds, reg['kinds'])
        self.assertEqual(kinds['native-development-owner'], 23)

    def test_authored(self):
        self.assertFalse(A['live_grader'] or A['native_execution'])
        rows = list(A['generated'].values())
        self.assertEqual(sorted(x['count'] for x in rows), [1,1,8,36])
        for row in rows:
            self.assertEqual(row['count'], len(row['files']))
            for value in [row['generator_sha256'], *row['files'].values()]:
                self.assertRegex(value, '^[a-f0-9]{64}$')

    def test_relative_targets(self):
        text = ("[file](../spec.md?a=1#x) [href](https://example.org/file) [anchor](#x)\n"
                "```\n[hidden](x)\n```\n`[code](x)` [dir](../module%20a/)\n"
                "~~~py\n[sample](./no)\n~~~")
        self.assertEqual(list(scope.link_targets('docs/new/README.md', text)),
                         [(1,'docs/spec.md'),(5,'docs/module a')])

    def test_materialized_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root/'x').write_bytes(b'a')
            oid = hashlib.sha1(b'blob 1\0a').hexdigest()
            entries = {'x':('100644','blob',oid)}
            self.assertEqual(scope.checked(root, entries, 'x'), b'a')
            (root/'x').write_bytes(b'b')
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                scope.checked(root, entries, 'x')


if __name__ == '__main__':
    unittest.main()
