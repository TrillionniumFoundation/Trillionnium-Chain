"""Native Bench emission stays within its existing 1 MiB output arena."""
from __future__ import annotations

import hashlib
from pathlib import Path
import unittest

from hia.platform.bench.main_build import (
    ADAPTER_SHA256, IMAGE_CAPACITY, PAYLOAD_CAPACITY, PREFIX,
)
from hia.platform.build import inspect_executable
from hia.tests.native_support import NativeModule


ROOT = Path(__file__).resolve().parents[2]
REFUSED = 0xFFFFFFFE


def payload(size):
    pattern = bytes(range(256))
    return (pattern * ((size + len(pattern) - 1) // len(pattern)))[:size]


class NativeBenchEmitterCapacity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = cls.enterClassContext(NativeModule(
            ROOT / "hia/platform/bench/main_emitter.hepta", byte_exports=("f0",)))

    def test_native_image_reaches_existing_arena_boundary(self):
        self.assertEqual(IMAGE_CAPACITY, 1 << 20)
        for size in (1, 950272, 950273, PAYLOAD_CAPACITY):
            with self.subTest(payload_bytes=size):
                source = payload(size)
                before = bytes([0xA5]) * IMAGE_CAPACITY
                scratch = bytes([0xD3]) * 64
                got = self.native.call("f0", [source, before, scratch]).require_returned()
                need = PREFIX + size
                self.assertEqual(got.value, need)
                image = got.arguments[1][:need]
                inspect_executable(image)
                self.assertEqual(image[PREFIX:], source)
                self.assertEqual(hashlib.sha256(image[176:PREFIX]).hexdigest(), ADAPTER_SHA256)
                self.assertEqual(got.arguments[1][need:], before[need:])
                self.assertEqual(got.arguments[2], scratch)

    def test_native_refusal_leaves_output_and_scratch_untouched(self):
        cases = ((0, IMAGE_CAPACITY), (PAYLOAD_CAPACITY + 1, IMAGE_CAPACITY),
                 (IMAGE_CAPACITY, IMAGE_CAPACITY), (1, PREFIX),
                 (PAYLOAD_CAPACITY, IMAGE_CAPACITY - 1), (1, 0), (0, 0))
        for size, capacity in cases:
            with self.subTest(payload_bytes=size, image_capacity=capacity):
                before = bytes([0xA5]) * capacity
                scratch = bytes([0xD3]) * 64
                got = self.native.call("f0", [payload(size), before, scratch]).require_returned()
                self.assertEqual(got.value, REFUSED)
                self.assertEqual(got.arguments[1], before)
                self.assertEqual(got.arguments[2], scratch)


if __name__ == "__main__":
    unittest.main()
