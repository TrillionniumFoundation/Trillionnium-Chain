"""Exact canary bytes from genuine original signed events, without writing history."""
from hashlib import sha256
import json
import os
import struct
import subprocess
import sys
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_upgrade_canary_body import ARENA, OUTPUT, SOURCE as BODY, frame
from hia.tests.test_upgrade_canary_prerequisite import FORMAL, PINS, ROOT, SOURCE as CANARY, frame as canary_frame
from hia.tests.test_upgrade_canary_receipt_binding import SOURCE as BINDING
from hia.tests.test_upgrade_canary_signature_value import VERIFY, VERIFY_ARENA
from hia.tests.test_upgrade_canary_signing_record import DIGEST_KEYS, SOURCE as RECORD, receipt_frame

EVENT = ROOT / "hia/src/model/upgrade_canary_event_value.hepta"
RECEIPT_OUTPUT = 901
EVENT_OUTPUT = 235
ORIGINAL = r"""
import copy,json,sys
sys.path.insert(0,sys.argv[1])
from test_upgrade_policy import UpgradePolicyTests,identity
from upgrade_policy import H,canonical

for name, start, obs_changes, conditions, stale, expected in (
    ("conditional",0,{}, {},False,4),
    ("separate-heights",101,{}, {},False,4),
    ("owner-unqualified",200,{"net_gain":[-1,1000000000]},{"window":"unknown"},False,2),
    ("safety",300,{"safety_failures":1},{},False,3),
    ("stale",400,{"uses":0},{"cost":"conflict"},True,1),
    ("full-range",(1<<63)-21,{"uses":1000000,"safety_failures":1000000},{},False,3),
):
    f=UpgradePolicyTests()
    f.setUp()
    attempt=f.begin(start=start)
    assert f.evaluate(attempt)["status"]=="conditional-evaluation-eligible"
    plan=f.plans[attempt]
    now=start+20 if name in ("separate-heights","full-range") else start+11
    if name=="full-range":
        obs_changes["height"]=now
    obs=f.canary(attempt,**obs_changes)
    parent=identity("another current parent") if stale else plan["parent"]
    signed=f.receipt(attempt,"canary",obs,obs["height"],**conditions)
    original=f.policy.observation()
    if name=="conditional":
        changed=copy.deepcopy(signed)
        signature=bytes.fromhex(changed["signature"])
        changed["signature"]=(signature[:-1]+bytes([signature[-1]^1])).hex()
        assert H("continuous-upgrade-receipt-v1",canonical(changed)) !=                H("continuous-upgrade-receipt-v1",canonical(signed))
        try:
            f.policy.observe_canary(attempt,obs,changed,current_parent=parent,height=now)
        except ValueError as exc:
            assert str(exc)=="UPGRADE_SIGNATURE"
        else:
            raise AssertionError("Altered signature emitted a canary event")
        assert f.policy.observation()==original
    else:
        changed=None
    result=f.policy.observe_canary(attempt,obs,signed,current_parent=parent,height=now)
    assert result["status"]==("conditional-canary-observed" if expected==4 else "NoUpdate")
    events=f.policy.observation()["events"][len(original["events"]):]
    assert len(events)==(1 if expected==4 else 2)
    event=events[0]
    assert event["phase"]=="canary" and event["attempt"]==attempt and event["height"]==now
    value=event["value"]
    assert value["observation"]==H("continuous-upgrade-body-v1",canonical(obs)).hex()
    assert value["receipt"]==H("continuous-upgrade-receipt-v1",canonical(signed)).hex()
    assert value["observed_at"]==obs["height"] and value["recorded_at"]==now
    print(json.dumps([name,expected,plan,obs,parent,signed,canonical(signed).hex(),value,
        canonical(value).hex(),[attempt,f.digests[attempt],f.policy._owner_key],None if changed is None else [
        changed["signature"],canonical(changed).hex(),H("continuous-upgrade-receipt-v1",canonical(changed)).hex()]]))
"""


class UpgradeCanaryEventValueTests(unittest.TestCase):
    def test_exact_event_value_from_native_receipt_and_body_after_strict_binding(self):
        def pins():
            return {name: sha256((FORMAL / name).read_bytes()).hexdigest() for name in PINS}
        self.assertEqual(pins(), PINS)
        python = os.environ.get("TRNM_HIA_FORMAL_RECEIPT_PYTHON", sys.executable)
        run = subprocess.run([python, "-IB", "-c", ORIGINAL, str(FORMAL)],
            capture_output=True, timeout=45, check=True)
        self.assertEqual(run.stderr, b"")
        self.assertEqual(pins(), PINS)
        cases = list(map(json.loads, run.stdout.splitlines()))
        self.assertEqual(len(cases), 6)
        body_out, strict_work, sha_work = b"\xa6" * OUTPUT, b"\xca" * VERIFY_ARENA, b"\xde" * (ARENA+1)
        receipt_out, event_out, scratch = b"\xbc" * (RECEIPT_OUTPUT+1), b"\xab" * (EVENT_OUTPUT+1), b"\xdd"
        for backend in ("direct", "selfhost"):
            with (NativeModule(BODY, backend=backend, byte_exports=("f0",)) as body_module,
                  NativeModule(RECORD, backend=backend, byte_exports=("f0",)) as record_module,
                  NativeModule(VERIFY, backend=backend, byte_exports=("f0",)) as verify_module,
                  NativeModule(BINDING, backend=backend, byte_exports=("f0",)) as binding_module,
                  NativeModule(CANARY, backend=backend, byte_exports=("f0",)) as disposition_module,
                  NativeModule(EVENT, backend=backend, byte_exports=("f0",)) as event_module):
                def receipt_value(packet, raw_hex, hash_hex):
                    observed = record_module.call("f0", [packet, receipt_out, sha_work]).require_returned()
                    self.assertEqual(observed.value, 0)
                    self.assertEqual(observed.arguments[2][ARENA:], sha_work[ARENA:])
                    content = bytes.fromhex(raw_hex)
                    actual = observed.arguments[1]
                    expected = struct.pack("<Q", len(content)) + bytes.fromhex(hash_hex) + content
                    self.assertEqual(actual, expected + receipt_out[len(expected):])
                    return actual[8:40]
                bad_event, bad_receipt = None, None
                for name, expected, plan, obs, parent, signed, raw_hex, val, val_hex, locked, changed in cases:
                    with self.subTest(backend=backend, event=name):
                        mr = body_module.call("f0", [frame(obs), body_out, sha_work]).require_returned()
                        self.assertEqual(mr.value, 0)
                        body_hash = mr.arguments[1][8:40]
                        self.assertEqual(body_hash.hex(), val["observation"])
                        record = signed["record"]
                        original_raw = receipt_frame(record, body_hash)
                        signature = bytes.fromhex(signed["signature"])
                        raw_record = original_raw[8:] + signature
                        handoff_packet = b"UPSIGR01" + raw_record
                        handoff = record_module.call("f0", [handoff_packet, b"\xbb"*128, sha_work]).require_returned()
                        self.assertEqual(handoff.value, 0)
                        signature_result = verify_module.call("f0", [handoff.arguments[1], b"", strict_work]).require_returned()
                        self.assertEqual(signature_result.value, 0)
                        reading = val["recorded_at"]
                        attempt, plan_root, pinned_owner = locked
                        frozen = dict(attempt=attempt,body=body_hash.hex(),context=plan["context"],
                                      parent=plan["parent"],plan=plan_root,signer=pinned_owner)
                        pinned = struct.pack("<8s3Q", b"UPPIN001", plan["freeze_height"], obs["height"], reading)
                        pinned += b"".join(bytes.fromhex(frozen[k]) for k in DIGEST_KEYS)
                        bound = binding_module.call("f0", [handoff_packet+pinned, b"\xbb", scratch]).require_returned()
                        self.assertEqual(bound.value, 0)
                        pre = canary_frame(plan, obs, reading, parent, ())
                        disposition_raw = b"UPCDSP01" + pre[8:] + handoff_packet
                        disposition = disposition_module.call("f0", [disposition_raw, b"\xbb", scratch]).require_returned()
                        self.assertEqual((disposition.value, disposition.arguments[1]), (0, bytes([expected])))
                        receipt_packet = b"UPRCPT01" + raw_record
                        receipt_hash = receipt_value(receipt_packet, raw_hex, val["receipt"])
                        event_frame = struct.pack("<8s2Q", b"UPEVNT01", obs["height"], reading)
                        event_frame += body_hash + receipt_hash
                        event = event_module.call("f0", [event_frame, event_out, scratch]).require_returned()
                        value = bytes.fromhex(val_hex)
                        correct = struct.pack("<Q", len(value)) + value
                        self.assertEqual((event.value, event.arguments), (0,
                            [event_frame, correct + event_out[len(correct):], scratch]))
                        if changed:
                            changed_sig, changed_raw, changed_digest = changed
                            changed_packet = receipt_packet[:-64] + bytes.fromhex(changed_sig)
                            self.assertNotEqual(receipt_value(changed_packet, changed_raw, changed_digest), receipt_hash)
                            altered_handoff = record_module.call("f0", [b"UPSIGR01" + changed_packet[8:],
                                b"\xbb"*128, sha_work]).require_returned()
                            self.assertEqual(altered_handoff.value, 0)
                            self.assertEqual(altered_handoff.arguments[1][96:], handoff.arguments[1][96:])
                            altered_verdict = verify_module.call("f0", [altered_handoff.arguments[1],
                                b"", strict_work]).require_returned()
                            self.assertEqual(altered_verdict.value, 5)
                            bad_event, bad_receipt = event_frame, receipt_packet
                for packet, out, code in ((bad_event[:-1],event_out,100),
                    (bad_event+b"z",event_out,100), (b"BADTAG01"+bad_event[8:],event_out,100),
                    (bad_event,event_out[:EVENT_OUTPUT-1],102),
                    (bad_event[:8]+struct.pack("<Q",1<<63)+bad_event[16:],event_out,111),
                    (bad_event[:8]+struct.pack("<2Q",10,9)+bad_event[24:],event_out,111)):
                    event = event_module.call("f0",[packet,out,scratch]).require_returned()
                    self.assertEqual((event.value,event.arguments),(code,[packet,out,scratch]))
                for packet,out,code in ((bad_receipt[:-1],receipt_out,100),
                    (bad_receipt,receipt_out[:RECEIPT_OUTPUT-1],102),
                    (bad_receipt[:24]+b"\0"+bad_receipt[25:],receipt_out,106)):
                    receipt = record_module.call("f0",[packet,out,sha_work]).require_returned()
                    self.assertEqual((receipt.value,receipt.arguments),(code,[packet,out,sha_work]))
