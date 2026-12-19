"""Original canary decision order from unchanged native values and signed fixture."""
from hashlib import sha256
import json
import os
import struct
import subprocess
import sys
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_upgrade_canary_body import ARENA, OUTPUT, SOURCE as BODY, frame as body_frame
from hia.tests.test_upgrade_canary_prerequisite import FORMAL, PINS, ROOT, SOURCE, frame as observation_frame
from hia.tests.test_upgrade_canary_receipt_binding import SOURCE as BINDING
from hia.tests.test_upgrade_canary_signature_value import VERIFY, VERIFY_ARENA
from hia.tests.test_upgrade_canary_signing_record import DIGEST_KEYS, SOURCE as RECORD, receipt_frame

ORIGINAL = r"""
import copy,json,sys
sys.path.insert(0,sys.argv[1])
from test_upgrade_policy import UpgradePolicyTests,identity
from upgrade_policy import H,canonical

labels=(
    ("healthy",{}, {},False,False,False,4),
    ("no-uses",{"uses":0},{},False,False,False,3),
    ("zero-benefit",{"net_gain":[0,1]},{},False,False,False,3),
    ("negative-benefit",{"net_gain":[-1,1]},{},False,False,False,3),
    ("safety-failure",{"safety_failures":1},{},False,False,False,3),
    ("shared-control",{"consumer_control":identity("producer")},{},False,False,False,2),
    ("owner-unknown-low-gain",{"uses":0},{"adoption":"unknown"},False,False,False,2),
    ("shared-control-low-gain",{"consumer_control":identity("producer"),"uses":0},
                              {},False,False,False,2),
    ("stale-qualified",{}, {},True,False,False,1),
    ("stale-over-everything",{"uses":0,"safety_failures":1,"consumer_control":identity("producer")},
                           {"cost":"revoked"},True,False,False,1),
    ("stale-does-not-mask-bad-signature",{}, {},True,False,True,0),
    ("favorable-not-signed",{}, {},False,False,True,0),
    ("replay-before-signature",{}, {},True,True,True,108),
    ("candidate-before-signature",{"candidate":identity("wrong candidate")}, {},
                                 False,False,True,105),
    ("observation-time-before-signature",{"height":10},{},False,False,True,104),
)
for name,over_obs,over_rcpt,stale,replay,corrupt,expected in labels:
    f=UpgradePolicyTests()
    f.setUp()
    f.plans={}
    a=f.begin()
    assert f.evaluate(a)["status"]=="conditional-evaluation-eligible"
    prior=[]
    if replay:
        reused=f.canary(a)
        assert f.observe(a,reused)["status"]=="conditional-canary-observed"
        prior.append(reused["operation"])
        a=f.begin(i=1,start=12)
        assert f.evaluate(a)["status"]=="conditional-evaluation-eligible"
        over_obs=dict(over_obs,operation=prior[0])
    plan=f.plans[a]
    obs=f.canary(a,**over_obs)
    clock=plan["evaluate_until"]+1
    receipt=f.receipt(a,"canary",obs,clock,**over_rcpt)
    if corrupt:
        raw=bytes.fromhex(receipt["signature"])
        receipt["signature"]=(raw[:-1]+bytes([raw[-1]^1])).hex()
    parent=identity("observed another chain head") if stale else plan["parent"]
    owner=f.policy
    before=owner.observation()
    try:
        result=owner.observe_canary(a,obs,receipt,current_parent=parent,height=clock)
        after=owner.observation()
        # This ordering is part of the original owner; fixture observes it,
        # while the native comparison claims no durable write or consumption.
        events=after["events"][len(before["events"]):]
        assert events[0]["phase"]=="canary"
        assert obs["operation"] in owner._uses
        if expected==4:
            assert len(events)==1 and result["status"]=="conditional-canary-observed"
        else:
            assert len(events)==2 and events[1]["phase"]=="NoUpdate"
            assert result["status"]=="NoUpdate"
        reason=result["reason"] or result["status"]
    except ValueError as err:
        assert owner.observation()==before
        assert obs["operation"] not in owner._uses or replay
        reason=str(err)
    wanted={0:"UPGRADE_SIGNATURE",1:"stale-parent",2:"canary-owner-conditions-unqualified",
            3:"canary-no-benefit-or-safety-failure",4:"conditional-canary-observed",
            104:"UPGRADE_CANARY_TIME",105:"UPGRADE_CANARY_BINDING",108:"UPGRADE_CONSUMER_REPLAY"}
    assert reason==wanted[expected],(name,reason)
    record=receipt["record"]
    msg=H("continuous-upgrade-owner-sign-v1",canonical(record)).hex()
    snapshot=dict(attempt=a,body=record["body"],context=owner._context,parent=plan["parent"],
                  plan=f.digests[a],signer=owner._owner_key)
    print(json.dumps([name,expected,plan,obs,clock,parent,prior,record,receipt["signature"],
                     snapshot,msg,corrupt,reason]))
"""


class UpgradeCanaryDispositionTests(unittest.TestCase):
    def test_signed_original_canary_decision_order_without_state_authority(self):
        def pins():
            return {name: sha256((FORMAL / name).read_bytes()).hexdigest() for name in PINS}
        self.assertEqual(pins(), PINS)
        python = os.environ.get("TRNM_HIA_FORMAL_RECEIPT_PYTHON", sys.executable)
        oracle = subprocess.run([python, "-IB", "-c", ORIGINAL, str(FORMAL)],
            capture_output=True, timeout=45, check=True)
        self.assertEqual(oracle.stderr, b"")
        self.assertEqual(pins(), PINS)
        rows = list(map(json.loads, oracle.stdout.splitlines()))
        self.assertEqual(len(rows), 15)
        body_out, record_out, facts_out = b"\xa6" * OUTPUT, b"\xbc" * 131, b"\xc9\x8e"
        sha_work, strict_work, facts_work = b"\xcc" * ARENA, b"\xab" * VERIFY_ARENA, b"\xad" * 4
        reason_for_value = {
            1: "stale-parent", 2: "canary-owner-conditions-unqualified",
            3: "canary-no-benefit-or-safety-failure", 4: "conditional-canary-observed",
            104: "UPGRADE_CANARY_TIME", 105: "UPGRADE_CANARY_BINDING", 108: "UPGRADE_CONSUMER_REPLAY",
        }
        for backend in ("direct", "selfhost"):
            with (NativeModule(BODY, backend=backend, byte_exports=("f0",)) as body,
                  NativeModule(RECORD, backend=backend, byte_exports=("f0",)) as signing,
                  NativeModule(VERIFY, backend=backend, byte_exports=("f0",)) as verifier,
                  NativeModule(BINDING, backend=backend, byte_exports=("f0",)) as binder,
                  NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as classifier):
                body_results = body.call_many([("f0", [body_frame(row[3]), body_out, sha_work])
                                                for row in rows])
                observations, signed, snapshots = [], [], []
                for result, (_, _, plan, obs, clock, parent, prior, record, sig, snapshot, _, _, _) in zip(
                        body_results, rows, strict=True):
                    result.require_returned()
                    self.assertEqual(result.value, 0)
                    root = result.arguments[1][8:40]
                    self.assertEqual(root.hex(), record["body"])
                    packet = receipt_frame(record, root)
                    signed.append(b"UPSIGR01" + packet[8:] + bytes.fromhex(sig))
                    snapshots.append(struct.pack("<8s3Q", b"UPPIN001", plan["freeze_height"],
                        obs["height"], clock) + b"".join(root if name == "body" else
                        bytes.fromhex(snapshot[name]) for name in DIGEST_KEYS))
                    observations.append(observation_frame(plan, obs, clock, parent, prior))
                emitted = signing.call_many([("f0", [pkt, record_out, sha_work]) for pkt in signed])
                packets = []
                for result, row in zip(emitted, rows, strict=True):
                    result.require_returned()
                    self.assertEqual(result.value, 0)
                    pkt = result.arguments[1][:128]
                    self.assertEqual(pkt, bytes.fromhex(row[7]["signer"] + row[8] + row[10]))
                    packets.append(pkt)
                # The mathematical verdict comes only from the actual native
                # strict verifier; a host validity flag never enters the kernel.
                strict = [r.require_returned().value == 0 for r in verifier.call_many(
                    [("f0", [pkt, b"", strict_work]) for pkt in packets], timeout=60)]
                self.assertEqual(strict, [not row[11] for row in rows])
                bound = binder.call_many([("f0", [pkt+snap, facts_out, facts_work])
                                           for pkt, snap in zip(signed,snapshots,strict=True)])
                self.assertTrue(all(r.require_returned().value == 0 for r in bound))
                pristine = classifier.call_many([("f0", [obs, facts_out, facts_work])
                                                 for obs in observations])
                classified_input = [b"UPCDSP01" + obs[8:] + pkt
                                    for obs,pkt in zip(observations,signed,strict=True)]
                classified = classifier.call_many([("f0", [raw, facts_out, facts_work])
                                                     for raw in classified_input])
                for i, (native, before, row) in enumerate(zip(classified, pristine, rows, strict=True)):
                    name, expected, *_, original = row
                    with self.subTest(backend=backend, case=name):
                        native.require_returned()
                        before.require_returned()
                        self.assertEqual(native.arguments[0], classified_input[i])
                        self.assertEqual(native.arguments[2], facts_work)
                        if before.value:
                            self.assertEqual((native.value, native.arguments[1]), (expected, facts_out))
                            got = reason_for_value[native.value]
                        elif not strict[i]:
                            self.assertEqual(expected, 0)
                            # Private classifier is not a signed policy owner;
                            # its numeric result is deliberately not consumed.
                            got = "UPGRADE_SIGNATURE"
                        else:
                            self.assertEqual((native.value, native.arguments[1]),
                                             (0, bytes([expected]) + facts_out[1:]))
                            got = reason_for_value[native.arguments[1][0]]
                        self.assertEqual(got, original)
                good = classified_input[0]
                for bad, output, code in (
                    (good[:-1], facts_out, 100),
                    (good+b"\0", facts_out, 100),
                    (b"UPCAN001"+good[8:], facts_out, 100),
                    (good[:368]+b"UPRECR01"+good[376:], facts_out, 100),
                    (good, b"", 102),
                    (good[:392]+b"\0"+good[393:], facts_out, 112),
                    (good[:399]+b"\1"+good[400:], facts_out, 112),
                ):
                    result = classifier.call("f0", [bad, output, facts_work]).require_returned()
                    self.assertEqual((result.value,result.arguments),
                                     (code,[bad,output,facts_work]))
