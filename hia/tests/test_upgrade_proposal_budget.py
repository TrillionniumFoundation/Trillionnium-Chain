"""Arithmetic parity against actual signed, complete original proposals."""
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
SOURCE = ROOT / "hia/src/model/upgrade_proposal_budget.hepta"
PINS = {
    "test_upgrade_policy.py": "abe8a07b04599bba1af042658443b7954fe50574c9aa6ce9e0da263d0e01f671",
    "upgrade_policy.py": "8d34ba29233b5ebbf28495d9269f1d46a9805c9f013ba97c2c63ec922330affa",
    "strict_signature.py": "73bc57699d1104d568130d565a090a555bfb13e9c70748cc77a84f3594e2a49e",
    "contract_wire.py": "cbe45d72ad20ed5683d50dceaa97b93bc74cdafced7d0896386edf9cbe9f98f6",
}
MAX = (1 << 63) - 1
ORIGINAL = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from test_upgrade_policy import UpgradePolicyTests, UpgradePolicy, identity, Encoding, PublicFormat
limit = (1 << 63) - 1
cases = [(0, 0, 0), (0, 0, 1), (150, 100, 50), (150, 100, 51),
         (150, 150, 0), (150, 150, 1), (limit, 0, limit),
         (limit, limit, 0), (limit, limit, 1), (limit, limit, limit),
         (limit, limit - 1, 1), (limit, limit - 1, 2), (limit - 1, limit - 1, limit)]
for cap, first, bonus in cases:
    fixture = UpgradePolicyTests()
    fixture.setUp()
    owner = fixture.key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    fixture.policy = UpgradePolicy(context=identity('context'), owner_key=owner,
                                   alpha=[1,20], bonus_cap=cap)
    results = []
    for i, amount in enumerate((first, bonus)):
        attempt = fixture.begin(i, i * 30, parent=identity(f'parent-{i}'), bonus_units=amount)
        assert fixture.evaluate(attempt)['status'] == 'conditional-evaluation-eligible'
        assert fixture.observe(attempt)['status'] == 'conditional-canary-observed'
        prior = fixture.policy.observation()
        result = fixture.propose(attempt)
        after = fixture.policy.observation()
        results.append((prior['proposed_bonus_units'], amount, cap,
                        result['status'], result.get('reason'), after['proposed_bonus_units'],
                        after['events'][-1]['phase']))
    print(json.dumps(results))
"""


def wire(*values):
    return struct.pack("<8s3Q", b"UPBUDG01", *values)


class UpgradeProposalBudgetTests(unittest.TestCase):
    def test_actual_signed_original_proposal_budget_after_canary(self):
        def pins():
            return {name: sha256((FORMAL / name).read_bytes()).hexdigest() for name in PINS}
        self.assertEqual(pins(), PINS)
        interpreter = os.environ.get("TRNM_HIA_FORMAL_RECEIPT_PYTHON", sys.executable)
        result = subprocess.run([interpreter, "-IB", "-c", ORIGINAL, str(FORMAL)],
                                capture_output=True, check=True, timeout=45)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(pins(), PINS)
        runs = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(runs), 13)
        expected = []
        for first, second in runs:
            self.assertEqual((first[0], first[3], first[4], first[5], first[6]),
                             (0, "conditional-promotion-proposal", None, first[1], "proposal"))
            self.assertEqual(second[0], first[5])
            for prior, bonus, cap, disposition, reason, total, event in (first, second):
                if disposition == "conditional-promotion-proposal":
                    self.assertEqual((reason, total, event), (None, prior + bonus, "proposal"))
                    expected.append((wire(prior, bonus, cap), 0))
                else:
                    self.assertEqual((disposition, reason, total, event),
                                     ("NoUpdate", "proposal-budget-exhausted", prior, "NoUpdate"))
                    expected.append((wire(prior, bonus, cap), 109))
        self.assertEqual({status for _, status in expected}, {0, 109})
        exact = wire(1, 1, 2)
        refusals = ((b"", 100), (exact[:-1], 100), (exact + b"x", 100),
                    (b"BADTAG01" + exact[8:], 100), (wire(3, 0, 2), 106),
                    (wire(0, 1 << 63, MAX), 106), (wire(0, 0, 1 << 63), 106),
                    (wire(1 << 63, 0, MAX), 106))
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as image:
                for packet, status in (*expected, *refusals):
                    for output, scratch in ((b"", b""), (b"\xb9" * 13, b"\xcd" * 11)):
                        arguments = [packet, output, scratch]
                        call = image.call("f0", arguments).require_returned()
                        self.assertEqual((call.value, call.arguments), (status, arguments))
