"""Execute a built V32 banked fold; this is not public Node qualification."""
from __future__ import annotations
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import time

from .fold_fixtures import JOURNAL, configuration, final_head, identity, journal_rows, statement, u64


class Fold:
    def __init__(self, image):
        self.image = Path(image).resolve(strict=True)
        self.identity = hashlib.sha256(self.image.read_bytes()).hexdigest()
        self.library = ctypes.CDLL(str(self.image))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.state = (ctypes.c_ubyte * 1048576)()
        self.banks = [(ctypes.c_ubyte * 1048576)() for _ in range(46)]
        self.calls = 0

    def word(self, at):
        return struct.unpack_from("<Q", self.state, at)[0]

    def call(self, packet, bank=0):
        wire = (ctypes.c_ubyte * len(packet)).from_buffer_copy(packet)
        value = self.function(wire, len(packet), self.state, len(self.state),
                              self.banks[bank], len(self.banks[bank]))
        self.calls += 1
        if value >> 32:
            raise ValueError(f"Actual HIA byte ABI refused {value:#x}")
        return value

    def require(self, value, expected):
        if value != expected:
            raise ValueError(f"Native fold returned {value}; wanted {expected}; phase={self.word(0)} "
                             f"kind={self.word(8)} detail={self.word(16)} diagnostic={self.word(552)} "
                             f"records={self.word(24)} operations={self.word(32)} seen={self.word(40)}")

    def run(self, records, complete):
        count, root = final_head(records, complete)
        self.require(self.call(u64(0) + JOURNAL + configuration() + u64(count) + root + u64(0)), 0)
        observed = 0
        row_bytes = 0
        payload_bytes = 0
        for row in journal_rows(records, complete):
            self.require(self.call(u64(1) + row), 198)
            bank = self.word(456)
            if bank >= 23:
                raise ValueError("Native command selected an invalid private bank")
            self.require(self.call(u64(3), bank), 0)
            row_bytes += len(row)
            payload_bytes += len(row) - 48
            observed += 1
        self.require(self.call(u64(2)), 0)
        if self.word(0) != 3 or self.word(24) != records or self.word(40) != count:
            raise ValueError("Native final census differs")
        expected_operations = records * 2 if complete else 0
        if self.word(32) != expected_operations or bytes(self.state[64:96]) != root:
            raise ValueError("Native final operations/head differ")
        for index in range(records):
            bank, slot = divmod(index, 180)
            at = 64 + slot * 5800
            raw = statement(index)
            if bytes(self.banks[bank][at:at + 601]) != identity(raw) + raw:
                raise ValueError("Native bank changed complete statement or ID")
        if hashlib.sha256(self.image.read_bytes()).hexdigest() != self.identity:
            raise ValueError("Executed native image changed")
        return {"records": records, "operations": expected_operations, "events": observed,
                "event_payload_bytes": payload_bytes, "row_transport_bytes": row_bytes,
                "initialize_packet_bytes": 188, "native_calls": self.calls, "image_sha256": self.identity,
                "max_public_borrowed_span_bytes": 1048576, "retained_full_history_bytes": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--records", type=int, default=4096)
    parser.add_argument("--complete", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.records <= 4096:
        raise ValueError("Fixture records must retain the original upper bound")
    began = time.monotonic_ns()
    result = Fold(args.image).run(args.records, args.complete)
    result.update(status="NATIVE_STREAMING_FOLD_OBSERVED", elapsed_ns=time.monotonic_ns() - began,
                  original_rust_compared=False, public_node_qualified=False, production_activation=False)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
