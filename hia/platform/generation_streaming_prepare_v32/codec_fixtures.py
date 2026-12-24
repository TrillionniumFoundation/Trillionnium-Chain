"""Borsh wire fixtures for the original private Event through its public store.

The zero-valued values are structurally decodable, not valid business records.
Expected failures come from the pinned Borsh 1.8.1 and Rust 1.95.0 contracts.
Python's independent strict UTF-8 decoder is used only by this test fixture.
"""
from __future__ import annotations

from dataclasses import dataclass
import itertools
import struct
from collections.abc import Iterator


@dataclass(frozen=True)
class Case:
    name: str
    payload: bytes
    expected: tuple[int, int, int]

    @property
    def expected_message(self) -> str | None:
        selector, arg0, arg1 = self.expected
        if selector == 0:
            return None
        if selector == 1:
            return "Unexpected length of input"
        if selector == 2:
            return "Not all bytes read"
        if selector == 3:
            return f"Unexpected variant tag: {arg0}"
        if selector == 4:
            return f"Invalid Option representation: {arg0}. The first byte must be 0 or 1"
        if selector == 5:
            return f"invalid utf-8 sequence of {arg1} bytes from index {arg0}"
        if selector == 6:
            return f"incomplete utf-8 byte sequence from index {arg0}"
        raise ValueError("Unknown test selector")


OK = (0, 0, 0)
SHORT = (1, 0, 0)
TRAILING = (2, 0, 0)


def sequence(value: bytes) -> bytes:
    return struct.pack("<I", len(value)) + value


def bind(value: bytes) -> bytes:
    return b"\x02" + bytes(128) + sequence(value)


def verified(profile: bytes, sdk: bytes) -> bytes:
    return b"\x03" + bytes(440) + sequence(profile) + sequence(sdk) + bytes(96)


def settlement(value: bytes) -> bytes:
    return b"\x06" + bytes(280) + sequence(value)


def utf8_expected(value: bytes) -> tuple[int, int, int]:
    try:
        value.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        if error.reason == "unexpected end of data":
            return (6, error.start, 0)
        return (5, error.start, error.end - error.start)
    return OK


def ordinary_wires() -> dict[str, bytes]:
    result = {
        "prepare": bytes(866),
        "intent": b"\x01" + bytes(248),
        "bind-empty": bind(b""),
        "bind-unicode": bind("A\u0000\u00e9\u4e2d\U0001f642".encode()),
        "verified-empty": verified(b"", b""),
        "verified-unicode": verified("\u00e9\u4e2d".encode(), "sdk\U0001f642".encode()),
        "cancel": b"\x05" + bytes(64),
        "settlement-empty": settlement(b""),
        "settlement-binary": settlement(bytes(range(256))),
    }
    for kind in range(4):
        for present in (0, 1):
            result[f"failure-{kind}-{present}"] = (
                b"\x04" + bytes(32) + bytes([kind]) + bytes(32)
                + bytes([present]) + bytes(32 * present)
            )
        result[f"payment-{kind}"] = b"\x07" + bytes(208) + bytes([kind]) + bytes(144)
    return result


def boundary_cases() -> Iterator[Case]:
    """Every prefix of each minimal variant, all invalid tags, and precedence."""
    for name, value in ordinary_wires().items():
        yield Case(name, value, OK)
        for length in range(len(value)):
            yield Case(f"{name}-prefix-{length}", value[:length], SHORT)
        yield Case(name + "-trailing-zero", value + b"\0", TRAILING)
        yield Case(name + "-trailing-invalid", value + b"\xff\xff", TRAILING)
    for tag in range(8, 256):
        yield Case(f"event-tag-{tag}", bytes([tag]), (3, tag, 0))
    for label, prefix, minimum in (
        ("lane", bytes(217), 1),
        ("failure-kind", b"\x04" + bytes(32), 4),
        ("funding-source", b"\x07" + bytes(208), 4),
    ):
        for tag in range(minimum, 256):
            # The unknown tag must win over missing subsequent fields.
            yield Case(f"{label}-{tag}", prefix + bytes([tag]), (3, tag, 0))
    for tag in range(2, 256):
        yield Case(f"option-{tag}", b"\x04" + bytes(65) + bytes([tag]), (4, tag, 0))
    for length in (1, 2, 4, 16_384, 0xffff_ffff):
        for available in (b"", b"\xff"):
            if len(available) < length:
                yield Case(f"bind-length-{length}-{len(available)}",
                           b"\x02" + bytes(128) + struct.pack("<I", length) + available, SHORT)
    # Field decoding precedes trailing-byte checks and later missing fields.
    yield Case("profile-invalid-before-missing-sdk", b"\x03" + bytes(440) + sequence(b"\xff"), (5, 0, 1))
    yield Case("sdk-invalid-before-missing-tail", b"\x03" + bytes(440) + sequence(b"") + sequence(b"\xff"), (5, 0, 1))
    yield Case("profile-short-before-invalid-prefix", b"\x03" + bytes(440) + struct.pack("<I", 3) + b"\xff", SHORT)
    yield Case("unicode-valid-before-missing-tail", b"\x03" + bytes(440) + sequence(b"\xc3\xa9") + sequence(b""), SHORT)
    # Borsh has no business-level 512-byte/control-character/string-length rule.
    yield Case("bind-codec-accepts-over-512", bind(b"x" * 513), OK)
    yield Case("bind-codec-accepts-controls", bind(bytes(range(32)) + b"\x7f"), OK)
    yield Case("bind-full-event-size", bind(b"x" * (16_384 - 133)), OK)
    yield Case("verified-full-event-size", verified(b"p" * 7919, b"s" * 7920), OK)
    yield Case("settlement-full-binary-event", settlement(b"\xff" * (16_384 - 285)), OK)


def utf8_cases(*, exhaustive_two_byte: bool) -> Iterator[Case]:
    # Every one- and two-byte string covers valid leads, continuation bytes,
    # overlong encodings, and short-vs-invalid second-byte precedence.
    for value in range(256):
        raw = bytes([value])
        yield Case(f"utf8-one-{value:02x}", bind(raw), utf8_expected(raw))
    if exhaustive_two_byte:
        for value in range(1 << 16):
            raw = value.to_bytes(2, "big")
            yield Case(f"utf8-two-{value:04x}", bind(raw), utf8_expected(raw))
    boundaries = (0x00, 0x7f, 0x80, 0x8f, 0x90, 0x9f, 0xa0, 0xbf, 0xc0, 0xff)
    values = set()
    for lead in (0xe0, 0xe1, 0xec, 0xed, 0xee, 0xef, 0xf0, 0xf1, 0xf3, 0xf4):
        for second, third in itertools.product(boundaries, repeat=2):
            values.add(bytes([lead, second, third]))
            if lead >= 0xf0:
                for fourth in boundaries:
                    values.add(bytes([lead, second, third, fourth]))
    values.update((b"\xe0\xa0", b"\xed\x9f", b"\xf0\x90", b"\xf0\x90\x80", b"\xf4\x8f\xbf"))
    for index, raw in enumerate(sorted(values)):
        yield Case(f"utf8-boundary-{index}", bind(raw), utf8_expected(raw))
    # UTF-8 indexes count bytes in each individual String, including valid
    # multi-byte prefixes; indexes are not offsets in the complete Event.
    for index, invalid in enumerate((b"\xff", b"\xe0\x80", b"\xe2\x82", b"\xe2\x82A", b"\xf0\x90\x80A")):
        raw = "\u4e2d\U0001f642".encode() + invalid
        expected = utf8_expected(raw)
        yield Case(f"utf8-bind-index-{index}", bind(raw), expected)
        yield Case(f"utf8-profile-index-{index}", verified(raw, b"sdk"), expected)
        yield Case(f"utf8-sdk-index-{index}", verified(b"profile", raw), expected)


def cases(*, exhaustive_two_byte: bool = False) -> Iterator[Case]:
    yield from boundary_cases()
    yield from utf8_cases(exhaustive_two_byte=exhaustive_two_byte)
