"""Compose native stat projection and leader-frontier check on one real owned child."""
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import select
import struct
import subprocess
import sys
import time
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_service_budget_proc_stat import HOLD, SOURCE as STAT_SOURCE

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/platform/service_budget_exit_frontier/leader.hepta"
sys.path.insert(0, str(ROOT / "scripts"))
import llm_runtime_exit_observation as original

ORIGINAL = ROOT / "scripts/llm_runtime_exit_observation.py"
PIN = "c1aa0ab8889e2cbe2efd8cc80ae4f9bbb52b464aebc756a51cc5bd872c3dd086"
EMPTY = b"\xad" * 7
WORK = b"\xf8" * 9
STAT_OUTPUT = b"\xdd" * 56


class ServiceBudgetExitFrontierTests(unittest.TestCase):
    def test_two_genuine_held_frontiers_match_the_original_exit_only_value(self):
        self.assertEqual(hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(), PIN)
        self.assertEqual(Path(original.__file__), ORIGINAL)
        with ExitStack() as scopes:
            emitters = {
                backend: (scopes.enter_context(NativeModule(STAT_SOURCE, backend=backend, byte_exports=("f0",))),
                          scopes.enter_context(NativeModule(SOURCE, backend=backend, byte_exports=("f0",))))
                for backend in ("direct", "selfhost")
            }
            child = scopes.enter_context(subprocess.Popen(
                [sys.executable, "-IB", "-c", HOLD], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE))
            scopes.callback(lambda: child.kill() if child.poll() is None else None)
            self.assertEqual(select.select([child.stdout], [], [], 10)[0], [child.stdout])
            self.assertEqual(child.stdout.readline(), b"ready\n")
            pidfd = os.pidfd_open(child.pid)
            scopes.callback(os.close, pidfd)
            visible, parent, ns = original._pidfd_identity(child.pid, pidfd)
            group = original._open_group(visible)
            scopes.callback(os.close, group)
            directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
            tasks = os.open("task", directory_flags, dir_fd=group)
            scopes.callback(os.close, tasks)
            leader = os.open(str(visible), directory_flags, dir_fd=tasks)
            scopes.callback(os.close, leader)
            identity = original._signature(leader)
            live_status = original._status(original._read(group, "status"))
            self.assertEqual(original._one(live_status, "Threads"), 3)
            live = [original._read(leader, "stat").encode() for _ in range(2)]
            live_stat = original._stat(live[0].decode())
            owner = object()
            with self.assertRaisesRegex(original.ExitObservationError, "exit-leader"):
                original.ExitOnlyObservation(child.pid, pidfd, owner, live_status, time.monotonic_ns())

            child.stdin.write(b"x")
            child.stdin.flush()
            self.assertEqual(select.select([pidfd], [], [], 10)[0], [pidfd])
            dead_status = original._status(original._read(group, "status"))
            view = original.ExitOnlyObservation(child.pid, pidfd, owner, dead_status, time.monotonic_ns())
            scopes.callback(view.close)
            self.assertTrue(view.belongs_to(child.pid, pidfd, owner))
            self.assertFalse(view.belongs_to(child.pid, pidfd, object()))
            self.assertEqual(view.identity, (visible, parent, ns))
            record = view.recheck()
            self.assertEqual(view.names, (str(visible),))
            self.assertEqual(identity, original._signature(leader))
            self.assertEqual(original._signature(leader), original._signature(view.task_fds[str(visible)]))
            terminal = []
            parsed = []
            for label in ("frontier_before", "frontier_after"):
                raw = original._read(leader, "stat")
                stat = original._stat(raw)
                self.assertEqual(record[label][str(visible)], stat)
                terminal.append(raw.encode())
                parsed.append(stat)
            self.assertEqual(live_stat["starttime"], view.starts[str(visible)])
            self.assertEqual(identity, original._signature(leader))

            def project(module, rows):
                result = module.call_many([("f0", [row, STAT_OUTPUT, WORK]) for row in rows])
                projected = []
                for receipt, row in zip(result, rows, strict=True):
                    receipt.require_returned()
                    self.assertEqual(receipt.value, 0)
                    got_row, values, scratch = receipt.arguments
                    self.assertEqual((got_row, scratch), (row, WORK))
                    from_original = original._stat(row.decode())
                    self.assertEqual(struct.unpack("<6Qq", values), (
                        from_original["pid"], from_original["ppid"], ord(from_original["state"]),
                        from_original["flags"], from_original["starttime"],
                        from_original["vsize"], from_original["rss"],
                    ))
                    projected.append(values)
                return projected

            for backend, (stat_module, value_module) in emitters.items():
                with self.subTest(backend=backend):
                    live_values = project(stat_module, live)
                    final_values = project(stat_module, terminal)
                    cold = struct.pack("<3Q", visible, parent, 0)
                    bound = struct.pack("<3Q", visible, parent, view.starts[str(visible)])
                    good = bound + b"".join(final_values)
                    samples = [
                        (good, 0), (cold + b"".join(final_values), 0),
                        (bound + b"".join(live_values), 104),
                        (bound + live_values[0] + final_values[1], 104),
                        (bound + final_values[0] + live_values[1], 104),
                        (good[:-1], 100), (good + b"x", 100),
                    ]
                    for word, value, code in (
                        (0, 0, 105), (1, 0, 105), (2, parsed[0]["starttime"] + 1, 105),
                        (3, visible ^ 1, 105), (4, parent ^ 1, 105), (7, 0, 105),
                        (10, visible ^ 1, 105), (11, parent ^ 1, 105),
                        (14, parsed[1]["starttime"] + 1, 105),
                        (5, ord("S"), 104), (6, parsed[0]["flags"] & ~4, 104),
                        (6, parsed[0]["flags"] | 0x200000, 104),
                        (8, 4096, 104), (9, 1, 104), (12, ord("R"), 104),
                        (13, 1 << 32, 104), (15, 4096, 104), (16, 1, 104),
                    ):
                        cut = word * 8
                        samples.append((good[:cut] + struct.pack("<Q", value) + good[cut+8:], code))
                    verdicts = value_module.call_many([("f0", [frame, EMPTY, WORK]) for frame, _ in samples])
                    for receipt, (frame, status) in zip(verdicts, samples, strict=True):
                        receipt.require_returned()
                        self.assertEqual((receipt.value, receipt.arguments), (status, [frame, EMPTY, WORK]))

            self.assertEqual(child.wait(timeout=10), 0)
            self.assertEqual(child.stderr.read(), b"")
            with self.assertRaises(OSError):
                original._read(leader, "stat")
            with self.assertRaises(original.ExitObservationError):
                view.recheck()
        self.assertEqual(hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(), PIN)
