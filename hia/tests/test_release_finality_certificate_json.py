"""Raw one-phase projection into native typed validation."""
import copy
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE, build_original, run

DIR = ROOT / "hia/src/consensus"
PARSER = DIR / "release_finality_certificate_json.hepta"
VERIFY = DIR / "release_finality_certificate.hepta"
ADAPTER = b"""
fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    let mut args = std::env::args().skip(1);
    let m = std::fs::read(args.next().unwrap())?;
    let c = std::fs::read(args.next().unwrap())?;
    for line in std::io::stdin().lock().lines() {
        let b = hex::decode(line?).unwrap();
        match verify_certificate(&b, &m, &c) {
            Ok(v) => println!("ok {} {} {}", v.commit_view(),
                             v.signer_counts().0, v.signer_counts().1),
            Err(_) => println!("denied"),
        }
    }
    Ok(())
}
"""


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")


class ReleaseFinalityCertificateJsonTests(unittest.TestCase):
    def test_original_raw_phases_project_into_both_native_verifiers(self):
        raw = FIXTURE.read_bytes()
        original = json.loads(raw)
        m = json.loads(COMMITTEE.read_bytes())
        keys = b"".join(bytes.fromhex(k) for k in m["members"])
        cases = []
        for kind in ("availability", "commit"):
            cert = original[kind]
            valid = canonical(cert)
            view = b'"view":' + str(cert["body"]["view"]).encode()
            sig = cert["votes"][0]["signature"].encode()
            signer = cert["votes"][0]["signer"].encode()
            cases.append((kind, valid, True, True))
            for bad in (
                valid[:-1], b" " + valid,
                valid.replace(b'"body":', b'"body": ', 1),
                valid.replace(b'"body":', b'"bo\\u0064y":', 1),
                valid.replace(b'"view":', b'"unknown":', 1),
                valid.replace(view, b'"view":0,'+view, 1),
                valid.replace(view, b'"view":9223372036854775808', 1),
                valid.replace(view, b'"view":1e0', 1),
                valid.replace(b'"phase":"' + kind.encode(), b'"phase":"other', 1),
                valid.replace(sig, sig.upper(), 1), valid.replace(signer, signer.upper(), 1),
                canonical({**cert, "votes": cert["votes"] * 9}),
            ):
                cases.append((kind, bad, False, False))
            for edit in range(5):
                changed = copy.deepcopy(cert)
                if edit == 0:
                    changed["votes"] = []
                elif edit == 1:
                    changed["votes"] = changed["votes"][::-1]
                elif edit == 2:
                    changed["votes"][-1]["body"]["context"] = "ab"*32
                elif edit == 3:
                    bits = bytearray.fromhex(changed["votes"][-1]["signature"])
                    bits[-1] ^= 128
                    changed["votes"][-1]["signature"] = bits.hex()
                else:
                    changed["votes"][-1]["body"]["view"] = 2**63 - 1
                cases.append((kind, canonical(changed), True, False))
        with tempfile.TemporaryDirectory(prefix="trnm-raw-phase-") as tmp:
            root = Path(tmp)
            adapter = root / "original.rs"
            adapter.write_bytes(ADAPTER)
            exe, env, source, deps = build_original(root, reference=adapter)
            oracle = run([str(exe), str(COMMITTEE), str(CONTEXT)], env=env, timeout=30, stdin="".join(
                raw.replace(canonical(original[kind]), phase, 1).hex() + "\n"
                for kind, phase, _, _ in cases
            ))
            self.assertFalse(oracle.stderr)
            self.assertEqual(oracle.stdout.splitlines(),
                             ["ok 1 4 4" if good else "denied" for _, _, _, good in cases])
        for backend in ("selfhost", "direct"):
            with (
                self.subTest(backend=backend),
                NativeModule(PARSER, byte_exports=("f0",), backend=backend) as parser,
                NativeModule(VERIFY, byte_exports=("f0",), backend=backend) as verify,
            ):
                out, scratch = b"O"*5730, b"S"*5720 + b"Z"*7
                observations = parser.call_many([("f0", [phase, out, scratch]) for _, phase, _, _ in cases])
                for got, (kind, phase, parse_ok, end_ok) in zip(observations, cases, strict=True):
                    self.assertEqual(got.require_returned().value, 0 if parse_ok else 1, phase)
                    self.assertEqual(got.arguments[0], phase)
                    self.assertEqual(got.arguments[2][5720:], scratch[5720:])
                    if not parse_ok:
                        self.assertEqual(got.arguments[1], out)
                        continue
                    projection = got.arguments[1]
                    count, = struct.unpack("<Q", projection[:8])
                    used = 88 + 176*count
                    self.assertEqual(projection[used:], out[used:])
                    body = original[kind]["body"]
                    typed = (b"RLFC0001" + projection[8:9] + bytes((kind == "commit",)) + bytes(6)
                             + projection[16:88] + bytes.fromhex(body["context"] + body["value"])
                             + struct.pack("<QQQ", m["quorum"], len(m["members"]), count)
                             + keys + projection[88:used])
                    observed = verify.call("f0", [typed, b"O"*16, bytes(140800)]).require_returned()
                    self.assertEqual(observed.value == 0, end_ok, phase)
                    want = struct.pack("<QQ", body["view"], 4) if end_ok else b"O"*16
                    self.assertEqual(observed.arguments[1], want)
                for o, w in ((b"Q", scratch), (out, scratch[:5719])):
                    refusal = parser.call("f0", [cases[0][1], o, w]).require_returned()
                    self.assertEqual(refusal.value, 2)
                    self.assertEqual(refusal.arguments[1], o)
                print(json.dumps({"backend": backend, "artifact_sha256": parser.artifact_sha256,
                                  "original_cases": len(cases), "abi_controls": 2,
                                  "original_source": source, "dependencies": deps},
                                 sort_keys=True), flush=True)
