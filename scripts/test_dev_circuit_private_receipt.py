"""Regression controls for local verification output, not native payment authority."""
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

import dev_circuit_evaluation as evaluation


class PrivateReceiptTests(unittest.TestCase):
    def receipt(self):
        return dict(task="01" * 32, output="02" * 32, result="03" * 32,
                    measurement_receipt="04" * 32, payment_operation="05" * 32,
                    development_units=2000, checked_evaluation_files=5)

    def write_capture(self, root, task, *, changed_reference=None):
        # Deliberately synthetic local capture with all original byte bindings;
        # it does NOT authenticate a native ledger or payment.
        from cell_learning_business_economics import _native_hash
        record = evaluation.record
        digest = evaluation.digest
        sha = evaluation.sha
        (root / "evaluation").mkdir()
        source = record(root / "SOURCE.json", [])
        model_schema = "hepta.frozen-circuit-bundle.v1"
        freeze = dict(schema="hepta.paired-cold.freeze.v1",
                      parent={"schema": model_schema, "fixture": "parent"},
                      candidate={"schema": model_schema, "fixture": "candidate"},
                      retention=[{"task": {"verifier": {"parameters": {"expected": True}}}}],
                      timeout_seconds=12)
        freeze_file = record(root / "FROZEN.json", freeze)
        submitted = dict(json.loads(evaluation.canonical(freeze)),
                         schema="hepta.paired-cold.request.v1", future=[{"fixture": "unseen"}])
        if changed_reference is not None:
            submitted["retention"][0]["task"]["verifier"]["parameters"]["expected"] = changed_reference
        record(root / "evaluation/REQUEST.json", submitted)
        result_file = record(root / "evaluation/RESULT.json", {"fixture": True})
        pins = dict(request=digest(submitted), candidate=digest(submitted["candidate"]), freeze=digest(freeze))
        delivery_schema = "trnm-isolated-circuit-evaluation-delivery-v1"
        request = record(root / "ADMISSION.json", dict(schema="trnm-isolated-circuit-evaluation-request-v1",
            output_schema=delivery_schema, source_listing_sha256=source, freeze_file_sha256=freeze_file,
            pins=pins, parent=digest(submitted["parent"])))
        terms = dict(request=list(bytes.fromhex(request)), model=list(bytes.fromhex(pins["candidate"])),
                     input=list(bytes.fromhex(pins["request"])), budget=2000)
        reservation = record(root / "RESERVATION.json", dict(terms=terms, request=request, task=task, reserved_units=2000))
        charge = record(root / "COST.json", dict(cpu_ns=17))
        files = {p.name: sha(p.read_bytes()) for p in (root / "evaluation").iterdir()}
        output = record(root / "DELIVERY.json", dict(schema=delivery_schema, request=request, task=task,
            reservation_sha256=reservation, model=pins["candidate"], paired_request=pins["request"],
            result_sha256=result_file, cost_sha256=charge, raw_evaluation_files=files))
        delivery, arbitration = bytes([1]), bytes([2])
        record(root / "SIGNED_EFFECTS.json", dict(signed_delivery=delivery.hex(), signed_arbitration=arbitration.hex()))
        payment = dict(operation=_native_hash(b"tx-id", arbitration), subject=output,
                       beneficiary_credit=2000, gross_escrow_debit=2000)
        record(root / "CURRENT.json", dict(schema="pon-native-task-operation-current-v3",
            original_full_contract=dict(terms=terms), task=task, output=output, target_receipt_commitment=result_file,
            declared_costs=dict(measurement_receipt=charge, evaluation_units=17),
            original_delivery_operation=_native_hash(b"tx-id", delivery), current_payment=payment,
            native_status="settled", remaining_native_escrow=0, current_branch_payment_membership=True,
            actual_consumer_use_verified=False, learning_improvement_bonus=False, chainwork_awarded=0))

    def test_original_verify_real_file_graph_accepts_digest_but_not_arbitrary_label(self):
        for task in ("01" * 32, "private raw text in a perfectly cross-bound capture"):
            with self.subTest(task=task), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.write_capture(root, task)
                if len(task) == 64:
                    self.assertEqual(evaluation.verify(root)["task"], task)
                else:
                    with self.assertRaisesRegex(ValueError, "invalid verification receipt digest"):
                        evaluation.verify(root)
                    with contextlib.redirect_stdout(io.StringIO()) as stdout, self.assertRaises(ValueError):
                        evaluation.verify_cli(root)
                    self.assertEqual(stdout.getvalue(), "")

    def test_rehashed_legacy_capture_must_replay_frozen_relation(self):
        # Every request, reservation, delivery, raw-file and native-shaped
        # commitment is recomputed; none authorizes different frozen semantics.
        for changed in (1, "different answer"):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.write_capture(root, "01" * 32, changed_reference=changed)
                with contextlib.redirect_stdout(io.StringIO()) as stdout, self.assertRaisesRegex(
                        ValueError, "frozen evaluation fields changed"):
                    evaluation.verify_cli(root)
                self.assertEqual(stdout.getvalue(), "")

    def test_public_protocol_projection(self):
        receipt = self.receipt()
        self.assertEqual(evaluation.verification_projection(**receipt), receipt)
        for field in receipt:
            for value in ("private raw text", True, -1, None, []):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        evaluation.verification_projection(**dict(receipt, **{field: value}))
        with self.assertRaises(ValueError):
            evaluation.verification_projection(**dict(receipt, private="unexpected"))

    def test_cli_stdout_reveals_no_commitments_or_amounts(self):
        with patch.object(evaluation, "verify", return_value=self.receipt()), contextlib.redirect_stdout(io.StringIO()) as stdout:
            evaluation.verify_cli(Path("unused"))
        self.assertEqual(json.loads(stdout.getvalue()), {"status": "CONSISTENT_DEVELOPMENT_CAPTURE"})
        self.assertNotIn(self.receipt()["task"], stdout.getvalue())
        self.assertNotIn("2000", stdout.getvalue())

    def test_explicit_private_receipt_is_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "receipt.json"
            with patch.object(evaluation, "verify", return_value=self.receipt()), contextlib.redirect_stdout(io.StringIO()):
                evaluation.verify_cli(Path("unused"), output)
                self.assertEqual(json.loads(output.read_bytes()), self.receipt())
                self.assertEqual(stat.S_IMODE(output.stat().st_mode) & 0o077, 0)
                with self.assertRaises(FileExistsError):
                    evaluation.verify_cli(Path("unused"), output)
                link = Path(tmp) / "link"
                os.symlink(output, link)
                with self.assertRaises(FileExistsError):
                    evaluation.verify_cli(Path("unused"), link)
                self.assertEqual(json.loads(output.read_bytes()), self.receipt())


if __name__ == "__main__":
    unittest.main()
