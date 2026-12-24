"""Synthetic facts/scores/meters test request binding, not model efficacy or metering."""
from copy import deepcopy
from dataclasses import asdict, replace
import unittest

import useful_learning_gate as gate
from checkpoint_transport import canonical
import hepta_g4_trial_record as record
import hepta_g4_trial_bridge as bridge


def pin(label):
    return gate.digest(["g4-bridge-structural-fixture", label])


def native_record():
    binding = {name: pin(name) for name in record.ROOT_FIELDS}
    known = sorted(pin("member/" + str(i)) for i in range(4))
    dataset = pin("dataset")
    binding.update(
        proposal_id="synthetic-g4", cell_id="synthetic-cell",
        parameter_scope="synthetic-scope-no-grant", anchor_generation=1, deployed_generation=3,
        candidate_generation=4, feature_ids=["x"], action_ids=["read", "abstain"],
        regularization_q24=str(1 << 24), snapshot_bytes="256", member_count=4,
        additional_members_vs_g3=1, new_authorization_count=1, source_dataset_digests=[dataset],
        required_training_roots=sorted(known + [dataset]), has_action_change=True,
        epoch="9007199254740993", captured_journal_sequence="9007199254740995",
        fit_cost=dict(numeric_elapsed_micros="7", validated_operation_elapsed_micros="500",
                      reserved_numeric_working_bytes=str(2 << 20)))
    observation = dict(checked_at_unix_seconds="50", journal_sequence=binding["captured_journal_sequence"],
                       journal_checkpoint=binding["captured_journal_checkpoint"], epoch=binding["epoch"],
                       head_digest=binding["deployed_head_digest"], namespace_digest=binding["namespace_digest"])
    return dict(schema=record.SCHEMA, binding=binding, observation=observation,
                authority={name: False for name in record.AUTHORITY_FIELDS})


class Fixture:
    def __init__(self, scope=None, native=None):
        self.record = deepcopy(native or native_record())
        self.raw = canonical(self.record)
        self.current = deepcopy(self.record)
        self.current["observation"]["journal_sequence"] = str(int(self.current["observation"]["journal_sequence"]) + 2)
        self.current["observation"]["journal_checkpoint"] = pin("later-inference-tail")
        self.current_raw = canonical(self.current)
        self.schema = dict(schema=bridge.MEASUREMENT_SCHEMA, fields={
            name: dict(unit=bridge.UNITS[name], phase=bridge.PHASES[name],
                       method_root=pin("method/" + name), coverage_root=pin("coverage/" + name))
            for name in gate.COST_FIELDS})
        b = self.record["binding"]
        self.plan = gate.Plan(
            scope or pin("study"), b["family_root"], bridge.study_semantics_root(b["semantics_root"], self.schema),
            b["parent_root"], (b["parent_root"], pin("frozen-strong-control")),
            (gate.Stratum("new", 0), gate.Stratum("retention", -250000)),
            50000, 32, 8, tuple((name, 1000) for name in gate.COST_FIELDS))
        self.inventory = dict(schema=bridge.EXPOSURE_SCHEMA, study_scope=self.plan.owner_study_scope,
                              collector_receipt_root=pin("collector"), complete=True,
                              training_roots=sorted(b["required_training_roots"] + [pin("other-training")]),
                              calibration_roots=[pin("known-calibration")])
        self.groups = tuple(gate.Group(pin(f"{s}/{i}/group"), pin(f"{s}/{i}/exposure"), s)
                            for s in ("new", "retention") for i in range(128))
        self.observations = [dict(group_root=g.group_root, candidate_loss_ppm=200000,
                                  reference_losses_ppm=[800000, 750000]) for g in self.groups]

    def reserve(self, work="work"):
        return bridge.prepare_reservation_payload(
            self.plan, self.raw, self.current_raw, self.inventory, self.schema, pin(work))

    def measurements(self, frozen):
        # Deliberately synthetic receipt/counter fixtures, NOT hardware measurements.
        return {name: dict(self.schema["fields"][name], value=100, receipt_root=pin("meter/" + name),
                           work_context_root=frozen["reserve_payload"]["proposal"]["root_work_id"])
                for name in gate.COST_FIELDS}

    def challenged(self, frozen):
        payload = frozen["reserve_payload"]
        state = gate.initial_state(self.plan)
        state = gate.reserve_trial(self.plan, state, gate.digest(state), gate.Proposal(**payload["proposal"]),
                                   payload["training_roots"], payload["calibration_roots"])
        state = gate.admit_challenge(self.plan, state, gate.digest(state), self.groups)
        return {"checkpoint": pin("synthetic-checkpoint"),
                "state": {"current": {"plan": asdict(self.plan), "gate_state": state}}}


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def test_reservation_freezes_schema_without_requiring_future_evaluation_costs(self):
        frozen = self.f.reserve()
        self.assertNotIn("costs", frozen["reserve_payload"])
        self.assertEqual(frozen["context"]["measurement_schema"], self.f.schema)
        old = deepcopy(frozen)
        self.f.inventory["training_roots"].clear()
        self.f.schema["fields"]["evaluation_cpu_ns"]["method_root"] = pin("mutated")
        self.assertEqual(frozen, old, "builder owns a frozen copy")

    def test_current_observation_is_required_and_all_immutable_binding_changes_refuse(self):
        with self.assertRaises(record.Unavailable):
            bridge.prepare_reservation_payload(self.f.plan, self.f.raw, None, self.f.inventory, self.f.schema, pin("w"))
        for name in ("snapshot_digest", "member_index_digest", "training_closure_frontier",
                     "deployed_manifest_digest", "artifact_storage_binding", "proposal_id"):
            changed = deepcopy(self.f.current)
            changed["binding"][name] = pin("changed/" + name)
            with self.subTest(field=name), self.assertRaises(ValueError):
                record.current_pair(self.f.raw, canonical(changed))

    def test_normal_inference_tail_can_advance_but_epoch_and_same_position_changes_refuse(self):
        record.current_pair(self.f.raw, self.f.current_raw)
        changed = deepcopy(self.f.current)
        changed["binding"]["epoch"] = changed["observation"]["epoch"] = "9007199254740994"
        with self.assertRaises(ValueError):
            record.current_pair(self.f.raw, canonical(changed))
        changed = deepcopy(self.f.record)
        changed["observation"]["journal_checkpoint"] = pin("other-tail")
        with self.assertRaises(ValueError):
            record.current_pair(self.f.raw, canonical(changed))

    def test_complete_known_exposure_and_separate_training_calibration_are_required(self):
        for field in ("required-member", "overlap", "incomplete"):
            inventory = deepcopy(self.f.inventory)
            if field == "required-member":
                inventory["training_roots"].remove(self.f.record["binding"]["required_training_roots"][0])
            elif field == "overlap":
                inventory["calibration_roots"] = [inventory["training_roots"][0]]
            else:
                inventory["complete"] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                bridge.prepare_reservation_payload(self.f.plan, self.f.raw, self.f.current_raw,
                                                   inventory, self.f.schema, pin("w"))
        with self.assertRaises(record.Unavailable):
            bridge.prepare_reservation_payload(self.f.plan, self.f.raw, self.f.current_raw,
                                               None, self.f.schema, pin("w"))

    def test_future_measurement_schema_and_actual_g3_comparison_parent_are_frozen(self):
        schema = deepcopy(self.f.schema)
        schema["fields"]["training_cpu_ns"]["unit"] = "wall_us"
        with self.assertRaises(ValueError):
            bridge.prepare_reservation_payload(self.f.plan, self.f.raw, self.f.current_raw,
                                               self.f.inventory, schema, pin("w"))
        wrong = replace(self.f.plan, parent_root=self.f.record["binding"]["anchor_head_digest"],
                        reference_roots=(self.f.record["binding"]["anchor_head_digest"],))
        with self.assertRaises(ValueError):
            bridge.prepare_reservation_payload(wrong, self.f.raw, self.f.current_raw,
                                               self.f.inventory, self.f.schema, pin("w"))

    def test_no_action_change_is_not_gain_from_a_new_generation_identity(self):
        self.f.record["binding"]["has_action_change"] = False
        self.f.current["binding"]["has_action_change"] = False
        self.assertNotEqual(self.f.record["binding"]["candidate_root"], self.f.record["binding"]["parent_root"])
        raw, current = canonical(self.f.record), canonical(self.f.current)
        record.read_record(raw)
        with self.assertRaisesRegex(record.Unavailable, "NoActionChange"):
            bridge.prepare_reservation_payload(self.f.plan, raw, current, self.f.inventory, self.f.schema, pin("w"))

    def test_finish_needs_every_actual_cost_and_receipt_without_zero_substitution(self):
        frozen = self.f.reserve()
        status = self.f.challenged(frozen)
        before = deepcopy(status)
        for missing in gate.COST_FIELDS:
            values = self.f.measurements(frozen)
            del values[missing]
            with self.subTest(missing=missing), self.assertRaises(record.Unavailable):
                bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, status,
                                              self.f.observations, values)
        for missing in (None, {}):
            with self.assertRaises(record.Unavailable):
                bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, status,
                                              self.f.observations, missing)
        self.assertEqual(status, before)

    def test_meter_contract_units_exact_context_and_bounded_integers_are_checked(self):
        frozen = self.f.reserve()
        status = self.f.challenged(frozen)
        changes = [("unit", "wall_us"), ("method_root", pin("other-method")),
                   ("coverage_root", pin("other-coverage")), ("work_context_root", pin("other-work")),
                   ("value", True), ("value", -1), ("value", 2**63), ("value", 1.5)]
        for key, value in changes:
            values = self.f.measurements(frozen)
            values["training_cpu_ns"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, status,
                                              self.f.observations, values)

    def test_finish_rejects_reference_arity_before_converting_any_values(self):
        frozen = self.f.reserve()
        status = self.f.challenged(frozen)
        before = deepcopy(status)
        expected = len(self.f.plan.reference_roots)
        for count in (0, expected - 1, expected + 1, expected + 1024):
            rows = deepcopy(self.f.observations)
            # Invalid objects make the validation order observable: a length
            # mismatch must refuse before attempting to inspect any member.
            rows[0]["reference_losses_ppm"] = [object()] * count
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, "^reference loss arity$"):
                bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, status,
                                              rows, self.f.measurements(frozen))
        self.assertEqual(status, before)

    def test_finish_uses_exact_challenged_state_and_retains_measurement_sidecar(self):
        frozen = self.f.reserve()
        status = self.f.challenged(frozen)
        values = self.f.measurements(frozen)
        result = bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, status,
                                               self.f.observations, values)
        self.assertEqual(result["expected_checkpoint"], status["checkpoint"])
        self.assertEqual(result["measurement_evidence"], values)
        self.assertTrue(all(value is False for value in result["authority"].values()))
        changed = deepcopy(status)
        changed["state"]["current"]["gate_state"]["pending"]["proposal"]["root_work_id"] = pin("other-work")
        with self.assertRaises(ValueError):
            bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, changed,
                                          self.f.observations, values)
        with self.assertRaises(record.Unavailable):
            bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, None,
                                          self.f.observations, values)

    def test_excess_real_reported_cost_remains_no_update_not_missing_or_gain(self):
        frozen = self.f.reserve()
        status = self.f.challenged(frozen)
        values = self.f.measurements(frozen)
        values["resident_bytes"]["value"] = 1001
        result = bridge.prepare_finish_payload(self.f.plan, frozen, self.f.current_raw, status,
                                               self.f.observations, values)
        state = status["state"]["current"]["gate_state"]
        rows = tuple(gate.Observation(x["group_root"], x["candidate_loss_ppm"], tuple(x["reference_losses_ppm"]))
                     for x in result["finish_payload"]["observations"])
        _, receipt = gate.finish_trial(self.f.plan, state, gate.digest(state), rows, result["finish_payload"]["costs"])
        self.assertEqual(receipt["decision"], "NoUpdate")

    def test_frozen_context_mutation_and_work_label_aliases_do_not_change_update_identity(self):
        first, alias = self.f.reserve("a"), self.f.reserve("b")
        self.assertNotEqual(first["reserve_payload"]["proposal"]["root_work_id"],
                            alias["reserve_payload"]["proposal"]["root_work_id"])
        self.assertEqual(first["reserve_payload"]["proposal"]["update_digest"],
                         alias["reserve_payload"]["proposal"]["update_digest"])
        changed = deepcopy(first)
        changed["context"]["measurement_schema"]["fields"]["serving_p95_ns"]["coverage_root"] = pin("other")
        with self.assertRaises(ValueError):
            bridge.prepare_finish_payload(self.f.plan, changed, self.f.current_raw, self.f.challenged(first),
                                          self.f.observations, self.f.measurements(first))

    def test_wire_rejects_duplicate_keys_numeric_u64_and_any_authority_escalation(self):
        self.assertEqual(record.read_record(self.f.raw)["binding"]["epoch"], "9007199254740993")
        duplicate = self.f.raw.replace(b'"schema":', b'"schema":"duplicate","schema":', 1)
        with self.assertRaises(ValueError):
            record.read_record(duplicate)
        for kind in ("numeric-u64", "authority"):
            changed = deepcopy(self.f.record)
            if kind == "numeric-u64":
                changed["binding"]["epoch"] = 9007199254740993
            else:
                changed["authority"]["adoption_authorized"] = True
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                record.read_record(canonical(changed))


if __name__ == "__main__":
    unittest.main()
