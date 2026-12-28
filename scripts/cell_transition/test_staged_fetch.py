"""Offline functional tests on the shared repository vector and TCJ1."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha512
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from cell_transition import Window, _project
from journal import Journal
from staged_fetch import Limits, Stage, Usage
from test_cell_transition import SIZE, VECTOR, fixture


LIMITS = Limits(64, 8 * SIZE + 24, 4 * SIZE)
BUDGET = 5 * SIZE


def _write_parts(release, *directories):
    keys = [k for member in _project(*release[:2]) for k in member.chunks]
    for i, k in enumerate(keys):
        (directories[i % len(directories)] / k.legacy.hex()).write_bytes(release[2](k))
    return keys


def _interrupted(directory):
    # Terminate after the next probe reservation commits and before that read.
    import staged_fetch
    root = Path(directory)
    real = staged_fetch._read_source
    calls = 0

    def stop(source, key):
        nonlocal calls
        calls += 1
        if calls == 3:
            os._exit(72)
        return real(source, key)

    staged_fetch._read_source = stop
    stage = Stage.open(root / "stage", *fixture()[:2], LIMITS)
    stage.switch(Journal.open(root / "journal", BUDGET, 0, None), 0, [root / "a"])


class Staging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = fixture()
        cls.second = fixture(84, 3)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a, self.b = self.root / "a", self.root / "b"
        self.a.mkdir()
        self.b.mkdir()
        self.path = self.root / "stage"
        self.owner = Journal.create(self.root / "journal", BUDGET)

    def create(self, release=None, limits=LIMITS):
        return Stage.create(self.path, *(release or self.first)[:2], limits)

    def test_two_partial_sources_and_readback(self):
        vector = json.loads(VECTOR.read_text(encoding="utf-8"))
        self.assertEqual((self.first[0].hex(), self.first[1].hex()),
                         (vector["wire_hex"], vector["commitment_sha512"]))
        keys = _write_parts(self.first, self.a, self.b)
        stage = self.create()
        receipt = stage.switch(self.owner, 0, [self.a, self.b])
        self.assertEqual(receipt.payload_readback_bytes, 4 * SIZE)
        self.assertEqual(stage.usage(), Usage(
            18, sum((1 + i % 2) * (k.size + 1) for i, k in enumerate(keys)), 4 * SIZE, 12))
        window = Window(BUDGET)
        window.switch(0, *self.first)
        with self.owner.read() as current, window.read() as reference:
            self.assertEqual(current.files, reference.files)

    def test_interrupted_probe_resumes_without_refund(self):
        keys = _write_parts(self.first, self.a)
        self.create()
        cmd = [sys.executable, "-B"] + (["-O"] if sys.flags.optimize else [])
        cmd += ["-c", "import test_staged_fetch as t,sys; t._interrupted(sys.argv[1])",
                str(self.root)]
        result = subprocess.run(cmd, cwd=Path(__file__).resolve().parent,
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 72, result.stderr)
        stage = Stage.open(self.path, *self.first[:2], LIMITS)
        self.assertEqual(stage.usage(), Usage(3, SIZE + 3, 32768, 2))
        owner = Journal.open(self.root / "journal", BUDGET, 0, None)
        for k in keys[:2]:
            (self.a / k.legacy.hex()).unlink()
        receipt = stage.switch(owner, 0, [self.a])
        self.assertEqual(receipt.fetched_chunks, 12)
        self.assertEqual(stage.usage(), Usage(13, 4 * SIZE + 12 + 2, 4 * SIZE, 12))
        Journal.open(self.root / "journal", BUDGET, 1, self.first[1])

    def test_delta_missing_then_resumed_with_old_reader(self):
        self.owner.switch(0, *self.first)
        keys = _write_parts(self.second, self.a)
        prior = {k for m in _project(*self.first[:2]) for k in m.chunks}
        delta = [k for k in keys if k not in prior]
        self.assertEqual(len(delta), 3)
        (self.a / delta[-1].legacy.hex()).unlink()
        stage = self.create(self.second)
        with self.owner.read() as old:
            with self.assertRaises(FileNotFoundError):
                stage.switch(self.owner, 1, [self.a])
            self.assertEqual(stage.usage(), Usage(3, SIZE + 3, SIZE - 1, 2))
            fresh = Journal.open(self.root / "journal", BUDGET, 1, self.first[1])
            stage = Stage.open(self.path, *self.second[:2], LIMITS)
            (self.b / delta[-1].legacy.hex()).write_bytes(self.second[2](delta[-1]))
            r = stage.switch(fresh, 1, [self.b])
            self.assertEqual((r.revision, r.fetched_chunks, r.fetched_bytes,
                              r.payload_readback_bytes), (2, 3, SIZE, 4 * SIZE))
            self.assertEqual((old.revision, old.pin, r.previous_pin),
                             (1, self.first[1], self.first[1]))
            self.assertEqual(stage.usage(), Usage(4, SIZE + 5, SIZE, 3))

    def test_incomplete_copy_falls_back(self):
        keys = _write_parts(self.first, self.a)
        k = keys[0]
        (self.b / k.legacy.hex()).write_bytes(self.first[2](k))
        (self.a / k.legacy.hex()).write_bytes(bytes(k.size))
        stage = self.create()
        stage.switch(self.owner, 0, [self.a, self.b])
        self.assertEqual(stage.usage(), Usage(
            13, 4 * SIZE + 12 + k.size + 1, 4 * SIZE, 12))

    def test_complete_payload_check_stays_with_owner(self):
        release = fixture(84, 3, bad_payload=True)
        _write_parts(release, self.a)
        self.owner.switch(0, *self.first)
        stage = self.create(release)
        with self.assertRaisesRegex(ValueError, "payload readback"):
            stage.switch(self.owner, 1, [self.a])
        Journal.open(self.root / "journal", BUDGET, 1, self.first[1])

    def test_cumulative_probe_budget_and_config(self):
        _write_parts(self.first, self.a)
        limits = Limits(1, 16385, 16384)
        stage = self.create(limits=limits)
        with self.assertRaisesRegex(ValueError, "stage budget"):
            stage.switch(self.owner, 0, [self.a])
        with self.assertRaisesRegex(ValueError, "stage pin or limits"):
            Stage.open(self.path, *self.first[:2], LIMITS)
        with self.assertRaisesRegex(ValueError, "stage pin or limits"):
            Stage.open(self.path, *self.second[:2], limits)
        reopened = Stage.open(self.path, *self.first[:2], limits)
        with patch("staged_fetch._read_source", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "stage budget"):
                reopened.switch(self.owner, 0, [self.a])
        self.assertEqual(reopened.usage(), Usage(1, 16385, 16384, 1))

    def test_exact_byte_limits_before_io(self):
        for i, limits in enumerate((Limits(12, 16384, 4 * SIZE), Limits(12, 10**6, 16383))):
            stage = Stage.create(self.root / str(i), *self.first[:2], limits)
            with patch("staged_fetch._read_source", side_effect=AssertionError):
                with self.assertRaisesRegex(ValueError, "stage budget"):
                    stage.switch(self.owner, 0, [self.a])
            self.assertEqual(stage.usage(), Usage(0, 0, 0, 0))

    def test_staged_data_checked_again(self):
        _write_parts(self.first, self.a)
        stage = self.create()
        stage.switch(Window(BUDGET), 0, [self.a])
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute("UPDATE chunks SET payload=zeroblob(size)")
        finally:
            db.close()
        with self.assertRaisesRegex(ValueError, "staged chunk readback"):
            stage.switch(self.owner, 0, [self.a])
        Journal.open(self.root / "journal", BUDGET, 0, None)

    def test_two_owners_share_stage(self):
        _write_parts(self.first, self.a)
        stage = self.create()
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(stage.switch, Window(BUDGET), 0, [self.a]) for _ in range(2)]
            self.assertEqual([j.result(timeout=15).pin for j in jobs], [self.first[1]] * 2)
        usage = stage.usage()
        self.assertEqual((usage.chunks, usage.retained), (12, 4 * SIZE))
        self.assertTrue(12 <= usage.probes <= 24)
        self.assertTrue(4 * SIZE + 12 <= usage.reserved <= 8 * SIZE + 24)

    def test_pin_directory_and_existing_file_checks(self):
        with self.assertRaisesRegex(ValueError, "TCV2 pin"):
            Stage.create(self.path, self.first[0], sha512(b"other").digest(), LIMITS)
        self.assertFalse(self.path.exists())
        stage = self.create()
        with self.assertRaises(FileExistsError):
            self.create()
        for roots in ([], [self.a, self.a], [self.a] * 9):
            with self.assertRaises(ValueError):
                stage.switch(self.owner, 0, roots)
        self.assertEqual(stage.usage(), Usage(0, 0, 0, 0))


if __name__ == "__main__":
    unittest.main()
