"""Differential for the original Node's structural PQ envelope profiles."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/transport/pq_outer_envelope.hepta"
CRATES = ROOT / "trillionnium/crates"
NODE = CRATES / "trnm-pon-node/src/ingress/pq_network.rs"
PROFILE = NODE.with_name("pq_network")
PROTOCOL = CRATES / "trnm-protocol/src"
FRAME_BYTES = 3487
MAX_WIRE = 2 << 20
MAGICS = b"PNQ2", b"PNP2", b"PQT1", b"PQS1", b"PQE1", b"PQR1"

# Thin standard-library adapter around the extracted, unchanged Rust function.
RUST = r"""
use std::io::{self, Read, Write};
type PqTlsEndpointPins = ();
struct Record { tls: Option<()>, endpoint: Option<PqTlsEndpointPins> }
struct PqNetworkPolicy { record: Record }
type Result<T> = std::result::Result<T, &'static str>;
fn ensure(allowed: bool, why: &'static str) -> Result<()> {
    if allowed { Ok(()) } else { Err(why) }
}
fn main() -> io::Result<()> {
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data)?;
    let mut input = data.as_slice();
    let mut output = io::stdout().lock();
    while !input.is_empty() {
        let n = u32::from_le_bytes(input[..4].try_into().unwrap()) as usize;
        let frame = &input[4..4 + n];
        let (direction, body) = frame.split_first().unwrap();
        assert!(*direction < 6);
        let policy = PqNetworkPolicy { record: Record {
            tls: (*direction >= 2).then_some(()),
            endpoint: (*direction >= 4).then_some(()),
        } };
        let magic = if direction & 1 == 0 { policy.request_magic() } else { policy.response_magic() };
        let (status, extent) = match decode_wire(body, magic) {
            Ok((signed, payload)) => {
                assert_eq!(signed.len(), TPQ1_SIGNED_BYTES);
                assert_eq!(signed.as_ptr(), body[8..].as_ptr());
                assert_eq!(payload.as_ptr(), body[8 + TPQ1_SIGNED_BYTES..].as_ptr());
                (0, payload.len() as u32)
            }
            Err("PQ_NETWORK_WIRE_LIMIT") => (100, 0),
            Err("PQ_NETWORK_WIRE_VERSION") => (101, 0),
            Err(other) => panic!("unexpected Rust error: {other}"),
        };
        output.write_all(&[status])?;
        output.write_all(&extent.to_le_bytes())?;
        input = &input[4 + n..];
    }
    Ok(())
}
"""


def original(cases):
    def item(path, name):
        return re.search(rb"^pub const " + name + rb": [^\n]+;\r?$",
                         path.read_bytes(), re.M).group()
    frame = PROTOCOL / "pq_frame.rs"
    profile = PROTOCOL / "pq_legacy_profile.rs"
    retained = [item(frame, name) for name in
                (b"TPQ1_UNSIGNED_BYTES", b"ML_DSA_65_SIGNATURE_BYTES", b"TPQ1_SIGNED_BYTES")]
    retained += [item(profile, name) for name in
                 (b"REQUEST_MAGIC", b"RESPONSE_MAGIC", b"MAX_WIRE")]
    retained.append(re.search(rb"^fn decode_wire[\s\S]*?\n}", NODE.read_bytes(), re.M).group())
    methods = []
    for path, name in ((PROFILE / "tls_profile.rs", b"transport_requires_tls"),
                       (PROFILE / "tls_endpoint.rs", b"tls_endpoint_pins"),
                       (PROFILE / "tls_profile.rs", b"request_magic"),
                       (PROFILE / "tls_profile.rs", b"response_magic")):
        methods.append(re.search(rb"^    pub(?:\(super\))? fn " + name + rb"[\s\S]*?\n    }",
                                 path.read_bytes(), re.M).group())
    retained.extend((b"mod retained_policy { use super::*; impl PqNetworkPolicy {", *methods, b"}}"))
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                             text=True, timeout=10).stdout
    if not version.startswith("rustc 1.95.0 (59807616e "):
        raise ValueError("wrong pinned rustc: " + version)
    with tempfile.TemporaryDirectory(prefix="trnm-pq-envelope-") as tmp:
        src, exe = Path(tmp) / "main.rs", Path(tmp) / "reference"
        src.write_bytes(b"\n".join([*retained, RUST.encode()]))
        subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(src), "-o", str(exe)],
                       check=True, timeout=30)
        request = b"".join(len(c).to_bytes(4, "little") + c for c in cases)
        answer = subprocess.run([str(exe)], input=request, check=True, capture_output=True,
                                timeout=30).stdout
    if len(answer) != len(cases) * 5:
        raise ValueError("malformed reference output")
    return [(answer[i], answer[i + 1:i + 5]) for i in range(0, len(answer), 5)]


def wire(direction, payload_size=0, *, magic=None, declared=None):
    return (bytes([direction]) + (MAGICS[direction] if magic is None else magic)
            + (payload_size if declared is None else declared).to_bytes(4, "big")
            + b"S" * FRAME_BYTES + b"P" * payload_size)


class PqOuterEnvelopeTests(unittest.TestCase):
    def verify(self, native, cases, expected):
        controls = [("f0", [value, output, b"scratch"]) for value, output in cases]
        for result, (_, args), (status, extent) in zip(
            native.call_many(controls), controls, expected, strict=True
        ):
            self.assertEqual(result.require_returned().value, status)
            written = extent + args[1][4:] if status == 0 else args[1]
            self.assertEqual(result.arguments, [args[0], written, args[2]])

    def test_original_decoder_and_native_output_contract(self):
        ordinary = []
        magic_matrix = []
        for direction in range(len(MAGICS)):
            for size in (0, 1, 255, 256, 257, 65535, 65536):
                ordinary.append(wire(direction, size))
            ordinary.extend((bytes([direction]), wire(direction)[:-1],
                             wire(direction, 1, declared=0),
                             wire(direction, 1, declared=0xFFFFFFFF),
                             wire(direction, magic=b"BAD!", declared=0xFFFFFFFF),
                             wire(direction, magic=b"BAD!")[:-1]))
            magic_matrix.extend(wire(direction, magic=other) for other in MAGICS)
        matrix_start = len(ordinary)
        ordinary.extend(magic_matrix)
        ceiling = MAX_WIRE - 8 - FRAME_BYTES
        wide = [wire(4, ceiling), wire(3, ceiling, declared=ceiling - 1),
                wire(5, ceiling + 1, magic=b"BAD!")]
        oracle = original(ordinary + wide)
        self.assertEqual({s for s, _ in oracle}, {0, 100, 101})
        self.assertEqual([s for s, _ in oracle[-3:]], [0, 100, 100])
        self.assertEqual([s for s, _ in oracle[matrix_start:len(ordinary)]],
                         [0 if selected == on_wire else 101
                          for selected in MAGICS for on_wire in MAGICS])
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend):
                cap = MAX_WIRE + 2 if backend == "selfhost" else 1 << 20
                values = ordinary + wide if backend == "selfhost" else ordinary
                control = [(v, b"output-canary") for v in values]
                expected = oracle[:len(values)]
                control += [(wire(0), b"xxx"), (wire(1, magic=b"BAD!"), b""),
                            (b"\x06" + wire(0)[1:], b"output-canary")]
                expected += [(102, b""), (101, b""), (103, b"")]
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend,
                                  max_input_extent=cap) as native:
                    # Separate multi-MiB qualification values to stay inside
                    # the worker protocol's per-job artifact and stdout caps.
                    for start, stop in ((0, len(ordinary)),
                                        *((i, i+1) for i in range(len(ordinary), len(control)))):
                        self.verify(native, control[start:stop], expected[start:stop])
