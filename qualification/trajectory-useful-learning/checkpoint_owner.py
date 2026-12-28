"""Durable qualification transitions over the existing native checkpoint owner.

This adapter is the sole application writer for one externally pinned scope.
Its immutable objects are evidence, not a second authority. It does not select
models, authenticate executions, grant disclosure rights, or authorize payment.
"""

from copy import deepcopy
from dataclasses import asdict, dataclass, fields

import useful_learning_gate as gate
from checkpoint_transport import (
    CheckpointError, CompareFailed, ZERO, canonical, checkpoint_bytes,
    decode, decode_checkpoint, identity,
)


SCHEMA = "trajectory-useful-learning-durable-owner-v2"
EVENT_SCHEMA = SCHEMA + "/event"
COMPLETION_SCHEMA = SCHEMA + "/reserved-cancel-close-v1"
PERMISSIONS = {
    "execution_authenticated": False, "independence_authenticated": False,
    "disclosure_authorized": False, "reward_authorized": False,
    "consensus_work_admitted": False, "production_activation": False,
}


def closed(value, keys, reason):
    gate.require(type(value) is dict and set(value) == set(keys.split()), reason)


def roots(values, maximum, reason):
    gate.require(type(values) is list and len(values) <= maximum, reason)
    for value in values:
        gate.root(value)
    gate.require(len(set(values)) == len(values), reason)
    return values


@dataclass(frozen=True)
class OwnerPolicy:
    owner_scope: str
    lifetime_alpha_ppm: int
    maximum_studies: int = 128
    maximum_operations: int = 4096

    def validate(self):
        gate.root(self.owner_scope)
        gate.integer(self.lifetime_alpha_ppm, 1, 100_000, "lifetime alpha")
        gate.integer(self.maximum_studies, 1, 1024, "study capacity")
        gate.integer(self.maximum_operations, 1, 65_536, "operation capacity")

    @property
    def root(self):
        self.validate()
        return identity(asdict(self))

    def study_scope(self, ordinal):
        gate.integer(ordinal, 1, self.maximum_studies, "study ordinal")
        return identity([SCHEMA, self.owner_scope, "study", ordinal])


def decode_plan(value):
    closed(value, " ".join(f.name for f in fields(gate.Plan)), "plan fields")
    roots(value["reference_roots"], 8, "reference roots")
    gate.require(type(value["strata"]) is list and len(value["strata"]) <= 8, "strata")
    for item in value["strata"]:
        closed(item, "name minimum_gain_ppm", "stratum fields")
    caps = value["resource_caps"]
    gate.require(type(caps) is list and len(caps) == len(gate.COST_FIELDS)
                 and all(type(row) is list and len(row) == 2 for row in caps), "resource caps")
    plan = gate.Plan(**dict(value, reference_roots=tuple(value["reference_roots"]),
                           strata=tuple(gate.Stratum(**item) for item in value["strata"]),
                           resource_caps=tuple(tuple(row) for row in caps)))
    plan.validate()
    return plan


class CommitUncertain(CheckpointError):
    """No disclosure result. Resolve by retrying the identical complete request."""



@dataclass(frozen=True)
class _TransitionPlan:
    """Immutable, uncommitted bytes; never a current native checkpoint capability."""
    request_bytes: bytes
    state_bytes: bytes
    target_bytes: bytes
    object_bytes: tuple


class TrialOwner:
    def __init__(self, policy, client, objects, *, materializer=None):
        gate.require(type(policy) is OwnerPolicy, "owner policy type")
        policy.validate()
        self.policy, self.client, self.objects = policy, client, objects
        gate.require(materializer is None or materializer.objects is objects, "materializer object binding")
        self._materializer = materializer

    def _load(self):
        raw = self.client.load(self.policy.owner_scope)
        if raw is None:
            return None, None
        checkpoint = decode_checkpoint(raw, self.policy.owner_scope, self.policy.root)
        state = self.objects.get(checkpoint.state_root)
        self._check_state(state, checkpoint)
        return checkpoint, state

    def _check_state(self, state, checkpoint):
        closed(state, "schema policy generation allocated_alpha_ppm study_count closed_studies "
               "exposure_roots current requests last_event", "owner state fields")
        gate.require(state["schema"] == SCHEMA and canonical(state["policy"]) == canonical(asdict(self.policy)),
                     "owner policy binding")
        gate.integer(state["generation"], 0, self.policy.maximum_operations - 1, "owner generation")
        gate.require(state["generation"] == checkpoint.generation, "owner generation binding")
        gate.integer(state["study_count"], 0, self.policy.maximum_studies, "study count")
        gate.integer(state["allocated_alpha_ppm"], 0, self.policy.lifetime_alpha_ppm, "allocated alpha")
        roots(state["exposure_roots"], gate.MAX_EXPOSURE_ROOTS, "global exposure inventory")
        gate.require(state["exposure_roots"] == sorted(state["exposure_roots"]), "exposure order")
        closed_studies = state["closed_studies"]
        gate.require(type(closed_studies) is list and len(closed_studies) <= self.policy.maximum_studies,
                     "closed study inventory")
        allocated = 0
        for ordinal, item in enumerate(closed_studies, 1):
            closed(item, "scope plan_digest terminal_object alpha_ppm", "closed study fields")
            gate.require(item["scope"] == self.policy.study_scope(ordinal), "closed study sequence")
            gate.root(item["plan_digest"])
            gate.root(item["terminal_object"])
            gate.integer(item["alpha_ppm"], 1, 100_000, "closed study alpha")
            allocated += item["alpha_ppm"]
        if state["current"] is not None:
            closed(state["current"], "plan gate_state", "current study fields")
            plan = decode_plan(state["current"]["plan"])
            gate.require(plan.owner_study_scope == self.policy.study_scope(len(closed_studies) + 1),
                         "current study sequence")
            current = state["current"]["gate_state"]
            gate.checked_state(plan, current, gate.digest(current))
            gate.require(current["exposure_roots"] == state["exposure_roots"], "global exposure binding")
            allocated += plan.total_alpha_ppm
        gate.require(allocated == state["allocated_alpha_ppm"], "lifetime allocation differs")
        gate.require(len(closed_studies) + int(state["current"] is not None) == state["study_count"],
                     "study sequence differs")
        requests = state["requests"]
        gate.require(type(requests) is dict and len(requests) == checkpoint.generation + 1,
                     "operation accounting differs")
        for request_id, event in requests.items():
            gate.root(request_id)
            gate.root(event)
        gate.require(state["last_event"] == checkpoint.event_root, "latest event binding")
        event = self._event(checkpoint.event_root)
        gate.require(event["generation"] == checkpoint.generation
                     and event["before_checkpoint"] == (None if checkpoint.generation == 0
                                                        else checkpoint.raw[56:88].hex()),
                     "event predecessor binding")
        gate.require(requests.get(event["request"]["request_id"]) == checkpoint.event_root,
                     "latest request binding")

    def _event(self, event_root):
        event = self.objects.get(event_root)
        closed(event, "schema generation before_checkpoint before_state request request_digest result", "event fields")
        gate.integer(event["generation"], 0, self.policy.maximum_operations - 1, "event generation")
        closed(event["request"], "request_id expected_checkpoint operation payload", "event request fields")
        gate.root(event["request"]["request_id"])
        for name in ("before_checkpoint", "before_state"):
            if event["generation"] == 0:
                gate.require(event[name] is None, "initial event predecessor")
            else:
                gate.root(event[name])
        gate.require(event["schema"] == EVENT_SCHEMA and identity(event["request"]) == event["request_digest"],
                     "event request binding")
        gate.require(event["request"]["expected_checkpoint"] == event["before_checkpoint"],
                     "event expected checkpoint binding")
        gate.require(type(event["result"]) is dict
                     and all(event["result"].get(name) is False for name in PERMISSIONS),
                     "event cannot grant authority")
        return event

    def status(self):
        checkpoint, state = self._load()
        return {"checkpoint": None if checkpoint is None else checkpoint.head, "state": state}

    def _reply(self, checkpoint, state, request):
        event_root = state["requests"].get(request["request_id"])
        if event_root is None:
            return None
        event = self._event(event_root)
        gate.require(event["request_digest"] == identity(request), "request identifier reused with different request")
        return {
            "committed": True, "current_checkpoint": checkpoint.head,
            "event_root": event_root, "operation_generation": event["generation"],
            "result": event["result"],
        }

    def _plan(self, checkpoint, state, request):
        """Compute the original transition bytes without allocating or advancing."""
        closed(request, "request_id expected_checkpoint operation payload", "operation request")
        request = decode(canonical(request))
        request_id = request["request_id"]
        gate.root(request_id)
        operation = request["operation"]
        gate.require(type(operation) is str and type(request["payload"]) is dict, "operation input")
        actual = None if checkpoint is None else checkpoint.head
        if request["expected_checkpoint"] != actual:
            raise CompareFailed("stale owner checkpoint")
        extra = ()
        if state is None:
            gate.require(operation == "initialize" and request["payload"] == {}, "uninitialized owner")
            state = dict(schema=SCHEMA, policy=asdict(self.policy), generation=0,
                         allocated_alpha_ppm=0, study_count=0, closed_studies=[], exposure_roots=[],
                         current=None, requests={}, last_event=None)
            result = dict(decision="OwnerInitialized", **PERMISSIONS)
            generation = 0
        else:
            gate.require(operation != "initialize", "owner already initialized")
            gate.require(request_id not in state["requests"], "request identifier already committed")
            gate.require(len(state["requests"]) < self.policy.maximum_operations, "operation capacity exhausted")
            state = deepcopy(state)
            if operation == "close_study" and state["current"] is not None:
                extra = (canonical(state["current"]),)
            result = self._transition(state, operation, request["payload"])
            generation = checkpoint.generation + 1
        event = dict(schema=EVENT_SCHEMA, generation=generation, before_checkpoint=actual,
                     before_state=None if checkpoint is None else checkpoint.state_root,
                     request=request, request_digest=identity(request), result=result)
        event_bytes = canonical(event)
        event_root = identity(event)
        state.update(generation=generation, last_event=event_root)
        state["requests"][request_id] = event_root
        state_bytes = canonical(state)
        target = checkpoint_bytes(self.policy.owner_scope, self.policy.root, generation,
                                  ZERO if checkpoint is None else checkpoint.raw[640:],
                                  identity(state), event_root)
        return _TransitionPlan(canonical(request), state_bytes, target,
                               extra + (event_bytes, state_bytes))

    def _completion_plans(self, checkpoint, state):
        """One deterministic owner-controlled cancel/close path, with no writes.

        Planning an abort is not evidence that an abort happened. The caller
        must later choose and commit that exact request through the native CAS.
        This does not reserve arbitrary finish payloads, execution, or payment.
        """
        if state is None or state["current"] is None:
            return ()
        result = []
        if state["current"]["gate_state"]["pending"] is not None:
            pending = state["current"]["gate_state"]["pending"]
            request = dict(
                request_id=identity([COMPLETION_SCHEMA, self.policy.root, checkpoint.head, "cancel-request"]),
                expected_checkpoint=checkpoint.head, operation="abort",
                payload=dict(
                    plan_digest=gate.digest(state["current"]["plan"]),
                    pending_digest=gate.digest(pending), reason="cancelled",
                    owner_evidence_root=identity([
                        COMPLETION_SCHEMA, self.policy.root, checkpoint.head,
                        "owner-cancellation-control-intent",
                    ]),
                ),
            )
            planned = self._plan(checkpoint, state, request)
            result.append(planned)
            checkpoint = decode_checkpoint(planned.target_bytes, self.policy.owner_scope, self.policy.root)
            state = decode(planned.state_bytes)
        request = dict(
            request_id=identity([COMPLETION_SCHEMA, self.policy.root, checkpoint.head, "close-request"]),
            expected_checkpoint=checkpoint.head, operation="close_study",
            payload=dict(
                plan_digest=gate.digest(state["current"]["plan"]),
                reason_evidence_root=identity([
                    COMPLETION_SCHEMA, self.policy.root, checkpoint.head, "owner-study-closure-control-intent",
                ]),
            ),
        )
        result.append(self._plan(checkpoint, state, request))
        return tuple(result)

    def _materialize_plan(self, planned):
        if self._materializer is not None:
            gate.require(self._materializer.objects is self.objects, "materializer object binding")
            self._materializer.materialize(planned)
            self._verify_materialized_plan(planned)
            return
        for raw in planned.object_bytes:
            value = decode(raw)
            gate.require(self.objects.put(value) == identity(value), "materialized object identity differs")
        self._check_state(
            decode(planned.state_bytes),
            decode_checkpoint(planned.target_bytes, self.policy.owner_scope, self.policy.root),
        )

    def _verify_materialized_plan(self, planned):
        for raw in planned.object_bytes:
            value = self.objects.get(identity(decode(raw)))
            gate.require(canonical(value) == raw, "reserved completion object differs")
        self._check_state(
            decode(planned.state_bytes),
            decode_checkpoint(planned.target_bytes, self.policy.owner_scope, self.policy.root),
        )

    def reserved_completion(self, expected_checkpoint):
        """Read the already-materialized exact requests for the current head.

        The returned request dictionaries are historical control intents, not
        authority. Missing legacy/corrupt objects are not silently recreated.
        A caller may retain the exact request and retry apply after a lost ACK.
        """
        gate.root(expected_checkpoint)
        checkpoint, state = self._load()
        if checkpoint is None or checkpoint.head != expected_checkpoint:
            raise CompareFailed("stale completion checkpoint")
        plans = self._completion_plans(checkpoint, state)
        for planned in plans:
            self._verify_materialized_plan(planned)
        self.objects.revalidate()
        return tuple(decode(planned.request_bytes) for planned in plans)

    def complete_reserved(self, expected_checkpoint):
        """Commit at most one pre-materialized step after an explicit choice.

        A pending trial first becomes Aborted; a second call closes the study.
        No lifetime alpha, exposure, request, or trial budget is refunded.
        The native owner is still the only mutable head. Availability of that
        owner, disk fsync, and arbitrary finish capacity are not guaranteed.
        """
        requests = self.reserved_completion(expected_checkpoint)
        gate.require(bool(requests), "no reserved completion for a closed owner")
        return self.apply(**requests[0])

    def apply(self, request_id, expected_checkpoint, operation, payload):
        """Exact request retries recover the original result, even after later commits.

        The returned result requires native readback of a committed operation.
        A failure never supplies disclosure/adoption authority or refunds a trial.
        """
        gate.root(request_id)
        if expected_checkpoint is not None:
            gate.root(expected_checkpoint)
        gate.require(type(operation) is str and type(payload) is dict, "operation input")
        # Freeze caller-owned values before reads, persistence or concurrent work.
        request = decode(canonical(dict(request_id=request_id, expected_checkpoint=expected_checkpoint,
                                        operation=operation, payload=payload)))
        checkpoint, state = self._load()
        if state is not None:
            replay = self._reply(checkpoint, state, request)
            if replay is not None:
                return replay
        actual = None if checkpoint is None else checkpoint.head
        if actual != expected_checkpoint:
            raise CompareFailed("stale owner checkpoint")
        planned = self._plan(checkpoint, state, request)
        future_checkpoint = decode_checkpoint(planned.target_bytes, self.policy.owner_scope, self.policy.root)
        future_state = decode(planned.state_bytes)
        completions = self._completion_plans(future_checkpoint, future_state)
        if self._materializer is not None:
            gate.require(self._materializer.objects is self.objects, "materializer object binding")
            # A primary write must not heal a pre-existing future closure.
            self._materializer.preflight((planned, *completions))
        # Every immutable object for the chosen termination path is durable
        # before the primary native CAS can make this head current.
        self._materialize_plan(planned)
        for completion in completions:
            self._materialize_plan(completion)
        target = planned.target_bytes
        self.objects.revalidate()
        failure = None
        try:
            self.client.compare_and_advance(None if checkpoint is None else checkpoint.raw, target)
        except (OSError, CheckpointError) as error:
            failure = error
        try:
            observed, observed_state = self._load()
        except (OSError, ValueError, CheckpointError) as error:
            raise CommitUncertain("commit readback unavailable; retry the identical complete request") from error
        if observed_state is not None:
            reply = self._reply(observed, observed_state, request)
            if reply is not None:
                return reply
        observed_head = None if observed is None else observed.head
        if observed_head != actual:
            raise CompareFailed("another owner transition won; no result committed for this request") from failure
        raise CommitUncertain("commit not observed; retry the identical complete request") from failure

    def _transition(self, state, operation, payload):
        completion_slots = {"open_study": 2, "reserve": 4, "challenge": 3,
                            "finish": 2, "abort": 2, "close_study": 1}
        gate.require(operation in completion_slots, "unsupported owner operation")
        gate.require(len(state["requests"]) + completion_slots[operation] <= self.policy.maximum_operations,
                     "operation capacity reserved for terminal transition and study closure")
        if operation == "open_study":
            closed(payload, "plan", "open study fields")
            gate.require(state["current"] is None, "current study must be closed")
            plan = decode_plan(payload["plan"])
            ordinal = state["study_count"] + 1
            gate.require(plan.owner_study_scope == self.policy.study_scope(ordinal), "owner study scope")
            allocated = state["allocated_alpha_ppm"] + plan.total_alpha_ppm
            gate.require(allocated <= self.policy.lifetime_alpha_ppm, "lifetime alpha exhausted")
            state.update(allocated_alpha_ppm=allocated, study_count=ordinal,
                         current=dict(plan=payload["plan"],
                                      gate_state=gate.initial_state(plan, state["exposure_roots"])))
            return dict(decision="StudyOpened", plan_digest=gate.digest(plan),
                        allocated_alpha_ppm=allocated, **PERMISSIONS)

        gate.require(state["current"] is not None, "no current study")
        plan = decode_plan(state["current"]["plan"])
        gate.require(payload.get("plan_digest") == gate.digest(plan), "operation plan binding")
        before = state["current"]["gate_state"]
        before_head = gate.digest(before)
        if operation == "close_study":
            closed(payload, "plan_digest reason_evidence_root", "close study fields")
            gate.root(payload["reason_evidence_root"])
            gate.require(before["pending"] is None, "pending trial must finish or abort")
            terminal = identity(state["current"])
            state["closed_studies"].append(dict(scope=plan.owner_study_scope, plan_digest=gate.digest(plan),
                                                terminal_object=terminal, alpha_ppm=plan.total_alpha_ppm))
            state["current"] = None
            return dict(decision="StudyClosed", terminal_object=terminal,
                        reason_evidence_root=payload["reason_evidence_root"], **PERMISSIONS)
        if operation == "reserve":
            closed(payload, "plan_digest proposal training_roots calibration_roots", "reservation fields")
            closed(payload["proposal"], "candidate_root update_digest root_work_id", "proposal fields")
            training = roots(payload["training_roots"], gate.MAX_EXPOSURE_ROOTS, "training roots")
            calibration = roots(payload["calibration_roots"], gate.MAX_EXPOSURE_ROOTS, "calibration roots")
            after = gate.reserve_trial(plan, before, before_head, gate.Proposal(**payload["proposal"]),
                                       training, calibration)
            result = dict(decision="CandidateReserved", proposal=after["pending"]["proposal"])
        elif operation == "challenge":
            closed(payload, "plan_digest reservation_digest groups", "challenge fields")
            self._pending(before, payload["reservation_digest"])
            groups = payload["groups"]
            gate.require(type(groups) is list and len(groups) <= gate.MAX_GROUPS_PER_TRIAL, "group capacity")
            for item in groups:
                closed(item, "group_root exposure_root stratum", "group fields")
            after = gate.admit_challenge(plan, before, before_head, tuple(gate.Group(**item) for item in groups))
            result = dict(decision="ChallengeRegistered", proposal=after["pending"]["proposal"])
        elif operation == "finish":
            closed(payload, "plan_digest challenge_digest observations costs", "finish fields")
            self._pending(before, payload["challenge_digest"])
            closed(payload["costs"], " ".join(gate.COST_FIELDS), "complete measured cost fields")
            observations = payload["observations"]
            gate.require(type(observations) is list and len(observations) <= gate.MAX_GROUPS_PER_TRIAL,
                         "observation capacity")
            for item in observations:
                closed(item, "group_root candidate_loss_ppm reference_losses_ppm", "observation fields")
                gate.require(type(item["reference_losses_ppm"]) is list, "reference loss list")
            rows = tuple(gate.Observation(**dict(item, reference_losses_ppm=tuple(item["reference_losses_ppm"])))
                         for item in observations)
            after, receipt = gate.finish_trial(plan, before, before_head, rows, payload["costs"])
            result = dict(decision=receipt["decision"], gate_receipt=receipt)
        elif operation == "abort":
            closed(payload, "plan_digest pending_digest reason owner_evidence_root", "abort fields")
            self._pending(before, payload["pending_digest"])
            after, receipt = gate.abort_trial(plan, before, before_head, payload["reason"], payload["owner_evidence_root"])
            result = dict(decision=receipt["decision"], gate_receipt=receipt)
        else:
            raise ValueError("unsupported owner operation")
        state["current"]["gate_state"] = after
        state["exposure_roots"] = after["exposure_roots"]
        result.update(plan_digest=gate.digest(plan), gate_state_digest=gate.digest(after),
                      pending_digest=None if after["pending"] is None else gate.digest(after["pending"]),
                      **PERMISSIONS)
        return result

    @staticmethod
    def _pending(state, expected):
        gate.root(expected)
        gate.require(state["pending"] is not None and gate.digest(state["pending"]) == expected,
                     "pending candidate or challenge binding")
