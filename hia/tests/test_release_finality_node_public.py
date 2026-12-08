"""Process-boundary witness linked to the retained Node's actual library."""
import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from contextlib import ExitStack

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_raw_pipeline import canonical
from hia.tests.test_release_finality_raw_prepare import PREPARE, PAIR, frame
from hia.tests.test_release_finality_vote_transcript import ROOT, FIXTURE, LOCK, ORIGINAL, sha

CONSENSUS = ROOT / "hia/src/consensus"
SUBJECT = CONSENSUS / "release_finality_subject_json.hepta"
SPANS = CONSENSUS / "release_finality_bundle_spans.hepta"
ADAPTER = """
use std::io::Write;
use trnm_pon_node::release_finality::verify_certificate;

fn main() -> std::io::Result<()> {
    let mut args = std::env::args_os().skip(1);
    let bundle = std::fs::read(args.next().unwrap())?;
    let committee = std::fs::read(args.next().unwrap())?;
    let context = std::fs::read(args.next().unwrap())?;
    let v = match verify_certificate(&bundle, &committee, &context) {
        Ok(v) => v,
        Err(error) => {
            eprintln!("{error:?}");
            std::process::exit(21)
        }
    };
    assert!(v.finality_certificate_valid());
    assert!(!v.model_quality_accepted());
    assert!(!v.long_term_availability_accepted());
    assert!(!v.hepta_final_use());
    assert!(!v.production_activation());
    let c = v.context();
    let s = v.statement();
    let (av, commit) = v.signer_counts();
    let mut output = std::io::stdout().lock();
    output.write_all(&v.value())?;
    for n in [v.commit_view(), av as u64, commit as u64] { output.write_all(&n.to_le_bytes())?; }
    output.write_all(&[1])?;
    for id in [c.genesis,c.committee,c.parent,c.parent_model] { output.write_all(&id)?; }
    output.write_all(&c.epoch.to_le_bytes())?;
    output.write_all(&c.height.to_le_bytes())?;
    output.write_all(&[u8::from(s.next_committee.is_some())])?;
    for id in [s.context,s.model,s.evaluation,s.availability] { output.write_all(&id)?; }
    output.write_all(&s.retention_height.to_le_bytes())?;
    output.write_all(&s.state_root)?;
    output.write_all(&s.next_committee.unwrap_or([0;32]))?;
    Ok(())
}
"""


def build_public_probe(tmp, *, adapter_source=ADAPTER, native_object=None):
    cargo, rustc = os.environ.get("CARGO", "cargo"), os.environ.get("RUSTC", "rustc")
    env = {**os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "2",
           "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_INCREMENTAL": "0"}
    version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                             text=True, env=env, timeout=10).stdout
    if not version.startswith("rustc 1.95.0 (59807616e "):
        raise ValueError("Expected pinned Rust 1.95.0")
    target = Path(os.environ.get("TRNM_HIA_RELEASE_FINALITY_CARGO_TARGET", tmp/"target")).resolve()
    built = subprocess.run([
        cargo, "build", "--locked", "--offline", "--manifest-path",
        str(ROOT/"trillionnium/Cargo.toml"), "-p", "trnm-pon-node", "--lib",
        "--target-dir", str(target), "--message-format=json",
    ], check=True, capture_output=True, text=True, env=env, timeout=360)
    (artifact,) = [r for line in built.stdout.splitlines() if
                   (r := json.loads(line)).get("reason") == "compiler-artifact"
                   and r["target"]["name"] == "trnm_pon_node"
                   and r["target"]["kind"] == ["lib"]]
    if artifact["features"] != ["default"]:
        raise ValueError("Expected retained Node default-feature library")
    (lib,) = [Path(f) for f in artifact["filenames"] if f.endswith(".rlib")]
    adapter, probe = tmp/"public_probe.rs", tmp/"public_probe"
    adapter.write_text(adapter_source)
    link = [] if native_object is None else ["-C", f"link-arg={native_object}"]
    subprocess.run([
        rustc, "--edition=2021", "-O", str(adapter), "--extern", f"trnm_pon_node={lib}",
        "-L", f"dependency={target/'debug/deps'}", *link, "-o", str(probe),
    ], check=True, capture_output=True, env=env, timeout=45)
    return probe, env, sha(lib)


class ReleaseFinalityNodePublicTests(unittest.TestCase):
    def test_actual_node_library_process_and_native_result_fields(self):
        raw, committee, context = (x.read_bytes() for x in (FIXTURE, COMMITTEE, CONTEXT))
        changed = copy.deepcopy(json.loads(raw))
        sig = bytearray.fromhex(changed["commit"]["votes"][-1]["signature"])
        sig[-1] ^= 128
        changed["commit"]["votes"][-1]["signature"] = sig.hex()
        fake_context = canonical({**json.loads(context), "height": 2})
        fixtures = [(raw, committee, context), (canonical(changed), committee, context),
                    (raw, committee, fake_context), (raw+b"\n", committee, context)]
        inputs = ORIGINAL, LOCK, FIXTURE, COMMITTEE, CONTEXT
        before = tuple(map(sha, inputs))
        outputs = []
        with tempfile.TemporaryDirectory(prefix="trnm-original-public-process-") as t:
            tmp = Path(t)
            probe, env, original_artifact = build_public_probe(tmp)
            for i, triple in enumerate(fixtures):
                args = []
                for j, data in enumerate(triple):
                    path = tmp/f"{i}-{j}.json"
                    path.write_bytes(data)
                    args.append(str(path))
                result = subprocess.run([str(probe), *args], capture_output=True, env=env,
                                        timeout=20, check=False)
                self.assertEqual(result.returncode, 0 if i == 0 else 21)
                if i:
                    self.assertEqual(result.stdout, b"")
                    self.assertEqual(result.stderr, (b"Signature\n", b"Context\n", b"Canonical\n")[i-1])
                else:
                    self.assertEqual(result.stderr, b"")
                    self.assertEqual(len(result.stdout), 402)
                outputs.append(result.stdout)
        self.assertEqual(before, tuple(map(sha, inputs)))

        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), ExitStack() as stack:
                prep, pair, subject, spans = [stack.enter_context(NativeModule(
                    path, byte_exports=("f0",), backend=backend
                )) for path in (PREPARE, PAIR, SUBJECT, SPANS)]
                work = bytes(140800)
                for i, triple in enumerate(fixtures):
                    built = prep.call("f0", [frame(*triple), b"X"*12640, work]).require_returned()
                    if i >= 2:
                        self.assertNotEqual(built.value, 0)
                        self.assertEqual(built.arguments[1], b"X"*12640)
                        continue
                    self.assertEqual(built.value, 0)
                    envelope = built.arguments[1]
                    length, = struct.unpack_from("<Q", envelope)
                    pair_frame = envelope[8:8+length]
                    checked = pair.call("f0", [pair_frame, b"Y"*24, work]).require_returned()
                    if i == 1:
                        self.assertEqual(checked.value, 19)
                        self.assertEqual(checked.arguments[1], b"Y"*24)
                        continue
                    self.assertEqual(checked.value, 0)
                    read = spans.call("f0", [triple[0], bytes(32), bytes(32)]).require_returned()
                    self.assertEqual(read.value, 0)
                    _, _, _, _, start_c, size_c, start_s, size_s = struct.unpack("<8I", read.arguments[1])
                    native_context = subject.call("f0", [
                        b"\0"+triple[0][start_c:start_c+size_c], bytes(145), bytes(145),
                    ]).require_returned()
                    native_statement = subject.call("f0", [
                        b"\1"+triple[0][start_s:start_s+size_s], bytes(201), bytes(201),
                    ]).require_returned()
                    self.assertEqual((native_context.value, native_statement.value), (0, 0))
                    facts = (pair_frame[40:72] + checked.arguments[1] +
                             native_context.arguments[1] + native_statement.arguments[1])
                    self.assertEqual(facts, outputs[0])
                    print(json.dumps({"backend": backend, "node_rlib_sha256": original_artifact,
                                      "public_result_facts_sha256": hashlib.sha256(facts).hexdigest(),
                                      "retained_raw_cases": len(fixtures)}, sort_keys=True), flush=True)
