"""Actual strict native Ed25519 fed by the native canary signing handoff."""
from hashlib import sha256
import json
import os
import subprocess
import sys
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_upgrade_canary_body import ARENA as SHA_ARENA, OUTPUT as BODY_OUTPUT, SOURCE as BODY, frame
from hia.tests.test_upgrade_canary_prerequisite import FORMAL, PINS, ROOT
from hia.tests.test_upgrade_canary_signing_record import SOURCE as RECORD, receipt_frame

VERIFY = ROOT / "hia/src/crypto/ed25519_verify.hepta"
VERIFY_ARENA = 140800

ORIGINAL = r"""
import json,sys
sys.path.insert(0,sys.argv[1])
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from test_upgrade_policy import UpgradePolicyTests, identity
from strict_signature import P,L,verify
from upgrade_policy import H,canonical,signed_receipt

fixture=UpgradePolicyTests()
fixture.setUp()
a=fixture.begin()
assert fixture.evaluate(a)["status"]=="conditional-evaluation-eligible"
obs=fixture.canary(a)
plan=fixture.plans[a]
first=fixture.receipt(a,"canary",obs,obs["height"])
second=fixture.receipt(a,"canary",obs,obs["height"],independence="unknown")
foreign_key=Ed25519PrivateKey.from_private_bytes(bytes(range(32,64)))
foreign=signed_receipt(foreign_key,context=plan["context"],attempt=a,
    plan=fixture.digests[a],phase="canary",body=obs,parent=plan["parent"],
    height=obs["height"],expires=plan["canary_until"],adoption="observed")
def observed(case, observation, record, sig, expected):
    digest=H("continuous-upgrade-owner-sign-v1",canonical(record))
    signer=bytes.fromhex(record["signer"])
    try:
        verify(signer,sig,digest)
        accepted=True
    except ValueError:
        accepted=False
    assert expected == accepted, case
    print(json.dumps([case,observation,record,sig.hex(),digest.hex(),accepted]))
def check_owner(receipt, observation, reason):
    old=fixture.policy.observation()
    try:
        fixture.policy.observe_canary(a,observation,receipt,current_parent=plan["parent"],height=obs["height"])
    except ValueError as error:
        assert str(error)==reason
        assert fixture.policy.observation()==old
    else:
        raise AssertionError("policy accepted an unbound value")
check_owner(foreign,obs,"UPGRADE_RECEIPT_BINDING")
for name, receipt in (("genuine",first),("unknown_conditions",second),("unpinned_signer",foreign)):
    observed(name,obs,receipt["record"],bytes.fromhex(receipt["signature"]),True)
main=first["record"]
sig=bytes.fromhex(first["signature"])
altered_obs=dict(obs,uses=2)
altered=dict(main,body=H("continuous-upgrade-body-v1",canonical(altered_obs)).hex())
check_owner(first,altered_obs,"UPGRADE_RECEIPT_BINDING")
observed("changed_observation",altered_obs,altered,sig,False)
observed("changed_attempt",obs,dict(main,attempt=identity("different attempt")),sig,False)
observed("different_valid_key",obs,dict(main,signer=foreign["record"]["signer"]),sig,False)
observed("changed_signature",obs,main,sig[:-1]+bytes([sig[-1]^1]),False)
observed("high_scalar",obs,main,sig[:32]+L.to_bytes(32,"little"),False)
observed("noncanonical_R",obs,main,P.to_bytes(32,"little")+sig[32:],False)
observed("weak_R",obs,main,(1).to_bytes(32,"little")+sig[32:],False)
observed("weak_key",obs,dict(main,signer=(1).to_bytes(32,"little").hex()),sig,False)
observed("noncanonical_key",obs,dict(main,signer=P.to_bytes(32,"little").hex()),sig,False)
assert fixture.policy.observe_canary(a,obs,second,current_parent=plan["parent"],
    height=obs["height"])["reason"]=="canary-owner-conditions-unqualified"
"""


class UpgradeCanarySignatureValueTests(unittest.TestCase):
    def test_native_signer_signature_digest_handoff_to_strict_verifier(self):
        def pins():
            return {name: sha256((FORMAL / name).read_bytes()).hexdigest() for name in PINS}
        self.assertEqual(pins(), PINS)
        python = os.environ.get("TRNM_HIA_FORMAL_RECEIPT_PYTHON", sys.executable)
        oracle = subprocess.run([python, "-IB", "-c", ORIGINAL, str(FORMAL)],
            capture_output=True, timeout=45, check=True)
        self.assertEqual(oracle.stderr, b"")
        self.assertEqual(pins(), PINS)
        cases = list(map(json.loads, oracle.stdout.splitlines()))
        self.assertEqual(len(cases), 12)
        body_out = b"\xbc" * BODY_OUTPUT
        out, work = b"\xab" * 131, b"\xde" * (SHA_ARENA + 3)
        arena = b"\xbe" * (VERIFY_ARENA + 3)
        abi_expected = (0, 0, 0, 5, 5, 5, 5, 5, 4, 5, 3, 1)
        for backend in ("direct", "selfhost"):
            with (NativeModule(BODY, backend=backend, byte_exports=("f0",)) as body,
                  NativeModule(RECORD, backend=backend, byte_exports=("f0",)) as record,
                  NativeModule(VERIFY, backend=backend, byte_exports=("f0",)) as verify):
                first = None
                for (name, obs, owner, sig, msg, accepted), code in zip(cases, abi_expected, strict=True):
                    with self.subTest(backend=backend, case=name):
                        raw = frame(obs)
                        body_result = body.call("f0", [raw, body_out, work]).require_returned()
                        self.assertEqual((body_result.value, body_result.arguments[0]), (0, raw))
                        committed = body_result.arguments[1][8:40]
                        self.assertEqual(committed.hex(), owner["body"])
                        sig = bytes.fromhex(sig)
                        packed = receipt_frame(owner, committed)
                        signed = b"UPSIGR01" + packed[8:] + sig
                        first = first or signed
                        handoff = record.call("f0", [signed, out, work]).require_returned()
                        fixed, response, scratch = handoff.arguments
                        self.assertEqual((handoff.value, fixed, response[128:], scratch[SHA_ARENA:]),
                                         (0, signed, out[128:], work[SHA_ARENA:]))
                        packet = response[:128]
                        self.assertEqual(packet, bytes.fromhex(owner["signer"]) + sig + bytes.fromhex(msg))
                        # The verifier sees the actual bytes emitted by the native handoff,
                        # never the expected bytes, a supplied digest, or a host verdict.
                        verdict = verify.call("f0", [packet, b"\xcc", arena]).require_returned()
                        self.assertEqual(verdict.value, code)
                        self.assertEqual(verdict.value == 0, accepted)
                        self.assertEqual(verdict.arguments[:2], [packet, b"\xcc"])
                        self.assertEqual(verdict.arguments[2][VERIFY_ARENA:], arena[VERIFY_ARENA:])
                invalid = ((first[:-1], out, 100), (first[:224], out, 100),
                    (b"UPRECR01" + first[8:], out, 100), (first+b"z", out, 100),
                    (first, out[:127], 102), (first[:24]+b"\0"+first[25:], out, 106))
                for raw, o, code in invalid:
                    handoff = record.call("f0", [raw, o, work]).require_returned()
                    self.assertEqual((handoff.value, handoff.arguments), (code, [raw, o, work]))
