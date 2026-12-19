"""Transport controls; actual HIA owner qualification uses the unchanged reader."""
import fcntl
import tempfile
import unittest
from pathlib import Path

from hia.platform.execution_state.native_io import Session
from hia.platform.state_import_delta.append_pipeline import append_rows

CHILD = b'''#!/usr/bin/python3
import struct, sys, time
seq = 0
incoming = sys.stdin.buffer
out = sys.stdout.buffer
while header := incoming.read(8):
    body = incoming.read(struct.unpack("<Q", header)[0])
    op, handle, _, _, _, length, _ = struct.unpack_from("<7Q", body, 8)
    seq += 1
    payload = body[-length:] if length else b""
    if payload.startswith(b"sleep"):
        time.sleep(3)
    if payload.startswith(b"exit"):
        sys.exit(4)
    status = 101 if payload.startswith(b"refuse") else 0
    seen = seq + 1 if payload.startswith(b"sequence") else seq
    response = b"SVPR0001" + struct.pack("<7Q", op, seen, status, seq, 0, 1, seq)
    framed = struct.pack("<Q", len(response)) + response
    for chunk in (framed[:3], framed[3:]):
        out.write(chunk)
        out.flush()
    if op == 26:
        sys.exit(0)
'''


class AppendPipelineTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def session(self, name, **kw):
        child = Session(CHILD, self.root / name, **kw)
        self.addCleanup(child.finish, allow_failure=True)
        fcntl.fcntl(child.process.stdin.fileno(), fcntl.F_SETPIPE_SZ, 4096)
        fcntl.fcntl(child.process.stdout.fileno(), fcntl.F_SETPIPE_SZ, 4096)
        return child

    def test_same_frames_journal_and_clean_close_under_backpressure(self):
        rows = [i.to_bytes(2, "big") + b"x" * 175 for i in range(67)]
        serial, pipeline = self.session("serial"), self.session("pipeline")
        for i, row in enumerate(rows, 1):
            self.assertEqual(serial.request(3, a=9, data=row)["result"], i)
        progress = []
        self.assertEqual(append_rows(pipeline, 3, 9, iter(rows), progress=progress.append), 67)
        self.assertEqual(progress, list(range(1, 68)))
        for child in serial, pipeline:
            self.assertEqual(child.request(26)["status"], 0)
            self.assertTrue(child.finish()["clean_close"])
        self.assertEqual(serial.receipt["files"], pipeline.receipt["files"])
        for row, paired in zip(serial.commands, pipeline.commands, strict=True):
            for target in row, paired:
                self.assertGreaterEqual(target["actual"].pop("elapsed_ns"), 0)
            self.assertEqual(row, paired)

    def test_malformed_sequence_and_status_fail_and_do_not_fetch_next_batch(self):
        for mode in ("sequence", "refuse", "exit"):
            with self.subTest(mode=mode):
                child = self.session(mode)
                sent = []
                def rows():
                    for row in [mode.encode(), b"ok", b"must not be fetched"]:
                        sent.append(row)
                        yield row
                with self.assertRaises((ValueError, RuntimeError)):
                    append_rows(child, 11, 1, rows(), progress=lambda _: None, window=2)
                self.assertEqual(len(sent), 2)
                self.assertIsNotNone(child.failure)
                self.assertNotIn("stdin", [key.data for key in child.selector.get_map().values()])

    def test_slow_child_uses_existing_absolute_deadline_and_cleanup(self):
        child = self.session("slow", seconds=0.20)
        deadline = child.deadline
        with self.assertRaisesRegex(TimeoutError, "child budget expired"):
            append_rows(child, 3, 1, [b"sleep", b"ok"], progress=lambda _: None)
        self.assertEqual(child.deadline, deadline)
        receipt = child.finish(allow_failure=True)
        self.assertEqual(receipt["wall_limit_seconds"], 0.20)
        self.assertEqual(receipt["cleanup_limit_seconds"], 3)
        self.assertEqual(receipt["cleanup"]["signal"], "SIGKILL")
        self.assertEqual(receipt["commands"], 0)


if __name__ == "__main__":
    unittest.main()
