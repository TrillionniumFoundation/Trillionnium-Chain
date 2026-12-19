"""Original Rust outer decoder and inner TPQ1 header versus native HIA."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_pq_outer_envelope import (
    FRAME_BYTES, MAGICS, PROTOCOL, ROOT, SOURCE as OUTER, original, wire,
)

SOURCE = ROOT / "hia/src/transport/pq_tpq1_header.hepta"
# Unchanged original check prefix is followed by Ok(()) at the stated boundary.
# The adapter makes no substitute signature, hashing, context, or replay verdict.
ADAPTER = r"""
use std::io::{self, Read, Write};
#[derive(Debug)]
enum PqFrameError { FrameLength, HeaderVersionAlgorithm, PurposeOrReserved }
struct Expectation { purpose: u8 }
fn header(bytes: &[u8], expected: &Expectation) -> Result<(), PqFrameError> {
"""
READER = r"""
    Ok(())
}
fn main() -> io::Result<()> {
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data)?;
    let mut window = data.as_slice();
    let mut output = io::stdout().lock();
    output.write_all(&[PEER_PURPOSE])?;
    while !window.is_empty() {
        let size = u16::from_le_bytes(window[..2].try_into().unwrap()) as usize;
        let input = &window[2..2 + size];
        let result = match input.split_first() {
            Some((&purpose, bytes)) => header(bytes, &Expectation { purpose }),
            None => Err(PqFrameError::FrameLength), // private descriptor is absent
        };
        let code = match result {
            Ok(()) => 0,
            Err(PqFrameError::FrameLength) => 110,
            Err(PqFrameError::HeaderVersionAlgorithm) => 111,
            Err(PqFrameError::PurposeOrReserved) => 112,
        };
        output.write_all(&[code])?;
        window = &window[2 + size..];
    }
    Ok(())
}
"""


def inner_reference(cases):
    original_frame = (PROTOCOL / "pq_frame.rs").read_bytes()
    original_profile = (PROTOCOL / "pq_legacy_profile.rs").read_bytes()
    constants = []
    for name in (b"TPQ1_UNSIGNED_BYTES", b"ML_DSA_65_SIGNATURE_BYTES",
                 b"TPQ1_SIGNED_BYTES", b"TPQ1_MAGIC", b"TPQ1_VERSION",
                 b"TPQ1_ALGORITHM", b"FIRST_PURPOSE", b"LAST_PURPOSE", b"PEER_PURPOSE"):
        source = original_profile if name == b"PEER_PURPOSE" else original_frame
        constants.append(re.search(rb"^pub(?:\(crate\))? const " + name +
                                   rb": [^\n]+;$", source, re.M).group())
    start = original_frame.index(b"\n    if bytes.len() != TPQ1_SIGNED_BYTES {",
                                 original_frame.index(b"pub fn preflight_unverified<'a>"))
    end = original_frame.index(b"\n    if &bytes[8..40]", start)
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.check_output([rustc, "--version"], text=True, timeout=10)
    if not version.startswith("rustc 1.95.0 (59807616e "):
        raise ValueError("wrong pinned rustc: " + version)
    with tempfile.TemporaryDirectory(prefix="trnm-pq-tpq1-header-") as tmp:
        src, exe = Path(tmp) / "main.rs", Path(tmp) / "reference"
        src.write_bytes(b"\n".join([*constants, ADAPTER.encode(),
                                    original_frame[start:end], READER.encode()]))
        subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(src), "-o", str(exe)],
                       check=True, timeout=30)
        request = b"".join(len(case).to_bytes(2, "little") + case for case in cases)
        result = subprocess.run([str(exe)], input=request, check=True,
                                capture_output=True, timeout=30).stdout
    if len(result) != len(cases) + 1 or result[0] != 6:
        raise ValueError("Rust oracle changed its network purpose or output shape")
    return tuple(result[1:])


def inner_frame(*, purpose=6, reserved=0, magic=b"TPQ1", version=1, algorithm=0x65):
    return magic + bytes((version, algorithm, purpose, reserved)) + bytes(FRAME_BYTES - 8)


def outer_frame(selected, signed, *, magic=None, declared=3):
    template = wire(selected, 3, magic=magic, declared=declared)
    return template[:9] + signed + template[9 + FRAME_BYTES:]


class PqTpq1HeaderTests(unittest.TestCase):
    def test_original_nested_structure_not_authority(self):
        valid = inner_frame()
        nested = []
        for selected in range(len(MAGICS)):
            nested.extend(outer_frame(selected, signed) for signed in (
                valid, inner_frame(magic=b"tPQ1"), inner_frame(version=0),
                inner_frame(algorithm=0x66, purpose=255, reserved=1),
                inner_frame(purpose=5), inner_frame(purpose=0),
                inner_frame(purpose=255), inner_frame(reserved=1),
            ))
            nested.extend((
                outer_frame(selected, inner_frame(version=9), magic=b"BAD!", declared=6),
                outer_frame(selected, inner_frame(version=9), declared=6),
                outer_frame(selected, valid)[:40],
            ))
        direct_inner = [b"", b"\x06", b"\x06" + valid[:-1], b"\x06" + valid + b"\x00"]
        for purpose in (0, 1, 2, 3, 4, 5, 6, 7, 255):
            for expected in (1, 6, purpose):
                direct_inner.append(bytes([expected]) + inner_frame(purpose=purpose))
        outer_expected = original(nested)
        forwarded = [b"\x06" + value[9:9 + FRAME_BYTES]
                     for value, (status, _) in zip(nested, outer_expected, strict=True)
                     if status == 0]
        self.assertEqual(len(forwarded), 48)
        inner_inputs = forwarded + direct_inner
        inner_expected = inner_reference(inner_inputs)
        self.assertEqual(inner_expected[:8], (0, 111, 111, 111, 112, 112, 112, 112))
        self.assertEqual(set(inner_expected), {0, 110, 111, 112})
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend):
                with NativeModule(OUTER, byte_exports=("f0",), backend=backend) as outer:
                    outer_controls = [("f0", [value, b"outer", b"scratch"]) for value in nested]
                    actual_inner = []
                    for result, (_, args), (status, size) in zip(
                        outer.call_many(outer_controls), outer_controls, outer_expected, strict=True
                    ):
                        self.assertEqual(result.require_returned().value, status)
                        if status == 0:
                            self.assertEqual(result.arguments, [args[0], size + b"r", args[2]])
                            actual_inner.append(b"\x06" + args[0][9:9 + FRAME_BYTES])
                        else:
                            self.assertEqual(result.arguments, args)
                self.assertEqual(actual_inner, forwarded)
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as inner:
                    controls = [("f0", [value, b"out", b"scratch"])
                                for value in actual_inner + direct_inner]
                    for result, (_, args), status in zip(
                        inner.call_many(controls), controls, inner_expected, strict=True
                    ):
                        self.assertEqual(result.require_returned().value, status)
                        self.assertEqual(result.arguments, args)
