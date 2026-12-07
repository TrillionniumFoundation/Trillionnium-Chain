"""Bounded original canonical context and statement leaves, through native bindings."""
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import (
    COMMITTEE, CONTEXT, SCRATCH, SOURCE as BINDINGS, frame as binding_frame,
)
from hia.tests.test_release_finality_vote_transcript import (
    FIXTURE, LOCK, ORIGINAL, ROOT, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_subject_json.hepta"
ADAPTER = b"""
fn typed(raw: &[u8]) -> Result<Vec<u8>> {
    let object = load(&raw[1..])?;
    let mut out = Vec::new();
    if raw[0] == 0 {
        shape(&object, "committee epoch genesis height parent parent_model profile")?;
        require(object["profile"] == "trnm-release-finality-v2", VerificationError::Context)?;
        out.push(1);
        for field in ["genesis", "committee", "parent", "parent_model"] {
            out.extend(hash(&object[field])?);
        }
        out.extend(number(&object["epoch"], 0)?.to_le_bytes());
        out.extend(number(&object["height"], 1)?.to_le_bytes());
    } else {
        shape(&object, "availability context evaluation model next_committee retention_height state_root")?;
        out.push(u8::from(!object["next_committee"].is_null()));
        for field in ["context", "model", "evaluation", "availability"] {
            out.extend(hash(&object[field])?);
        }
        out.extend(number(&object["retention_height"], 1)?.to_le_bytes());
        out.extend(hash(&object["state_root"])?);
        out.extend(if object["next_committee"].is_null() {
            [0; 32]
        } else {
            hash(&object["next_committee"])?
        });
    }
    Ok(out)
}

fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).unwrap();
        match typed(&raw) {
            Ok(output) => println!("0 {}", hex::encode(output)),
            Err(_) => println!("101"),
        }
    }
    Ok(())
}
"""


def json_bytes(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def corpus(context, statement):
    contexts = [context, {**context, "epoch": 0}, {**context, "height": (1 << 63) - 1},
                {**context, "epoch": (1 << 63) - 1}]
    statements = [statement, {**statement, "next_committee": None},
                  {**statement, "next_committee": "00"*32},
                  {**statement, "next_committee": "ab"*32},
                  {**statement, "retention_height": 1}, {**statement, "retention_height": (1 << 63)-1}]
    for mode, items in enumerate((contexts, statements)):
        for item in items:
            yield bytes([mode]) + json_bytes(item)
        field = "epoch" if mode == 0 else "retention_height"
        other = "committee" if mode == 0 else "state_root"
        for number in (-1, -(1 << 63), 1 << 63, 1 << 64, True, "1", 1.0, None, [], {}):
            yield bytes([mode]) + json_bytes({**items[0], field: number})
        for weird in ("FF"*32, "a"*63, "g"*64, "00"*31, 1, {}, None):
            yield bytes([mode]) + json_bytes({**items[0], other: weird})
        for key in items[0]:
            small = dict(items[0])
            del small[key]
            yield bytes([mode]) + json_bytes(small)
        src = json_bytes(items[0])
        malformed = (b" " + src, src+b"\n", b"{}", b"[]", src[:-1],
                     src + b"\0", src.replace(b":", b": ", 1),
                     src.replace(b'{', b'{"extra":0,', 1),
                     src.replace(b'{', b'{"'+other.encode()+b'":0,', 1),
                     src.replace(other.encode(), b"\\u00"+f"{ord(other[0]):02x}".encode()+other[1:].encode(), 1),
                     src.replace(b'":', b'" :', 1))
        for variant in malformed:
            yield bytes([mode]) + variant
    yield b"\x00" + json_bytes({**context, "height": 0})
    yield b"\x00" + json_bytes({**context, "profile": "release-v2"})
    yield b"\x01" + json_bytes({**statement, "retention_height": 0})
    yield b"\x01" + json_bytes({**statement, "next_committee": False})


class ReleaseFinalitySubjectJsonTests(unittest.TestCase):
    def test_original_canonical_values_and_native_binding(self):
        frozen = CONTEXT, FIXTURE, ORIGINAL, LOCK, COMMITTEE
        pinned = tuple(map(sha, frozen))
        committee, context, bundle = (json.loads(p.read_bytes()) for p in (COMMITTEE, CONTEXT, FIXTURE))
        statement = bundle["statement"]
        cases = list(corpus(context, statement))
        with tempfile.TemporaryDirectory(prefix="trnm-release-subject-json-") as d:
            root = Path(d)
            adapter = root / "subject.rs"
            adapter.write_bytes(ADAPTER)
            oracle, env, _, _ = build_original(root, reference=adapter)
            comparison = run([str(oracle)], env=env, timeout=30,
                             stdin="".join(f"{x.hex()}\n" for x in cases))
        self.assertFalse(comparison.stderr)
        rows = [x.split() for x in comparison.stdout.splitlines()]
        self.assertEqual(len(rows), len(cases))
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native, NativeModule(
                    BINDINGS, byte_exports=("f0",), backend=backend) as binding:
                for raw, answer, call in zip(cases, rows, native.call_many(
                        [("f0", [r, b"o"*207, b"w"*209]) for r in cases]), strict=True):
                    observed = call.require_returned()
                    body = b"" if len(answer) == 1 else bytes.fromhex(answer[1])
                    self.assertEqual(observed.value, int(answer[0]))
                    self.assertEqual(observed.arguments[:2], [raw, body+b"o"*(207-len(body))])
                    self.assertEqual(observed.arguments[2][201:], b"w"*8)
                c = native.call("f0", [b"\0"+CONTEXT.read_bytes(), bytes(145), bytes(145)]).require_returned()
                s = native.call("f0", [b"\1"+json_bytes(statement), bytes(201), bytes(201)]).require_returned()
                self.assertEqual((c.value, s.value), (0, 0))
                # Only fixed framing and independently provided committee facts
                # are marshalled here; no subject acceptance or digest is filled in.
                original_frames = binding_frame(committee, context, bundle["context"], statement)
                a, v = c.arguments[1], s.arguments[1]
                frame = original_frames[:8] + a[:1]*2 + v[:1] + bytes(5) + original_frames[16:88] + a[1:]*2 + v[1:]
                self.assertEqual(frame, original_frames)
                result = binding.call("f0", [frame, bytes(64), bytes(SCRATCH)]).require_returned()
                self.assertEqual(result.value, 0)
                self.assertEqual(result.arguments[1][:32], bytes.fromhex(statement["context"]))
        self.assertEqual(tuple(map(sha, frozen)), pinned)

    def test_private_frame_and_buffer_capacity(self):
        packet = b"\0" + CONTEXT.read_bytes()
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                for args, status in (([packet, bytes(144), bytes(145)], 102),
                                     ([packet, bytes(145), bytes(144)], 102),
                                     ([b"\2"+packet[1:], bytes(145), bytes(145)], 101),
                                     ([bytes(770), bytes(145), bytes(145)], 101)):
                    observed = native.call("f0", args).require_returned()
                    self.assertEqual((observed.value, observed.arguments), (status, args))
