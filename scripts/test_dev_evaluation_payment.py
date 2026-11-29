"""Keep archived payment statements bound to original development wire bytes."""
from copy import deepcopy
from pathlib import Path
import shutil
import tempfile
import unittest

import cell_learning_business_economics as economics
import dev_circuit_evaluation as evaluation
import dev_evaluation_payment as payment


CAPTURE = Path(__file__).resolve().parents[1] / "evidence" / "cell-circuit-funded-evaluation-20261123"


def inputs(capture=CAPTURE):
    admission, reservation, current, effects = (
        evaluation.read(capture / (name + ".json"))
        for name in ("ADMISSION", "RESERVATION", "CURRENT", "SIGNED_EFFECTS")
    )
    return admission, reservation, current, effects, current["output"]


def rewrite_fee_statements(capture, amount):
    """Reproduce the old reader's counterexample without changing signed bytes."""
    reservation = evaluation.read(capture / "RESERVATION.json")
    reservation["reserved_units"] = reservation["terms"]["budget"] = amount
    (capture / "RESERVATION.json").write_bytes(evaluation.canonical(reservation))
    delivery = evaluation.read(capture / "DELIVERY.json")
    delivery["reservation_sha256"] = evaluation.sha((capture / "RESERVATION.json").read_bytes())
    (capture / "DELIVERY.json").write_bytes(evaluation.canonical(delivery))
    current = evaluation.read(capture / "CURRENT.json")
    output = evaluation.sha((capture / "DELIVERY.json").read_bytes())
    current["output"] = output
    current["original_full_contract"]["terms"]["budget"] = amount
    current["original_full_contract"]["delivered_output"] = list(bytes.fromhex(output))
    for name in ("historical_payment", "current_payment"):
        current[name]["gross_escrow_debit"] = current[name]["beneficiary_credit"] = amount
        current[name]["subject"] = output
    (capture / "CURRENT.json").write_bytes(evaluation.canonical(current))


class DevelopmentPaymentBindingsTests(unittest.TestCase):
    def test_three_original_captures_keep_structural_results_without_authority(self):
        for name in ("cell-circuit-funded-evaluation-20261123",
                     "cell-historical-funded-evaluation-20261123",
                     "cell-released-pair-funded-evaluation-20261123"):
            with self.subTest(capture=name):
                result = evaluation.verify(CAPTURE.parent / name)
                self.assertEqual(result["development_units"], 2000)
                proof = result["payment_evidence"]
                self.assertTrue(proof["signed_reservation_terms_matched"])
                self.assertTrue(proof["signed_delivery_and_arbitration_contents_matched"])
                for key in ("signatures_verified", "native_transition_replayed",
                            "current_branch_membership_authenticated", "native_payment_verified",
                            "settlement_authorized", "consensus_credit_authorized"):
                    self.assertIs(proof[key], False)

    def test_rehashed_fee_claim_cannot_override_unchanged_signed_wire(self):
        with tempfile.TemporaryDirectory() as directory:
            capture = Path(directory) / "capture"
            shutil.copytree(CAPTURE, capture, ignore=shutil.ignore_patterns("node", "*.sqlite"))
            effects = (capture / "SIGNED_EFFECTS.json").read_bytes()
            reservation_wire = evaluation.read(capture / "RESERVATION.json")["signed_reservation"]
            rewrite_fee_statements(capture, 1_000_000)
            self.assertEqual(effects, (capture / "SIGNED_EFFECTS.json").read_bytes())
            self.assertEqual(reservation_wire, evaluation.read(capture / "RESERVATION.json")["signed_reservation"])
            with self.assertRaisesRegex(ValueError, "contract or task identity differs"):
                evaluation.public_verification_summary(capture)

    def test_owner_operation_is_not_reservation_transaction_identity(self):
        admission, reservation, current, effects, output = inputs()
        transaction_id = economics._native_hash(b"tx-id", bytes.fromhex(reservation["signed_reservation"]))
        self.assertNotEqual(transaction_id, current["operation"])
        reservation["operation"] = current["operation"] = transaction_id
        with self.assertRaisesRegex(ValueError, "owner identity differs"):
            payment.payment_wire_bindings(admission, reservation, current, effects, output)

    def test_matching_json_claims_still_require_the_original_producer_identity(self):
        args = inputs()
        args[1]["claim"] = args[2]["claim"] = "ab" * 32
        with self.assertRaisesRegex(ValueError, "owner identity differs"):
            payment.payment_wire_bindings(*args)

    def test_reservation_wire_framing_context_and_bounds(self):
        original = inputs()
        raw = bytes.fromhex(original[1]["signed_reservation"])
        variants = {
            "uppercase": raw.hex().upper(), "odd": raw.hex()[:-1],
            "truncated": raw[:-1].hex(), "extra": (raw + b"\x00").hex(),
            "magic": (b"PNX2" + raw[4:]).hex(),
            "length": (raw[:93] + b"\x00\x00" + raw[95:]).hex(),
            "nonce": (raw[:68] + bytes(8) + raw[76:]).hex(),
            "expiry": (raw[:76] + bytes(8) + raw[84:]).hex(),
            "fee": (raw[:84] + (10_000_001).to_bytes(8, "little") + raw[92:]).hex(),
            "sender": (raw[:36] + bytes(32) + raw[68:]).hex(),
            "network": (raw[:4] + bytes(32) + raw[36:]).hex(),
            "tag": (raw[:92] + b"\x04" + raw[93:]).hex(),
            "payload": (raw[:95] + b"TSC2" + raw[99:]).hex(),
        }
        for case, changed in variants.items():
            with self.subTest(case=case):
                args = deepcopy(original)
                args[1]["signed_reservation"] = changed
                with self.assertRaisesRegex(ValueError, "signed development envelope"):
                    payment.payment_wire_bindings(*args)

    def test_delivery_and_arbitration_payloads_are_compared_not_just_hashed(self):
        for key, offset in (("signed_delivery", 95), ("signed_arbitration", 99),
                            ("signed_arbitration", 227)):
            with self.subTest(key=key, offset=offset):
                args = inputs()
                raw = bytearray.fromhex(args[3][key])
                raw[offset] ^= 1
                args[3][key] = raw.hex()
                txid = economics._native_hash(b"tx-id", raw)
                if key == "signed_delivery":
                    args[2]["original_delivery_operation"] = txid
                else:
                    for name in ("historical_payment", "current_payment"):
                        args[2][name]["operation"] = txid
                with self.assertRaisesRegex(ValueError, "context or payload differs"):
                    payment.payment_wire_bindings(*args)

    def test_both_payment_records_bind_beneficiary_amount_subject_and_source(self):
        variants = {"source": "task:" + "ab" * 32, "subject": "ab" * 32,
                    "beneficiary": "ab" * 32, "gross_escrow_debit": 1_000_000,
                    "beneficiary_credit": 1_000_000}
        for name in ("historical_payment", "current_payment"):
            for key, changed in variants.items():
                with self.subTest(record=name, field=key):
                    args = inputs()
                    args[2][name][key] = changed
                    with self.assertRaisesRegex(ValueError, "ECONOMICS_PAYMENT_BINDING"):
                        payment.payment_wire_bindings(*args)

    def test_payment_anchor_continuity_and_delivery_relationships(self):
        for name, field, value in (
            ("current_payment", "block", [171] * 32),
            ("historical_payment", "block", [171] * 32),
            ("historical_payment", "generation", 100),
            ("historical_delivery_anchor", "height", 100),
            ("historical_delivery_anchor", "generation", 100),
            ("current_delivery_anchor", "height", 100),
            ("current_delivery_anchor", "generation", 100),
        ):
            with self.subTest(record=name, field=field):
                args = inputs()
                target = args[2][name]
                if name.endswith("payment"):
                    target = target["anchor"]
                target[field] = value
                with self.assertRaisesRegex(ValueError, "anchors differ"):
                    payment.payment_wire_bindings(*args)

    def test_strict_membership_zero_and_scope_statements(self):
        variants = {"current_branch_delivery_membership": False,
                    "current_branch_payment_membership": 1, "remaining_native_escrow": False,
                    "chainwork_awarded": False, "scope": "VERIFIED_PAYMENT",
                    "execution_authority": True, "production_activation": True,
                    "target_scope_commitment": "ab" * 32}
        for key, changed in variants.items():
            with self.subTest(field=key):
                args = inputs()
                args[2][key] = changed
                with self.assertRaises(ValueError):
                    payment.payment_wire_bindings(*args)

    def test_payer_cannot_also_be_the_arbitrator(self):
        args = inputs()
        payer = args[2]["original_full_contract"]["payer"]
        args[1]["terms"]["arbitrator"] = payer
        args[2]["original_full_contract"]["terms"]["arbitrator"] = payer
        with self.assertRaisesRegex(ValueError, "arbitrator equals payer"):
            payment.payment_wire_bindings(*args)

    def test_exact_observation_structure_is_retained(self):
        for variant in ("extra_field", "checkpoint_sequence", "reconciliation_root"):
            with self.subTest(variant=variant):
                args = inputs()
                if variant == "extra_field":
                    args[2]["authority"] = "VERIFIED"
                elif variant == "checkpoint_sequence":
                    args[2]["m12_checkpoint"]["sequence"] = 0
                else:
                    args[2]["retained_reconciliation_root"] = "0" * 64
                with self.assertRaises(ValueError):
                    payment.payment_wire_bindings(*args)

    def test_structurally_matching_signature_bytes_never_claim_verification(self):
        args = inputs()
        raw = bytearray.fromhex(args[3]["signed_arbitration"])
        raw[-1] ^= 1
        args[3]["signed_arbitration"] = raw.hex()
        operation = economics._native_hash(b"tx-id", raw)
        for name in ("historical_payment", "current_payment"):
            args[2][name]["operation"] = operation
        result = payment.payment_wire_bindings(*args)
        self.assertIs(result["signatures_verified"], False)
        self.assertIs(result["native_payment_verified"], False)
        self.assertIs(result["settlement_authorized"], False)
