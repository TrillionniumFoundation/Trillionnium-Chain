"""Retained raw image through native exact span, leaf, bind and crypto stages."""
from contextlib import ExitStack
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT, SCRATCH
from hia.tests.test_release_finality_vote_transcript import (
    FIXTURE, LOCK, ORIGINAL, ROOT, build_original, run, sha,
)

SOURCES = ROOT / "hia/src/consensus"
ADAPTER = b"""
fn main() -> std::io::Result<()> {
    let mut args = std::env::args_os().skip(1);
    while let Some(bundle) = args.next() {
        let committee = std::fs::read(args.next().unwrap())?;
        let ctx = std::fs::read(args.next().unwrap())?;
        match verify_certificate(&std::fs::read(bundle)?, &committee, &ctx) {
            Ok(value) => {
                assert!(value.finality_certificate_valid());
                assert!(!value.production_activation());
                let (a, b) = value.signer_counts();
                println!("ok {} {} {} {}", hex::encode(value.value()), value.commit_view(), a, b);
            }
            Err(_) => println!("denied"),
        }
    }
    Ok(())
}
"""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def raw_pipeline(steps, bundle, committee, context):
    modules = ("bundle_spans", "committee_json", "committee_keys", "committee_identity",
               "subject_json", "bindings", "certificate_json", "certificate")

    class Refused(Exception):
        pass

    def stage(name, data, out, scratch):
        call = steps[modules.index(name)].call(
            "f0", [data, b"O"*out, bytes(scratch)], timeout=30).require_returned()
        if call.value:
            if call.arguments[1] != b"O"*out:
                raise AssertionError(f"{name} wrote a refused output")
            raise Refused
        if call.arguments[0] != data:
            raise AssertionError(f"{name} changed its input")
        return call.arguments[1]

    try:
        span = struct.unpack("<8I", stage("bundle_spans", bundle, 32, 32))
        parts = [bundle[span[i]:span[i]+span[i+1]] for i in range(0, 8, 2)]
        committee_frame = stage("committee_json", committee, 1096, 1088)
        width, = struct.unpack_from("<Q", committee_frame)
        typed = committee_frame[8:8+width]
        member_bytes = typed[64:]
        stage("committee_keys", member_bytes, 0, 140800)
        committee_id = stage("committee_identity", typed, 32, 4096)
        trusted = stage("subject_json", b"\0"+context, 145, 145)
        presented = stage("subject_json", b"\0"+parts[2], 145, 145)
        statement = stage("subject_json", b"\1"+parts[3], 201, 201)
        request = (b"RLFB0001"+trusted[:1]+presented[:1]+statement[:1]+bytes(5)
                   +typed[32:64]+committee_id+typed[8:16]+trusted[1:]+presented[1:]+statement[1:])
        ids = stage("bindings", request, 64, SCRATCH)
        phases = []
        for expected, raw_certificate in enumerate(parts[:2]):
            wire = stage("certificate_json", raw_certificate, 5720, 5720)
            n, = struct.unpack_from("<Q", wire)
            body, votes = wire[8:88], wire[88:88+176*n]
            request = (b"RLFC0001" + body[:1] + bytes([expected]) + bytes(6)
                       + body[8:] + ids + typed[24:32] + struct.pack("<QQ", len(member_bytes)//32, n)
                       + member_bytes + votes)
            phases.append(struct.unpack("<QQ", stage("certificate", request, 16, 140800)))
        return f"ok {ids[32:].hex()} {phases[1][0]} {phases[0][1]} {phases[1][1]}"
    except Refused:
        return "denied"


class ReleaseFinalityRawPipelineTests(unittest.TestCase):
    def test_original_raw_bundle_without_python_subject_or_vote_extraction(self):
        fixed = FIXTURE, COMMITTEE, CONTEXT, ORIGINAL, LOCK
        original_digests = tuple(map(sha, fixed))
        raw, committee, context = (p.read_bytes() for p in fixed[:3])
        fixture = json.loads(raw)
        edited = fixture["commit"]["votes"][-1]
        sig = edited["signature"]
        edited["signature"] = ("0" if sig[0] != "0" else "1") + sig[1:]
        tampered_signature = canonical(fixture)
        wrong_context = canonical({**json.loads(context), "parent": "ff"*32})
        fixtures = [(raw, committee, context), (tampered_signature, committee, context),
                    (raw+b"\n", committee, context), (raw, committee, wrong_context),
                    (raw, b" "+committee, context), (raw[:-1], committee, context),
                    (raw.replace(b'{"availability":', b'{"statement":{},"availability":',1), committee, context)]
        with tempfile.TemporaryDirectory(prefix="m08-raw-pipeline-") as directory:
            root = Path(directory)
            adapter = root/"oracle.rs"
            adapter.write_bytes(ADAPTER)
            oracle, env, _, _ = build_original(root, reference=adapter)
            args = [str(oracle)]
            for i, trio in enumerate(fixtures):
                for j, part in enumerate(trio):
                    p = root/f"case-{i}-{j}.json"
                    p.write_bytes(part)
                    args.append(str(p))
            result = run(args, env=env, timeout=30)
        self.assertFalse(result.stderr)
        expected = result.stdout.splitlines()
        self.assertTrue(expected[0].startswith("ok "))
        self.assertEqual(expected[1:], ["denied"]*(len(fixtures)-1))
        order = ("bundle_spans","committee_json","committee_keys","committee_identity",
                 "subject_json","bindings","certificate_json","certificate")
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), ExitStack() as ctx:
                stages = [ctx.enter_context(NativeModule(
                    SOURCES/f"release_finality_{name}.hepta", byte_exports=("f0",), backend=backend))
                    for name in order]
                self.assertEqual([raw_pipeline(stages, *sample) for sample in fixtures], expected)
        self.assertEqual(tuple(map(sha, fixed)), original_digests)

    def test_single_loan_exact_stored_component_spans(self):
        raw = FIXTURE.read_bytes()
        fixture = json.loads(raw)  # Independent span comparison only.
        wanted = [canonical(fixture[key]) for key in ("availability", "commit", "context", "statement")]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCES/"release_finality_bundle_spans.hepta",
                              byte_exports=("f0",), backend=backend) as splitter:
                read = splitter.call("f0",[raw,b"x"*41,b"s"*35]).require_returned()
                self.assertEqual(read.value,0)
                spans = struct.unpack("<8I", read.arguments[1][:32])
                self.assertEqual([raw[spans[i]:spans[i]+spans[i+1]] for i in range(0,8,2)], wanted)
                self.assertEqual((read.arguments[0],read.arguments[1][32:],read.arguments[2][32:]),
                                 (raw,b"x"*9,b"s"*3))
                for r,o,w,code in [(raw,b"x"*31,b"w"*32,102),(raw,b"x"*32,b"w"*31,102),
                                     (raw+b" ",b"x"*32,b"w"*32,101),
                                     (b"[]" ,b"x"*32,b"w"*32,101)]:
                    deny=splitter.call("f0",[r,o,w]).require_returned()
                    self.assertEqual((deny.value,deny.arguments[1]),(code,o))
