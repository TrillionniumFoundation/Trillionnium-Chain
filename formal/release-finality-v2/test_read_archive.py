"""Positive archive checks with the release-v2 test identities only."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from protocol import canonical
from read_archive import ReadArchive
from read_sequence import read_sequence
from test_sequence import run_sequence


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.heads = [bytes([a, b]) for a in range(3) for b in [1, 2, 1]]
        cls.blobs = [b"shared" + t for t in cls.heads]
        cls.pins, cls.records, _ = run_sequence(cls.blobs)
        cls.entries = list(zip(cls.records, cls.blobs, strict=True))
        cls.complete = read_sequence(*cls.pins, 9, cls.entries)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "history.db"

    def test_reopen_and_resume_after_each_height(self):
        for i, (wire, body) in enumerate(self.entries, 1):
            with closing(ReadArchive(self.path, *self.pins, create=(i == 1))) as store:
                self.assertEqual(store.next_height(), i)
                self.assertTrue(store.append(i, wire, iter((body[:-2], body[-2:]))))
            with closing(ReadArchive(self.path, *self.pins)) as store:
                self.assertEqual(store.next_height(), i+1)
                self.assertFalse(store.append(i, wire, [body]))
                self.assertEqual(store.read(i)[0], body)
                self.assertEqual(store.verify(i), read_sequence(*self.pins, i, self.entries[:i]))
        with closing(ReadArchive(self.path, *self.pins)) as store:
            self.assertEqual(store.verify(9), self.complete)

    def test_repeated_content_and_noncurrent_record(self):
        with closing(ReadArchive(self.path, *self.pins, create=True)) as store:
            for i, (wire, body) in enumerate(self.entries, 1):
                self.assertTrue(store.append(i, wire, (body[:6], body[6:])))
            self.assertFalse(store.append(1, self.records[0], [self.blobs[0]]))
            self.assertEqual(store.next_height(), 10)
            self.assertEqual(store.read(1)[0], store.read(3)[0])
            self.assertNotEqual(store.read(1)[1], store.read(3)[1])
            self.assertEqual(store.verify(9), self.complete)
            size = store.db.execute("SELECT count(*), sum(length(body)) FROM read_v1_piece")
            self.assertEqual(size.fetchone(), (7, 18))

    def test_resume_at_trusted_noninitial_height(self):
        earlier = read_sequence(*self.pins, 4, self.entries[:4])
        pins = canonical(earlier["next_context"]), canonical(earlier["next_committee"])
        with closing(ReadArchive(self.path, *pins, create=True)) as store:
            self.assertEqual(store.next_height(), 5)
            for i, (wire, body) in enumerate(self.entries[4:], 5):
                self.assertTrue(store.append(i, wire, [body]))
            out = store.verify(9)
            self.assertEqual(out, read_sequence(*pins, 9, self.entries[4:]))
            self.assertEqual(out["next_context"], self.complete["next_context"])
            self.assertEqual(out["changes"], 1)

    def test_prior_reader_keeps_snapshot(self):
        with closing(ReadArchive(self.path, *self.pins, create=True)) as writer:
            writer.append(1, self.records[0], [self.blobs[0]])
            with closing(ReadArchive(self.path, *self.pins)) as reader:
                saved = reader.read(1)
                writer.append(2, self.records[1], [self.blobs[1]])
                self.assertEqual(reader.read(1), saved)
                self.assertEqual(reader.read(2)[0], self.blobs[1])
                self.assertEqual(reader.next_height(), 3)


if __name__ == "__main__":
    unittest.main()
