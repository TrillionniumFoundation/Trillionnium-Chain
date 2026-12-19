#!/usr/bin/env python3
"""Execute a freshly built HIA codec ELF; this is not a Node qualification."""
from __future__ import annotations

import argparse
from collections import Counter
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import time
import traceback

from .codec_fixtures import cases


class Codec:
    def __init__(self, library: Path):
        self.library = ctypes.CDLL(str(library.resolve(strict=True)))
        self.function = self.library.g32c_validate
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 2
        self.function.restype = ctypes.c_uint64
        self.calls = 0

    def run(self, value: bytes, output_size: int = 64) -> tuple[int, bytes]:
        source = ctypes.create_string_buffer(value or b"\0")
        initial = source.raw
        destination = ctypes.create_string_buffer(b"\xa5" * (output_size + 32), output_size + 32)
        result = int(self.function(ctypes.addressof(source), len(value),
                                   ctypes.addressof(destination) + 16, output_size))
        self.calls += 1
        if source.raw != initial:
            raise AssertionError("Native codec changed borrowed read-only bytes")
        if destination.raw[:16] != b"\xa5" * 16 or destination.raw[-16:] != b"\xa5" * 16:
            raise AssertionError("Native codec crossed the borrowed output boundary")
        if result >> 32:
            raise AssertionError(f"Native foreign ABI failed: {result}")
        return result, destination.raw[16:16 + output_size]


def observe(library: Path, output: Path, *, exhaustive_two_byte: bool) -> dict:
    output.mkdir(parents=True, exist_ok=False)
    before = hashlib.sha256(library.read_bytes()).hexdigest()
    codec = Codec(library)
    started = time.monotonic()
    counts: Counter[str] = Counter()
    digest = hashlib.sha256()
    result = {"schema": "trnm.generation-streaming-prepare-v32.codec-observation.v1",
              "status": "FAIL", "elf": str(library.resolve()), "elf_sha256": before,
              "original_rust_compared": False, "public_node_qualified": False,
              "business_validity_claimed": False, "exhaustive_two_byte_utf8": exhaustive_two_byte}
    try:
        for case in cases(exhaustive_two_byte=exhaustive_two_byte):
            returned, raw = codec.run(case.payload)
            if raw[:8] != b"GC32\x01\0\0\0" or raw[48:] != bytes(16):
                raise AssertionError(f"{case.name}: malformed GC32 observation")
            selector, arg0, arg1, cursor, size = struct.unpack_from("<QQQQQ", raw, 8)
            if (selector, arg0, arg1) != case.expected or returned != int(bool(selector)):
                raise AssertionError(f"{case.name}: got {(returned,selector,arg0,arg1)} expected {case.expected}")
            if size != len(case.payload) or (not selector and cursor != size):
                raise AssertionError(f"{case.name}: input-size or complete-decode cursor mismatch")
            digest.update(case.name.encode() + b"\0" + hashlib.sha256(case.payload).digest() + raw)
            counts[str(selector)] += 1
        for size in (0, 1, 63, 65, 96):
            returned, raw = codec.run(b"\x05" + bytes(64), size)
            if returned != 199 or raw != b"\xa5" * size:
                raise AssertionError("Wrong output span was not rejected without writes")
        if hashlib.sha256(library.read_bytes()).hexdigest() != before:
            raise AssertionError("Codec ELF changed during observation")
        result.update(status="NATIVE_CODEC_OBSERVED", native_calls=codec.calls,
                      cases=sum(counts.values()), selector_counts=dict(counts),
                      observations_sha256=digest.hexdigest(), elf_unchanged=True,
                      input_unchanged=True, output_canaries_unchanged=True)
    except Exception as error:
        result.update(failure=repr(error), native_calls=codec.calls)
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        result["driver_seconds"] = time.monotonic() - started
        (output / "result.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--exhaustive-two-byte", action="store_true")
    args = parser.parse_args()
    print(json.dumps(observe(args.library, args.output,
                             exhaustive_two_byte=args.exhaustive_two_byte), sort_keys=True))


if __name__ == "__main__":
    main()
