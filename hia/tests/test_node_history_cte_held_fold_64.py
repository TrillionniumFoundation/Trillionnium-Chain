"""Private held CTE-to-fold lifecycle and original locked SQLite qualification."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.history_cte.fixture_host_64 import SQL
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.history_page_fold_original import original
from hia.tests.native_support import NativeModule
from hia.tests.test_node_history_cte_acquire_64 import exact_original
from hia.tests.test_node_history_cte_frame import HISTORY, identity, witness, words
from hia.tests import test_node_history_cte_interrupt as protocol

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "hia/src/node/history_cte_acquire_fold_64.hepta"
HOST = ROOT / "hia/platform/history_cte/fixture_host_fold_64.py"
FILE_HOST = HOST.with_name("fixture_host_fold_file.py")
REFERENCE = Path(__file__).with_name("rust_history_cte_held_fold_reference.rs")
MODE = {0: (64, 0), 1: (3, 63), 2: (0, 66)}
DB, STMT = 601, 703
GOOD, DONE = words(0, 0, 0), words(101, 0, 0)
EXPECTED_COMMIT = b"COMMIT"


def expected_rows(count):
    retained = list(range(66, 66 - count, -1))[-16:]
    return (words(count) + identity(66 - count) + words(len(retained), 1, count, len(retained))
            + b"".join(map(identity, retained)))


def original_files():
    files, pins = exact_original()
    main = files["main.rs"]
    if main.count(b"fn main() {\n") != 1:
        raise ValueError("Original acquisition and fold harness seam changed")
    return {**files, "main.rs": main[:main.index(b"fn main() {\n")] + REFERENCE.read_bytes()}, pins


class HeldHistoryCte(unittest.TestCase):
    def call(self, native, state, reply):
        value = native.call("f0", [reply, state, b""]).require_returned()
        self.assertEqual((value.arguments[0], value.arguments[2]), (reply, b""))
        return value.value, value.arguments[1]

    def prefix(self, native, mode, *, corrupt=False):
        setup = [(1, 2, None, words(0, DB, 0))]
        for _ in range(4):
            setup += [(2, 5, DB, (0, STMT)), (4, 7, STMT, DONE), (6, 9, STMT, GOOD)]
        setup += [(2, 5, DB, (0, STMT)), (8, 13, STMT, words(0, 11, 0))]
        setup += [(3, 6, STMT, GOOD)] * 4
        [query] = re.findall(rb'"(WITH RECURSIVE ancestry.*?ORDER BY a.ordinal)"',
                             HISTORY.read_bytes(), re.DOTALL)
        self.assertEqual(sha256(query).hexdigest(), SQL[4])
        n, after = MODE[mode]
        hca, _, _ = witness(query.decode(), 66, after, [], wrong_child_height=corrupt)
        data = hca[136:]
        at = 0
        for _ in range(n):
            setup.append((4, 7, STMT, words(100, 0, 0)))
            for _ in range(11):
                kind, length = struct.unpack_from("<2Q", data, at)
                payload = data[at + 16:at + 16 + length]
                at += 16 + length
                setup.append((5, 8, STMT, words(0, kind or 5, length) + payload))
        self.assertEqual(at, len(data))
        setup += [(4, 7, STMT, DONE)]
        setup += [(6, 9, STMT, GOOD)]
        return protocol.HistoryCteInterrupt.drive(self, native, (words(mode), bytes(65536)), setup)[1]

    def test_stock_fold_after_select_finalize_and_before_commit(self):
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(SRC, backend=backend,
                                                             byte_exports=("f0",)) as native:
                selected = self.prefix(native, 1)
                self.assertEqual(selected[2048:2048+584], bytes(584))
                self.assertEqual(struct.unpack_from("<Q", selected, 24)[0], 0)
                expected = expected_rows(3)
                ready, staging = self.call(native, selected, GOOD)
                self.assertEqual(ready, 198)
                self.assertEqual(struct.unpack_from("<4Q", staging), (2, 5, 22, 0))
                self.assertEqual(staging[256:278], words(DB, len(EXPECTED_COMMIT)) + EXPECTED_COMMIT)
                self.assertEqual(staging[2048:2048+584], expected + bytes(584-len(expected)))
                self.assertEqual(staging[4096:], selected[4096:])
                pending = protocol.HistoryCteInterrupt.drive(self, native, (GOOD, selected), [
                    (2, 5, DB, (0, STMT)), (4, 7, STMT, DONE), (6, 9, STMT, GOOD),
                    (7, 3, DB, GOOD),
                ])[1]
                self.assertEqual(pending[4096:], selected[4096:])
                success, final = self.call(native, pending, GOOD)
                self.assertEqual(success, 0)
                self.assertEqual(struct.unpack_from("<Q", final, 24)[0], len(expected))
                self.assertEqual(final[4096:], expected + pending[4096+len(expected):])
                self.assertEqual(self.call(native, final, GOOD), (100, final))

                for name, snapshot, reply in (
                    ("select finalize error", selected, words(5, 0, 0)),
                    ("select finalize malformed", selected, words(0, 0, 1)),
                    ("commit prepare error", staging, words(1, 0, 0)),
                    ("commit prepare malformed", staging, words(0, STMT, 5)),
                    ("success close error", pending, words(5, 0, 0)),
                    ("success close malformed", pending, words(0, 1, 0)),
                ):
                    with self.subTest(case=name):
                        self.assertEqual(self.call(native, snapshot, reply), (100, snapshot))

                step_pending = protocol.HistoryCteInterrupt.drive(self, native, (GOOD, selected),
                                              [(2, 5, DB, (0, STMT)), (4, 7, STMT, DONE)])[1]
                fin_pending = protocol.HistoryCteInterrupt.drive(self, native, (GOOD, selected),
                                             [(2, 5, DB, (0, STMT)), (4, 7, STMT, DONE),
                                              (6, 9, STMT, GOOD)])[1]
                for snapshot, reply in ((step_pending, words(101, 1, 0)),
                                        (fin_pending, words(0, 0, 1)),
                                        (fin_pending, words(1, 0, 0))):
                    self.assertEqual(self.call(native, snapshot, reply), (100, snapshot))

                # Recognized lock result still finalizes and closes with the old
                # continuation; a precomputed fold is not permission to publish.
                _, failure_end = protocol.HistoryCteInterrupt.drive(self, native, (words(5, 0, 0), step_pending), [
                    (9, 9, STMT, words(5, 0, 0)), (10, 3, DB, GOOD),
                ])
                self.assertEqual(self.call(native, failure_end, GOOD), (100, failure_end))

                for mode, corrupt, refusal in ((2, False, 40), (1, True, 100)):
                    empty = self.prefix(native, mode, corrupt=corrupt)
                    _, will_close = protocol.HistoryCteInterrupt.drive(self, native, (GOOD, empty), [(11, 3, DB, GOOD)])
                    self.assertEqual(will_close[2048:2048+584], bytes(584))
                    self.assertEqual(self.call(native, will_close, GOOD), (refusal, will_close))
                    self.assertEqual(self.call(native, will_close, words(5, 0, 0)), (100, will_close))
                    self.assertEqual(self.call(native, will_close, words(0, 0, 1)), (100, will_close))

                short = bytes(8192)
                self.assertEqual(self.call(native, short, words(0)), (100, short))
                self.assertEqual(self.call(native, bytes(65536), words(3)), (100, bytes(65536)))

    def test_actual_locked_provider_and_retained_rust_fold(self):
        with tempfile.TemporaryDirectory(prefix="trnm-history-held-fold-") as temp:
            root = Path(temp)
            original_dir = root / "original"
            original_dir.mkdir()
            raw, _ = original(original_dir, source_factory=original_files)
            expected = []
            at = 0
            while at < len(raw):
                status, n = struct.unpack_from("<2Q", raw, at)
                at += 16
                expected.append((status, raw[at:at+n]))
                at += n
            self.assertEqual(at, len(raw))
            self.assertEqual(expected, [(0, expected_rows(64)), (0, expected_rows(3)), (40, b"")])

            cargo = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo"))
            [dependency] = sorted(cargo.glob("registry/src/*/libsqlite3-sys-0.39.1"))
            provider = ProviderBuild(dependency, root / "provider").run()
            reader = Reader()
            check_provider(reader.read, provider.parent, ROOT)
            provider_pin = reader.checked[str(provider)]["sha256"]
            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(SRC, backend=backend,
                                                                 byte_exports=("f0",)) as native:
                    for mode in range(4):
                        request = dict(reader=[str(native.library), native.artifact_sha256],
                                       provider=[str(provider), provider_pin], mode=mode)
                        got = subprocess.run([sys.executable, "-I", "-S", "-B", str(HOST)],
                                             input=json.dumps(request), capture_output=True,
                                             text=True, timeout=30)
                        self.assertEqual((got.returncode, got.stderr), (0, ""))
                        actual = json.loads(got.stdout)
                        self.assertEqual(actual["released"], 0)
                        if mode == 3:
                            self.assertEqual(actual, dict(status=100, released=0, log=[], sql=[], result=None))
                            continue
                        status, out = expected[mode]
                        self.assertEqual(actual["status"], status)
                        self.assertEqual(actual["result"], out.hex() if out else None)
                        self.assertEqual(actual["sql"], list(SQL[:5 if status else 6]))
                        n, _ = MODE[mode]
                        ops = [2] + [5, 7, 9] * 4 + [5, 13] + [6] * 4
                        ops += ([7] + [8] * 11) * n + [7, 9]
                        ops += [3] if status else [5, 7, 9, 3]
                        self.assertEqual([row[1] for row in actual["log"]], ops)
                        self.assertEqual(actual["log"][-1], [11 if status else 7, 3, 24, 0])
                    request = dict(reader=[str(native.library), native.artifact_sha256],
                                   provider=[str(provider), provider_pin])
                    got = subprocess.run([sys.executable, "-I", "-S", "-B", str(FILE_HOST)],
                                         input=json.dumps(request), capture_output=True,
                                         text=True, timeout=30)
                    self.assertEqual((got.returncode, got.stderr), (0, ""))
                    self.assert_file_observation(json.loads(got.stdout), expected[1][1])

    def assert_file_observation(self, file, exact_output):
        self.assertEqual(file["refused"], dict(status=100, released=0, sql=[SQL[0]], result=None,
            log=[[1, 2, 24, 0], [2, 5, 24, 0], [4, 7, 24, 5], [9, 9, 24, 5], [10, 3, 24, 0]]))
        recovered = file["recovered"]
        self.assertEqual((recovered["status"], recovered["released"], recovered["result"]),
                         (0, 0, exact_output.hex()))
        self.assertEqual(recovered["sql"], list(SQL))
        self.assertEqual(recovered["log"][-6:], [[4, 7, 24, 101], [6, 9, 24, 0],
            [2, 5, 24, 0], [4, 7, 24, 101], [6, 9, 24, 0], [7, 3, 24, 0]])
        [held] = file["checkpoint_held"]
        busy, frames, copied = held
        self.assertEqual(busy, 1)
        self.assertGreater(frames, copied)
        self.assertGreaterEqual(copied, 0)
        self.assertEqual(file["checkpoint_after"], [0, 0, 0])
        self.assertEqual((file["timeout_controls"], file["durable"], file["journal"]),
                         ([5000, 5000], [1], ["wal"]))
