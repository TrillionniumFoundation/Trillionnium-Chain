"""TCJ1 file-backed tests. The two exit paths run in disposable children."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

import cell_transition
from journal import Journal
from test_cell_transition import fixture, SIZE

BUDGET = 5 * SIZE


def _interrupt(path, phase):
    """Exit with dirty pages before commit, or after commit before the receipt."""
    a, b = fixture(), fixture(84, 3)
    writer = Journal.open(path, BUDGET, 1, a[1])
    original = sqlite3.connect

    class StopAtCommit(sqlite3.Connection):
        writing = False

        def execute(self, sql, *args):
            if sql == "BEGIN IMMEDIATE":
                self.writing = True
                super().execute("PRAGMA cache_size=2")
            return super().execute(sql, *args)

        def commit(self):
            if self.writing and phase == "before":
                os._exit(71)
            super().commit()
            if self.writing and phase == "after":
                os._exit(72)

    def connect(*args, **kwargs):
        return original(*args, factory=StopAtCommit, **kwargs)

    with patch.object(sqlite3, "connect", connect):
        writer.switch(1, *b)
    raise AssertionError("commit boundary was never reached")


class FileJournal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = fixture()
        cls.b = fixture(84, 3)
        cls.c = fixture(101, 4)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "local.sqlite"
        self.writer = Journal.create(self.path, BUDGET)
        self.seed = self.writer.switch(0, *self.a)

    def reopen(self, revision, pin):
        return Journal.open(self.path, BUDGET, revision, pin)

    def history(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT * FROM tcj1_history ORDER BY revision").fetchall()

    def confirm(self, revision, release):
        reader = self.reopen(revision, release[1])
        with reader.read() as view:
            expected = cell_transition.Window(BUDGET)
            expected.switch(0, *release)
            with expected.read() as fresh:
                self.assertEqual((view.revision, view.pin, view.files),
                                 (revision, fresh.pin, fresh.files))
        return reader

    def interrupt(self, phase, code):
        dirs = [Path(__file__).resolve().parent, Path(cell_transition.__file__).resolve().parent]
        command = [sys.executable, "-B"]
        if sys.flags.optimize:
            command.append("-O")
        command += ["-c", "from test_journal import _interrupt; import sys; "
                    "_interrupt(*sys.argv[1:])", str(self.path), phase]
        result = subprocess.run(command, cwd=self.path.parent, timeout=20,
                                env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, dirs))},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr)

    def test_reopen_reuse_and_monotone_rollback(self):
        self.assertIsNone(self.seed.previous_pin)
        reopened = self.confirm(1, self.a)
        with reopened.read() as old:
            r = reopened.switch(1, *self.b)
            self.assertEqual((old.pin, old.revision), (self.a[1], 1))
            self.assertEqual((r.fetched_chunks, r.fetched_bytes), (3, SIZE))
            self.assertEqual(r.previous_pin, old.pin)
            second = self.confirm(2, self.b)
        undo = second.switch(2, *self.a)
        self.assertEqual((undo.revision, undo.previous_pin), (3, self.b[1]))
        self.confirm(3, self.a)
        self.assertEqual(self.history(), [(1, None, self.a[1]), (2, self.a[1], self.b[1]),
                                          (3, self.b[1], self.a[1])])

    def test_only_new_chunks_are_written(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE writes (direction TEXT, bytes INTEGER);
                CREATE TRIGGER insert_count AFTER INSERT ON tcj1_chunks
                BEGIN INSERT INTO writes VALUES('in', NEW.size); END;
                CREATE TRIGGER delete_count AFTER DELETE ON tcj1_chunks
                BEGIN INSERT INTO writes VALUES('out', OLD.size); END;
                CREATE TRIGGER update_count AFTER UPDATE ON tcj1_chunks
                BEGIN INSERT INTO writes VALUES('changed', NEW.size); END;
            """)
        self.writer.switch(1, *self.b)
        self.confirm(2, self.b)
        with closing(sqlite3.connect(self.path)) as db:
            results = db.execute("SELECT direction,count(*),sum(bytes) FROM writes "
                                 "GROUP BY direction ORDER BY direction").fetchall()
            self.assertEqual(results, [("in", 3, SIZE), ("out", 3, SIZE)])
        metadata = fixture(84, 4)
        self.writer.switch(2, metadata[0], metadata[1], self.fail)
        self.confirm(3, metadata)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM writes").fetchone(), (6,))

    def test_shared_bytes_rechecked_with_writer_lock(self):
        first = True

        def fetch(key):
            nonlocal first
            if first:
                first = False
                with closing(sqlite3.connect(self.path)) as db, db:
                    db.execute("UPDATE tcj1_chunks SET payload=zeroblob(size) WHERE size=16384")
            return self.b[2](key)

        with self.assertRaisesRegex(ValueError, "changed reusable"):
            self.writer.switch(1, *self.b[:2], fetch)
        self.assertEqual(self.history(), [(1, None, self.a[1])])
        with self.assertRaisesRegex(ValueError, "chunk readback"):
            self.reopen(1, self.a[1])

    def test_stale_anchor_and_wrong_namespace(self):
        with self.assertRaisesRegex(ValueError, "stale"):
            self.reopen(1, self.b[1])
        with self.assertRaisesRegex(ValueError, "stale"):
            self.reopen(0, None)
        with self.assertRaises(FileExistsError):
            Journal.create(self.path, BUDGET)
        other = self.path.with_name("other.sqlite")
        with self.assertRaises(sqlite3.OperationalError):
            Journal.open(other, BUDGET, 0, None)
        self.assertFalse(other.exists())
        with closing(sqlite3.connect(other)) as db:
            db.execute("CREATE TABLE unrelated (id INTEGER)")
        with self.assertRaisesRegex(ValueError, "namespace"):
            Journal.open(other, BUDGET, 0, None)

    def test_changed_chunk_refuses_reopen_and_read(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE tcj1_chunks SET payload=zeroblob(size) WHERE size=16384")
        with self.assertRaisesRegex(ValueError, "chunk readback"):
            self.reopen(1, self.a[1])
        with self.assertRaisesRegex(ValueError, "chunk readback"):
            with self.writer.read():
                self.fail("unverified view")

    def test_substituted_metadata_refuses_reopen(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE tcj1_active SET wire=?", (self.b[0],))
        with self.assertRaisesRegex(ValueError, "TCV2 pin"):
            self.reopen(1, self.a[1])

    def test_sql_abort_rolls_back_staged_payloads_and_history(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TRIGGER stop_publication BEFORE INSERT ON tcj1_active
                          BEGIN SELECT RAISE(ABORT, 'stop publication'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "stop publication"):
            self.writer.switch(1, *self.b)
        self.assertEqual(self.history(), [(1, None, self.a[1])])
        self.confirm(1, self.a)

    def test_predecessor_rechecked_on_reopen(self):
        self.writer.switch(1, *self.b)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE tcj1_history SET previous_pin=? WHERE revision=2", (self.c[1],))
        with self.assertRaisesRegex(ValueError, "history"):
            self.reopen(2, self.b[1])

    def test_staging_refusal_preserves_database(self):
        small = Journal.open(self.path, 4 * SIZE, 1, self.a[1])
        with self.assertRaisesRegex(ValueError, "budget"):
            small.switch(1, *self.b[:2], self.fail)
        with self.assertRaisesRegex(ValueError, "payload readback"):
            self.writer.switch(1, *fixture(84, 3, bad_payload=True))
        self.confirm(1, self.a)
        self.assertEqual(len(self.history()), 1)

    def test_two_staged_writers_exactly_one_commit(self):
        barrier = Barrier(2, timeout=5)

        def stage(release):
            writer = self.reopen(1, self.a[1])
            first = True

            def fetch(key):
                nonlocal first
                if first:
                    first = False
                    barrier.wait()
                return release[2](key)

            try:
                return writer.switch(1, *release[:2], fetch)
            except ValueError as exc:
                self.assertIn("stale", str(exc))
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(stage, (self.b, self.c)))
        self.assertEqual(results.count(None), 1)
        winner = self.b if results[0] else self.c
        self.confirm(2, winner)
        self.assertEqual(self.history()[-1], (2, self.a[1], winner[1]))
        with self.assertRaisesRegex(ValueError, "stale"):
            self.writer.switch(1, *self.c[:2], self.fail)

    def test_exit_before_commit_preserves_prior_revision(self):
        self.interrupt("before", 71)
        self.assertTrue(Path(str(self.path) + "-journal").is_file())
        resumed = self.confirm(1, self.a)
        self.assertEqual(len(self.history()), 1)
        self.assertEqual(resumed.switch(1, *self.b).revision, 2)
        self.confirm(2, self.b)

    def test_exit_after_commit_without_receipt(self):
        self.interrupt("after", 72)
        self.confirm(2, self.b)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.reopen(1, self.a[1])
        self.assertEqual(len(self.history()), 2)


if __name__ == "__main__":
    unittest.main()
