"""Prepare bounded research trial requests; never execute, adopt, pay or sign.

Reservation freezes caps and measurement definitions, not future measurements.
Finish requires a complete reported actual-meter bundle. This module validates
bindings and units, not physical-meter authenticity or statistical independence.
The real TrialOwner must commit/read back reserve and challenge before disclosure.
"""
from copy import deepcopy
import useful_learning_gate as gate
from checkpoint_transport import canonical
from hepta_g4_trial_record import Unavailable, closed, current_pair, roots

SCHEMA = "hepta.g4-readout-trial-request.v1"
MEASUREMENT_SCHEMA = SCHEMA + "/measurement-schema"
EXPOSURE_SCHEMA = SCHEMA + "/exposure-inventory"
UNITS = dict(zip(gate.COST_FIELDS, ("cpu_ns", "cpu_ns", "wall_ns", "bytes", "bytes", "byte_seconds")))
PHASES = dict(zip(gate.COST_FIELDS, ("training", "evaluation", "serving", "transfer", "resident", "retention")))


def checked_measurement_schema(schema):
    if schema is None:
        raise Unavailable("frozen measurement schema unavailable")
    closed(schema, ("schema", "fields"), "measurement schema fields")
    gate.require(schema["schema"] == MEASUREMENT_SCHEMA, "measurement schema profile")
    closed(schema["fields"], gate.COST_FIELDS, "complete measurement definitions")
    for name in gate.COST_FIELDS:
        field = schema["fields"][name]
        closed(field, ("unit", "phase", "method_root", "coverage_root"), "measurement definition")
        gate.require(field["unit"] == UNITS[name] and field["phase"] == PHASES[name],
                     "explicit measurement unit/phase")
        gate.root(field["method_root"])
        gate.root(field["coverage_root"])
    return deepcopy(schema)


def study_semantics_root(native_semantics_root, measurement_schema):
    gate.root(native_semantics_root)
    schema = checked_measurement_schema(measurement_schema)
    return gate.digest([SCHEMA + "/study-semantics", native_semantics_root, schema])


def checked_inventory(inventory, plan, binding):
    if inventory is None:
        raise Unavailable("complete collector exposure inventory unavailable")
    closed(inventory, ("schema", "study_scope", "collector_receipt_root", "complete",
                       "training_roots", "calibration_roots"), "exposure inventory fields")
    gate.require(inventory["schema"] == EXPOSURE_SCHEMA, "exposure inventory schema")
    gate.require(inventory["study_scope"] == plan.owner_study_scope, "exposure inventory study")
    gate.root(inventory["collector_receipt_root"])
    gate.require(inventory["complete"] is True, "collector must declare complete known exposure")
    training = roots(inventory["training_roots"], gate.MAX_EXPOSURE_ROOTS, "training inventory")
    calibration = roots(inventory["calibration_roots"], gate.MAX_EXPOSURE_ROOTS, "calibration inventory")
    gate.require(set(binding["required_training_roots"]) <= training, "missing native training exposure")
    gate.require(not training & calibration, "training/calibration exposure overlap")
    gate.require(len(training | calibration) <= gate.MAX_EXPOSURE_ROOTS, "exposure capacity")
    return deepcopy(inventory)


def prepare_reservation_payload(plan, candidate_record, current_record, exposure_inventory,
                                measurement_schema, caller_work_id):
    """No future evaluation/serving cost is accepted or required at reservation.

    Context is a local sidecar, not a new owner. Its complete content is bound by
    proposal.root_work_id. Retain it for exact retry; never allocate a fresh ID
    after unknown CAS. The pure builder reserves no physical storage capacity.
    """
    plan.validate()
    original, _ = current_pair(candidate_record, current_record)
    binding = original["binding"]
    if not binding["has_action_change"]:
        raise Unavailable("NoActionChange: keep moments; no gain trial or adoption is implied")
    schema = checked_measurement_schema(measurement_schema)
    gate.require(plan.family_root == binding["family_root"], "trial readout family")
    gate.require(plan.parent_root == binding["parent_root"], "actual g3 comparison parent")
    gate.require(plan.semantics_root == study_semantics_root(binding["semantics_root"], schema),
                 "frozen readout/measurement semantics")
    inventory = checked_inventory(exposure_inventory, plan, binding)
    gate.root(caller_work_id)
    context = dict(schema=SCHEMA + "/frozen-context", plan_digest=gate.digest(plan),
                   caller_work_id=caller_work_id, candidate=original,
                   exposure_inventory=inventory, measurement_schema=schema)
    # Existing object ceiling is not credit against remaining WAL bytes/files.
    canonical(context)
    proposal = dict(candidate_root=binding["candidate_root"], update_digest=binding["update_digest"],
                    root_work_id=gate.digest([SCHEMA + "/context", context]))
    payload = dict(plan_digest=gate.digest(plan), proposal=proposal,
                   training_roots=inventory["training_roots"], calibration_roots=inventory["calibration_roots"])
    return dict(context=deepcopy(context), reserve_payload=deepcopy(payload))


def measured_costs(schema, measurements, work_context_root):
    """All six actual-meter reports are required; missing is never zero."""
    if measurements is None:
        raise Unavailable("actual resource measurements unavailable")
    if type(measurements) is not dict or set(measurements) != set(gate.COST_FIELDS):
        raise Unavailable("complete six-field actual resource measurements unavailable")
    costs = {}
    for name in gate.COST_FIELDS:
        measurement = measurements[name]
        if type(measurement) is not dict or measurement.get("receipt_root") is None:
            raise Unavailable("actual measurement receipt unavailable: " + name)
        closed(measurement, ("value", "unit", "phase", "method_root", "coverage_root", "receipt_root", "work_context_root"),
               "measured resource fields")
        for key, value in schema["fields"][name].items():
            gate.require(measurement[key] == value, "measured resource contract changed: " + name)
        gate.root(measurement["receipt_root"])
        gate.require(measurement["work_context_root"] == work_context_root,
                     "measurement belongs to a different frozen work context")
        gate.integer(measurement["value"], 0, 2**63 - 1, "actual measured resource integer")
        costs[name] = measurement["value"]
    return costs


def prepare_finish_payload(plan, frozen, current_record, owner_status, observations, measurements):
    """Prepare finish against the exact current challenged owner state.

    owner_status must be freshly read from the actual TrialOwner.status(). Apply
    still performs its own native CAS/readback. This parser cannot authenticate a
    received status dict, and a builder result is not a committed result.
    """
    closed(frozen, ("context", "reserve_payload"), "frozen trial fields")
    context = frozen["context"]
    closed(context, ("schema", "plan_digest", "caller_work_id", "candidate",
                     "exposure_inventory", "measurement_schema"), "frozen context fields")
    gate.require(context["schema"] == SCHEMA + "/frozen-context"
                 and context["plan_digest"] == gate.digest(plan), "frozen context plan")
    rebuilt = prepare_reservation_payload(
        plan, canonical(context["candidate"]), current_record, context["exposure_inventory"],
        context["measurement_schema"], context["caller_work_id"])
    gate.require(rebuilt == frozen, "frozen trial context changed")
    if owner_status is None:
        raise Unavailable("actual current TrialOwner status unavailable")
    closed(owner_status, ("checkpoint", "state"), "TrialOwner status fields")
    gate.root(owner_status["checkpoint"])
    canonical(owner_status)
    state = owner_status["state"]
    gate.require(type(state) is dict and type(state.get("current")) is dict, "current study required")
    current = state["current"]
    gate.require(gate.digest(current.get("plan")) == gate.digest(plan), "current owner plan changed")
    gate_state = current.get("gate_state")
    gate.require(type(gate_state) is dict, "current gate state required")
    pending = gate_state.get("pending")
    gate.require(type(pending) is dict and pending.get("groups") is not None, "committed challenge required")
    gate.require(pending.get("proposal") == frozen["reserve_payload"]["proposal"], "challenged proposal changed")
    costs = measured_costs(context["measurement_schema"], measurements,
                           frozen["reserve_payload"]["proposal"]["root_work_id"])
    rows = []
    gate.require(type(observations) in (list, tuple) and len(observations) <= gate.MAX_GROUPS_PER_TRIAL,
                 "bounded complete observation list")
    for item in observations:
        closed(item, ("group_root", "candidate_loss_ppm", "reference_losses_ppm"), "observation fields")
        gate.root(item["group_root"])
        gate.integer(item["candidate_loss_ppm"], 0, gate.SCALE, "candidate loss")
        gate.require(type(item["reference_losses_ppm"]) is list, "reference loss list")
        gate.require(len(item["reference_losses_ppm"]) == len(plan.reference_roots),
                     "reference loss arity")
        for value in item["reference_losses_ppm"]:
            gate.integer(value, 0, gate.SCALE, "reference loss")
        rows.append(gate.Observation(item["group_root"], item["candidate_loss_ppm"],
                                     tuple(item["reference_losses_ppm"])))
    # Validate unchanged pure-gate rules, but discard the uncommitted transition.
    gate.finish_trial(plan, gate_state, gate.digest(gate_state), tuple(rows), costs)
    payload = dict(plan_digest=gate.digest(plan), challenge_digest=gate.digest(pending),
                   observations=deepcopy(list(observations)), costs=costs)
    # The request ID binds the retained measurement sidecar, including its exact
    # frozen work context. Native CAS still cannot authenticate physical meters.
    request_id = gate.digest([SCHEMA + "/finish-request", payload, measurements])
    return dict(request_id=request_id, expected_checkpoint=owner_status["checkpoint"], finish_payload=payload,
                measurement_evidence=deepcopy(measurements),
                authority=dict(execution_authenticated=False, independence_authenticated=False,
                               reward_authorized=False, consensus_work_admitted=False,
                               production_activation=False))
