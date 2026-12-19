"""Read a real held child and compare the unchanged original diagnostic's values."""
import hashlib
import os
import select
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/platform/service_budget_proc_stat/stat.hepta"
sys.path.insert(0, str(ROOT / "scripts"))
from llm_runtime_rss_diagnostics import _task_stat, owned_child_rss_gap

ORIGINAL = ROOT / "scripts/llm_runtime_rss_diagnostics.py"
HOLD = r"""
import ctypes, os, sys, threading
def configure(name):
    assert ctypes.CDLL(None).prctl(15, name, 0, 0, 0) == 0
configure(b'main ) x ( byte')
ready = threading.Barrier(3)
release = threading.Event()
def worker(name):
    configure(name)
    pages = bytearray(2 * 1024 * 1024)
    for i in range(0, len(pages), 4096):
        pages[i] = 1
    ready.wait(timeout=5)
    release.wait(timeout=30)
for label in (b'one ) S ( xyz', b'two\n) R ) abc'):
    threading.Thread(target=worker, args=(label,)).start()
ready.wait(timeout=5)
os.write(1, b'ready\n')
assert sys.stdin.buffer.read(1) == b'x'
release.set()
"""
FIELDS = ("pid", "ppid", "state", "flags", "starttime_ticks", "vsize_bytes", "rss_pages")


def pack(record):
    values = [record[name] for name in FIELDS]
    values[2] = ord(values[2])
    return struct.pack("<6Qq", *values)


class ServiceBudgetProcStatTests(unittest.TestCase):
    def test_original_diagnostic_and_native_match_on_owned_live_threads(self):
        digest = hashlib.sha256(ORIGINAL.read_bytes()).hexdigest()
        self.assertEqual(digest, "d15f4ddc914475ecc8ab473a16f8916b7dd805d8b39d741e49a9d2f63d8fe320")
        self.assertEqual(_task_stat.__code__.co_filename, str(ORIGINAL))
        samples = []
        with subprocess.Popen([sys.executable, "-IB", "-c", HOLD], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            try:
                self.assertEqual(select.select([child.stdout], [], [], 10)[0], [child.stdout])
                self.assertEqual(child.stdout.readline(), b"ready\n")
                fd = os.pidfd_open(child.pid)
                try:
                    original = owned_child_rss_gap(child.pid, fd)
                    self.assertEqual(original["diagnostic_status"], "observed", original)
                    self.assertTrue(original["identity_verified"] and original["task_list_stable"] and
                                    original["held_pidfd_identity_unchanged_after"])
                    self.assertEqual(original["held_pidfd_poll_events"], [])
                    self.assertEqual(len(original["task_samples"]), original["reported_threads"])
                    self.assertEqual(original["reported_threads"], 3)
                    seen = set()
                    for item in original["task_samples"]:
                        record = item["stat"]
                        # The verified leader's visible PID is the leader task's
                        # own stat PID; visible task IDs come only from original verified rows.
                        leader, = [task["stat"]["pid"] for task in original["task_samples"]
                                   if task["leader"]]
                        path = Path("/proc") / str(leader) / "task" / str(record["pid"]) / "stat"
                        raw = path.read_bytes()
                        seen.add(raw.split(b" (", 1)[1].rsplit(b") ", 1)[0])
                        actual = _task_stat(path)
                        self.assertEqual(raw, path.read_bytes())
                        self.assertEqual(record, actual)
                        self.assertEqual(actual["pf_exiting"], bool(actual["flags"] & 4))
                        self.assertFalse(actual["pf_kthread"])
                        self.assertGreater(actual["rss_pages"], 0)
                        samples.append((raw, pack(actual)))
                    self.assertEqual(seen, {b"main ) x ( byte", b"one ) S ( xyz", b"two\n) R ) abc"})
                    child.stdin.write(b"x")
                    child.stdin.flush()
                    self.assertEqual(select.select([fd], [], [], 10)[0], [fd])
                    # Read the real exited-but-not-yet-reaped task while the
                    # original pidfd remains held. This value is not a reap.
                    zombie = owned_child_rss_gap(child.pid, fd)
                    self.assertEqual(zombie["diagnostic_status"], "observed", zombie)
                    self.assertTrue(zombie["identity_verified"] and zombie["task_list_stable"] and
                                    zombie["held_pidfd_identity_unchanged_after"])
                    self.assertEqual(zombie["leader_state"], "Z")
                    self.assertIsNone(zombie["leader_rss_fields"])
                    self.assertTrue(zombie["held_pidfd_poll_events"])
                    final, = zombie["task_samples"]
                    path = Path("/proc") / str(leader) / "task" / str(leader) / "stat"
                    terminal_raw = path.read_bytes()
                    terminal = _task_stat(path)
                    self.assertEqual(terminal, final["stat"])
                    self.assertTrue(terminal["pf_exiting"])
                    samples.append((terminal_raw, pack(terminal)))
                finally:
                    os.close(fd)
                self.assertEqual(child.wait(timeout=10), 0)
                self.assertEqual(child.stderr.read(), b"")
            finally:
                if child.poll() is None:
                    child.kill()
        self.assertEqual(hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(), digest)
        raw = samples[0][0]
        prefix, suffix = raw.rsplit(b") ", 1)
        tokens = suffix.split()
        malformed = [b"", raw[:-1], b"x " + raw, raw[:12], b"x" * 65537,
                     prefix + b") [ " + b" ".join(tokens[1:]) + b"\n",
                     prefix + b") x 0 ", prefix + b") " + b" ".join(tokens[:12]) + b"\n"]
        with tempfile.TemporaryDirectory() as local:
            fixture = Path(local) / "stat"
            # The OS may not supply negative RSS or boundary u64 in this room.
            # These separately labelled decimal/ABI controls do not replace the real samples.
            changed = tokens.copy()
            changed[6], changed[19], changed[20], changed[21] = (
                b"18446744073709551615", b"18446744073709551615",
                b"18446744073709551615", b"-9223372036854775808")
            fixture.write_bytes(prefix + b") " + b" ".join(changed) + b"\n")
            samples.append((fixture.read_bytes(), pack(_task_stat(fixture))))
            for i, bad in ((6, b"18446744073709551616"), (19, b"18446744073709551616"),
                           (20, b"18446744073709551616"), (21, b"-9223372036854775809")):
                edit = changed.copy()
                edit[i] = bad
                malformed.append(prefix + b") " + b" ".join(edit) + b"\n")
        output, scratch = b"\xa5" * 64, b"\x48" * 9
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                cases = ([(data, output, scratch, 0, wanted + output[56:]) for data, wanted in samples] +
                         [(data, output, scratch, 100, output) for data in malformed] +
                         [(raw, output[:55], scratch, 102, output[:55])])
                result = native.call_many([("f0", [data, before, work])
                                           for data, before, work, _, _ in cases])
                for observed, (data, before, work, status, wanted) in zip(result, cases, strict=True):
                    observed.require_returned()
                    self.assertEqual((observed.value, observed.arguments), (status, [data, wanted, work]))
