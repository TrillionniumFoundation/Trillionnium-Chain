"""Valid history lifecycle checks for the local, opt-in reference receiver."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from client_confirmation import confirmation, confirmations, history_pages, receive_stream
from contract_wire import H, state_root
import history_parent_reuse as reuse
from history_parent_reuse import import_history
import ledger
from ledger import GENESIS, Ledger, key, public, sign
from test_history_page_size import populate


def encode(pages):
    return b'\n'.join(pages) + b'\n'


class HistoryReuseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.source = Ledger(Path(tmp.name)/'source')
        cls.addClassCleanup(cls.source.close)
        cls.ids, cls.queries, cls.now = populate(cls.source, 9)
        cls.tip = cls.ids[-1]
        cls.pages = list(history_pages(cls.source, cls.tip, blocks_per_page=3))

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = Path(folder.name)/'receiver'

    def import_pages(self, path, pages, after=GENESIS, **kwargs):
        return import_history(path, BytesIO(encode(pages)), expected_tip=self.tip,
                              after=after, observed_now=self.now, **kwargs)

    def assert_original_state(self, path):
        with closing(Ledger(path)) as receiver:
            self.assertEqual(receiver.recover(), self.tip)
            self.assertEqual(receiver.read_active()[2], self.source.read_active()[2])
            self.assertEqual([receiver.block(bid) for bid in self.ids],
                             [self.source.block(bid) for bid in self.ids])
            rows = confirmations(receiver, self.queries, observed_now=self.now)
            self.assertTrue(all(not r['finalized'] and not r['execution_authority'] for r in rows))
            return rows

    def test_existing_validation_runs_for_new_blocks(self):
        # Every spy invokes the original function with its original arguments.
        with patch.object(ledger.work, 'verify', wraps=ledger.work.verify) as verify, \
             patch.object(ledger, 'verify_signature', wraps=ledger.verify_signature) as signatures, \
             patch.object(reuse, 'state_root', wraps=state_root) as parent_roots, \
             patch.object(ledger, 'state_root', wraps=state_root) as ledger_roots:
            result = self.import_pages(self.target, self.pages)
        self.assertEqual((result.new_blocks, result.reused_parents), (9, 8))
        self.assertTrue(0 < result.peak_retained_bytes <= reuse.MAX_PARENT_BYTES)
        self.assertEqual(verify.call_count, 9)
        self.assertEqual(signatures.call_count, len(self.queries))
        expected = [self.source.block(bid)[6] for bid in self.ids[1:]]
        self.assertEqual([state_root(c.args[0]) for c in parent_roots.call_args_list], expected[:-1])
        seen = {state_root(c.args[0]) for c in ledger_roots.call_args_list}
        self.assertTrue(set(expected) <= seen)
        self.assert_original_state(self.target)

    def test_independent_local_owners_equal_ordinary_receiver(self):
        ordinary = self.target.with_name('ordinary')
        with closing(Ledger(ordinary)) as receiver:
            terminal = receive_stream(receiver, BytesIO(encode(self.pages)), expected_tip=self.tip,
                                      after=GENESIS, observed_now=self.now)
        reference = self.assert_original_state(ordinary)
        paths = [self.target, self.target.with_name('other')]
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(self.import_pages, p, self.pages) for p in paths]
            for job in jobs:
                self.assertEqual(job.result().terminal, terminal)
                self.assertEqual(job.result().reused_parents, 8)
        for path in paths:
            self.assertEqual(self.assert_original_state(path), reference)

    def test_resume_verified_prefix_from_another_process(self):
        # A bounded stream ending after one valid page must not activate its target.
        code = """
from pathlib import Path
import sys
from history_parent_reuse import import_history
try:
    import_history(Path(sys.argv[1]), sys.stdin.buffer,
                   expected_tip=bytes.fromhex(sys.argv[2]), observed_now=int(sys.argv[3]))
except ValueError as exc:
    if str(exc) != 'INCOMPLETE_HISTORY':
        raise
else:
    raise AssertionError('a prefix cannot complete the stream')
"""
        subprocess.run([sys.executable, '-B', '-c', code, str(self.target), self.tip.hex(), str(self.now)],
                       cwd=Path(__file__).parent, input=encode(self.pages[:1]), check=True, timeout=120)
        with closing(Ledger(self.target)) as prefix:
            self.assertEqual(prefix.active()[0], GENESIS)
            self.assertEqual(prefix.block(self.ids[3]), self.source.block(self.ids[3]))
        result = self.import_pages(self.target, self.pages[1:], after=self.ids[3])
        self.assertEqual((result.new_blocks, result.reused_parents), (6, 5))
        self.assert_original_state(self.target)

    def test_retry_valid_pages_after_reader_interruption(self):
        class Reader(BytesIO):
            def readline(self, size=-1):
                if self.tell():
                    raise InterruptedError('reader stopped')
                return super().readline(size)
        with self.assertRaises(InterruptedError):
            import_history(self.target, Reader(encode(self.pages)), expected_tip=self.tip,
                           observed_now=self.now)
        with patch.object(ledger.work, 'verify', wraps=ledger.work.verify) as verify:
            first = self.import_pages(self.target, self.pages)
            again = self.import_pages(self.target, self.pages)
        self.assertEqual((first.new_blocks, first.reused_parents), (6, 5))
        self.assertEqual((again.new_blocks, again.reused_parents, again.peak_retained_bytes), (0, 0, 0))
        self.assertEqual(first.terminal, again.terminal)
        self.assertEqual(verify.call_count, 6)
        self.assert_original_state(self.target)

    def test_ordinary_read_when_state_exceeds_retention_budget(self):
        for limit in (0, 1):
            with self.subTest(limit=limit):
                path = self.target.with_name(f'limited-{limit}')
                result = self.import_pages(path, self.pages, byte_limit=limit)
                self.assertEqual((result.new_blocks, result.reused_parents), (9, 0))
                self.assertEqual(result.peak_retained_bytes, 0)
                self.assert_original_state(path)

    def test_heavier_valid_fork_and_return_to_lighter_history(self):
        self.import_pages(self.target, self.pages)
        tx, old = next(q for q in self.queries if q[1] == self.ids[3])
        with closing(Ledger(self.target)) as receiver:
            before = confirmation(receiver, tx, old, observed_now=self.now)
            self.assertEqual(before['status'], 'confirmed')
        shared = self.ids[2]
        branch = self.target.with_name('branch')
        with closing(Ledger(branch)) as other:
            prefix = list(history_pages(self.source, shared))
            receive_stream(other, BytesIO(encode(prefix)), expected_tip=shared,
                           after=GENESIS, observed_now=self.now)
            tip = shared
            now = self.now + 10
            payment = sign(key(2), 1, 'transfer', {'recipient': public(key(3)), 'amount': 7})
            for height in range(3, 11):
                packet = other.make(tip, [payment] if height == 3 else [], miner=public(key(2)))
                tip = other.admit(*packet, observed_now=now)
                self.assertEqual(other.activate(tip), tip)
                if height == 3:
                    included = tip
            pages = list(history_pages(other, tip, shared, blocks_per_page=2))
            state = other.read_active()[2]
        changed = import_history(self.target, BytesIO(encode(pages)), expected_tip=tip,
                                 after=shared, observed_now=now)
        self.assertTrue(changed.terminal['requested_tip_active'])
        self.assertEqual((changed.new_blocks, changed.reused_parents), (8, 7))
        lighter = self.import_pages(self.target, self.pages)
        self.assertFalse(lighter.terminal['requested_tip_active'])
        with closing(Ledger(self.target)) as receiver:
            self.assertEqual(receiver.recover(), tip)
            self.assertEqual(receiver.read_active()[2], state)
            after = confirmation(receiver, tx, old, observed_now=now)
            self.assertEqual(after['status'], 'reorged')
            self.assertNotEqual(before['active_generation'], after['active_generation'])
            current = confirmation(receiver, H('tx-id', payment), included, observed_now=now)
            self.assertEqual(current['status'], 'confirmed')
            self.assertFalse(current['execution_authority'])
            self.assertFalse(current['finalized'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
