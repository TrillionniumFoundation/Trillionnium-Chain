"""Actual native strict signatures joined to canary receipt binding observations."""
from hashlib import sha256
import json
import os
import struct
import subprocess
import sys
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_upgrade_canary_body import ARENA, OUTPUT, SOURCE as BODY, frame
from hia.tests.test_upgrade_canary_prerequisite import FORMAL, PINS, ROOT
from hia.tests.test_upgrade_canary_signature_value import VERIFY, VERIFY_ARENA
from hia.tests.test_upgrade_canary_signing_record import DIGEST_KEYS, SOURCE as RECORD, receipt_frame

SOURCE = ROOT / "hia/src/model/upgrade_canary_receipt_binding.hepta"
ORIGINAL = r"""
import copy,json,sys
sys.path.insert(0,sys.argv[1])
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from test_upgrade_policy import UpgradePolicyTests,identity
from upgrade_policy import H,canonical,signed_receipt
from strict_signature import verify

fixture=UpgradePolicyTests()
fixture.setUp()
a=fixture.begin(start=100)
assert fixture.evaluate(a)["status"]=="conditional-evaluation-eligible"
policy=fixture.policy
entry=policy._entries[a]
plan=fixture.plans[a]
obs=fixture.canary(a)
current=obs["height"]+1
key=fixture.key
foreign=Ed25519PrivateKey.from_private_bytes(bytes(range(32,64)))
expected=dict(attempt=a,body=H("continuous-upgrade-body-v1",canonical(obs)).hex(),
              context=policy._context,parent=plan["parent"],plan=entry["digest"],
              signer=policy._owner_key)
base=dict(context=plan["context"],attempt=a,plan=entry["digest"],phase="canary",
          body=obs,parent=plan["parent"],height=obs["height"],expires=current,adoption="observed")
good=signed_receipt(key,**base)
def issue(**overlay):
    changes=dict(base,**overlay)
    return signed_receipt(changes.pop("key",key),**changes)
def corrupt_char(receipt):
    x=copy.deepcopy(receipt)
    sig=bytes.fromhex(x["signature"])
    x["signature"]=(sig[:-1]+bytes([sig[-1]^1])).hex()
    return x
before=policy.observation()
vectors=[
  ("valid",good,obs,True,True,0,15),
  ("valid-late-receipt",issue(height=current),obs,True,True,0,15),
  ("wrong-signer-valid-signature",issue(key=foreign),obs,"UPGRADE_RECEIPT_BINDING",True,110,None),
  ("wrong-attempt-valid-signature",issue(attempt=identity("old attempt")),obs,"UPGRADE_RECEIPT_BINDING",True,110,None),
  ("wrong-plan-valid-signature",issue(plan=identity("old plan")),obs,"UPGRADE_RECEIPT_BINDING",True,110,None),
  ("wrong-parent-valid-signature",issue(parent=identity("old parent")),obs,"UPGRADE_RECEIPT_BINDING",True,110,None),
  ("wrong-context-valid-signature",issue(context=identity("old chain")),obs,"UPGRADE_RECEIPT_BINDING",True,110,None),
  ("wrong-body-valid-signature",issue(body=dict(obs,uses=2)),dict(obs,uses=2),"UPGRADE_RECEIPT_BINDING",True,110,None),
  ("early-issue",issue(height=obs["height"]-1),obs,"UPGRADE_RECEIPT_TIME",True,111,None),
  ("pre-freeze",issue(height=plan["freeze_height"]-1),obs,"UPGRADE_RECEIPT_TIME",True,111,None),
  ("future-issue",issue(height=current+1,expires=current+1),obs,"UPGRADE_RECEIPT_TIME",True,111,None),
  ("expired",issue(expires=current-1),obs,"UPGRADE_RECEIPT_TIME",True,111,None),
  ("unobserved-adoption",issue(adoption="not-applicable"),obs,False,True,0,14),
  ("incomplete-cost",issue(cost="unknown"),obs,False,True,0,13),
  ("revoked-independence",issue(independence="revoked"),obs,False,True,0,11),
  ("conflicted-window",issue(window="conflict"),obs,False,True,0,7),
  ("all-unqualified",issue(adoption="unknown",cost="revoked",independence="conflict",window="complete"),obs,False,True,0,0),
  ("invalid-signature",corrupt_char(good),obs,"UPGRADE_SIGNATURE",False,0,15),
  ("invalid-enum",issue(adoption="unknown invented value"),obs,"UPGRADE_CONDITIONS",True,112,None),
]
for name,receipt,signed_obs,wanted,sig_wanted,code,bits in vectors:
    try:
        disposition=policy._receipt(entry,receipt,"canary",obs,current,obs["height"])
    except ValueError as err:
        disposition=str(err)
    assert type(disposition) is type(wanted) and disposition==wanted,(name,disposition)
    record=receipt["record"]
    msg=H("continuous-upgrade-owner-sign-v1",canonical(record))
    try:
        verify(bytes.fromhex(record["signer"]),bytes.fromhex(receipt["signature"]),msg)
        strict=True
    except ValueError:
        strict=False
    assert strict == sig_wanted
    assert policy.observation()==before
    print(json.dumps([name,record,receipt["signature"],strict,msg.hex(),signed_obs,
                      disposition,code,bits]))
print(json.dumps([obs,expected,plan["freeze_height"],obs["height"],current]))
"""


class UpgradeCanaryReceiptBindingTests(unittest.TestCase):
    def test_original_private_receipt_alignment_after_native_strict_ed25519(self):
        def pins():
            return {name: sha256((FORMAL / name).read_bytes()).hexdigest() for name in PINS}
        self.assertEqual(pins(), PINS)
        python = os.environ.get("TRNM_HIA_FORMAL_RECEIPT_PYTHON", sys.executable)
        oracle = subprocess.run([python, "-IB", "-c", ORIGINAL, str(FORMAL)],
            capture_output=True, timeout=45, check=True)
        self.assertEqual(oracle.stderr, b"")
        self.assertEqual(pins(), PINS)
        *cases, policy = map(json.loads, oracle.stdout.splitlines())
        self.assertEqual(len(cases), 19)
        true_observation, pins_, freeze, minimum, current = policy
        native_obs = [true_observation, cases[7][5]]
        body_inputs = [frame(obs) for obs in native_obs]
        receipt_out, binding_out = b"\xab" * 129, b"\xff\xcc"
        body_out, sha_work = b"\xba" * OUTPUT, b"\xcc" * (ARENA + 3)
        verify_work, binding_work = b"\xde" * (VERIFY_ARENA + 3), b"\xe1" * 3
        for backend in ("direct", "selfhost"):
            with (NativeModule(BODY, backend=backend, byte_exports=("f0",)) as body,
                  NativeModule(RECORD, backend=backend, byte_exports=("f0",)) as signing,
                  NativeModule(VERIFY, backend=backend, byte_exports=("f0",)) as verifier,
                  NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as binding):
                finished = body.call_many([("f0", [arg, body_out, sha_work]) for arg in body_inputs])
                roots = {
                    obs["uses"]: result.require_returned().arguments[1][8:40]
                    for obs, result in zip(native_obs, finished, strict=True)
                }
                self.assertTrue(all(result.value == 0 for result in finished))
                self.assertEqual(roots[true_observation["uses"]].hex(), pins_["body"])
                snapshot = struct.pack("<8s3Q", b"UPPIN001", freeze, minimum, current) + b"".join(
                    roots[true_observation["uses"]] if k == "body" else bytes.fromhex(pins_[k])
                    for k in DIGEST_KEYS)
                signed_frames = []
                for index, (_, row, sig, _, _, obs, _, _, _) in enumerate(cases):
                    if index == 18:
                        # The typed private representation cannot carry the
                        # invalid string. Its out-of-codebook byte is refused.
                        raw = signed_frames[0]
                        signed_frames.append(raw[:24] + b"\xff" + raw[25:])
                        continue
                    root = roots[obs["uses"]]
                    self.assertEqual(root.hex(), row["body"])
                    packet = receipt_frame(row, root)
                    signed_frames.append(b"UPSIGR01" + packet[8:] + bytes.fromhex(sig))
                handoffs = signing.call_many(
                    [("f0", [raw, receipt_out, sha_work]) for raw in signed_frames])
                verify_calls = []
                for raw, result, (_, row, sig, _, msg, _, _, code, _) in zip(
                        signed_frames, handoffs, cases, strict=True):
                    result.require_returned()
                    if code == 112:
                        self.assertEqual((result.value, result.arguments),
                                         (106, [raw, receipt_out, sha_work]))
                        continue
                    self.assertEqual(result.value, 0)
                    packet = result.arguments[1][:128]
                    self.assertEqual(packet, bytes.fromhex(row["signer"] + sig + msg))
                    verify_calls.append(("f0", [packet, b"", verify_work]))
                verdicts = [
                    result.require_returned().value == 0
                    for result in verifier.call_many(verify_calls, timeout=60)
                ]
                self.assertEqual(verdicts, [c[3] for c in cases[:-1]])
                # Evaluate policy observations only after obtaining the actual
                # strict results of the same immutable signing payloads.
                binding_inputs = [raw + snapshot for raw in signed_frames]
                joined = binding.call_many([("f0", [raw, binding_out, binding_work])
                                            for raw in binding_inputs])
                for index, (raw, result, (name, _, _, _, _, _, original, code, bits)) in enumerate(
                        zip(binding_inputs, joined, cases, strict=True)):
                    with self.subTest(backend=backend, case=name):
                        result.require_returned()
                        want = binding_out if bits is None else bytes([bits]) + binding_out[1:]
                        self.assertEqual((result.value, result.arguments),
                                         (code, [raw, want, binding_work]))
                        if result.value == 110:
                            combined = "UPGRADE_RECEIPT_BINDING"
                        elif result.value == 111:
                            combined = "UPGRADE_RECEIPT_TIME"
                        elif result.value == 112:
                            combined = "UPGRADE_CONDITIONS"
                        elif not verdicts[index]:
                            combined = "UPGRADE_SIGNATURE"
                        else:
                            combined = result.arguments[1][0] == 15
                        self.assertEqual(combined, original)
                first = binding_inputs[0]
                for bad, output, code in (
                    (first[:-1], binding_out, 100),
                    (first + b"x", binding_out, 100),
                    (first[:288] + b"WRONGPIN" + first[296:], binding_out, 100),
                    (b"UPRECR01" + first[8:], binding_out, 100),
                    (first, b"", 102),
                    (first[:31] + b"\1" + first[32:], binding_out, 112),
                ):
                    result = binding.call("f0", [bad, output, binding_work]).require_returned()
                    self.assertEqual((result.value, result.arguments),
                                     (code, [bad, output, binding_work]))
