"""Lossless function-boundary observer. Never import scientific modules here."""
import base64
import dataclasses
from enum import Enum
import datetime
from fractions import Fraction
import functools
import hashlib
import json
import os
import time
import traceback
import unittest

MAX_CAPTURE_BYTES = 64 * 1024 * 1024
MAX_SINGLE_CAPTURE_BYTES = 8 * 1024 * 1024
MAX_METADATA_BYTES = 8 * 1024 * 1024
MAX_CALLS, MAX_EVENTS = 10000, 80000
MAX_BLOCKED_GROUPS, MAX_FAILURE_TEXT = 64, 4096
MAX_OPAQUE_OBJECTS = 64


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def json_bytes(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"


def write_new(path, data, sync=False):
    with path.open("xb") as handle:
        if handle.write(data) != len(data):
            raise OSError("short evidence write")
        handle.flush()
        if sync:
            os.fsync(handle.fileno())


def atomic_json(path, value):
    temporary = path.with_name(path.name + ".new")
    write_new(temporary, json_bytes(value), sync=True)
    os.replace(temporary, path)
    descriptor = os.open(str(path.parent), os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class EvidenceFailure(RuntimeError):
    pass


class Observer:
    def __init__(self, root, byte_pool):
        self.root = root
        self.byte_pool = byte_pool
        self.calls, self.events, self.stack = [], [], []
        self.pending_captures, self.capture_index = [], []
        self.capture_bytes = 0
        self.budget_types, self.budgets, self.budget_ids = (), [], {}
        self.opaque_objects, self.opaque_ids, self.opaque_named_bindings = [], {}, {}
        self.failure, self.current_test = None, None
        self.blocked_aggregate, self.blocked_other = {}, None
        self.origin_wall = time.perf_counter()
        self.totals = dict(attempts=0, invocations=0, original_returns=0,
                           original_raises=0, delivered_returns=0, delivered_raises=0,
                           blocked_before_original=0, observer_generated_raises=0,
                           observer_replaced_returns=0, evidence_failures=0)

    def poison(self, phase, exc):
        self.totals["evidence_failures"] += 1
        if self.failure is None:
            message = str(exc)
            self.failure = {"phase": phase, "type": type(exc).__name__,
                            "message": message[:MAX_FAILURE_TEXT],
                            "message_truncated": len(message) > MAX_FAILURE_TEXT,
                            "utc": utc_now()}

    def aggregate_block(self, name, attempt_sequence, reason):
        """Bounded summaries when individual call records cannot be admitted."""
        if name in self.blocked_aggregate:
            row = self.blocked_aggregate[name]
        elif len(self.blocked_aggregate) < MAX_BLOCKED_GROUPS:
            row = {"name": name, "attempts": 0, "first_attempt": attempt_sequence,
                   "last_attempt": attempt_sequence, "reasons": {}}
            self.blocked_aggregate[name] = row
        else:
            if self.blocked_other is None:
                self.blocked_other = {"name": "other_boundary_names", "attempts": 0,
                                      "first_attempt": attempt_sequence,
                                      "last_attempt": attempt_sequence, "reasons": {}}
            row = self.blocked_other
        row["attempts"] += 1
        row["last_attempt"] = attempt_sequence
        row["reasons"][reason] = row["reasons"].get(reason, 0) + 1
        row["original_invocations"] = 0
        row["delivered_outcome"] = "raise"
        row["delivered_origin"] = "observer"
        row["individual_arguments_captured"] = False

    def observer_raise(self, call, invoked, phase, message, cause=None):
        """Record the actual boundary exception separately from original outcomes."""
        self.totals["observer_generated_raises"] += 1
        self.totals["delivered_raises"] += 1
        if not invoked:
            self.totals["blocked_before_original"] += 1
        else:
            self.totals["observer_replaced_returns"] += 1
        if call is not None:
            call.update(delivered=True, delivered_outcome="raise",
                        delivered_origin="observer", observer_failure_phase=phase,
                        blocked_before_original=not invoked, evidence_complete=False)
            if not invoked:
                call["original_outcome"] = "not_invoked"
        error = EvidenceFailure(message)
        if cause is None:
            raise error
        raise error from cause

    def event(self, kind, call_id):
        if len(self.events) >= MAX_EVENTS:
            raise EvidenceFailure("event admission limit")
        self.events.append({"sequence": len(self.events), "kind": kind,
                            "call_id": call_id, "test": self.current_test,
                            "wall_since_observer_seconds": time.perf_counter() - self.origin_wall})

    def budget_id(self, value):
        key = id(value)
        if key not in self.budget_ids:
            self.budget_ids[key] = "budget_%04d" % len(self.budgets)
            self.budgets.append(value)
        return self.budget_ids[key]

    def encode(self, value, depth=0):
        if depth > 40:
            raise EvidenceFailure("capture depth admission limit")
        descend = lambda item: self.encode(item, depth + 1)
        if isinstance(value, Enum):
            return {"$": "enum", "module": type(value).__module__,
                    "class": type(value).__name__, "name": value.name, "value": descend(value.value)}
        if value is None or type(value) in (bool, str):
            return value
        if type(value) is int:
            return {"$": "int", "hex": format(value, "x")}
        if type(value) is float:
            return {"$": "float", "hex": value.hex()}
        if type(value) is Fraction:
            return {"$": "Fraction", "n_hex": format(value.numerator, "x"),
                    "d_hex": format(value.denominator, "x")}
        if type(value) is bytes:
            if len(value) >= 64 * 1024:
                return self.byte_pool.reference(value)
            return {"$": "bytes", "length": len(value),
                    "base64": base64.b64encode(value).decode("ascii")}
        if type(value) is object:
            return {"$": "opaque_identity", "class": "builtins.object",
                    "id": self.opaque_id(value)}
        if type(value) in self.budget_types:
            return {"$": "Budget", "id": self.budget_id(value),
                    "module": type(value).__module__, "class": type(value).__name__,
                    "attributes": descend(vars(value))}
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            return {"$": "dataclass", "module": type(value).__module__,
                    "class": type(value).__name__,
                    "fields": {field.name: descend(getattr(value, field.name))
                               for field in dataclasses.fields(value)}}
        if type(value) in (tuple, list):
            return {"$": type(value).__name__, "items": [descend(item) for item in value]}
        if type(value) is dict:
            return {"$": "dict", "items": [[descend(k), descend(v)] for k, v in value.items()]}
        raise EvidenceFailure("unsupported original capture type: " + type(value).__module__ + "." + type(value).__name__)

    def opaque_id(self, value):
        """Preserve identity of attribute-free builtins.object, including refusal inputs."""
        if type(value) is not object:
            raise EvidenceFailure("only exact builtins.object may use opaque identity")
        key = id(value)
        if key not in self.opaque_ids:
            if len(self.opaque_objects) >= MAX_OPAQUE_OBJECTS:
                raise EvidenceFailure("opaque object identity admission limit")
            self.opaque_ids[key] = "opaque_%04d" % len(self.opaque_objects)
            self.opaque_objects.append(value)
        return self.opaque_ids[key]

    def exception(self, exc):
        return {"type": type(exc).__name__, "module": type(exc).__module__,
                "args": exc.args, "attributes": vars(exc),
                "traceback": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))}

    def capture(self, call_id, phase, value):
        data = json_bytes(self.encode(value))
        if len(data) > MAX_SINGLE_CAPTURE_BYTES or self.capture_bytes + len(data) > MAX_CAPTURE_BYTES:
            raise EvidenceFailure("complete capture bytes admission limit")
        relative = "captures/%06d_%s.json" % (call_id, phase)
        path = self.root / relative
        write_new(path, data)
        entry = {"path": relative, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self.capture_bytes += len(data)
        self.capture_index.append(entry)
        self.pending_captures.append(path)
        return entry

    def wrap(self, function, qualified_name):
        if type(qualified_name) is not str or len(qualified_name) > 256:
            raise EvidenceFailure("bounded qualified boundary name required")

        @functools.wraps(function)
        def observed(*args, **kwargs):
            attempt_sequence = self.totals["attempts"]
            self.totals["attempts"] += 1
            invoked = False
            if len(self.calls) >= MAX_CALLS:
                exc = EvidenceFailure("call admission limit")
                if self.failure is None:
                    self.poison("before_call", exc)
                self.aggregate_block(qualified_name, attempt_sequence, "call_admission_limit")
                self.observer_raise(None, invoked, "before_call",
                                    "call admission limit; original not invoked", exc)
            call_id = len(self.calls)
            call = {"id": call_id, "attempt_sequence": attempt_sequence,
                    "name": qualified_name, "test": self.current_test,
                    "parent": self.stack[-1] if self.stack else None,
                    "invoked": False, "original_outcome": None, "delivered": False,
                    "delivered_outcome": None, "delivered_origin": None,
                    "blocked_before_original": False, "evidence_complete": False}
            self.calls.append(call)
            if self.failure is not None:
                self.observer_raise(call, invoked, "after_prior_evidence_failure",
                                    "science blocked after evidence failure")
            try:
                self.event("attempt", call_id)
                call["before"] = self.capture(call_id, "before", {"args": args, "kwargs": kwargs})
                self.event("invoked", call_id)
            except BaseException as exc:
                self.poison("before_call", exc)
                self.observer_raise(call, invoked, "before_call",
                                    "pre-call evidence failed; original not invoked", exc)
            invoked = call["invoked"] = True
            self.totals["invocations"] += 1
            self.stack.append(call_id)
            start_wall, start_cpu = time.perf_counter(), time.process_time()
            try:
                value = function(*args, **kwargs)
            except BaseException as original:
                call["original_outcome"] = "raise"
                self.totals["original_raises"] += 1
                call["inclusive_wall_seconds"] = time.perf_counter() - start_wall
                call["inclusive_cpu_seconds"] = time.process_time() - start_cpu
                self.stack.pop()
                try:
                    self.event("original_raise", call_id)
                    call["after"] = self.capture(call_id, "after", {
                        "args": args, "kwargs": kwargs, "exception": self.exception(original)})
                    self.event("delivered_raise", call_id)
                    call["evidence_complete"] = True
                except BaseException as evidence:
                    self.poison("after_original_raise", evidence)
                call.update(delivered=True, delivered_outcome="raise", delivered_origin="original")
                self.totals["delivered_raises"] += 1
                raise
            else:
                call["original_outcome"] = "return"
                self.totals["original_returns"] += 1
                call["inclusive_wall_seconds"] = time.perf_counter() - start_wall
                call["inclusive_cpu_seconds"] = time.process_time() - start_cpu
                self.stack.pop()
                try:
                    self.event("original_return", call_id)
                    call["after"] = self.capture(call_id, "after", {
                        "args": args, "kwargs": kwargs, "return": value})
                    self.event("delivered_return", call_id)
                except BaseException as evidence:
                    self.poison("after_original_return", evidence)
                    self.observer_raise(call, invoked, "after_original_return",
                                        "original returned; post-call evidence failed", evidence)
                call.update(delivered=True, delivered_outcome="return",
                            delivered_origin="original", evidence_complete=True)
                self.totals["delivered_returns"] += 1
                return value
        return observed

    def snapshot(self):
        t = self.totals
        quiescent = not self.stack and all(call["delivered"] for call in self.calls)
        aggregated = sum(row["attempts"] for row in self.blocked_aggregate.values())
        aggregated += 0 if self.blocked_other is None else self.blocked_other["attempts"]
        relations = {
            "attempts_eq_individual_plus_aggregated":
                t["attempts"] == len(self.calls) + aggregated,
            "blocked_eq_individual_plus_aggregated":
                t["blocked_before_original"] ==
                sum(call["blocked_before_original"] for call in self.calls) + aggregated,
            "attempts_eq_invoked_plus_blocked":
                t["attempts"] == t["invocations"] + t["blocked_before_original"],
            "invocations_eq_original_returns_plus_raises":
                t["invocations"] == t["original_returns"] + t["original_raises"],
            "attempts_eq_delivered_returns_plus_raises":
                t["attempts"] == t["delivered_returns"] + t["delivered_raises"],
            "delivered_raises_eq_original_raises_plus_observer_raises":
                t["delivered_raises"] == t["original_raises"] + t["observer_generated_raises"],
            "observer_raises_eq_blocked_plus_replaced_returns":
                t["observer_generated_raises"] ==
                t["blocked_before_original"] + t["observer_replaced_returns"],
        }
        return {"totals": dict(t), "calls": self.calls,
                "events": self.events, "captures": self.capture_index,
                "capture_bytes": self.capture_bytes, "evidence_failure": self.failure,
                "raw_bytes_pool": self.byte_pool.snapshot(),
                "capture_bytes_exclude_separately_accounted_raw_bytes": True,
                "budgets": [self.encode(budget) for budget in self.budgets],
                "opaque_identity_registry": [self.encode(value) for value in self.opaque_objects],
                "opaque_named_bindings": dict(self.opaque_named_bindings),
                "opaque_scope": "attribute-free builtins.object identity within this original process",
                "call_cap_blocked_aggregates": self.blocked_aggregate,
                "call_cap_other_boundaries": self.blocked_other,
                "call_cap_summary_scope": "known pre-original blocks; bounded summaries, not full arguments",
                "quiescent": quiescent, "counter_relations_at_quiescence": relations if quiescent else None,
                "active_call_ids": list(self.stack),
                "boundary_times_are_nested_and_must_not_be_added": True,
                "budget_snapshots_are_cumulative_and_must_not_be_added_across_calls": True}

    def flush(self, checkpoint):
        payload = self.snapshot()
        if payload["quiescent"] and not all(payload["counter_relations_at_quiescence"].values()):
            raise EvidenceFailure("quiescent boundary accounting relation failed")
        if len(json_bytes(payload)) > MAX_METADATA_BYTES:
            raise EvidenceFailure("call metadata admission limit")
        for path in self.pending_captures:
            with path.open("rb") as handle:
                os.fsync(handle.fileno())
        if self.pending_captures:
            descriptor = os.open(str(self.root / "captures"), os.O_RDONLY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        self.pending_captures.clear()
        self.byte_pool.flush()
        payload["raw_bytes_pool"] = self.byte_pool.snapshot()
        atomic_json(self.root / "CALL_LEDGER.json", payload)
        atomic_json(self.root / "CHECKPOINT.json", checkpoint)


class FrozenResult(unittest.TestResult):
    def __init__(self, observer, run_id):
        super().__init__()
        self.observer, self.run_id, self.records = observer, run_id, []

    def startTest(self, test):
        super().startTest(test)
        self.observer.current_test = test._testMethodName
        self.records.append({"method": test._testMethodName, "qualified_id": test.id(), "status": "started",
                             "start_utc": utc_now(), "start_wall": time.perf_counter(),
                             "start_cpu": time.process_time()})

    def addSuccess(self, test):
        super().addSuccess(test)
        self.records[-1]["status"] = "passed"

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.records[-1].update(status="failed", original_traceback=self.failures[-1][1])

    def addError(self, test, err):
        super().addError(test, err)
        self.records[-1].update(status="error", original_traceback=self.errors[-1][1])

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.records[-1]["status"] = "subtest_failed"
            self.records[-1].setdefault("subtest_failures", []).append({
                "description": str(subtest),
                "original_traceback": "".join(traceback.format_exception(*err))})

    def stopTest(self, test):
        row = self.records[-1]
        row["inclusive_wall_seconds"] = time.perf_counter() - row.pop("start_wall")
        row["inclusive_cpu_seconds"] = time.process_time() - row.pop("start_cpu")
        row["end_utc"] = utc_now()
        try:
            self.observer.flush({"run_id": self.run_id, "phase": "test_finished",
                                 "tests": self.records, "unknown_uncheckpointed_suffix": True})
        except BaseException as exc:
            self.observer.poison("test_checkpoint", exc)
        if self.observer.failure is not None:
            self.stop()
        self.observer.current_test = None
        super().stopTest(test)

