"""Round-trip tests for exact JSON page sizing on a real reference ledger."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import client_confirmation as client
from contract_wire import H, PARAMS
from ledger import GENESIS, Ledger, key, public, sign


def populate(source, count, *, full_blocks=False):
    """Produce genuine verified development blocks with variable body lengths."""
    ids = [GENESIS]
    now = PARAMS['genesis_timestamp'] + count * 10
    ids_by_tx = []
    sender = key(0)
    to = public(key(1))
    for height in range(1, count + 1):
        start = len(ids_by_tx) + 1
        width = PARAMS['max_transactions'] if full_blocks else (height * 3) % 7
        txs = [sign(sender, start + j, 'transfer', {'recipient': to, 'amount': 1})
               for j in range(width)]
        packet = source.make(ids[-1], txs)
        bid = source.admit(*packet, observed_now=now)
        if source.activate(bid) != bid:
            raise AssertionError('failed to activate development block')
        ids.append(bid)
        ids_by_tx.extend((H('tx-id', tx), bid) for tx in txs)
    return ids, ids_by_tx, now


class HistoryPageSizeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        cls.path = Path(root.name)
        cls.source = Ledger(cls.path / 'producer')
        cls.addClassCleanup(cls.source.close)
        cls.ids, cls.queries, cls.now = populate(cls.source, 17)
        cls.tip = cls.ids[-1]
        cls.items = [json.loads(raw)['blocks'][0] for raw in
                     client.history_pages(cls.source, cls.tip, blocks_per_page=1)]

    def full_page(self, start, stop, end=17):
        return client._page(self.ids[end], self.ids[start], self.items[start:stop], self.ids[stop])

    def test_every_count_limit_and_continuation(self):
        for width in range(1, 17):
            for start in (0, 9, 17):
                with self.subTest(width=width, start=start):
                    actual = list(client.history_pages(self.source, self.tip, self.ids[start],
                                                       blocks_per_page=width))
                    expected = [self.full_page(i, min(i + width, 17))
                                for i in range(start, 17, width)] or [self.full_page(17, 17)]
                    self.assertEqual(actual, expected)

    def test_nonterminal_size_exact_and_one_byte_below(self):
        full = self.full_page(0, 4)
        for limit in (len(full) - 1, len(full), len(full) + 1):
            with self.subTest(limit=limit), patch.object(client, 'MAX_PAGE_BYTES', limit):
                pages = list(client.history_pages(self.source, self.tip))
                self.assertEqual(pages[0], self.full_page(0, 3) if limit < len(full) else full)
                self.assertTrue(all(len(raw) <= limit for raw in pages))
                self.assertEqual([b for raw in pages for b in json.loads(raw)['blocks']], self.items)

    def test_completion_flag_and_singleton_limit(self):
        # JSON true occupies one fewer byte than false for otherwise fixed lengths.
        full = self.full_page(0, 4, 4)
        self.assertEqual(len(full) + 1, len(self.full_page(0, 4)))
        with patch.object(client, 'MAX_PAGE_BYTES', len(full)):
            self.assertEqual(list(client.history_pages(self.source, self.ids[4])), [full])
        with patch.object(client, 'MAX_PAGE_BYTES', len(full) - 1):
            self.assertEqual(list(client.history_pages(self.source, self.ids[4])),
                             [self.full_page(0, 3, 4), self.full_page(3, 4, 4)])
        singleton = self.full_page(0, 1, 1)
        with patch.object(client, 'MAX_PAGE_BYTES', len(singleton) - 1):
            with self.assertRaisesRegex(ValueError, 'PAGE_BYTES'):
                list(client.history_pages(self.source, self.ids[1]))

    def test_progress_and_ordered_replay_after_size_split(self):
        target = Ledger(self.path / 'target')
        self.addCleanup(target.close)
        cursor, seen = GENESIS, []
        with patch.object(client, 'MAX_PAGE_BYTES', len(self.full_page(0, 4))):
            for page in client.history_pages(self.source, self.tip,
                                             progress=lambda stage, n: seen.append((stage, n))):
                result = client.receive_page(target, page, expected_tip=self.tip,
                                             after=cursor, observed_now=self.now)
                cursor = bytes.fromhex(result['next_after'])
        self.assertEqual(cursor, self.tip)
        self.assertEqual(seen, [('export', i) for i in range(1, 18)])
        self.assertEqual(target.read_active()[2], self.source.read_active()[2])
        rows = client.confirmations(target, self.queries, observed_now=self.now)
        self.assertEqual([row['status'] for row in rows],
                         ['confirmed' if self.ids.index(bid) <= 11 else 'included'
                          for _, bid in self.queries])
        self.assertTrue(all(not row['finalized'] and not row['execution_authority'] for row in rows))


if __name__ == '__main__':
    unittest.main(verbosity=2)
