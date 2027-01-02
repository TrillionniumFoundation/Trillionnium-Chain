"""Buffered audit for dyadic public APIs; no scientific imports at module load."""
import dataclasses
from fractions import Fraction
from functools import wraps
import hashlib
import json
import os
from pathlib import Path
import time
import traceback

from stage1_run_storage import TraceSpool

MAX_PUBLIC_CALLS = 128
MAX_MANAGED_BYTES = 32 * 1024 * 1024
MAX_CAPTURE_BYTES = 1024 * 1024
MAX_EMERGENCY_BYTES = 131072


class AuditFault(RuntimeError):
    pass


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    return {"wall_ns": time.perf_counter_ns()-start[0],
            "cpu_ns": time.process_time_ns()-start[1]}


def encode(value, depth=0, nodes=None):
    nodes = [0] if nodes is None else nodes
    nodes[0] += 1
    if depth > 24 or nodes[0] > 32768:
        raise AuditFault("capture_structure_budget")
    again = lambda item: encode(item, depth+1, nodes)
    if type(value) is Fraction:
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 12288:
            raise AuditFault("capture_fraction_bits")
        return {"fraction": [str(value.numerator), str(value.denominator)]}
    if value is None or type(value) is bool:
        return value
    if type(value) is int:
        if abs(value).bit_length() > 12288:
            raise AuditFault("capture_integer_bits")
        return value
    if type(value) is str:
        if len(value) > 131072:
            raise AuditFault("capture_string_budget")
        return value
    if type(value) is float:
        return {"binary64_hex": value.hex()}
    if type(value) is tuple:
        return {"tuple": [again(item) for item in value]}
    if type(value) is list:
        return [again(item) for item in value]
    if type(value) is dict:
        if not all(type(key) is str for key in value):
            raise AuditFault("capture_dictionary_key")
        return {key: again(item) for key, item in value.items()}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {"dataclass": type(value).__module__+"."+type(value).__name__,
                "fields": {field.name: again(getattr(value, field.name))
                           for field in dataclasses.fields(value)}}
    raise AuditFault("unsupported_capture_type:"+type(value).__name__)


def error_record(error):
    return {"type": type(error).__module__+"."+type(error).__name__,
            "message": str(error), "args": error.args,
            "attributes": vars(error),
            "traceback": "".join(traceback.format_exception(
                type(error), error, error.__traceback__))}


def fresh_counts():
    return {key: 0 for key in ("attempts", "original_invocations", "original_returns",
            "original_raises", "wrapper_returns", "wrapper_raises",
            "blocked_before_original", "evidence_failures")}


class Journal:
    def __init__(self, output):
        self.output = Path(output)
        self.emergency = (self.output/"EMERGENCY.jsonl").open("xb", buffering=0)
        self.stack, self.active, self.faults = [], {}, []
        self.counts, self.cases, self.verification_status = {}, {}, {}
        self.serial = self.managed_bytes = self.emergency_bytes = 0
        self.case = None
        self.budget_observer = None
        self.phases = {}
        self.trace = TraceSpool(self.output, self.reserve, self.persist_new)

    def measured(self, name, function):
        start = clock()
        phase = self.phases.setdefault(name, {"attempts": 0, "returns": 0,
                                               "wall_ns": 0, "cpu_ns": 0})
        phase["attempts"] += 1
        try:
            value = function()
            phase["returns"] += 1
            return value
        finally:
            for key, value in elapsed(start).items():
                phase[key] += value

    def reserve(self, size):
        if self.managed_bytes+size > MAX_MANAGED_BYTES:
            raise AuditFault("managed_evidence_bytes")
        self.managed_bytes += size

    def persist_new(self, path, raw):
        self.reserve(len(raw))
        with Path(path).open("xb") as stream:
            if stream.write(raw) != len(raw):
                raise AuditFault("short_evidence_write")
            stream.flush()
            os.fsync(stream.fileno())

    def event(self, kind, **items):
        return self.measured("event_staging", lambda: self.trace.append_event(encode({
            "kind": kind, "case": self.case, "monotonic_ns": time.perf_counter_ns(),
            **items})))

    def capture(self, call_id, label, value):
        def serialize():
            raw = json.dumps({"call_id": call_id, "label": label, "value": encode(value)},
                             sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
            if len(raw) > MAX_CAPTURE_BYTES:
                raise AuditFault("capture_bytes")
            return raw
        raw = self.measured("serialization", serialize)
        return self.measured("capture_staging",
                             lambda: self.trace.append_payload("capture", raw))

    def fault(self, stage, error, call_id=None):
        record = {"stage": stage, "call_id": call_id, "error": error_record(error),
                  "known_counts": {name: dict(row) for name, row in self.counts.items()},
                  "active_calls": {str(key): dict(value) for key, value in self.active.items()},
                  "uncheckpointed_suffix": "unknown-not-zero"}
        self.faults.append(record)
        try:
            raw = (json.dumps(encode(record), sort_keys=True, allow_nan=False)+"\n").encode()
            if self.emergency_bytes+len(raw) > MAX_EMERGENCY_BYTES:
                raise AuditFault("emergency_bytes")
            self.emergency_bytes += len(raw)
            if self.emergency.write(raw) != len(raw):
                raise AuditFault("short_emergency_write")
            self.emergency.flush()
            os.fsync(self.emergency.fileno())
        except BaseException as second:
            record["emergency_persistence_error"] = type(second).__name__+":"+str(second)
        return AuditFault(stage+":"+type(error).__name__+":"+str(error))

    def install(self, module, name):
        original = getattr(module, name)
        self.counts[name] = fresh_counts()

        @wraps(original)
        def observed(*args, **kwargs):
            self.serial += 1
            identifier = self.serial
            counters = self.counts[name]
            local = self.cases.setdefault(self.case, {}).setdefault(name, fresh_counts())
            def increment(key):
                counters[key] += 1
                local[key] += 1
            increment("attempts")
            parent = self.stack[-1] if self.stack else None
            self.stack.append(identifier)
            self.active[identifier] = {"api": name, "case": self.case, "phase": "before-original"}
            invoked = evidence_failed = terminal_complete = False
            def evidence(function):
                nonlocal evidence_failed
                try:
                    return function()
                except BaseException as error:
                    if not evidence_failed:
                        increment("evidence_failures")
                    evidence_failed = True
                    raise self.fault("public_evidence", error, identifier) from error
            try:
                if identifier > MAX_PUBLIC_CALLS:
                    raise AuditFault("public_call_limit")
                evidence(lambda: self.event("call_begin", call_id=identifier, api=name,
                                             parent_call_id=parent))
                args_ref = evidence(lambda: self.capture(
                    identifier, "arguments", {"args": args, "kwargs": kwargs}))
                evidence(lambda: self.event("call_arguments", call_id=identifier,
                                             capture=args_ref))
                start = clock()
                invoked = True
                increment("original_invocations")
                self.active[identifier]["phase"] = "original-entered"
                try:
                    result = original(*args, **kwargs)
                except BaseException as error:
                    cost = elapsed(start)
                    increment("original_raises")
                    self.active[identifier]["phase"] = "original-raised"
                    evidence(lambda: self.event("original_raise", call_id=identifier,
                                                 api=name, cost=cost,
                                                 error_type=type(error).__name__))
                    ref = evidence(lambda: self.capture(identifier, "exception",
                                                         error_record(error)))
                    evidence(lambda: self.event("call_exception", call_id=identifier,
                                                 capture=ref))
                    terminal_complete = True
                    raise
                else:
                    cost = elapsed(start)
                    increment("original_returns")
                    self.active[identifier]["phase"] = "original-returned"
                    status = result.get("status") if name == "verify_row" else None
                    if name == "verify_row":
                        by_case = self.verification_status.setdefault(self.case, {})
                        by_case[status] = by_case.get(status, 0)+1
                    evidence(lambda: self.event("original_return", call_id=identifier,
                                                 api=name, cost=cost, status=status))
                    ref = evidence(lambda: self.capture(identifier, "return", result))
                    evidence(lambda: self.event("call_return", call_id=identifier,
                                                 capture=ref))
                    terminal_complete = True
                    increment("wrapper_returns")
                    return result
            except BaseException as error:
                if not invoked:
                    increment("blocked_before_original")
                if not evidence_failed and (not invoked or not terminal_complete):
                    increment("evidence_failures")
                    evidence_failed = True
                    self.fault("public_observer", error, identifier)
                increment("wrapper_raises")
                raise
            finally:
                self.active.pop(identifier, None)
                self.stack.pop()

        setattr(module, name, observed)

    def projection(self):
        return {name: {"attempts": row["original_invocations"],
                      "returns": row["original_returns"], "raises": row["original_raises"]}
                for name, row in self.counts.items()}

    def state(self):
        balanced = all(
            row["attempts"] == row["original_invocations"]+row["blocked_before_original"]
            and row["original_invocations"] == row["original_returns"]+row["original_raises"]
            and row["attempts"] == row["wrapper_returns"]+row["wrapper_raises"]
            for row in self.counts.values())
        return {"api_counts": self.counts, "original_projection": self.projection(),
                "case_counts": self.cases, "verification_status": self.verification_status,
                "active_calls": {str(key): dict(value) for key, value in self.active.items()},
                "faults": self.faults,
                "counter_balanced": balanced, "assigned_call_ids": self.serial,
                "managed_bytes": self.managed_bytes, "phases": self.phases,
                "budget_observation": None if self.budget_observer is None else
                self.budget_observer.snapshot(),
                "call_durations_include_nested_observer_cost": True,
                "phase_timings_overlap_and_must_not_be_added": True}

    def checkpoint(self, reason):
        state = self.state()
        self.event("checkpoint_requested", reason=reason)
        self.measured("checkpoint", lambda: self.trace.commit(reason, state))

    def close(self):
        self.trace.close_and_verify()
        self.emergency.close()
