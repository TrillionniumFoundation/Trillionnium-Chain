"""Positive TRC1 examples using the public cell transition fixtures."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cell_transition import _project
from history_store import History
from receipt_store import Request, Store
from test_cell_transition import fixture


class LocalReceipts(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = fixture()
        self.b = fixture(84, 3)
        self.args = (self.root / "new.sqlite", 2 << 20, 12, 32)
        self.store = Store.create(*self.args)

    @staticmethod
    def request(number, ordinal, pin):
        return Request(number.to_bytes(32, "big"), ordinal, pin, b"C" * 32)

    def publish_a(self):
        wire, pin, source = self.a
        return self.store.publish(self.request(1, 1, pin), [], wire, source)

    def test_publication_and_completed_read(self):
        created = self.publish_a()
        self.assertEqual((created.request_units, created.publications), (1, 1))
        self.assertTrue(created.receipt.completed)
        self.assertGreater(created.receipt.new_bytes, 0)
        done = Store(*self.args).completed("publish", created.receipt.request)
        self.assertEqual((done.request_units, done.publications), (0, 0))
        self.assertEqual((done.receipt, done.view), (created.receipt, created.view))

    def test_distinct_requests_share_an_ordinal(self):
        original = self.publish_a()
        for i in range(2, 5):
            got = Store(*self.args).read(self.request(i, 1, self.a[1]))
            self.assertEqual((got.receipt.ordinal, got.view.revision), (i, 1))
            self.assertEqual(got.view, original.view)
            self.assertEqual((got.request_units, got.publications), (1, 0))

    def test_read_retry_after_reopen(self):
        self.publish_a()
        req = self.request(2, 1, self.a[1])
        first = self.store.read(req)
        replay = Store(*self.args).read(req)
        self.assertEqual(first.receipt, replay.receipt)
        self.assertEqual((first.request_units, replay.request_units), (1, 0))
        self.assertEqual(replay.view, first.view)

    def test_retry_publication_after_later_version(self):
        one = self.publish_a()
        second = self.store.publish(self.request(2, 2, self.b[1]), [self.a[1]], self.b[0], self.b[2])
        calls = []

        def source(key):
            calls.append(key)
            return self.a[2](key)

        replay = Store(*self.args).publish(one.receipt.request, [], self.a[0], source)
        self.assertEqual((one.view, one.receipt), (replay.view, replay.receipt))
        self.assertEqual((calls, replay.request_units, replay.publications), ([], 0, 0))
        old = self.store.read(self.request(3, 1, self.a[1]))
        self.assertEqual((second.view.revision, old.receipt.ordinal, old.view.revision), (2, 3, 1))
        self.assertEqual(one.view.files, old.view.files)

    def test_explicit_new_publication_of_existing_content(self):
        one = self.publish_a()
        again = self.store.publish(self.request(2, 2, self.a[1]), [self.a[1]], self.a[0], self.a[2])
        self.assertEqual(again.view.files, one.view.files)
        self.assertEqual((again.view.revision, again.request_units, again.publications), (2, 1, 1))
        self.assertEqual((again.receipt.new_parts, again.receipt.new_bytes), (0, 0))

    def test_original_archive_remains_read_only(self):
        old_path = self.root / "earlier.sqlite"
        old = History.create(old_path, 2 << 20, 4)
        old.append([], [self.a[:2]], self.a[2])
        before = sha256(old_path.read_bytes()).digest()
        old_view = History(old_path, 2 << 20, 4).read(1, self.a[1])
        parts = {key: part for m in _project(*self.a[:2])
                 for key, part in zip(m.chunks, old_view.files[m.locator], strict=True)}
        migrated = self.store.publish(self.request(1, 1, self.a[1]), [], self.a[0],
                                      lambda key: parts[key])
        self.assertEqual(migrated.view, old_view)
        self.assertEqual(sha256(old_path.read_bytes()).digest(), before)


if __name__ == "__main__":
    unittest.main()
