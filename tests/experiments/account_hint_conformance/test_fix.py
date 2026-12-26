"""Reconcile original and corrected assertions without a native build."""
import ast
from copy import deepcopy
import json
from pathlib import Path
import unittest

import fix

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = fix.read(ROOT)
NEW = fix.edit(OLD)
LOG = json.loads((HERE/'observed/observations.json').read_bytes())
TARGETS = {
    'test_block_scoped_workers_and_no_duplicate_main_signature_on_conflict',
    'test_funding_dependency_replays_state_not_main_signature',
    'test_hot_recipient_conflict_reexecutes_once_in_canonical_order',
}
ADDED = 'test_account_hints_propagate_through_a_deferred_transfer'
CONTROLS = {'test_hot_sender_degrades_to_serial_without_speculation',
            'test_independent_senders_commit_without_false_conflicts'}


def methods(src):
    cls, = [n for n in ast.parse(src).body if isinstance(n, ast.ClassDef)]
    return {n.name:n for n in cls.body if isinstance(n, ast.FunctionDef)}


def candidate_helper():
    node = deepcopy(methods(NEW)['assert_transfer_schedule'])
    code = compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), fix.TEST, 'exec')
    ctx = {}
    exec(code, ctx)
    return ctx['assert_transfer_schedule']


def rows(count, predictions, same_sender=False):
    result = {}
    for w in (1,2,4,8):
        cap = min(count,w)
        result[w] = dict(speculative=predictions if w>1 else 0, reexecuted=0,
                         committed_without_replay=count, peak_inflight=1 if same_sender else cap,
                         serial_conflict_batches=int(w>1 and predictions<count),
                         workers_spawned=cap if w>1 else 0, signature_verifications=count)
    return result


class TestFix(unittest.TestCase):
    def test_source_hashes(self):
        self.assertEqual(fix.sha(fix.patch(OLD).encode()), LOG['patch_sha256'])
        self.assertEqual({n:fix.sha((HERE/n).read_bytes()) for n in ('fix.py','replay.py')}, LOG['runner'])
        for arm in LOG['runs'].values():
            self.assertEqual(arm['original']['source'], fix.PINS[fix.TEST])
            self.assertEqual(arm['candidate']['source'], fix.sha(NEW.encode()))

    def test_all_reference_comparisons_unchanged(self):
        before, after = methods(OLD), methods(NEW)
        self.assertEqual(set(after)-set(before), {'assert_transfer_schedule', ADDED})
        for name, node in before.items():
            self.assertIn(name, after)
            if name not in TARGETS | CONTROLS:
                self.assertEqual(ast.dump(node), ast.dump(after[name]), name)
            else:
                def invocations(tree):
                    return [ast.dump(c) for c in ast.walk(tree) if isinstance(c,ast.Call)
                            and getattr(c.func,'attr',None)=='run_block']
                self.assertTrue(invocations(node))
                self.assertEqual(invocations(node), invocations(after[name]))

    def test_old_failures_retained(self):
        self.assertEqual(set(LOG['runs']), {'main_source','v10b_source'})
        self.assertEqual(len({r['executor'] for r in LOG['runs'].values()}),2)
        for arm in LOG['runs'].values():
            old = arm['original']
            self.assertEqual(old['exit'],1)
            self.assertEqual(len(old['cases']),19)
            self.assertEqual({k for k,v in old['cases'].items() if v=='FAIL'},TARGETS)
            self.assertEqual(set(old['cases'].values()), {'ok','FAIL'})
            self.assertEqual(sorted(old['mismatch']), sorted([['0',str(i)] for i in (1,15,31)]))

    def test_candidate_all_cases(self):
        for arm in LOG['runs'].values():
            new = arm['candidate']
            self.assertEqual(new['exit'],0)
            self.assertEqual(new['mismatch'],[])
            self.assertEqual(set(new['cases']), set(arm['original']['cases'])|{ADDED})
            self.assertEqual(set(new['cases'].values()),{'ok'})
            self.assertEqual(set(new['cases']),{k for k in methods(NEW) if k.startswith('test_')})

    def test_metrics_checked_in_each_lane(self):
        check = candidate_helper()
        for n, predictions, same in [(32,1,False),(16,1,False),(16,0,True),(2,1,False),
                                      (16,16,False),(4,2,False)]:
            good = rows(n,predictions,same)
            self.last_metrics = good
            check(self,n,predictions,same)
            for w,metrics in good.items():
                for key in metrics:
                    self.last_metrics = deepcopy(good)
                    self.last_metrics[w][key] += 1
                    # An independent case keeps subtest failures inside assertRaises.
                    fake = unittest.TestCase()
                    fake.last_metrics = self.last_metrics
                    with self.assertRaises(AssertionError,msg=(n,w,key)):
                        check(fake,n,predictions,same)

    def test_exact_application(self):
        with self.assertRaises(ValueError):
            fix.edit(NEW)


if __name__ == '__main__':
    unittest.main()
