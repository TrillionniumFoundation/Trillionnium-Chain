"""Closed physical recipes for the existing V2 logical objects.

These recipes do not authorize a transition. They reconstruct canonical bytes
already selected by the original TrialOwner and native checkpoint authority.
Only one predecessor and new content are stored; no cumulative reference list.
"""

from copy import deepcopy
from dataclasses import asdict

import useful_learning_gate as gate
from checkpoint_owner import EVENT_SCHEMA, OwnerPolicy, PERMISSIONS, SCHEMA, closed, decode_plan, roots
from checkpoint_transport import canonical, identity


DELTA_SCHEMA = "trajectory-useful-learning-physical-state-delta-v1"
VIEW_SCHEMA = "trajectory-useful-learning-physical-terminal-view-v1"
DELTA_SUFFIX = ".state-delta-v1"
VIEW_SUFFIX = ".terminal-view-v1"
MAX_HISTORY_NODES = 65_536
STATE_FIELDS = (
    "schema policy generation allocated_alpha_ppm study_count closed_studies "
    "exposure_roots current requests last_event"
)
DELTA_FIELDS = (
    "schema logical_root base_state_root event_root generation request_id operation "
    "allocated_alpha_ppm study_count exposure_additions closed_append current_delta"
)
VIEW_FIELDS = "schema logical_root base_state_root base_generation projection"
OPERATIONS = ("open_study", "reserve", "challenge", "finish", "abort", "close_study")


def _ordered_roots(value, maximum, reason):
    roots(value, maximum, reason)
    gate.require(value == sorted(value), reason)
    return value


def _pending(value, plan):
    closed(value, "trial proposal update_key groups training_roots calibration_roots", "physical pending fields")
    gate.integer(value["trial"], 1, plan.max_trials, "physical pending trial")
    closed(value["proposal"], "candidate_root update_digest root_work_id", "physical proposal fields")
    for item in value["proposal"].values():
        gate.root(item)
    gate.root(value["update_key"])
    for name in ("training_roots", "calibration_roots"):
        _ordered_roots(value[name], gate.MAX_EXPOSURE_ROOTS, "physical pending sources")
    groups = value["groups"]
    if groups is not None:
        gate.require(type(groups) is list and 1 <= len(groups) <= gate.MAX_GROUPS_PER_TRIAL,
                     "physical groups capacity")
        names = {s.name for s in plan.strata}
        for item in groups:
            closed(item, "group_root exposure_root stratum", "physical group fields")
            gate.root(item["group_root"])
            gate.root(item["exposure_root"])
            gate.require(item["stratum"] in names, "physical group stratum")
        gate.require(groups == sorted(groups, key=lambda item: item["group_root"]), "physical group order")


def validate_state(value):
    """Validate the original structural contract, not execution or utility."""
    closed(value, STATE_FIELDS, "physical owner state fields")
    gate.require(value["schema"] == SCHEMA, "physical owner state schema")
    closed(value["policy"], "owner_scope lifetime_alpha_ppm maximum_studies maximum_operations",
           "physical owner policy fields")
    policy = OwnerPolicy(**value["policy"])
    policy.validate()
    gate.integer(value["generation"], 0, policy.maximum_operations - 1, "physical generation")
    gate.integer(value["study_count"], 0, policy.maximum_studies, "physical study count")
    gate.integer(value["allocated_alpha_ppm"], 0, policy.lifetime_alpha_ppm, "physical allocated alpha")
    _ordered_roots(value["exposure_roots"], gate.MAX_EXPOSURE_ROOTS, "physical global exposure")
    history = value["closed_studies"]
    gate.require(type(history) is list and len(history) <= policy.maximum_studies, "physical closed studies")
    allocated = 0
    for ordinal, item in enumerate(history, 1):
        closed(item, "scope plan_digest terminal_object alpha_ppm", "physical closed study fields")
        gate.require(item["scope"] == policy.study_scope(ordinal), "physical closed study sequence")
        gate.root(item["plan_digest"])
        gate.root(item["terminal_object"])
        gate.integer(item["alpha_ppm"], 1, 100_000, "physical closed study alpha")
        allocated += item["alpha_ppm"]
    current = value["current"]
    if current is not None:
        closed(current, "plan gate_state", "physical current fields")
        plan = decode_plan(current["plan"])
        gate.require(plan.owner_study_scope == policy.study_scope(len(history) + 1),
                     "physical current study sequence")
        gate.require(type(current["gate_state"]) is dict, "physical gate state")
        gate.checked_state(plan, current["gate_state"], gate.digest(current["gate_state"]))
        gate.require(current["gate_state"]["exposure_roots"] == value["exposure_roots"],
                     "physical exposure binding")
        if current["gate_state"]["pending"] is not None:
            _pending(current["gate_state"]["pending"], plan)
        allocated += plan.total_alpha_ppm
    gate.require(allocated == value["allocated_alpha_ppm"], "physical allocation binding")
    gate.require(len(history) + int(current is not None) == value["study_count"], "physical study accounting")
    requests = value["requests"]
    gate.require(type(requests) is dict and len(requests) == value["generation"] + 1,
                 "physical request accounting")
    for key, item in requests.items():
        gate.root(key)
        gate.root(item)
    gate.root(value["last_event"])
    gate.require(value["last_event"] in requests.values(), "physical last event membership")
    canonical(value)
    return policy


def record_header(record, key, suffix):
    gate.root(key)
    if suffix == DELTA_SUFFIX:
        closed(record, DELTA_FIELDS, "physical delta fields")
        gate.require(record["schema"] == DELTA_SCHEMA, "physical delta schema")
        gate.integer(record["generation"], 1, MAX_HISTORY_NODES - 1, "physical delta generation")
        gate.root(record["event_root"])
        gate.root(record["request_id"])
        gate.require(record["operation"] in OPERATIONS, "physical delta operation")
        gate.integer(record["allocated_alpha_ppm"], 0, 100_000, "physical delta alpha")
        gate.integer(record["study_count"], 0, 1024, "physical delta studies")
        _ordered_roots(record["exposure_additions"], gate.MAX_EXPOSURE_ROOTS, "physical exposure additions")
        gate.require(type(record["closed_append"]) is list and len(record["closed_append"]) <= 1,
                     "physical closed append")
        gate.require(type(record["current_delta"]) is dict, "physical current delta")
    elif suffix == VIEW_SUFFIX:
        closed(record, VIEW_FIELDS, "physical terminal view fields")
        gate.require(record["schema"] == VIEW_SCHEMA and record["projection"] == "current",
                     "physical terminal view schema")
        gate.integer(record["base_generation"], 0, MAX_HISTORY_NODES - 1, "physical view generation")
    else:
        raise ValueError("unknown physical representation")
    gate.require(record["logical_root"] == key, "physical logical identity binding")
    gate.root(record["base_state_root"])
    gate.require(record["base_state_root"] != key, "physical self reference")
    return record["base_state_root"]


def _event(event, record):
    closed(event, "schema generation before_checkpoint before_state request request_digest result",
           "physical event fields")
    gate.require(event["schema"] == EVENT_SCHEMA and identity(event) == record["event_root"],
                 "physical event identity")
    gate.require(type(event["generation"]) is int and event["generation"] == record["generation"],
                 "physical event generation")
    gate.require(event["before_state"] == record["base_state_root"], "physical event predecessor")
    gate.root(event["before_checkpoint"])
    request = event["request"]
    closed(request, "request_id expected_checkpoint operation payload", "physical event request fields")
    gate.require(request["request_id"] == record["request_id"] and request["operation"] == record["operation"],
                 "physical event request binding")
    gate.require(request["expected_checkpoint"] == event["before_checkpoint"]
                 and identity(request) == event["request_digest"], "physical event expected binding")
    gate.require(type(request["payload"]) is dict, "physical event payload")
    result = event["result"]
    gate.require(type(result) is dict and all(result.get(name) is False for name in PERMISSIONS),
                 "physical event cannot grant authority")
    return request["payload"], result


def _append_only(before, after, maximum, reason):
    gate.require(type(before) is list and type(after) is list, reason)
    gate.require(after[:len(before)] == before and len(after) - len(before) <= maximum, reason)
    return deepcopy(after[len(before):])


def build_delta(before_key, before, event_key, event, after):
    validate_state(before)
    validate_state(after)
    gate.require(identity(before) == before_key and identity(event) == event_key, "physical builder input identity")
    gate.require(canonical(before["policy"]) == canonical(after["policy"]), "physical unchanged policy")
    operation = event["request"]["operation"]
    gate.require(operation in OPERATIONS, "physical builder operation")
    exposure = set(before["exposure_roots"])
    gate.require(exposure <= set(after["exposure_roots"]), "physical exposure removal")
    left, right = before["current"], after["current"]
    if operation == "open_study":
        gate.require(left is None and right is not None, "physical open shape")
        initial = deepcopy(right["gate_state"])
        initial.pop("exposure_roots")
        current = {"kind": "open", "plan": deepcopy(right["plan"]), "initial_gate": initial}
    elif operation == "close_study":
        gate.require(left is not None and right is None, "physical close shape")
        current = {"kind": "close"}
    else:
        gate.require(left is not None and right is not None
                     and canonical(left["plan"]) == canonical(right["plan"]), "physical retained plan")
        old, new = left["gate_state"], right["gate_state"]
        current = {
            "kind": "gate", "next_trial": new["next_trial"],
            "candidate_append": _append_only(old["candidate_roots"], new["candidate_roots"], 1, "candidate prefix"),
            "update_append": _append_only(old["update_keys"], new["update_keys"], 1, "update prefix"),
            "terminal_append": _append_only(old["terminal_digests"], new["terminal_digests"], 1, "terminal prefix"),
        }
        if operation == "reserve":
            current["pending_delta"] = {"kind": "replace", "value": deepcopy(new["pending"])}
        elif operation == "challenge":
            gate.require(old["pending"] is not None and new["pending"] is not None, "physical challenge shape")
            current["pending_delta"] = {"kind": "groups", "value": deepcopy(new["pending"]["groups"])}
        else:
            gate.require(new["pending"] is None, "physical terminal pending")
            current["pending_delta"] = {"kind": "clear"}
    record = {
        "schema": DELTA_SCHEMA, "logical_root": identity(after), "base_state_root": before_key,
        "event_root": event_key, "generation": after["generation"],
        "request_id": event["request"]["request_id"], "operation": operation,
        "allocated_alpha_ppm": after["allocated_alpha_ppm"], "study_count": after["study_count"],
        "exposure_additions": sorted(set(after["exposure_roots"]) - exposure),
        "closed_append": _append_only(before["closed_studies"], after["closed_studies"], 1, "closed study prefix"),
        "current_delta": current,
    }
    check = deepcopy(before)
    apply_delta_in_place(check, record, event)
    gate.require(canonical(check) == canonical(after), "physical recipe changes logical bytes")
    canonical(record)
    return record


def apply_delta_in_place(state, record, event):
    """Apply one fixed typed recipe to a private working state, validating its root."""
    key = record.get("logical_root")
    record_header(record, key, DELTA_SUFFIX)
    policy = validate_state(state)
    gate.require(identity(state) == record["base_state_root"], "physical base state identity")
    gate.require(state["generation"] + 1 == record["generation"], "physical predecessor generation")
    payload, result = _event(event, record)
    gate.require(record["request_id"] not in state["requests"], "physical repeated request")
    operation = record["operation"]
    additions = record["exposure_additions"]
    exposed = set(state["exposure_roots"])
    gate.require(not exposed.intersection(additions), "physical duplicate exposure addition")
    next_exposure = sorted(exposed.union(additions))
    gate.require(len(next_exposure) <= gate.MAX_EXPOSURE_ROOTS, "physical exposure capacity")
    change = record["current_delta"]
    current = state["current"]

    if operation == "open_study":
        closed(change, "kind plan initial_gate", "physical open fields")
        closed(payload, "plan", "physical open payload")
        gate.require(change["kind"] == "open" and current is None and not additions
                     and not record["closed_append"], "physical open boundary")
        gate.require(canonical(change["plan"]) == canonical(payload["plan"]), "physical open plan binding")
        plan = decode_plan(change["plan"])
        gate.require(plan.owner_study_scope == policy.study_scope(state["study_count"] + 1),
                     "physical open scope")
        initial = gate.initial_state(plan, next_exposure)
        without_exposure = dict(initial)
        without_exposure.pop("exposure_roots")
        gate.require(canonical(change["initial_gate"]) == canonical(without_exposure), "physical initial gate")
        gate.require(record["study_count"] == state["study_count"] + 1
                     and record["allocated_alpha_ppm"] == state["allocated_alpha_ppm"] + plan.total_alpha_ppm,
                     "physical open counters")
        state["current"] = {"plan": deepcopy(change["plan"]), "gate_state": initial}
    elif operation == "close_study":
        closed(change, "kind", "physical close fields")
        closed(payload, "plan_digest reason_evidence_root", "physical close payload")
        gate.root(payload["reason_evidence_root"])
        gate.require(change["kind"] == "close" and current is not None
                     and current["gate_state"]["pending"] is None and not additions, "physical close boundary")
        plan = decode_plan(current["plan"])
        gate.require(payload["plan_digest"] == gate.digest(plan), "physical close plan")
        terminal = identity(current)
        expected = {"scope": plan.owner_study_scope, "plan_digest": gate.digest(plan),
                    "terminal_object": terminal, "alpha_ppm": plan.total_alpha_ppm}
        gate.require(canonical(record["closed_append"]) == canonical([expected])
                     and result.get("terminal_object") == terminal, "physical terminal projection binding")
        gate.require(record["study_count"] == state["study_count"]
                     and record["allocated_alpha_ppm"] == state["allocated_alpha_ppm"], "physical close counters")
        state["current"] = None
    else:
        closed(change, "kind next_trial candidate_append update_append terminal_append pending_delta",
               "physical gate delta fields")
        gate.require(change["kind"] == "gate" and current is not None and not record["closed_append"],
                     "physical gate delta boundary")
        plan = decode_plan(current["plan"])
        gate.require(payload.get("plan_digest") == gate.digest(plan), "physical gate plan")
        old = current["gate_state"]
        gate.integer(change["next_trial"], 1, plan.max_trials + 1, "physical next trial")
        for field in ("candidate_append", "update_append", "terminal_append"):
            roots(change[field], 1, "physical gate append")
        gate.require(record["study_count"] == state["study_count"]
                     and record["allocated_alpha_ppm"] == state["allocated_alpha_ppm"], "physical gate counters")
        pending = change["pending_delta"]
        counts = tuple(len(change[name]) for name in ("candidate_append", "update_append", "terminal_append"))

        if operation == "reserve":
            closed(payload, "plan_digest proposal training_roots calibration_roots", "physical reserve payload")
            closed(pending, "kind value", "physical reserve pending")
            gate.require(pending["kind"] == "replace" and old["pending"] is None
                         and counts == (1, 1, 0) and change["next_trial"] == old["next_trial"] + 1,
                         "physical reserve delta")
            value = pending["value"]
            _pending(value, plan)
            expected_update = gate.digest([plan.family_root, plan.parent_root, payload["proposal"]["update_digest"]])
            gate.require(value["trial"] == old["next_trial"] and value["groups"] is None
                         and canonical(value["proposal"]) == canonical(payload["proposal"])
                         and value["update_key"] == expected_update
                         and change["candidate_append"] == [value["proposal"]["candidate_root"]]
                         and change["update_append"] == [expected_update], "physical reservation binding")
            for name in ("training_roots", "calibration_roots"):
                roots(payload[name], gate.MAX_EXPOSURE_ROOTS, "physical reserve known sources")
                gate.require(value[name] == sorted(payload[name]), "physical reserve source binding")
            known = set(value["training_roots"]).union(value["calibration_roots"])
            gate.require(set(additions) == known - exposed, "physical reserve exposure difference")
            old["pending"] = deepcopy(value)
        elif operation == "challenge":
            closed(payload, "plan_digest reservation_digest groups", "physical challenge payload")
            closed(pending, "kind value", "physical challenge pending")
            gate.require(pending["kind"] == "groups" and old["pending"] is not None
                         and old["pending"]["groups"] is None and counts == (0, 0, 0)
                         and change["next_trial"] == old["next_trial"], "physical challenge delta")
            gate.require(payload["reservation_digest"] == gate.digest(old["pending"]),
                         "physical reservation digest")
            gate.require(type(payload["groups"]) is list and len(payload["groups"]) <= gate.MAX_GROUPS_PER_TRIAL,
                         "physical challenge payload capacity")
            expected_groups = sorted(payload["groups"], key=lambda item: item["group_root"])
            gate.require(canonical(pending["value"]) == canonical(expected_groups), "physical challenge group binding")
            trial = deepcopy(old["pending"])
            trial["groups"] = deepcopy(pending["value"])
            _pending(trial, plan)
            new_roots = {item[name] for item in trial["groups"] for name in ("group_root", "exposure_root")}
            gate.require(set(additions) == new_roots - exposed, "physical challenge exposure difference")
            old["pending"]["groups"] = trial["groups"]
        else:
            closed(pending, "kind", "physical terminal pending fields")
            gate.require(pending["kind"] == "clear" and old["pending"] is not None and not additions
                         and counts == (0, 0, 1) and change["next_trial"] == old["next_trial"],
                         "physical terminal delta")
            digest_field = "challenge_digest" if operation == "finish" else "pending_digest"
            gate.require(payload.get(digest_field) == gate.digest(old["pending"]), "physical terminal pending binding")
            gate.require(type(result.get("gate_receipt")) is dict
                         and change["terminal_append"] == [gate.digest(result["gate_receipt"])],
                         "physical terminal receipt binding")
            old["pending"] = None

        old["candidate_roots"].extend(change["candidate_append"])
        old["update_keys"].extend(change["update_append"])
        old["terminal_digests"].extend(change["terminal_append"])
        old["next_trial"] = change["next_trial"]
        old["exposure_roots"] = list(next_exposure)

    state["closed_studies"].extend(deepcopy(record["closed_append"]))
    state["exposure_roots"] = next_exposure
    state["allocated_alpha_ppm"] = record["allocated_alpha_ppm"]
    state["study_count"] = record["study_count"]
    state["generation"] = record["generation"]
    state["last_event"] = record["event_root"]
    state["requests"][record["request_id"]] = record["event_root"]
    validate_state(state)
    gate.require(identity(state) == key, "reconstructed logical state differs")
    return state


def build_view(terminal, base_key, base):
    validate_state(base)
    gate.require(identity(base) == base_key and base["current"] is not None
                 and base["current"]["gate_state"]["pending"] is None, "physical terminal base")
    gate.require(canonical(terminal) == canonical(base["current"]), "physical terminal projection")
    record = {
        "schema": VIEW_SCHEMA, "logical_root": identity(terminal),
        "base_state_root": base_key, "base_generation": base["generation"], "projection": "current",
    }
    apply_view(base, record)
    canonical(record)
    return record


def apply_view(state, record):
    key = record.get("logical_root")
    record_header(record, key, VIEW_SUFFIX)
    validate_state(state)
    gate.require(identity(state) == record["base_state_root"]
                 and state["generation"] == record["base_generation"], "physical terminal base binding")
    gate.require(state["current"] is not None and state["current"]["gate_state"]["pending"] is None,
                 "physical terminal projection unavailable")
    terminal = deepcopy(state["current"])
    gate.require(identity(terminal) == key, "reconstructed terminal differs")
    return terminal
