"""Original continuous-owner receiver pair, with no persistence or authentication."""
from hashlib import sha256
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule


ROOT = Path(__file__).resolve().parents[2]
HIA = ROOT / "hia/src/node/history_receiver_pair.hepta"
ORIGINAL = Path("trillionnium/crates/trnm-pon-node/src/store/operator_continuous_owner.rs")
ERROR_OWNER = Path("trillionnium/crates/trnm-pon-node/src/lib.rs")
DRIVER = Path(__file__).with_name("rust_history_receiver_pair_reference.rs")
SOURCE_SHA256 = "59398375101f36e234001dbd5bb15cd767a7b8537f457ccb104c41b110dfef4a"
ERROR_SHA256 = "baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d"
PARENT = bytes((i * 37 + 133) % 256 for i in range(32))
PARENT_HEX = PARENT.hex().encode()
DEFAULT = (PARENT_HEX, PARENT_HEX, b"task", b"task", b"class", b"class", b"binding", b"binding")


def run(command, *, data=None, cwd=ROOT, env=None):
    return subprocess.run(command, input=data, capture_output=True, check=True,
                          timeout=30, cwd=cwd, env=env)


def exact() -> bytes:
    run(["git", "diff", "--quiet", "HEAD", "--", ORIGINAL, ERROR_OWNER])
    source = (ROOT / ORIGINAL).read_bytes()
    error_owner = (ROOT / ERROR_OWNER).read_bytes()
    if sha256(source).hexdigest() != SOURCE_SHA256 or sha256(error_owner).hexdigest() != ERROR_SHA256:
        raise ValueError("Frozen continuous history receiver or error owner changed")
    ensure_match = re.findall(rb"(?ms)^pub\(crate\) fn ensure\(.*?^}\n", error_owner)
    pattern = (rb"(?ms)^        let v = validation\.claim\(\);\n"
               rb"        let a = activation\.claim\(\);\n"
               rb"(        ensure\(\n.*?            \"OWNER_CONTINUOUS_RECEIVER_PAIR\",\n        \)\?;\n)")
    matches = re.findall(pattern, source)
    if len(matches) != 1 or len(ensure_match) != 1:
        raise ValueError("Missing unique original pair or ensure body")
    # The original crate's Error is not linked in this standalone fixture.
    # The extracted ensure body is compatible with the standalone String error.
    return (ensure_match[0]
            + b"fn exact_receiver_pair(parent: [u8; 32], generation: u64, v: Claim<'_>, a: Claim<'_>) -> Result<()> {\n"
            + matches[0] + b"    Ok(())\n}\n")


def rust_compare(rows):
    source, driver = exact(), DRIVER.read_bytes()
    data = b"".join(struct.pack("<I", len(row)) + row for row in rows)
    tool = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = run([tool, "--version"]).stdout
    sysroot = Path(run([tool, "--print", "sysroot"]).stdout.decode().strip()).resolve(strict=True)
    rust = sysroot / "bin/rustc"
    if version.decode().split()[:2] != ["rustc", pin] or run([rust, "--version"]).stdout != version:
        raise ValueError("Pinned original rustc required")
    with tempfile.TemporaryDirectory(prefix="trnm-history-pair-original-") as scratch:
        work = Path(scratch)
        (work / "frozen_receiver_pair.rs").write_bytes(source)
        (work / "main.rs").write_bytes(driver)
        binary = work / "original"
        compiled = run([rust, "--edition=2021", "-Dwarnings", "main.rs", "-o", binary], cwd=work)
        actual = run([binary], data=data, cwd=work, env={})
        if (compiled.stderr or actual.stderr or len(actual.stdout) != len(rows)
                or not set(actual.stdout) <= {0, 1, 100}
                or exact() != source or DRIVER.read_bytes() != driver
                or (work / "frozen_receiver_pair.rs").read_bytes() != source
                or (work / "main.rs").read_bytes() != driver):
            raise ValueError("Invalid or changed original receiver-pair test")
        return list(actual.stdout)


def frame(gens=(4, 4, 4), fields=DEFAULT, parent=PARENT):
    return (b"HIAHRP01" + parent + struct.pack("<11Q", *gens, *(len(item) for item in fields))
            + b"".join(fields))


def replace(fields, index, value):
    return fields[:index] + (value,) + fields[index + 1:]


def cases():
    result = [(frame(), 0), (frame((0, 0, 0)), 0), (frame((2**64-1,) * 3), 0)]
    for i in range(3):
        result.append((frame(replace((4, 4, 4), i, 5)), 1))
    for idx in range(8):
        for suffix in (b"", b"x", b"\0", "é".encode()):
            old = DEFAULT[idx]
            result.append((frame(fields=replace(DEFAULT, idx, old[:-1] + suffix)), 1))
    both_upper = (PARENT_HEX.upper(), PARENT_HEX.upper(), *DEFAULT[2:])
    result += [(frame(fields=both_upper), 1), (frame(parent=bytes(32)), 1)]
    rng = random.Random(739)
    for i in range(24):
        with_equal = tuple(bytes(rng.randrange(1, 127) for _ in range(rng.randrange(1, 91)))
                           for _ in range(3))
        ordered = (PARENT_HEX, PARENT_HEX, *(s for val in with_equal for s in (val, val)))
        g = rng.getrandbits(64)
        result.append((frame((g, g, g), ordered), 0))
        field = 2 + i % 6
        raw = ordered[field]
        different = bytes([(raw[0] + 1) % 127]) + raw[1:]
        result.append((frame((g, g, g), replace(ordered, field, different)), 1))
    # Equality, not an independent claim-schema validation. Empty equal
    # text and multi-byte UTF-8 compare exactly, without NUL termination.
    edge = (PARENT_HEX, PARENT_HEX, b"", b"", b"\0", b"\0", "汉".encode(), "汉".encode())
    result.append((frame(fields=edge), 0))
    large = (PARENT_HEX, PARENT_HEX, b"a" * 1920, b"a" * 1920, b"", b"", b"", b"")
    result += [(frame(fields=large), 0), (frame(fields=replace(large, 3, b"a" * 1919 + b"b")), 1)]
    sample = frame()
    invalid = [b"", sample[:127], sample[:-1], sample + b"a", b"X" + sample[1:]]
    invalid += [sample[:i] + struct.pack("<Q", 2**64 - 1) + sample[i + 8:]
                for i in range(64, 128, 8)]
    invalid += [frame(fields=replace(large, 7, b"X"))]
    return result + [(row, 100) for row in invalid]


class HistoryReceiverPair(unittest.TestCase):
    def test_original_and_both_stock_machines_preserve_every_buffer(self):
        items = cases()
        frames, expected = zip(*items, strict=True)
        self.assertEqual(rust_compare(frames), list(expected))
        for backend in ("direct", "selfhost"):
            with NativeModule(HIA, backend=backend, byte_exports=("f0",)) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                for start in range(0, len(items), 16):
                    batch = items[start:start + 16]
                    calls = [("f0", [row, bytes([0xa1]) * (i % 11), bytes([0xda]) * (i % 19)])
                             for i, (row, _) in enumerate(batch)]
                    actual = native.call_many(calls)
                    for (_, initial), call, (_, predicted) in zip(calls, actual, batch, strict=True):
                        with self.subTest(backend=backend, index=start, expected=predicted):
                            call.require_returned()
                            self.assertEqual(list(call.arguments), initial)
                            self.assertEqual(call.value, predicted)
