"""Runtime observers for the frozen Stage1 suite; no numerical module is imported here."""
import base64
from contextvars import ContextVar
import dataclasses
from fractions import Fraction
from functools import wraps
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import time
import traceback
import types

from stage1_run_storage import TraceSpool, IO_PROFILE

MAX_CALLS = 100000
MAX_MANAGED_BYTES = 256*1024*1024
MAX_CAPTURE_BYTES = 8*1024*1024
MAX_EMERGENCY_BYTES = 1024*1024


class AuditFault(RuntimeError):
    pass


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    return {"wall_ns": time.perf_counter_ns()-start[0], "cpu_ns": time.process_time_ns()-start[1]}


def encode(value, depth=0, nodes=None):
    if nodes is None:
        nodes = [0]
    nodes[0] += 1
    if depth > 32 or nodes[0] > 262144:
        raise AuditFault("audit_value_structure_budget")
    again = lambda item: encode(item, depth+1, nodes)
    if value is None or type(value) in (bool, str):
        return value
    if type(value) is int:
        if value.bit_length() > 8192:
            raise AuditFault("audit_integer_budget")
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"__nonfinite_float__": value.hex()}
    if type(value) is bytes:
        return {"__bytes_base64__": base64.b64encode(value).decode(),
                "bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    if isinstance(value, Path):
        return {"__path__": str(value)}
    if type(value) is Fraction:
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 8192:
            raise AuditFault("audit_fraction_budget")
        return {"__fraction__": [str(value.numerator), str(value.denominator)]}
    if type(value) in (list, tuple):
        return [again(x) for x in value]
    if type(value) is dict:
        if not all(type(key) is str for key in value):
            raise AuditFault("audit_dictionary_key")
        return {key: again(item) for key, item in value.items()}
    if isinstance(value, types.ModuleType):
        return {"__module__": value.__name__, "file": getattr(value, "__file__", None),
                "schema": getattr(value, "SCHEMA", None), "profile": getattr(value, "NUMERIC_PROFILE", None)}
    if isinstance(value, (types.FunctionType, types.MethodType, type)):
        return {"__callable__": getattr(value, "__qualname__", type(value).__name__),
                "module": getattr(value, "__module__", None)}
    if isinstance(value, subprocess.CompletedProcess):
        return {"__completed_process__": True, "args": again(value.args), "returncode": value.returncode,
                "stdout": again(value.stdout), "stderr": again(value.stderr)}
    if type(value).__module__.startswith("numpy") and hasattr(value, "tolist"):
        return {"__numpy_snapshot__": type(value).__name__, "dtype": str(value.dtype),
                "shape": list(getattr(value, "shape", ())), "values": again(value.tolist())}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {"__dataclass__": type(value).__name__,
                "fields": {field.name: again(getattr(value, field.name, None)) for field in dataclasses.fields(value)}}
    if type(value).__module__.startswith(("pft_probability_", "_pft_probability_pinned_")):
        return {"__stage1_object__": type(value).__name__, "attributes": again(vars(value))}
    raise AuditFault("unsupported_audit_value:"+type(value).__module__+"."+type(value).__name__)


class Journal:
    def __init__(self, output):
        self.output = Path(output)
        self.emergency = (self.output/"EMERGENCY.jsonl").open("xb", buffering=0)
        self.stack = ContextVar("stage1_audit_stack", default=())
        self.full_depth = ContextVar("stage1_audit_full_depth", default=0)
        self.test_id = None
        self.counts, self.edges, self.active, self.hooks, self.faults = {}, {}, {}, [], []
        self.next_call = self.managed_bytes = self.emergency_bytes = 0
        self.phases = {name: {"attempts": 0, "wall_ns": 0, "cpu_ns": 0}
                       for name in ("serialization", "capture_staging", "event_io", "checkpoint_io")}
        self.cold_observations = []
        self.trace = TraceSpool(self.output, self.reserve, self.persist_new)

    def phase(self, name, start):
        sample = elapsed(start)
        item = self.phases[name]
        item["attempts"] += 1
        item["wall_ns"] += sample["wall_ns"]
        item["cpu_ns"] += sample["cpu_ns"]
        return sample

    def reserve(self, size):
        if self.managed_bytes + size > MAX_MANAGED_BYTES:
            raise AuditFault("managed_evidence_budget")
        self.managed_bytes += size

    def write(self, stream, raw):
        self.reserve(len(raw))
        if stream.write(raw) != len(raw):
            raise AuditFault("short_evidence_write")
        stream.flush()
        os.fsync(stream.fileno())

    def persist_new(self, path, raw):
        with path.open("xb") as stream:
            self.write(stream, raw)

    def checkpoint(self, reason):
        started = clock()
        state = {"counts": self.counts, "call_edges": self.edges, "active_calls": dict(self.active),
                 "assigned_call_ids": self.next_call, "audit_faults": self.faults,
                 "test_id": self.test_id, "managed_bytes_reserved_before_checkpoint": self.managed_bytes}
        try:
            self.event("checkpoint_requested", reason=reason, state=state)
            self.trace.commit(reason, state)
        except BaseException as error:
            raise self.fail("checkpoint_persistence", error) from error
        finally:
            self.phase("checkpoint_io", started)

    def fail(self, stage, error, call_id=None):
        fault = {"stage": stage, "call_id": call_id, "error_type": type(error).__name__,
                 "message": str(error)[:4096], "active_calls": dict(self.active), "counts": self.counts,
                 "trace_storage": self.trace.metadata()}
        self.faults.append({"stage": stage, "call_id": call_id, "error_type": type(error).__name__,
                            "message": str(error)[:4096]})
        try:
            raw = (json.dumps({"kind": "audit_fault", **fault}, sort_keys=True)+"\n").encode()
            if self.emergency_bytes + len(raw) <= MAX_EMERGENCY_BYTES:
                self.emergency.write(raw)
                self.emergency.flush()
                os.fsync(self.emergency.fileno())
                self.emergency_bytes += len(raw)
            os.write(2, raw)
        except BaseException:
            os.write(2, b'{"kind":"audit_fault","detail_persistence_failed":true}\n')
        return AuditFault(stage)

    def event(self, kind, **data):
        start = clock()
        try:
            record = {"kind": kind, "test_id": self.test_id, "wall_clock_ns": time.time_ns(),
                      "monotonic_ns": time.perf_counter_ns(), "process_cpu_ns": time.process_time_ns(), **data}
            self.trace.append_event(record)
        except BaseException as error:
            raise self.fail("event_staging", error, data.get("call_id")) from error
        finally:
            self.phase("event_io", start)

    def capture(self, call_id, label, suffix, value):
        start = clock()
        try:
            raw = (json.dumps({"call_id": call_id, "function": label, "suffix": suffix, "value": encode(value)},
                              sort_keys=True, separators=(",", ":"), allow_nan=False)).encode()
            if len(raw) > MAX_CAPTURE_BYTES:
                raise AuditFault("single_capture_budget")
            digest = hashlib.sha256(raw).hexdigest()
        except BaseException as error:
            timing = self.phase("serialization", start)
            self.event("serialization_failed", call_id=call_id, function=label, suffix=suffix,
                       timing=timing, error_type=type(error).__name__, message=str(error)[:4096])
            raise self.fail("value_serialization", error, call_id) from error
        timing = self.phase("serialization", start)
        self.event("value_serialized", call_id=call_id, function=label, suffix=suffix,
                   bytes=len(raw), sha256=digest, timing=timing)
        start = clock()
        try:
            locator = self.trace.append_payload("capture", raw)
        except BaseException as error:
            self.phase("capture_staging", start)
            raise self.fail("value_staging", error, call_id) from error
        timing = self.phase("capture_staging", start)
        self.event("value_staged", call_id=call_id, function=label, suffix=suffix,
                   locator=locator, bytes=len(raw), payload_sha256=digest, timing=timing,
                   checkpointed_at_emission=False)

    def wrap(self, original, label, full=True, after_return=None):
        self.counts.setdefault(label, {"mode": "full" if full else "aggregate",
            "attempts": 0, "original_invocations": 0, "original_returns": 0, "original_raises": 0,
            "wrapper_returns": 0, "blocked_before_original": 0, "evidence_failures": 0,
            "inclusive_wall_ns": 0, "inclusive_cpu_ns": 0, "original_wall_ns": 0, "original_cpu_ns": 0})
        @wraps(original)
        def watched(*args, **kwargs):
            count = self.counts[label]
            count["attempts"] += 1
            if self.faults or self.next_call >= MAX_CALLS:
                count["blocked_before_original"] += 1
                raise self.fail("new_call_blocked", AuditFault("prior_fault_or_call_budget"))
            self.next_call += 1
            call_id, parents = self.next_call, self.stack.get()
            parent_id = parents[-1][0] if parents else None
            if parents:
                edge = parents[-1][1]+" -> "+label
                self.edges[edge] = self.edges.get(edge, 0)+1
            token = self.stack.set(parents+((call_id, label),))
            outer = full and self.full_depth.get() == 0
            depth_token = self.full_depth.set(self.full_depth.get()+int(full))
            self.active[call_id] = label
            invoked = False
            try:
                if full:
                    self.event("call_begin", call_id=call_id, parent_id=parent_id, function=label)
                    self.capture(call_id, label, "arguments", {"args": args, "kwargs": kwargs})
                start = clock()
                count["original_invocations"] += 1
                invoked = True
                try:
                    value = original(*args, **kwargs)
                except BaseException as error:
                    timing = elapsed(start)
                    count["original_raises"] += 1
                    count["original_wall_ns"] += timing["wall_ns"]
                    count["original_cpu_ns"] += timing["cpu_ns"]
                    self.active.pop(call_id, None)
                    if full:
                        self.event("original_raised", call_id=call_id, function=label, timing=timing,
                                   error_type=type(error).__name__, message=str(error)[:4096],
                                   aggregate_observation=self.counts if outer else None)
                        details = {"type": type(error).__name__, "message": str(error),
                            "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
                        for name in ("code", "details", "receipt", "stdout", "stderr", "output", "returncode", "cmd"):
                            if hasattr(error, name):
                                details[name] = getattr(error, name)
                        self.capture(call_id, label, "exception", details)
                    raise
                else:
                    timing = elapsed(start)
                    count["original_returns"] += 1
                    count["original_wall_ns"] += timing["wall_ns"]
                    count["original_cpu_ns"] += timing["cpu_ns"]
                    self.active.pop(call_id, None)
                    if full:
                        # Original completion enters the bounded trace before hooks/encoding; only checkpoints are synchronized.
                        self.event("original_returned", call_id=call_id, function=label, timing=timing,
                                   return_type=type(value).__name__, aggregate_observation=self.counts if outer else None)
                    if after_return is not None:
                        try:
                            after_return(value)
                        except BaseException as error:
                            raise self.fail("observer_installation", error, call_id) from error
                    if full:
                        self.capture(call_id, label, "return", value)
                    count["wrapper_returns"] += 1
                    return value
                finally:
                    observed = elapsed(start)
                    count["inclusive_wall_ns"] += observed["wall_ns"]
                    count["inclusive_cpu_ns"] += observed["cpu_ns"]
            except AuditFault:
                count["evidence_failures"] += 1
                if not invoked:
                    count["blocked_before_original"] += 1
                    self.active.pop(call_id, None)
                raise
            finally:
                self.stack.reset(token)
                self.full_depth.reset(depth_token)
        return watched

    def install(self, owner, name, label, full=True, after_return=None):
        original = vars(owner)[name]
        if isinstance(original, classmethod):
            replacement = classmethod(self.wrap(original.__func__, label, full, after_return))
        elif isinstance(original, staticmethod):
            replacement = staticmethod(self.wrap(original.__func__, label, full, after_return))
        elif isinstance(original, property):
            replacement = property(self.wrap(original.fget, label, full), original.fset, original.fdel, original.__doc__)
        else:
            replacement = self.wrap(original, label, full, after_return)
        setattr(owner, name, replacement)
        self.hooks.append((owner, name, original))

    def restore(self):
        for owner, name, original in reversed(self.hooks):
            setattr(owner, name, original)
        self.hooks.clear()

    def snapshot(self):
        return {"counts": self.counts, "call_edges": self.edges, "audit_faults": self.faults,
                "incomplete_calls": dict(self.active), "assigned_call_ids": self.next_call,
                "phases": self.phases, "managed_bytes": self.managed_bytes,
                "emergency_bytes": self.emergency_bytes, "cold_observations": self.cold_observations,
                "trace_storage": self.trace.metadata(),
                "managed_bytes_unit": "reserved trace bytes plus attempted durable control writes",
                "original_completions_buffered_before_encoding": True,
                "outer_call_aggregate_observation_is_not_a_durability_checkpoint": True,
                "abrupt_loss_after_checkpoint_leaves_all_later_calls_unknown": True,
                "inclusive_timings_must_not_be_added": True, "execution_authentication": False,
                "original_timing_includes_nested_observers_but_excludes_own_return_serialization": True,
                "counts_are_not_model_utility_payment_or_consensus": True}

    def close(self):
        try:
            self.checkpoint("process-finalization")
            self.trace.close_and_verify()
        except BaseException as error:
            raise self.fail("trace_finalization", error) from error
        finally:
            for current in self.trace.segments:
                if not current["stream"].closed:
                    current["stream"].close()
            try:
                if self.emergency_bytes:
                    self.emergency.flush()
                    os.fsync(self.emergency.fileno())
            finally:
                self.emergency.close()
