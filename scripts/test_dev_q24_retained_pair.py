#!/usr/bin/env python3
"""Bounded synthetic Python controls; no native panel, model fit or permission."""
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import dev_hepta_head_owned as owned_head
import dev_native_head_evaluation as native
import dev_q24_retained_pair as q24
import dev_retained_panel_ledger as join
from dev_clustered_usefulness import MixtureEvidenceLedger, pair

ROOT = Path(__file__).resolve().parent.parent
Q = 1 << 24


def pin(value):
    return hashlib.sha256(value.encode()).hexdigest()


def source(prefix="one"):
    feature_contract = dict(schema=q24.FEATURES, input_recipe=q24.RECIPE,
                            input_width=2, action_rule=q24.ACTION_RULE,
                            semantic_pins={key: pin(key) for key in native.PINS})
    encoder = q24.identity_encoder(q24.sha(q24.wire(feature_contract)), 2)

    def head(generation, action_weights):
        value = dict(cell_id="compatible-synthetic-cell", generation=generation,
                     encoder_digest=encoder, head_digest="0" * 64,
                     input_width=2, action_width=2, action_ids=["read", "search"],
                     weights_q24=action_weights + [Q // 2, -Q // 4, 0, 0],
                     bias_q24=[0, 0, Q // 4, Q // 2], abstain_threshold_q24=Q // 2)
        value["head_digest"] = native.head_digest(value)
        return value

    rows = []
    for partition, features in [("future", [Q, 0]), ("retention", [0, Q])]:
        rows.append(dict(partition=partition, task_id=prefix + ":" + partition,
                         cluster_id=prefix + ":cluster:" + partition,
                         source_event_sha256=pin(prefix + ":event:" + partition),
                         outcome_receipt_sha256=pin(prefix + ":outcome:" + partition),
                         features_q24=features, feature_digest=native.feature_digest(features)))
    return dict(schema=q24.SOURCE, source_pair=dict(chain="a" * 40, hepta="b" * 40),
                feature_contract=feature_contract, parent=head(11, [Q, 0, 0, Q]),
                candidate=head(12, [0, Q, Q, 0]), rows=rows)


def prepare(value=None):
    raw = q24.wire(source() if value is None else value)
    return q24.prepare(raw, q24.sha(raw))


def changed_head(value, arm="candidate"):
    value[arm]["head_digest"] = native.head_digest(value[arm])
    return value


def spec(roots):
    return dict(cost_cap=pair(Fraction(1000)), cost_weight=pair(Fraction(1, 1000)),
                net_margin=pair(Fraction(0)), minimum_clusters=2, maximum_clusters=8,
                sampling_rule_sha256=pin("declared synthetic cluster rule"),
                complete_cost_rule_sha256=pin("declared synthetic complete cost rule"),
                members=[dict(root=str(root), external_complete_cost_bounds=None) for root in roots])


class CompatibleProjectionTests(unittest.TestCase):
    def test_exact_head_identity_all_parameter_rows_and_action_order_preserved(self):
        value = source()
        before = q24.wire(value)
        projection, artifacts = prepare(value)
        for arm in ("parent", "candidate"):
            exported = json.loads(artifacts[arm + ".json"])
            for key in ("cell_id", "generation", "input_width", "action_width",
                        "weights_q24", "bias_q24", "abstain_threshold_q24"):
                self.assertEqual(exported[key], value[arm][key])
            for key in ("encoder_digest", "head_digest"):
                self.assertEqual(bytes(exported[key]).hex(), value[arm][key])
        self.assertEqual(json.loads(artifacts["pair.json"])["candidate_ids"],
                         value["parent"]["action_ids"])
        self.assertEqual(projection["source"]["feature_contract"]["semantic_pins"],
                         value["feature_contract"]["semantic_pins"])
        self.assertEqual(q24.wire(value), before)
        self.assertTrue(projection["same_q24_head_identity"])
        self.assertFalse(projection["new_training"])
        for key in q24.FLAGS:
            self.assertIs(projection[key], False)

    def test_existing_signed_native_fixture_encoder_and_eleven_field_bindings(self):
        base = ROOT / "trillionnium/crates/trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1"
        contract = json.loads((base / "signed-contract.json").read_bytes())
        source_pin = bytes(contract["source_profile_digest"]).hex()
        for arm in ("parent", "candidate"):
            raw = (base / ("signed-" + arm + ".json")).read_bytes()
            head = json.loads(raw)
            self.assertEqual(q24.identity_encoder(source_pin, head["input_width"]),
                             bytes(head["encoder_digest"]).hex())
            self.assertEqual(q24.binding(head, q24.sha(raw), source_pin, contract["candidate_ids"]),
                             contract[arm + "_binding_digest"])

    def test_existing_owned_shape_validator_accepts_compatible_export(self):
        _, artifacts = prepare()
        inputs = {name.removesuffix(".json"): raw for name, raw in artifacts.items()}
        _, contract, parent, candidate, schedule = owned_head.no_label_shapes(inputs, native.owned)
        self.assertEqual(contract["profile"], q24.PAIR)
        self.assertEqual(parent["generation"] + 1, candidate["generation"])
        self.assertEqual(schedule, [("future", "one:future"), ("retention", "one:retention")])

    def test_arbitrary_encoder_refuses_even_with_valid_recomputed_head_digest(self):
        value = source()
        for arm in ("parent", "candidate"):
            value[arm]["encoder_digest"] = pin("different declared coordinates")
            changed_head(value, arm)
        with self.assertRaisesRegex(ValueError, "Q24_ENCODER_NOT_COMPATIBLE"):
            prepare(value)

    def test_changed_semantic_contract_cannot_silently_recontextualize(self):
        value = source()
        value["feature_contract"]["semantic_pins"]["normalization_digest"] = pin("different scale")
        with self.assertRaisesRegex(ValueError, "Q24_ENCODER_NOT_COMPATIBLE"):
            prepare(value)

    def test_auxiliary_weights_bias_and_threshold_are_frozen(self):
        for kind in ("weights", "bias", "threshold"):
            with self.subTest(kind=kind):
                value = source()
                if kind == "weights":
                    value["candidate"]["weights_q24"][4] += 1
                elif kind == "bias":
                    value["candidate"]["bias_q24"][3] += 1
                else:
                    value["candidate"]["abstain_threshold_q24"] += 1
                changed_head(value)
                with self.assertRaisesRegex(ValueError, "Q24_FROZEN_AUXILIARY"):
                    prepare(value)

    def test_action_order_and_consecutive_generation_cannot_drift(self):
        value = source()
        value["candidate"]["action_ids"].reverse()
        with self.assertRaisesRegex(ValueError, "Q24_PARENT_RELATION"):
            prepare(value)
        value = source()
        value["candidate"]["generation"] += 1
        changed_head(value)
        with self.assertRaisesRegex(ValueError, "Q24_GENERATION"):
            prepare(value)

    def test_labels_selection_and_recovered_reports_are_not_source_inputs(self):
        for field in ("expected_action_id", "prediction", "correct"):
            value = source()
            value["rows"][0][field] = "not-admitted"
            with self.subTest(field=field), self.assertRaises(ValueError):
                prepare(value)
        for schema in ("Selection", "Recovered", "trnm-native-head-learning-completion-v1"):
            value = source()
            value["schema"] = schema
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                prepare(value)

    def test_duplicate_observation_alias_and_transitive_partition_overlap_refuse(self):
        value = source()
        alias = copy.deepcopy(value["rows"][0])
        alias["task_id"] = "renamed"
        value["rows"].insert(1, alias)
        with self.assertRaisesRegex(ValueError, "Q24_DUPLICATE_OBSERVATION"):
            prepare(value)
        value = source()
        value["rows"][1]["outcome_receipt_sha256"] = value["rows"][0]["outcome_receipt_sha256"]
        with self.assertRaisesRegex(ValueError, "crosses future/retention"):
            prepare(value)

    def test_signed_coordinates_bounds_and_feature_digest_are_checked(self):
        value = source()
        value["rows"][0]["features_q24"] = [-Q // 2, Q]
        value["rows"][0]["feature_digest"] = native.feature_digest(value["rows"][0]["features_q24"])
        _, artifacts = prepare(value)
        self.assertEqual(json.loads(artifacts["pair.json"])["rows"][0]["input_q24"], [-Q // 2, Q])
        value["rows"][0]["features_q24"][0] = 8 * Q + 1
        with self.assertRaises(ValueError):
            prepare(value)
        value = source()
        value["rows"][0]["feature_digest"] = pin("wrong features")
        with self.assertRaisesRegex(ValueError, "Q24_FEATURE_DIGEST"):
            prepare(value)

    def test_first_maximum_and_threshold_boundary_are_not_changed_to_unique(self):
        value = source()
        for arm in ("parent", "candidate"):
            value[arm]["weights_q24"][:4] = [0, 0, 0, 0]
            changed_head(value, arm)
        projection, artifacts = prepare(value)
        self.assertEqual(projection["action_rule"], "argmax-lowest-unless-abstain-v1")
        self.assertEqual(json.loads(artifacts["pair.json"])["profile"], q24.PAIR)
        result = native.replay_query(value["parent"], value["rows"][0])
        self.assertEqual(result["action_logits_q24"], [0, 0])
        self.assertFalse(result["abstain"])
        value["feature_contract"]["action_rule"] = owned_head.UNIQUE_ACTION_RULE
        with self.assertRaisesRegex(ValueError, "Q24_FEATURE_RULE"):
            prepare(value)

    def test_wrong_pin_noncanonical_duplicate_keys_and_bound_refuse(self):
        raw = q24.wire(source())
        cases = [(raw, "0" * 64), (raw + b"\n", q24.sha(raw + b"\n")),
                 (b'{"schema":"a","schema":"b"}', q24.sha(b'{"schema":"a","schema":"b"}')),
                 (b"x" * (q24.MAX_BYTES + 1), q24.sha(b"x" * (q24.MAX_BYTES + 1)))]
        for data, digest in cases:
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                q24.prepare(data, digest)

    def test_create_only_private_cli_exports_no_labels_or_result(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            raw = q24.wire(source())
            source_path = root / "source.json"
            source_path.write_bytes(raw)
            output = root / "prepared"
            argv = [sys.executable, "-B", str(ROOT / "scripts/dev_q24_retained_pair.py"),
                    "prepare", "--source", str(source_path), "--source-sha256", q24.sha(raw),
                    "--output", str(output)]
            first = subprocess.run(argv, capture_output=True, timeout=15)
            self.assertEqual(first.returncode, 0, first.stderr.decode())
            self.assertEqual(set(path.name for path in output.iterdir()),
                             set(q24.ARTIFACTS) | {"PROJECTION.json"})
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o700)
            before = {path.name: path.read_bytes() for path in output.iterdir()}
            for path in output.iterdir():
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            second = subprocess.run(argv, capture_output=True, timeout=15)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(before, {path.name: path.read_bytes() for path in output.iterdir()})


class ProspectiveJoinTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.namespace = self.root / "risk"
        allocation = dict(schema=join.ALLOCATION_SCHEMA,
                          declared_owner_scope_sha256=pin("synthetic allocation declaration only"),
                          allocation_id_sha256=pin("unit allocation"), alpha=pair(Fraction(1, 40)))
        self.risk = join.create_mixture_namespace(self.namespace, allocation)
        self.spec = spec([self.root / "panel-one"])
        self.projection = prepare()[0]
        self.plan = q24.make_enrollment(self.spec, self.risk["namespace_sha256"], [self.projection])

    def tearDown(self):
        self.temp.cleanup()

    def checked(self, plan=None, *, expected_spec=None, risk=None):
        value = self.plan if plan is None else plan
        raw = q24.wire(value)
        return q24.checked_enrollment(raw, q24.sha(raw),
                                      self.spec if expected_spec is None else expected_spec,
                                      self.risk["namespace_sha256"] if risk is None else risk)

    def descriptor(self, member=None):
        member = self.plan["members"][0] if member is None else member
        commitment = dict(profile="trnm-hepta-head-retained-panel-owner-v1",
                          owner_id=list(bytes.fromhex(pin(member["root"]))),
                          context_sha256=list(bytes.fromhex(pin("synthetic context"))),
                          hidden_labels_commitment=list(bytes.fromhex(pin("no labels were read"))))
        return dict(root=member["root"], commitment=commitment,
                    member_sha256=join.commitment_id(commitment),
                    source_sha256={"inputs/" + name: digest for name, digest
                                   in member["projection"]["artifacts_sha256"].items()},
                    systems={arm: pin("synthetic system " + arm) for arm in ("parent", "candidate")})

    def budget(self):
        ledger = MixtureEvidenceLedger(Path(self.risk["ledger"]))
        try:
            return ledger.budget_observation()
        finally:
            ledger.close()

    def enroll_unit_metadata(self, run=None, plan=None, descriptor=None):
        """Only panel-status metadata is mocked; no live native/evidence result."""
        run = self.root / "run" if run is None else run
        value = self.plan if plan is None else plan
        descriptor = self.descriptor() if descriptor is None else descriptor
        raw = q24.wire(value)
        status = dict(commitment=descriptor["commitment"], phase="ready",
                      revoked=False, historical_result_sha256=None)
        with patch.object(join.sys, "platform", "linux"), \
             patch.object(join, "file_digest", return_value=pin("unit ELF metadata")), \
             patch.object(join, "describe", return_value=copy.deepcopy(descriptor)), \
             patch.object(join, "command", return_value=({"exit_code": 0}, status)) as command:
            result = join.enroll(Path(self.risk["ledger"]), run, self.root / "unused-native",
                                 pin("unit ELF metadata"), self.spec, mixture_root=self.namespace,
                                 prospective_raw=raw, prospective_sha256=q24.sha(raw))
            self.assertEqual(command.call_count, 1)
            self.assertEqual(command.call_args.args[2], "panel-status")
        return run, result

    def test_complete_plan_binds_original_spec_risk_and_projection(self):
        self.assertEqual(self.checked(), self.plan)
        self.assertEqual(self.plan["members"][0]["projection"], self.projection)
        self.assertEqual(self.budget()["allocated_candidates"], 0)
        for flag in q24.FLAGS:
            self.assertFalse(self.plan[flag])

    def test_cross_member_duplicate_observation_cannot_receive_extra_weight(self):
        second = copy.deepcopy(source())
        for row in second["rows"]:
            row["task_id"] = "alias:" + row["task_id"]
        proposals = [self.projection, prepare(second)[0]]
        value = spec([self.root / "a", self.root / "b"])
        with self.assertRaisesRegex(ValueError, "Q24_REUSED_BATCH_OBSERVATION"):
            q24.make_enrollment(value, self.risk["namespace_sha256"], proposals)

    def test_cross_member_transitive_partition_link_refuses(self):
        second = source("two")
        second["rows"][0]["outcome_receipt_sha256"] = source()["rows"][1]["outcome_receipt_sha256"]
        value = spec([self.root / "a", self.root / "b"])
        with self.assertRaisesRegex(ValueError, "crosses future/retention"):
            q24.make_enrollment(value, self.risk["namespace_sha256"],
                                 [self.projection, prepare(second)[0]])

    def test_mixed_candidate_or_declared_source_pair_refuses(self):
        for kind in ("weights", "source"):
            second = source("two")
            if kind == "weights":
                second["candidate"]["weights_q24"][0] += 1
                changed_head(second)
            else:
                second["source_pair"]["hepta"] = "c" * 40
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "Q24_MIXED_CANDIDATES"):
                q24.make_enrollment(spec([self.root / "a", self.root / "b"]),
                                     self.risk["namespace_sha256"],
                                     [self.projection, prepare(second)[0]])

    def test_changed_projection_plan_flags_and_member_order_refuse(self):
        mutations = [
            lambda value: value["members"][0]["projection"]["artifacts_sha256"].update(
                {"pair.json": pin("replacement")}),
            lambda value: value["members"][0]["projection"].update(same_q24_head_identity=False),
            lambda value: value.update(useful_work_authorized=True),
            lambda value: value["members"][0].update(root=str(self.root / "other")),
            lambda value: value.update(components=[]),
        ]
        for index, change in enumerate(mutations):
            value = copy.deepcopy(self.plan)
            change(value)
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.checked(value)

    def test_spec_cost_rule_or_risk_namespace_change_refuses(self):
        other = copy.deepcopy(self.spec)
        other["complete_cost_rule_sha256"] = pin("different complete costs")
        with self.assertRaisesRegex(ValueError, "Q24_ENROLLMENT_CHANGED"):
            self.checked(expected_spec=other)
        with self.assertRaisesRegex(ValueError, "Q24_ENROLLMENT_CHANGED"):
            self.checked(risk=pin("different risk namespace"))

    def test_every_actual_retained_input_pin_is_required_before_native_status(self):
        for name in q24.ARTIFACTS:
            descriptor = self.descriptor()
            descriptor["source_sha256"]["inputs/" + name] = pin("wrong input")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Q24_RETAINED_INPUT_CHANGED"):
                q24.match_descriptor(descriptor, self.plan["members"][0])
        descriptor = self.descriptor()
        descriptor["source_sha256"]["inputs/pair.json"] = pin("changed actual pair")
        raw = q24.wire(self.plan)
        with patch.object(join.sys, "platform", "linux"), \
             patch.object(join, "file_digest", return_value=pin("unit ELF metadata")), \
             patch.object(join, "describe", return_value=descriptor), \
             patch.object(join, "command") as command:
            with self.assertRaisesRegex(ValueError, "Q24_RETAINED_INPUT_CHANGED"):
                join.enroll(Path(self.risk["ledger"]), self.root / "refused",
                            self.root / "unused-native", pin("unit ELF metadata"), self.spec,
                            mixture_root=self.namespace, prospective_raw=raw,
                            prospective_sha256=q24.sha(raw))
            command.assert_not_called()
        self.assertEqual(self.budget()["allocated_candidates"], 0)

    def test_valid_enrollment_uses_original_ledger_and_cold_reopen_keeps_pending(self):
        run, result = self.enroll_unit_metadata()
        self.assertEqual(result["profile"], join.PROSPECTIVE_PROFILE)
        self.assertEqual(result["budget"]["allocated_candidates"], 1)
        owner = join.NativePanelJoin(run)
        try:
            observed = owner.status()
            self.assertEqual(observed["cluster_state"], "pending")
            self.assertEqual(observed["ledger"]["alpha"], pair(Fraction(1, 80)))
            self.assertEqual(observed["ledger"]["first_crossing"], None)
            self.assertFalse(observed["useful_work_authorized"])
            self.assertEqual(observed["budget"], self.budget())
        finally:
            owner.close()

    def test_recorded_intent_reopen_is_history_and_never_dispatches(self):
        run, _ = self.enroll_unit_metadata()
        join.save(run / "RUN_STARTED.json", {"synthetic_unit_control": True})
        owner = join.NativePanelJoin(run)
        try:
            with patch.object(join, "command") as command:
                result = owner.execute()
                command.assert_not_called()
            self.assertEqual(result["status"], "HISTORICAL_NO_NEW_EXECUTION")
            self.assertEqual(result["observation"]["ledger"]["closed_clusters"], 0)
            self.assertEqual(result["observation"]["budget"]["allocated_candidates"], 1)
        finally:
            owner.close()

    def test_new_manifest_cannot_drop_plan_or_switch_to_legacy_profile(self):
        run, _ = self.enroll_unit_metadata()
        path = run / "MANIFEST.json"
        original = json.loads(path.read_bytes())
        for kind in ("missing", "legacy", "changed"):
            value = copy.deepcopy(original)
            if kind == "missing":
                del value["prospective_enrollment"]
            elif kind == "legacy":
                value["profile"] = join.MIXTURE_PROFILE
            else:
                value["prospective_enrollment_sha256"] = pin("other plan")
            path.write_bytes(join.wire(value))
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                join.NativePanelJoin(run)
        path.write_bytes(join.wire(original))
        self.assertEqual(self.budget()["allocated_candidates"], 1)

    def test_partial_or_wrong_plan_pin_refuses_before_binary_or_status(self):
        raw = q24.wire(self.plan)
        with patch.object(join.sys, "platform", "linux"), \
             patch.object(join, "file_digest") as binary, patch.object(join, "command") as command:
            for expected in (None, pin("wrong plan")):
                with self.subTest(expected=expected), self.assertRaises(ValueError):
                    join.enroll(Path(self.risk["ledger"]), self.root / "refused",
                                self.root / "unused-native", pin("ELF"), self.spec,
                                mixture_root=self.namespace, prospective_raw=raw,
                                prospective_sha256=expected)
            binary.assert_not_called()
            command.assert_not_called()
        self.assertEqual(self.budget()["allocated_candidates"], 0)


if __name__ == "__main__":
    unittest.main()
