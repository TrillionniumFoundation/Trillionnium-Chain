"""Frozen original public M15 checked-reply guard, never signing or transport."""
from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_m15_protected_owner_binding import ROOT, between, checked_original, locked_oracle

SOURCE = ROOT / "hia/src/release_bundle/m15_checked_reply.hepta"
DRIVER = Path(__file__).with_name("rust_m15_checked_reply.rs")
DOMAIN = b"TRNM/M15/ProtectedOwner/ExactRequest/v1\x00"
FIXTURE = ROOT / "trillionnium/crates/trnm-crypto-primitives/tests/fixtures/pq/tuf_tap21_mldsa65_v1.json"
FIXTURE_SHA = "d56d1c460e0372e262fe4d0cfc4b255b9dc325eda93e512638bedbd3e18deef2"
MAX_PAYLOAD = 14_782
STATE_EFFECT = b"            self.last_frontier = Some(reply.frontier.clone());\n"


def oracle_source():
    frozen = checked_original()
    module = frozen["trust_wire.rs"]
    op = between(module, b"#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]",
                 b"#[derive(Serialize, Deserialize)]\n#[serde(deny_unknown_fields)]\npub(super) struct Signed<T>")
    signed = between(module, b"#[derive(Serialize, Deserialize)]\n#[serde(deny_unknown_fields)]\npub(super) struct Signed<T>",
                     b"pub(super) fn decode<")
    fixture = FIXTURE.read_bytes()
    if sha256(fixture).hexdigest() != FIXTURE_SHA:
        raise ValueError("Frozen public ML-DSA-65 fixture changed")
    signature = bytes.fromhex(json.loads(fixture)["signature_hex"])
    if len(signature) != 3309:
        raise ValueError("Frozen public signature size changed")
    signature_array = repr(list(signature)).encode()
    frame_cap = next(line for line in module.splitlines() if b"const MAX_FRAME:" in line)
    front = frozen["frontier.rs"]
    hashing = between(front, b"pub(super) fn invalid(", b"pub(super) fn index_digest(")
    value = between(front, b"#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]",
                    b"    pub fn digest(") + b"}\n"
    validity = between(front, b"#[derive(Clone, Copy, Debug, Serialize, Deserialize)]", b"impl Validity {")
    digest_at = module.index(b"pub(super) fn request_digest(")
    digest = module[digest_at:]
    if digest.count(b"fn ") != 1:
        raise ValueError("Original request digest boundary changed")
    guard = between(frozen["trust_client.rs"], b"        if reply.schema_version != 1",
                    b"        let sample = ticket.authenticated(reply.now_seconds);")
    if guard.count(STATE_EFFECT) != 1:
        raise ValueError("Original post-verifier pure/write boundary changed")
    return (b"use serde::{Deserialize, Serialize};\nuse sha2::{Sha256,Digest};\n"
            b"type Result<T> = std::io::Result<T>;\ntype Digest32 = [u8;32];\n"
            + hashing.replace(b"pub(super) ", b"")
            + value.replace(b"pub(super) ", b"")
            + b"mod wire {use super::{Digest32,Serialize,Deserialize,hash,Frontier,Result,invalid,io};\n"
            + frame_cap + b"\n" + validity + op + signed + digest + b"}\n"
            + b"const PUBLIC_SIGNATURE: [u8;3309] = " + signature_array + b";\n"
            + b"impl CheckedReplyOwner {\n"
              b"fn checked_reply(&self, raw:&[u8],challenge:Digest32,operation:wire::Operation,"
              b"reply:&wire::Reply)->Result<()> {\n"
            + guard.replace(STATE_EFFECT, b"") + b"Ok(())\n}\n}\n" + DRIVER.read_bytes())


class M15CheckedReply(unittest.TestCase):
    def test_frozen_original_checked_reply_and_request_digest(self):
        with tempfile.TemporaryDirectory(prefix="trnm-m15-checked-reply-") as temp:
            raw = locked_oracle(Path(temp), oracle_source)
        vectors = []
        while raw:
            status, length = struct.unpack_from("<II", raw)
            frame = raw[8:8+length]
            self.assertEqual(len(frame), length)
            self.assertEqual(frame[:4], b"MRB1")
            payload = frame[405:]
            digest = sha256(DOMAIN + struct.pack(">Q", len(payload)) + payload).digest()
            if status != 1:
                self.assertEqual(frame[157:189], digest)
            vectors.append((frame, status, digest))
            raw = raw[8+length:]
        self.assertEqual(len(vectors), 230)
        self.assertEqual([(len(frame)-405, status) for frame,status,_ in vectors[224:226]], [(1,0),(8192,0)])
        self.assertEqual({status for _, status, _ in vectors}, set(range(6)))
        self.assertEqual([status for _, status, _ in vectors[:28]],
                         [0,0,0,2,4,0,1,1,1,1,1,1,1,3,3,3,3,3,5,0,0,5,0,1,0,3,1,0])
        for tag, (frame, status, _) in zip((0, 1, 2, 2), vectors[226:], strict=True):
            payload = frame[405:]
            envelope = json.loads(payload)
            self.assertEqual((frame[4], status, len(envelope["signature"])), (tag, 0, 3309))
            self.assertEqual(envelope["body"]["operation"], ("Clock", "Load", "CompareAndSet")[tag])
            self.assertLess(8192, len(payload))
            self.assertLessEqual(len(payload), MAX_PAYLOAD)
        self.assertEqual(len(vectors[-1][0]) - 405, MAX_PAYLOAD)
        good = vectors[0][0]
        bad_flag = good[:7] + b"\x02" + good[8:]
        controls = [(good[:405], 1280, 100), (good[:405] + bytes(MAX_PAYLOAD + 1), 1280, 100),
                    (b"X" + good[1:], 1279, 100), (bad_flag, 1280, 100), (good, 1279, 102)]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as module:
                self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
                batches = iter(vectors)
                while cases := list(islice(batches, 24)):
                    frames = [(f, b"R"*9, b"S"*1288) for f, _, _ in cases]
                    results = module.call_many([("f0", v) for v in frames])
                    for result, data, (_, status, digest) in zip(results, frames, cases, strict=True):
                        result.require_returned()
                        self.assertEqual((result.value, result.arguments[:2]), (status, list(data[:2])))
                        if struct.unpack_from("<I", data[0], 25)[0] == 1:
                            self.assertEqual(result.arguments[2][1168:1200], digest)
                        else:
                            self.assertEqual(result.arguments[2], data[2])
                        self.assertEqual(result.arguments[2][1280:], data[2][1280:])
                frames = [(f, b"R"*9, b"S"*n) for f, n, _ in controls]
                results = module.call_many([("f0", v) for v in frames])
                for result, data, (_, _, status) in zip(results, frames, controls, strict=True):
                    result.require_returned()
                    self.assertEqual((result.value, result.arguments), (status, list(data)))
                print(f"M15 checked reply {backend}: {len(vectors)} exact original rows + "
                      f"{len(controls)} ABI controls; no owner effects", flush=True)
