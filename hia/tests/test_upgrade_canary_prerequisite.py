"""Native observations against the pinned original signed canary fixture."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
FORMAL = ROOT / "formal/pon-nakamoto-v1"
SOURCE = ROOT / "hia/src/model/upgrade_canary_prerequisite.hepta"
PINS = {
    "test_upgrade_policy.py": "abe8a07b04599bba1af042658443b7954fe50574c9aa6ce9e0da263d0e01f671",
    "upgrade_policy.py": "8d34ba29233b5ebbf28495d9269f1d46a9805c9f013ba97c2c63ec922330affa",
    "strict_signature.py": "73bc57699d1104d568130d565a090a555bfb13e9c70748cc77a84f3594e2a49e",
    "contract_wire.py": "cbe45d72ad20ed5683d50dceaa97b93bc74cdafced7d0896386edf9cbe9f98f6",
}
ORIGINAL = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from test_upgrade_policy import UpgradePolicyTests, identity

def cases():
    configs = (
        ({}, {}, None, None, False),
        ({"uses": 0}, {}, None, None, False),
        ({"net_gain": [0,1]}, {}, None, None, False),
        ({"net_gain": [-1,1000000000]}, {}, None, None, False),
        ({"net_gain": [1,1000000000]}, {}, None, None, False),
        ({"net_gain": [1000000000,1], "uses": 1000000}, {}, 20, None, False),
        ({"safety_failures": 1000000}, {}, None, None, False),
        ({"consumer_control": identity("producer")}, {}, None, None, False),
        ({"consumer_control": identity("producer"), "uses": 0}, {}, None, None, False),
        ({"safety_failures": 1}, {}, None, identity("stale"), False),
        ({"uses": 1000001}, {}, None, None, False),
        ({"safety_failures": 1000001}, {}, None, None, False),
        ({"net_gain": [2,2]}, {}, None, None, False),
        ({"net_gain": [0,2]}, {}, None, None, False),
        ({"net_gain": [1,0]}, {}, None, None, False),
        ({"net_gain": [-1000000001,1]}, {}, None, None, False),
        ({"net_gain": [-1000000000,1]}, {}, None, None, False),
        ({"candidate": identity("wrong-candidate")}, {}, None, None, False),
        ({"window": identity("wrong-window")}, {}, None, None, False),
        ({"height": 10}, {}, None, None, False),
        ({"height": 12}, {}, None, None, False),
        ({}, {}, 21, None, False),
        ({}, {}, 10, None, False),
        ({}, {}, None, None, True),
        ({}, {"adoption": "unknown"}, None, None, False),
    )
    for changes, receipt_changes, recorded, parent, reuse in configs:
        fixture = UpgradePolicyTests()
        fixture.setUp()
        prior = []
        if reuse:
            a = fixture.begin()
            assert fixture.evaluate(a)["status"] == "conditional-evaluation-eligible"
            assert fixture.observe(a)["status"] == "conditional-canary-observed"
            prior.append(fixture.canary(a)["operation"])
            start = 12
            changes = dict(changes, operation=prior[0])
        else:
            start = 0
        a = fixture.begin(i=int(reuse),start=start)
        assert fixture.evaluate(a)["status"] == "conditional-evaluation-eligible"
        p = fixture.plans[a]
        observation = fixture.canary(a, **changes)
        recorded = p["evaluate_until"] + 1 if recorded is None else recorded
        parent = p["parent"] if parent is None else parent
        before = fixture.policy.observation()
        try:
            out = fixture.policy.observe_canary(a, observation,
                fixture.receipt(a,"canary",observation,recorded,**receipt_changes),
                current_parent=parent,height=recorded)
        except ValueError as err:
            assert before == fixture.policy.observation()
            out = dict(error=str(err))
        result = [p, observation, recorded, parent, prior, out]
        print(json.dumps(result))

cases()
"""
# Native status codes describe this private frame, not a public JSON or
# signed-policy API. The reference fixture tests the actual policy callable.
EXPECTED = (
    (0, 7, "conditional-canary-observed"),
    (0, 3, "canary-no-benefit-or-safety-failure"),
    (0, 3, "canary-no-benefit-or-safety-failure"),
    (0, 3, "canary-no-benefit-or-safety-failure"),
    (0, 7, "conditional-canary-observed"),
    (0, 7, "conditional-canary-observed"),
    (0, 3, "canary-no-benefit-or-safety-failure"),
    (0, 5, "canary-owner-conditions-unqualified"),
    (0, 1, "canary-owner-conditions-unqualified"),
    (0, 2, "stale-parent"),
    (106, None, "UPGRADE_INTEGER"),
    (106, None, "UPGRADE_INTEGER"),
    (107, None, "UPGRADE_RATIONAL_CANONICAL"),
    (107, None, "UPGRADE_RATIONAL_CANONICAL"),
    (106, None, "UPGRADE_INTEGER"),
    (106, None, "UPGRADE_INTEGER"),
    (0, 3, "canary-no-benefit-or-safety-failure"),
    (105, None, "UPGRADE_CANARY_BINDING"),
    (105, None, "UPGRADE_CANARY_BINDING"),
    (104, None, "UPGRADE_CANARY_TIME"),
    (104, None, "UPGRADE_CANARY_TIME"),
    (104, None, "UPGRADE_CANARY_TIME"),
    (104, None, "UPGRADE_CANARY_TIME"),
    (108, None, "UPGRADE_CONSUMER_REPLAY"),
    (0, 7, "canary-owner-conditions-unqualified"),
)


def frame(plan, obs, recorded, parent, prior):
    return struct.pack("<8s6Qq2Q", b"UPCAN001", plan["evaluate_until"],
        plan["canary_until"], recorded, obs["height"], obs["uses"],
        obs["safety_failures"], *obs["net_gain"], len(prior)) + b"".join(map(bytes.fromhex, (
            plan["candidate"], obs["candidate"], plan["canary_window"], obs["window"],
            plan["producer_control"], obs["consumer_control"], plan["parent"], parent,
            obs["operation"], *prior)))


class UpgradeCanaryPrerequisiteTests(unittest.TestCase):
    def test_signed_original_observation_prerequisites_and_atomic_refusal(self):
        def pins():
            return {name: sha256((FORMAL / name).read_bytes()).hexdigest() for name in PINS}
        self.assertEqual(pins(), PINS)
        comparator = os.environ.get("TRNM_HIA_FORMAL_RECEIPT_PYTHON", sys.executable)
        ref = subprocess.run([comparator, "-IB", "-c", ORIGINAL, str(FORMAL)],
            capture_output=True, timeout=45, check=True)
        self.assertEqual(ref.stderr, b"")
        self.assertEqual(pins(), PINS)
        frames = []
        for observed, (expected_code, mask, expected_original) in zip(
                map(json.loads, ref.stdout.splitlines()), EXPECTED, strict=True):
            original = observed[-1]
            self.assertEqual(original.get("error") or original.get("reason") or original["status"],
                             expected_original)
            frames.append((frame(*observed[:-1]), expected_code, mask))
        canonical = frames[0][0]
        op = canonical[336:368]
        max_prefix = b"\x08" * (32 * 1023)
        many = canonical[:72] + struct.pack("<Q", 1024) + canonical[80:] + max_prefix
        out, scratch = b"\xbe\xdf", b"\xa6" * 9
        malformed = (
            (canonical[:367], out, 100, None),
            (canonical + b"x", out, 100, None),
            (b"WRONG001" + canonical[8:], out, 100, None),
            (canonical[:16] + struct.pack("<Q", 1 << 63) + canonical[24:], out, 104, None),
            (canonical[:56] + struct.pack("<q", -(1 << 63)) + canonical[64:], out, 106, None),
            (canonical, b"", 102, None),
            (many + op, out, 108, None),
            (many + b"\x08" * 32, out, 0, 7),
            (many[:72] + struct.pack("<Q", 1025) + many[80:] + op + op, out, 100, None),
        )
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as module:
                matrix = [(raw, out, code, mask) for raw, code, mask in frames]
                for raw, before, code, mask in (*matrix, *malformed):
                    call = module.call("f0", [raw, before, scratch]).require_returned()
                    want = before if mask is None else bytes([mask]) + before[1:]
                    self.assertEqual((call.value, call.arguments), (code, [raw, want, scratch]))
