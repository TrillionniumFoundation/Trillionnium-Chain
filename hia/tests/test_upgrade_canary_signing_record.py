"""Exact native canonical record and message against a pinned signed owner fixture."""
from hashlib import sha256
import json
import os
import struct
import subprocess
import sys
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_upgrade_canary_body import ARENA, OUTPUT as BODY_OUTPUT, SOURCE as BODY, frame
from hia.tests.test_upgrade_canary_prerequisite import FORMAL, PINS, ROOT

SOURCE = ROOT / "hia/src/model/upgrade_canary_signing_record.hepta"
OUTPUT = 747
CONDITIONS = ("reviewed", "fresh", "complete", "observed", "not-applicable", "unknown",
              "revoked", "conflict")
DIGEST_KEYS = ("attempt", "body", "context", "parent", "plan", "signer")
COND_KEYS = ("adoption", "cost", "independence", "window")
ORIGINAL = r"""
import copy, json, sys
sys.path.insert(0,sys.argv[1])
from test_upgrade_policy import UpgradePolicyTests, identity
from upgrade_policy import H, canonical
from strict_signature import InvalidSignature, verify

def transcript(record):
    return [record, canonical(record).hex(),
            H("continuous-upgrade-owner-sign-v1",canonical(record)).hex()]

terms=("reviewed","fresh","complete","observed","not-applicable","unknown","revoked","conflict")
keys=("adoption","cost","independence","window")
for k in range(8):
    fixture=UpgradePolicyTests()
    fixture.setUp()
    start=(1<<63)-21 if k==7 else k*10
    a=fixture.begin(start=start)
    assert fixture.evaluate(a)["status"]=="conditional-evaluation-eligible"
    obs=fixture.canary(a, uses=k+1, net_gain=[-1,1000000000] if k%2 else [1,1])
    if k==7:
        obs["height"]=(1<<63)-1
    conditions=(dict(zip(keys,(terms[(k+i)%8] for i in range(4)),strict=True)) if k
                else dict(adoption="observed",cost="complete",independence="reviewed",window="fresh"))
    receipt=fixture.receipt(a,"canary",obs,obs["height"],**conditions)
    record=receipt["record"]
    pinned=bytes.fromhex(record["signer"])
    signature=bytes.fromhex(receipt["signature"])
    normal=transcript(record)
    verify(pinned,signature,bytes.fromhex(normal[2]))
    variants=[]
    if k==0:
        for key in ("attempt","body","context","parent","plan","signer","expires","height",*keys):
            changed=copy.deepcopy(record)
            if key in keys:
                changed["conditions"][key]="conflict"
            elif key in ("expires","height"):
                changed[key]+=1
            elif key=="body":
                edited=dict(obs, uses=obs["uses"]+1)
                changed[key]=H("continuous-upgrade-body-v1",canonical(edited)).hex()
            else:
                changed[key]=identity("different "+key)
            altered=transcript(changed)
            assert altered[2]!=normal[2]
            try:
                verify(pinned,signature,bytes.fromhex(altered[2]))
            except (InvalidSignature,ValueError):
                pass
            else:
                raise AssertionError("Old signature accepted a different signing transcript")
            variants.append(altered)
    result=fixture.policy.observe_canary(a,obs,receipt,
            current_parent=fixture.plans[a]["parent"],height=obs["height"])
    assert result["status"]==("NoUpdate" if k else "conditional-canary-observed")
    print(json.dumps([obs,normal,variants]))
"""


def receipt_frame(record, native_body=None):
    fields = [bytes.fromhex(record[k]) for k in DIGEST_KEYS]
    if native_body is not None:
        fields[1] = native_body
    return struct.pack("<8s2Q4BI", b"UPRECR01", record["height"], record["expires"],
        *(1 + CONDITIONS.index(record["conditions"][k]) for k in COND_KEYS), 0) + b"".join(fields)


def change(packet, at, word):
    return packet[:at] + word + packet[at + len(word):]


class UpgradeCanarySigningRecordTests(unittest.TestCase):
    def test_original_signing_record_and_digest_from_native_canary_body(self):
        def pins():
            return {name: sha256((FORMAL / name).read_bytes()).hexdigest() for name in PINS}
        self.assertEqual(pins(), PINS)
        python = os.environ.get("TRNM_HIA_FORMAL_RECEIPT_PYTHON", sys.executable)
        ref = subprocess.run([python, "-IB", "-c", ORIGINAL, str(FORMAL)],
            capture_output=True, timeout=45, check=True)
        self.assertEqual(ref.stderr, b"")
        self.assertEqual(pins(), PINS)
        rows = list(map(json.loads, ref.stdout.splitlines()))
        self.assertEqual(len(rows), 8)
        record_out, body_out, work = b"\x9d" * (OUTPUT + 3), b"\xa6" * BODY_OUTPUT, b"\xde" * (ARENA + 3)

        def call_record(module, packet, expected):
            raw, digest = map(bytes.fromhex, expected)
            want = struct.pack("<Q", len(raw)) + digest + raw
            result = module.call("f0", [packet, record_out, work]).require_returned()
            fixed, actual, scratch = result.arguments
            self.assertEqual((result.value, fixed, actual, scratch[ARENA:]),
                             (0, packet, want + record_out[len(want):], work[ARENA:]))
            return actual[8:40]

        for backend in ("direct", "selfhost"):
            with (NativeModule(BODY, backend=backend, byte_exports=("f0",)) as body,
                  NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as signing):
                def body_digest(observation):
                    data = frame(observation)
                    result = body.call("f0", [data, body_out, work]).require_returned()
                    self.assertEqual((result.value, result.arguments[0]), (0, data))
                    return result.arguments[1][8:40]
                canonical = None
                for observed, (record, *expected), variants in rows:
                    root = body_digest(observed)
                    self.assertEqual(root.hex(), record["body"])
                    packet = receipt_frame(record, root)
                    signed = call_record(signing, packet, expected)
                    if canonical is None:
                        canonical = packet
                    for altered, *altered_output in variants:
                        altered_body = root
                        if altered["body"] != record["body"]:
                            altered_body = body_digest(dict(observed, uses=observed["uses"] + 1))
                            self.assertEqual(altered_body.hex(), altered["body"])
                        changed = call_record(signing, receipt_frame(altered, altered_body), altered_output)
                        self.assertNotEqual(changed, signed)
                self.assertIsNotNone(canonical)
                invalid = (
                    (canonical[:-1], record_out, work, 100),
                    (canonical + b"\0", record_out, work, 100),
                    (b"BADRECR" + canonical[7:], record_out, work, 100),
                    (canonical, record_out[:OUTPUT - 1], work, 102),
                    (canonical, record_out, work[:ARENA - 1], 102),
                    (change(canonical, 8, struct.pack("<Q", 1 << 63)), record_out, work, 106),
                    (change(canonical, 16, struct.pack("<Q", 1 << 63)), record_out, work, 106),
                    (change(canonical, 24, b"\x00"), record_out, work, 106),
                    (change(canonical, 25, b"\x09"), record_out, work, 106),
                    (change(canonical, 26, b"\xa0"), record_out, work, 106),
                    (change(canonical, 27, b"\xff"), record_out, work, 106),
                    (change(canonical, 31, b"\x01"), record_out, work, 106),
                )
                for packet, output, scratch, code in invalid:
                    result = signing.call("f0", [packet, output, scratch]).require_returned()
                    self.assertEqual((result.value, result.arguments),
                                     (code, [packet, output, scratch]))
