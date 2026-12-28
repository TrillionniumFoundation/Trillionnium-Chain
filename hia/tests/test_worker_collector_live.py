"""Exercise the real live collector continuation and independent C consumers."""
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/platform/worker_collector_v1/step.hepta"
LIVE_C = Path(__file__).with_name("c_worker_collector_live.c")
MAGIC = int.from_bytes(b"WCOLL01\0", "little")
U64_MAX = (1 << 64) - 1
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
SENTINEL = bytes([0xAD]) * 37
SCRATCH = bytes([0xE9]) * 29


def elf_text(path):
    """Read actual ELF64 section bytes independently of the HIA receipt."""
    raw = Path(path).read_bytes()
    if raw[:6] != b"\x7fELF\x02\x01":
        raise ValueError("Expected a little-endian ELF64 artifact")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    if header[2] != 62 or header[11] != 64 or not 0 < header[13] < header[12]:
        raise ValueError("Unexpected native ELF section layout")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, header[6] + i * 64)
                for i in range(header[12])]
    names_section = sections[header[13]]
    names = raw[names_section[4]:names_section[4] + names_section[5]]
    found = []
    for section in sections:
        start = section[0]
        end = names.find(b"\0", start)
        if end < 0:
            raise ValueError("Unterminated ELF section name")
        if names[start:end] == b".text":
            if section[2] & 7 != 6:
                raise ValueError("Native code must be allocated executable and nonwritable")
            data = raw[section[4]:section[4] + section[5]]
            if len(data) != section[5] or not data:
                raise ValueError("Missing ELF instruction bytes")
            found.append(data)
    if len(found) != 1:
        raise ValueError("Expected exactly one native .text section")
    return found[0]


def frame(phase, *, timeout=(1, 0), elapsed=(0, 0), progress=(0, 0),
          opened=(1, 1), wait=0):
    return struct.pack("<11Q", MAGIC, phase, *timeout, *elapsed,
                       *progress, *opened, wait & U64_MAX)


class WorkerCollectorLiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = []
        try:
            for backend in ("direct", "selfhost"):
                cls.modules.append((backend, NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend)))
        except BaseException:
            for _, module in cls.modules:
                module.close()
            raise

    @classmethod
    def tearDownClass(cls):
        for _, module in cls.modules:
            module.close()

    def require_cases(self, cases):
        """Expected protocol actions are independent of implementation bytes."""
        for backend, module in self.modules:
            answers = module.call_many([
                ("f0", [data, SENTINEL, SCRATCH]) for data, _, _ in cases])
            for index, ((data, action, detail), answer) in enumerate(
                    zip(cases, answers, strict=True)):
                with self.subTest(backend=backend, index=index, action=action):
                    value = answer.require_returned()
                    self.assertEqual(value.value, 0)
                    self.assertEqual(value.arguments, [data,
                        struct.pack("<QQ", action, detail) + SENTINEL[16:], SCRATCH])

    def test_only_the_completed_live_operation_selects_the_next_action(self):
        cases = []
        # At initial/after-sleep entry, request an actual clock observation.
        # At a successful drain boundary, never skip the other stream or wait.
        for phase, action in ((5, 0), (1, 3), (2, 4)):
            for flags in itertools.product((0, 1), repeat=4):
                # A later wait result is intentionally not yet meaningful.
                cases.append((frame(phase, elapsed=(9, 0), progress=flags[:2],
                                    opened=flags[2:], wait=2), action, 0))
        for progress in itertools.product((0, 1), repeat=2):
            for opened in itertools.product((0, 1), repeat=2):
                for exited in (0, 1):
                    action = (5 if exited and opened == (0, 0)
                              else 0 if any(progress) else 7)
                    cases.append((frame(3, progress=progress, opened=opened,
                                        wait=exited), action, 0))
                # EINTR restarts before terminal/progress/sleep decisions.
                cases.append((frame(3, progress=progress, opened=opened,
                                    wait=-4), 0, 0))
                for errno in (1, 5, 10, 4095):
                    cases.append((frame(3, progress=progress, opened=opened,
                                        wait=-errno), 6, errno))
        self.require_cases(cases)

    def test_deadline_and_sleep_use_full_width_duration_values(self):
        durations = [
            ((0, 1), (0, 0)), ((0, 1), (0, 1)), ((0, 1), (1, 0)),
            ((1, 0), (0, 999999999)), ((1, 0), (0, 999000000)),
            ((1, 0), (0, 998999999)), ((1, 0), (1, 0)),
            ((1, 1), (1, 0)), ((1, 1), (0, 999999999)),
            ((U64_MAX, 0), (U64_MAX, 0)),
            ((U64_MAX, 0), (U64_MAX - 1, 999999999)),
            ((U64_MAX, 999999999), (U64_MAX, 999999998)),
            ((U64_MAX, 999999999), (U64_MAX, 998999999)),
            ((U64_MAX, 999999999), (U64_MAX, 998999998)),
            ((U64_MAX, 999999999), (0, 0)),
            ((1, 0), (U64_MAX, 999999999)),
        ]
        cases = []
        for timeout, elapsed in durations:
            # Unbounded Python integers provide an independent duration oracle.
            left = timeout[0] * 1000000000 + timeout[1]
            used = elapsed[0] * 1000000000 + elapsed[1]
            cases.append((frame(0, timeout=timeout, elapsed=elapsed),
                          1 if used >= left else 2, 0))
            cases.append((frame(4, timeout=timeout, elapsed=elapsed),
                          8, min(1000000, max(0, left - used))))
        self.require_cases(cases)

    def test_malformed_frames_are_atomic_and_do_not_speculate_on_wait(self):
        good = frame(0)
        malformed = [(good[:87], SENTINEL, INVALID),
                     (good + b"\0", SENTINEL, INVALID),
                     (b"", b"", INVALID),
                     (good, SENTINEL[:15], SHORT),
                     (good, b"", SHORT)]
        for word, bad in ((0, 0), (1, 6), (3, 1000000000),
                          (5, 1000000000), (6, 2), (7, 2), (8, 2), (9, 2)):
            words = list(struct.unpack("<11Q", good))
            words[word] = bad
            data = struct.pack("<11Q", *words)
            malformed.append((data, SENTINEL, INVALID))
            malformed.append((data, SENTINEL[:15], SHORT))
        malformed.append((frame(0, timeout=(0, 0)), SENTINEL, INVALID))
        for wait in (2, 4095, -4096, 1 << 63):
            malformed.append((frame(3, wait=wait), SENTINEL, INVALID))
        for backend, module in self.modules:
            answers = module.call_many([
                ("f0", [data, output, SCRATCH]) for data, output, _ in malformed])
            for index, ((data, output, status), answer) in enumerate(
                    zip(malformed, answers, strict=True)):
                with self.subTest(backend=backend, index=index):
                    value = answer.require_returned()
                    self.assertEqual(value.value, status)
                    self.assertEqual(value.arguments, [data, output, SCRATCH])

    def test_real_pipes_wait_observations_and_deadlines_drive_native_actions(self):
        compiler = shutil.which("cc")
        if compiler is None:
            self.fail("A C11 compiler is required for the live consumer")
        for backend, module in self.modules:
            with self.subTest(backend=backend), tempfile.TemporaryDirectory(
                    prefix="trnm-live-collector-") as temporary:
                binary = Path(temporary) / "consumer"
                subprocess.run([compiler, "-std=c11", "-O2", "-Wall", "-Wextra",
                                "-Werror", str(LIVE_C), str(module.library),
                                "-Wl,-rpath," + str(module.library.parent),
                                "-o", str(binary)], check=True, capture_output=True,
                               text=True, timeout=30)
                completed = subprocess.run([str(binary)], capture_output=True,
                                           text=True, check=True, timeout=10)
                observations = [json.loads(line) for line in completed.stdout.splitlines()]
                self.assertEqual(len(observations), 3)
                self.assertEqual([row["mode"] for row in observations], [0, 1, 2])
                for row in (observations[0], observations[2]):
                    self.assertTrue(row["completed"])
                    self.assertFalse(row["timeout"])
                    self.assertEqual(row["stdout"], 20 * 8192)
                    self.assertEqual(row["stderr"], 20 * 8192)
                self.assertTrue(observations[1]["timeout"])
                self.assertFalse(observations[1]["completed"])
                self.assertGreater(observations[1]["sleeps"], 0)
                self.assertGreater(observations[2]["sleeps"], 0)
                print(json.dumps({"backend": backend,
                    "artifact_sha256": module.artifact_sha256,
                    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                    "consumer_sha256": hashlib.sha256(LIVE_C.read_bytes()).hexdigest(),
                    "live_observations": observations}, sort_keys=True), flush=True)

    def test_static_archive_instructions_survive_actual_consumer_link(self):
        builder_path = ROOT / "hia/platform/worker_collector_v1/static_build.py"
        spec = importlib.util.spec_from_file_location("collector_static_builder", builder_path)
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        with tempfile.TemporaryDirectory(prefix="trnm-static-collector-") as temporary:
            output = Path(temporary) / "build"
            built = builder.build(ROOT, output, os.environ["HIA_NATIVE_COMPILER"])
            self.assertEqual(built["status"], "PASS")
            self.assertEqual(set(built["objects"]), {"worker-collector-step.o"})
            self.assertTrue(built["emission"]["claims"]["self_hosted"])
            self.assertFalse(built["emission"]["claims"]["python_emitter_used"])
            self.assertFalse(built["emission"]["claims"]["fallback_used"])
            instructions = elf_text(output / "worker-collector-step.o")
            binary = Path(temporary) / "static-consumer"
            subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-Df0=trnm_worker_collector_step_hia_v1", str(LIVE_C),
                            built["archive"]["path"], "-o", str(binary)],
                           check=True, capture_output=True, text=True, timeout=30)
            # No object relocations or imports are admitted. The exact native
            # instruction section must therefore survive in the final ELF.
            self.assertEqual(elf_text(binary).count(instructions), 1)
            completed = subprocess.run([str(binary)], capture_output=True, text=True,
                                       check=True, timeout=10)
            observations = [json.loads(line) for line in completed.stdout.splitlines()]
            self.assertEqual([row["mode"] for row in observations], [0, 1, 2])
            print(json.dumps({"static_archive_sha256": built["archive"]["sha256"],
                "native_text_bytes": len(instructions),
                "native_text_sha256": hashlib.sha256(instructions).hexdigest(),
                "final_consumer_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                "source_inputs": len(built["source_map"]),
                "live_observations": observations}, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
