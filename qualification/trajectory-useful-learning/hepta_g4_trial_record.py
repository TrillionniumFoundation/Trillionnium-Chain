"""Strict bounded decoding of native g4 trial facts, never an authority verifier.

The independent current_record argument must come from a fresh call to the real
Hepta owner, through the caller's established trusted boundary. Received JSON,
timestamps and digest equality cannot establish that boundary or grant export.
"""
from copy import deepcopy
import useful_learning_gate as gate
from checkpoint_transport import decode

SCHEMA = "hepta.g4-readout-trial-binding.v1"
MAX_RECORD_BYTES = 8 * 1024 * 1024
AUTHORITY_FIELDS = (
    "source_export_authorized", "execution_authorized", "adoption_authorized",
    "settlement_authorized", "consensus_work_admitted", "production_activation",
)
ROOT_FIELDS = (
    "family_root semantics_root parent_root candidate_root update_digest target_digest "
    "anchor_head_digest deployed_head_digest candidate_head_digest genesis_manifest_digest "
    "original_parent_manifest_digest deployed_manifest_digest encoder_digest feature_schema_digest "
    "normalization_digest action_schema_digest snapshot_digest member_index_digest "
    "inherited_g3_training_closure training_closure_frontier namespace_digest file_pair_digest "
    "ledger_identity_digest selector_trust_digest artifact_trust_digest artifact_storage_binding "
    "captured_journal_checkpoint journal_binding_digest"
).split()
DECIMAL_FIELDS = ("regularization_q24", "snapshot_bytes", "epoch", "captured_journal_sequence")
FIT_COST_FIELDS = (
    "numeric_elapsed_micros", "validated_operation_elapsed_micros",
    "reserved_numeric_working_bytes",
)
BINDING_FIELDS = set(ROOT_FIELDS) | set(DECIMAL_FIELDS) | {
    "proposal_id", "cell_id", "parameter_scope", "anchor_generation",
    "deployed_generation", "candidate_generation", "feature_ids", "action_ids",
    "member_count", "additional_members_vs_g3", "new_authorization_count",
    "source_dataset_digests", "required_training_roots", "has_action_change", "fit_cost",
}


class Unavailable(ValueError):
    """A required actual-owner observation, inventory or measurement is absent."""


def closed(value, fields, reason):
    gate.require(type(value) is dict and set(value) == set(fields), reason)


def decimal(value, reason, minimum=0):
    gate.require(type(value) is str and 1 <= len(value) <= 20, reason)
    gate.require(value.isascii() and value.isdecimal(), reason)
    integer = int(value)
    gate.require(str(integer) == value and minimum <= integer <= 2**64 - 1, reason)
    return integer


def roots(value, maximum, reason):
    gate.require(type(value) is list and len(value) <= maximum, reason)
    for item in value:
        gate.root(item)
    gate.require(value == sorted(set(value)), reason)
    return set(value)


def names(value, minimum, maximum, reason):
    gate.require(type(value) is list and minimum <= len(value) <= maximum, reason)
    gate.require(all(type(x) is str and 1 <= len(x.encode("utf-8")) <= 256 for x in value), reason)
    gate.require(len(set(value)) == len(value), reason)


def read_record(raw):
    gate.require(type(raw) is bytes and len(raw) <= MAX_RECORD_BYTES, "bounded native record bytes")
    record = decode(raw)
    closed(record, ("schema", "binding", "observation", "authority"), "native record fields")
    gate.require(record["schema"] == SCHEMA, "native record schema")
    binding = record["binding"]
    closed(binding, BINDING_FIELDS, "native binding fields")
    for key in ROOT_FIELDS:
        gate.root(binding[key])
    for key in DECIMAL_FIELDS:
        decimal(binding[key], "native decimal " + key, 1 if key in ("regularization_q24", "snapshot_bytes") else 0)
    for key in ("proposal_id", "cell_id", "parameter_scope"):
        value = binding[key]
        gate.require(type(value) is str and 1 <= len(value.encode("utf-8")) <= 256, "native text " + key)
    for key, expected in (("anchor_generation", 1), ("deployed_generation", 3), ("candidate_generation", 4)):
        gate.require(type(binding[key]) is int and binding[key] == expected, "native generations")
    names(binding["feature_ids"], 1, 64, "ordered input features")
    names(binding["action_ids"], 1, 16, "ordered actions")
    gate.integer(binding["member_count"], 1, 65536, "complete member count")
    gate.integer(binding["additional_members_vs_g3"], 0, binding["member_count"], "additional member count")
    gate.integer(binding["new_authorization_count"], 1, 64, "authorization count")
    datasets = roots(binding["source_dataset_digests"], 64, "native source datasets")
    required = roots(binding["required_training_roots"], gate.MAX_EXPOSURE_ROOTS, "complete native training roots")
    gate.require(bool(datasets) and datasets <= required and len(required) >= binding["member_count"],
                 "native known training coverage")
    gate.require(type(binding["has_action_change"]) is bool, "explicit parameter change")
    cost = binding["fit_cost"]
    closed(cost, FIT_COST_FIELDS, "native fit wall/reservation fields")
    for key in FIT_COST_FIELDS:
        decimal(cost[key], "native fit cost " + key)
    gate.require(int(cost["numeric_elapsed_micros"]) <= int(cost["validated_operation_elapsed_micros"]),
                 "nested fit wall timing")
    gate.require(int(cost["reserved_numeric_working_bytes"]) == 2 << 20, "fixed backing reservation")
    observation = record["observation"]
    closed(observation, ("checked_at_unix_seconds", "journal_sequence", "journal_checkpoint",
                         "epoch", "head_digest", "namespace_digest"), "native observation fields")
    for key in ("checked_at_unix_seconds", "journal_sequence", "epoch"):
        decimal(observation[key], "native observation " + key)
    for key in ("journal_checkpoint", "head_digest", "namespace_digest"):
        gate.root(observation[key])
    gate.require(observation["epoch"] == binding["epoch"]
                 and observation["head_digest"] == binding["deployed_head_digest"]
                 and observation["namespace_digest"] == binding["namespace_digest"], "native observation model")
    sequence, captured = int(observation["journal_sequence"]), int(binding["captured_journal_sequence"])
    gate.require(sequence >= captured, "native captured prefix order")
    if sequence == captured:
        gate.require(observation["journal_checkpoint"] == binding["captured_journal_checkpoint"],
                     "native captured checkpoint")
    closed(record["authority"], AUTHORITY_FIELDS, "native authority fields")
    gate.require(all(value is False for value in record["authority"].values()), "record cannot grant authority")
    return deepcopy(record)


def current_pair(candidate_record, current_record):
    if current_record is None:
        raise Unavailable("actual current native owner observation unavailable")
    original, current = read_record(candidate_record), read_record(current_record)
    gate.require(original["binding"] == current["binding"], "current native binding changed")
    before, after = original["observation"], current["observation"]
    gate.require(int(after["checked_at_unix_seconds"]) >= int(before["checked_at_unix_seconds"]),
                 "current observation time regressed")
    gate.require(int(after["journal_sequence"]) >= int(before["journal_sequence"]),
                 "current journal tail regressed")
    if after["journal_sequence"] == before["journal_sequence"]:
        gate.require(after["journal_checkpoint"] == before["journal_checkpoint"], "same tail changed")
    return original, current
