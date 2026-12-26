"""Produce a strict test-only candidate for the shared classic transfer executor."""
import argparse
import difflib
import hashlib
from pathlib import Path
import sys

FORMAL = 'formal/pon-nakamoto-v1'
TEST = FORMAL+'/test_native_execution.py'
OWNER = 'trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs'
PINS = {
    TEST:'259f47785ff0f695979793a0e94f6a3bde63bc4b1dae3c002e863e789c11116d',
    OWNER:'86365541647e8ded120c87c43959074578ad78c933baeab4e4b0b9387b2c5059',
    FORMAL+'/native_execution.py':'0af0fd022b3c75ec960dc27ca0c578d3852724936029bba092b23be6ff3d6e55',
}

HELPER = '''    def assert_transfer_schedule(self, count, predictions, same_sender=False):
        # Keep the historical test names for the procedure registry. These
        # checks describe the default classic-account executor, whose workers
        # defer a state prediction after a previous account dependency.
        for workers in (1, 2, 4, 8):
            with self.subTest(schedule_workers=workers):
                m = self.last_metrics[workers]
                lanes = min(count, workers)
                serial = same_sender or workers == 1
                self.assertEqual(m['speculative'], 0 if serial else predictions)
                self.assertEqual(m['reexecuted'], 0)
                self.assertEqual(m['committed_without_replay'], count)
                self.assertEqual(m['peak_inflight'], 1 if serial else lanes)
                self.assertEqual(m['serial_conflict_batches'],
                                 int(workers > 1 and (same_sender or predictions < count)))
                self.assertEqual(m['workers_spawned'], 0 if workers == 1 else lanes)
                self.assertEqual(m['signature_verifications'], count)

'''

MIXED = '''    def test_account_hints_propagate_through_a_deferred_transfer(self):
        # A -> B, B -> C, D -> C, E -> F. The third transfer shares only
        # the SECOND transfer's recipient. The fourth is independent.
        self.run_block([self.tx(0, 'transfer', dict(recipient=public(key(i)), amount=10000))
                        for i in (4, 7, 8)])
        self.run_block([self.tx(s, 'transfer', dict(recipient=public(key(t)), amount=x))
                        for s, t, x in ((4, 5, 3000), (5, 6, 1), (7, 6, 1), (8, 9, 1))])
        self.assert_transfer_schedule(4, 2)

'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(root):
    for name, expected in PINS.items():
        path = root/name
        if path.resolve() != path or sha(path.read_bytes()) != expected:
            raise ValueError('unexpected input '+name)
    return (root/TEST).read_bytes().decode()


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('unexpected test shape')
    return text.replace(old, new)


def edit(text):
    marker = '    def test_independent_senders_commit_without_false_conflicts(self):'
    text = once(text, marker, HELPER + marker)
    text = once(text, """        for workers in [2,4,8]:self.assertEqual(self.last_metrics[workers]['reexecuted'],0)
        self.assertEqual(self.last_metrics[8]['peak_inflight'],8)""",
                '        self.assert_transfer_schedule(16, 16)')
    text = once(text, """        self.assertEqual(self.last_metrics[8]['reexecuted'],0)
        self.assertEqual(self.last_metrics[8]['peak_inflight'],1)
        self.assertEqual(self.last_metrics[8]['serial_conflict_batches'],1)""",
                '        self.assert_transfer_schedule(16, 0, same_sender=True)')
    text = once(text, """        self.assertEqual(self.last_metrics[8]['reexecuted'],15)
        self.assertEqual(self.last_metrics[8]['peak_inflight'],8)
        self.assertEqual(self.last_metrics[8]['serial_conflict_batches'],0)""",
                '        self.assert_transfer_schedule(16, 1)')
    text = once(text, "        self.assertEqual(self.last_metrics[8]['reexecuted'],31)",
                '        self.assert_transfer_schedule(32, 1)')
    text = once(text, """        for workers in [2,4,8]:
            self.assertEqual(self.last_metrics[workers]['reexecuted'],1)
            self.assertEqual(self.last_metrics[workers]['signature_verifications'],2)
""", '        self.assert_transfer_schedule(2, 1)\n\n'+MIXED.rstrip()+'\n')
    compile(text, TEST, 'exec')
    return text


def patch(text):
    return ''.join(difflib.unified_diff(text.splitlines(True), edit(text).splitlines(True),
                                       fromfile='a/'+TEST, tofile='b/'+TEST))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    options = ap.parse_args()
    sys.stdout.write(patch(read(options.root.resolve())))
