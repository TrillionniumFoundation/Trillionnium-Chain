"""Native canonical canary bytes and digest bind to the original signed body."""
from hashlib import sha256
import json
import os
import struct
import subprocess
import sys
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_upgrade_canary_prerequisite import FORMAL, PINS, ROOT

SOURCE = ROOT / "hia/src/model/upgrade_canary_body.hepta"
ARENA = 132256
OUTPUT = 467
ORIGINAL = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from test_upgrade_policy import UpgradePolicyTests, identity
from upgrade_policy import H, canonical
from strict_signature import verify

for start, gain, uses, failures in (
    (0, [1,1], 1, 0),
    (0, [0,1], 0, 1),
    (0, [-1,1000000000], 10, 1000000),
    (0, [1000000000,1], 1000000, 0),
    ((1<<63)-21, [-1000000000,999999999], 1000000, 1000000),
):
    fixture=UpgradePolicyTests()
    fixture.setUp()
    a=fixture.begin(start=start)
    assert fixture.evaluate(a)["status"]=="conditional-evaluation-eligible"
    observation=fixture.canary(a, net_gain=gain, uses=uses, safety_failures=failures)
    recorded=observation["height"]
    if start:
        observation["height"] = recorded = (1<<63)-1
    plan=fixture.plans[a]
    receipt=fixture.receipt(a,"canary",observation,recorded)
    signed=receipt["record"]
    message=H("continuous-upgrade-owner-sign-v1",canonical(signed))
    verify(bytes.fromhex(signed["signer"]),bytes.fromhex(receipt["signature"]),message)
    altered = dict(observation, uses=(uses+1) % 1000001)
    before = fixture.policy.observation()
    try:
        fixture.policy.observe_canary(a,altered,receipt,current_parent=plan["parent"],height=recorded)
    except ValueError as exc:
        assert str(exc) == "UPGRADE_RECEIPT_BINDING"
    else:
        raise AssertionError("A changed observation accepted an earlier receipt")
    assert fixture.policy.observation() == before
    result=fixture.policy.observe_canary(a,observation,receipt,current_parent=plan["parent"],height=recorded)
    output = [
        observation, canonical(observation).hex(), signed["body"],
        altered, canonical(altered).hex(),
        H("continuous-upgrade-body-v1",canonical(altered)).hex(),
        signed, receipt["signature"], message.hex(), result["status"],
    ]
    print(json.dumps(output))
"""


def frame(obs):
    return struct.pack("<8sQq3Q", b"UPBODY01", obs["height"], *obs["net_gain"],
                       obs["safety_failures"], obs["uses"]) + b"".join(
        bytes.fromhex(obs[name]) for name in ("candidate", "consumer_control", "operation", "window"))


def replace(packet, at, value):
    return packet[:at] + value + packet[at + len(value):]


class UpgradeCanaryBodyTests(unittest.TestCase):
    def test_exact_original_signed_canary_body_and_separation(self):
        def pins():
            return {name: sha256((FORMAL / name).read_bytes()).hexdigest() for name in PINS}
        self.assertEqual(pins(), PINS)
        comparator = os.environ.get("TRNM_HIA_FORMAL_RECEIPT_PYTHON", sys.executable)
        ref = subprocess.run([comparator, "-IB", "-c", ORIGINAL, str(FORMAL)],
            capture_output=True, timeout=45, check=True)
        self.assertEqual(ref.stderr, b"")
        self.assertEqual(pins(), PINS)
        fixtures = list(map(json.loads, ref.stdout.splitlines()))
        self.assertEqual([x[-1] for x in fixtures], [
            "conditional-canary-observed", "NoUpdate", "NoUpdate",
            "conditional-canary-observed", "NoUpdate",
        ])
        original = frame(fixtures[0][0])
        out, work = b"\x9d" * (OUTPUT + 3), b"\xde" * (ARENA + 3)
        expected = []
        for obs, raw, digest, edited, edited_raw, edited_hash, *_ in fixtures:
            self.assertNotEqual(digest, edited_hash)
            for payload, body, body_hash in ((obs, raw, digest), (edited, edited_raw, edited_hash)):
                body, body_hash = bytes.fromhex(body), bytes.fromhex(body_hash)
                prefix = struct.pack("<Q", len(body)) + body_hash + body
                expected.append((frame(payload), prefix + out[len(prefix):]))
        errors = (
            (original[:-1], out, work, 100),
            (original + b"x", out, work, 100),
            (b"wrongtag" + original[8:], out, work, 100),
            (original, out[:OUTPUT - 1], work, 102),
            (original, out, work[:ARENA - 1], 102),
            (replace(original, 8, struct.pack("<Q", 1 << 63)), out, work, 106),
            (replace(original, 16, struct.pack("<q", -(1 << 63))), out, work, 106),
            (replace(original, 16, struct.pack("<qQ", 2, 2)), out, work, 106),
            (replace(original, 16, struct.pack("<qQ", 0, 2)), out, work, 106),
            (replace(original, 24, struct.pack("<Q", 0)), out, work, 106),
            (replace(original, 40, struct.pack("<Q", 1000001)), out, work, 106),
        )
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as module:
                for raw, want in expected:
                    result = module.call("f0", [raw, out, work]).require_returned()
                    fixed, produced, scratch = result.arguments
                    self.assertEqual((result.value, fixed, produced, scratch[ARENA:]),
                                     (0, raw, want, work[ARENA:]))
                for raw, output, scratch, code in errors:
                    result = module.call("f0", [raw, output, scratch]).require_returned()
                    self.assertEqual((result.value, result.arguments),
                                     (code, [raw, output, scratch]))
