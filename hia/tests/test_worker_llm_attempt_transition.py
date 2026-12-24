"""Actual Direct and pinned Selfhost executions of the LLM attempt boundary."""
from hashlib import sha256
import json
from pathlib import Path
import random
import struct
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/llm_attempt_transition.hepta"
DEPENDENCY = ROOT / "hia/src/worker_agent/adapter_retry_policy.hepta"
DEPENDENCY_SHA256 = "fde8f82aaec6f996b13b7107f9461e47263c40eef3698166bda3ea72d2136abd"
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
MAX64, MAX32 = (1 << 64) - 1, (1 << 32) - 1
OUTPUT, SCRATCH = b"\xa5" * 23, b"\xc7" * 17


def frame(base, attempt, maximum, outcome):
    return struct.pack("<QIIB", base, attempt, maximum, outcome)


def expected(base, attempt, maximum, outcome):
    if outcome == 0:
        action, delay = 0, 0
    elif outcome == 2:
        action, delay = 1, 0
    elif attempt == maximum:
        action, delay = 2, 0
    else:
        action = 3
        delay = 0 if base == 0 else MAX64 if attempt >= 64 else min(MAX64, base * 2 ** attempt)
    return struct.pack("<BQ", action, delay)


class WorkerLlmAttemptTransition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = []
        for backend in ("direct", "selfhost"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.modules.append((backend, module))

    def check_vectors(self, vectors):
        for backend, module in self.modules:
            with self.subTest(backend=backend):
                for offset in range(0, len(vectors), 256):
                    batch = vectors[offset:offset + 256]
                    calls = [("f0", (frame(*value), OUTPUT, SCRATCH)) for value in batch]
                    for value, call in zip(batch, module.call_many(calls), strict=True):
                        call.require_returned()
                        self.assertEqual((call.value, tuple(call.arguments)),
                            (0, (frame(*value), expected(*value) + OUTPUT[9:], SCRATCH)), value)

    def test_original_helper_and_real_backend_identities(self):
        self.assertEqual(sha256(DEPENDENCY.read_bytes()).hexdigest(), DEPENDENCY_SHA256)
        includes = json.loads((ROOT / "hia/components.json").read_bytes())["includes"]
        self.assertEqual(includes["src/worker_agent/llm_attempt_transition.hepta"],
                         [{"functions": ["worker_retry_read_le"],
                           "source": "src/worker_agent/adapter_retry_policy.hepta"}])
        for backend, module in self.modules:
            self.assertEqual(module.exports, frozenset({"f0"}))
            migration = module.receipt["chain_migration"]
            self.assertEqual(migration["toolchain_revision"], TOOLCHAIN)
            self.assertEqual(migration["backend"], backend)
            self.assertIn({"path": "src/worker_agent/adapter_retry_policy.hepta",
                           "sha256": DEPENDENCY_SHA256}, migration["inputs"])
            if backend == "selfhost":
                self.assertEqual(module.receipt["compiler_sha256"], COMPILER)
                self.assertFalse(module.receipt["claims"]["fallback_used"])
                self.assertFalse(module.receipt["claims"]["python_emitter_used"])

    def test_actions_priority_zero_base_and_full_width_attempts(self):
        vectors = [(base, attempt, maximum, outcome)
                   for base in (0, 1, MAX64)
                   for attempt, maximum in ((0, 0), (0, 1), (63, 63), (63, 64),
                                            (64, 64), (64, 65), (MAX32 - 1, MAX32),
                                            (MAX32, MAX32))
                   for outcome in (0, 1, 2)]
        self.check_vectors(vectors)

    def test_every_exponent_boundary_product_and_seeded_full_width_values(self):
        vectors = []
        for attempt in range(65):
            threshold = MAX64 >> attempt
            bases = {0, 1, max(0, threshold - 1), threshold, min(MAX64, threshold + 1), MAX64}
            vectors.extend((base, attempt, maximum, outcome)
                           for base in sorted(bases)
                           for maximum in (attempt, attempt + 1)
                           for outcome in (0, 1, 2))
        rng = random.Random(872114)
        for _ in range(256):
            attempt = rng.getrandbits(32)
            vectors.append((rng.getrandbits(64), attempt, rng.randrange(attempt, MAX32 + 1),
                            rng.randrange(3)))
        self.check_vectors(vectors)

    def test_malformed_precedes_capacity_and_never_mutates(self):
        valid = frame(2, 2, 3, 1)
        malformed = [valid[:size] for size in range(17)]
        malformed += [valid + b"\x00", valid + b"\xff" * 17]
        malformed += [frame(2, 2, 3, outcome) for outcome in range(3, 256)]
        malformed += [frame(base, attempt, maximum, outcome)
                      for base in (0, MAX64)
                      for attempt, maximum in ((1, 0), (MAX32, 0), (MAX32, MAX32 - 1))
                      for outcome in (0, 1, 2)]
        cases = [(raw, OUTPUT[:size], SCRATCH if size % 2 else b"")
                 for raw in malformed for size in (0, 8, 9, len(OUTPUT))]
        for backend, module in self.modules:
            with self.subTest(backend=backend):
                for offset in range(0, len(cases), 256):
                    batch = cases[offset:offset + 256]
                    calls = [("f0", case) for case in batch]
                    for case, call in zip(batch, module.call_many(calls), strict=True):
                        call.require_returned()
                        self.assertEqual((call.value, tuple(call.arguments)), (1, case))

    def test_every_short_output_and_exact_extent_preserve_all_sentinels(self):
        vectors = [(7, 0, 0, 0), (MAX64, MAX32, MAX32, 2),
                   (MAX64, MAX32, MAX32, 1), (1, 63, 64, 1), (0, MAX32 - 1, MAX32, 1)]
        cases = [(value, OUTPUT[:size], scratch)
                 for value in vectors for size in range(10) for scratch in (b"", SCRATCH)]
        for backend, module in self.modules:
            with self.subTest(backend=backend):
                calls = [("f0", (frame(*value), output, scratch)) for value, output, scratch in cases]
                for (value, output, scratch), call in zip(cases, module.call_many(calls), strict=True):
                    call.require_returned()
                    want = (2, (frame(*value), output, scratch)) if len(output) < 9 else (
                        0, (frame(*value), expected(*value), scratch))
                    self.assertEqual((call.value, tuple(call.arguments)), want)


if __name__ == "__main__":
    unittest.main()
