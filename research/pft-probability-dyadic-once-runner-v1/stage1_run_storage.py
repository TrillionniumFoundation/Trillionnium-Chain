"""Bounded combined event/value trace; explicit checkpoint prefixes, no target code."""
import hashlib
import json
import os
from pathlib import Path
import time

IO_PROFILE = {
    "schema": "trnm.pft.stage1-observer-io-profile.v2",
    "maximum_buffer_bytes": 1048576, "maximum_event_payload_bytes": 524288,
    "maximum_capture_payload_bytes": 8388608, "maximum_trace_records": 1000000,
    "maximum_trace_bytes": 268435456, "maximum_segment_bytes": 16777216,
    "maximum_segments": 64, "maximum_checkpoint_bytes": 8388608,
    "main_checkpoints": ["observers-ready", "each-original-test-end", "process-finalization"],
    "cold_checkpoints": ["process-finalization"],
    "buffer_pressure_writes_without_fsync": True, "per_event_or_capture_fsync": False,
    "checkpoint_trace_and_marker_fsync": True,
    "normal_close_does_not_resync_an_unchanged_trace": True,
    "hard_termination_uncheckpointed_suffix": "unknown-not-zero",
}


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


class StorageFault(RuntimeError):
    pass


class TraceSpool:
    def __init__(self, output, reserve, persist_new):
        self.output = Path(output)
        self.reserve, self.persist_new = reserve, persist_new
        (self.output/"checkpoints").mkdir(exist_ok=False)
        (self.output/"trace").mkdir(exist_ok=False)
        self.segments = []
        self._new_segment()
        self.buffer = bytearray()
        self.sequence = self.accepted_bytes = self.written_sequence = self.written_bytes = 0
        self.event_records = self.capture_records = 0
        self.synced_sequence = self.synced_bytes = 0
        self.prefix_hash = hashlib.sha256()
        self.checkpoint_attempts = self.checkpoint_returns = 0
        self.last_checkpoint = None
        self.partial_append_possible = self.closed = False
        self.readback = {"status": "not-performed"}
        self.phases = {name: {"attempts": 0, "returns": 0, "wall_ns": 0, "cpu_ns": 0}
            for name in ("event_encode", "trace_append", "trace_sync", "checkpoint_persist", "terminal_readback")}

    def _new_segment(self):
        if len(self.segments) >= IO_PROFILE["maximum_segments"]:
            raise StorageFault("trace_segment_count_budget")
        path = self.output/"trace"/("%06d.jsonl" % (len(self.segments)+1))
        self.segments.append({"path": path, "stream": path.open("xb", buffering=0),
            "accepted_bytes": 0, "written_bytes": 0, "synced_bytes": 0, "hash": hashlib.sha256()})

    def segment_records(self):
        return [{"path": str(x["path"].relative_to(self.output)), "bytes": x["written_bytes"],
                 "sha256": x["hash"].hexdigest()} for x in self.segments]

    def measured(self, name, invoke):
        started, returned = clock(), False
        self.phases[name]["attempts"] += 1
        try:
            result = invoke()
            returned = True
            return result
        finally:
            phase = self.phases[name]
            phase["returns"] += int(returned)
            phase["wall_ns"] += time.perf_counter_ns()-started[0]
            phase["cpu_ns"] += time.process_time_ns()-started[1]

    def append_event(self, value):
        raw = self.measured("event_encode", lambda: json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())
        return self.append_payload("event", raw)

    def append_payload(self, kind, payload):
        if self.closed or self.partial_append_possible:
            raise StorageFault("trace_spool_not_writable")
        if kind not in ("event", "capture") or type(payload) is not bytes:
            raise StorageFault("trace_payload_type")
        cap = IO_PROFILE["maximum_"+kind+"_payload_bytes"]
        if len(payload) > cap or self.sequence >= IO_PROFILE["maximum_trace_records"]:
            raise StorageFault("trace_record_budget")
        sequence = self.sequence+1
        raw = (b'{"record_type":"'+kind.encode()+b'","trace_sequence":'+str(sequence).encode()
               +b',"'+kind.encode()+b'":'+payload+b"}\n")
        if len(raw) > IO_PROFILE["maximum_segment_bytes"]:
            raise StorageFault("single_trace_record_exceeds_segment_budget")
        if self.accepted_bytes+len(raw) > IO_PROFILE["maximum_trace_bytes"]:
            raise StorageFault("trace_byte_budget")
        if self.segments[-1]["accepted_bytes"]+len(raw) > IO_PROFILE["maximum_segment_bytes"]:
            self.flush_buffer()
            self._new_segment()
        if len(self.buffer)+len(raw) > IO_PROFILE["maximum_buffer_bytes"]:
            self.flush_buffer()
        self.reserve(len(raw))
        current = self.segments[-1]
        locator = {"stream": str(current["path"].relative_to(self.output)), "trace_sequence": sequence,
                   "offset": current["accepted_bytes"], "global_trace_offset": self.accepted_bytes,
                   "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                   "payload_sha256": hashlib.sha256(payload).hexdigest()}
        self.sequence, self.accepted_bytes = sequence, self.accepted_bytes+len(raw)
        current["accepted_bytes"] += len(raw)
        self.event_records += int(kind == "event")
        self.capture_records += int(kind == "capture")
        try:
            if len(raw) > IO_PROFILE["maximum_buffer_bytes"]:
                self.write_batch(raw, sequence)
            else:
                self.buffer.extend(raw)
                if len(self.buffer) == IO_PROFILE["maximum_buffer_bytes"]:
                    self.flush_buffer()
        except BaseException:
            self.partial_append_possible = True
            raise
        return locator

    def write_batch(self, raw, last_sequence):
        current = self.segments[-1]
        def append():
            try:
                if current["stream"].write(raw) != len(raw):
                    raise StorageFault("short_trace_batch_write")
                current["stream"].flush()
            except BaseException:
                self.partial_append_possible = True
                raise
            current["written_bytes"] += len(raw)
            current["hash"].update(raw)
            self.prefix_hash.update(raw)
            self.written_bytes += len(raw)
            self.written_sequence = last_sequence
        self.measured("trace_append", append)

    def flush_buffer(self):
        if self.partial_append_possible:
            raise StorageFault("uncertain_trace_suffix_must_not_be_reappended")
        if self.buffer:
            self.write_batch(bytes(self.buffer), self.sequence)
            self.buffer.clear()

    def commit(self, reason, state):
        self.checkpoint_attempts += 1
        index = self.checkpoint_attempts
        self.flush_buffer()
        if self.written_bytes != self.synced_bytes:
            for current in self.segments:
                if current["written_bytes"] != current["synced_bytes"]:
                    def sync():
                        os.fsync(current["stream"].fileno())
                        current["synced_bytes"] = current["written_bytes"]
                    self.measured("trace_sync", sync)
            self.synced_sequence, self.synced_bytes = self.written_sequence, self.written_bytes
        record = {"schema": "trnm.pft.stage1-checkpoint-prefix.v2", "checkpoint_index": index,
            "reason": reason, "trace_sequence": self.synced_sequence, "trace_bytes": self.synced_bytes,
            "trace_prefix_sha256": self.prefix_hash.hexdigest(), "segments": self.segment_records(),
            "state_at_checkpoint": state,
            "suffix_after_this_prefix": "unknown-if-no-later-complete-terminal-receipt",
            "durability_scope": "OS file fsync returned; no physical-storage or crash-survival attestation",
            "marker_own_persistence_timing_excluded": True}
        raw = (json.dumps(record, sort_keys=True, allow_nan=False)+"\n").encode()
        if len(raw) > IO_PROFILE["maximum_checkpoint_bytes"]:
            raise StorageFault("checkpoint_record_budget")
        path = self.output/"checkpoints"/("%06d.json" % index)
        self.measured("checkpoint_persist", lambda: self.persist_new(path, raw))
        self.checkpoint_returns += 1
        self.last_checkpoint = {"index": index, "reason": reason, "trace_sequence": self.synced_sequence,
            "trace_bytes": self.synced_bytes, "trace_prefix_sha256": self.prefix_hash.hexdigest(),
            "segments": self.segment_records(), "marker_path": str(path.relative_to(self.output)), "marker_sha256": hashlib.sha256(raw).hexdigest()}

    def close_and_verify(self):
        if self.closed:
            raise StorageFault("trace_spool_already_closed")
        for current in self.segments:
            current["stream"].close()
        self.closed = True
        def verify():
            if self.buffer or self.partial_append_possible or self.last_checkpoint is None:
                raise StorageFault("terminal_trace_suffix_not_complete")
            digest, sequence, size = hashlib.sha256(), 0, 0
            events, captures = 0, 0
            maximum = IO_PROFILE["maximum_capture_payload_bytes"]+512
            for segment in self.segment_records():
                local_digest, local_size = hashlib.sha256(), 0
                with (self.output/segment["path"]).open("rb") as stream:
                    while True:
                        raw = stream.readline(maximum+1)
                        if not raw:
                            break
                        if len(raw) > maximum or not raw.endswith(b"\n"):
                            raise StorageFault("terminal_trace_record_budget_or_partial_line")
                        value = json.loads(raw)
                        sequence += 1
                        if value.get("trace_sequence") != sequence or sequence > IO_PROFILE["maximum_trace_records"]:
                            raise StorageFault("terminal_trace_sequence")
                        kind = value.get("record_type")
                        if kind not in ("event", "capture") or type(value.get(kind)) is not dict:
                            raise StorageFault("terminal_trace_record_type")
                        events += int(kind == "event")
                        captures += int(kind == "capture")
                        digest.update(raw)
                        local_digest.update(raw)
                        size += len(raw)
                        local_size += len(raw)
                if local_size != segment["bytes"] or local_digest.hexdigest() != segment["sha256"]:
                    raise StorageFault("terminal_segment_identity")
            expected = self.last_checkpoint
            if (sequence != self.sequence or sequence != expected["trace_sequence"]
                    or size != expected["trace_bytes"] or digest.hexdigest() != expected["trace_prefix_sha256"]
                    or events != self.event_records or captures != self.capture_records):
                raise StorageFault("terminal_trace_prefix_identity")
            self.readback = {"status": "verified", "trace_sequence": sequence,
                "bytes": size, "sha256": digest.hexdigest(), "events": events, "captures": captures}
        try:
            self.measured("terminal_readback", verify)
        except BaseException as error:
            self.readback = {"status": "failed", "error_type": type(error).__name__, "message": str(error)[:4096]}
            raise

    def metadata(self):
        previous = self.last_checkpoint["trace_sequence"] if self.last_checkpoint else 0
        checkpointed = previous == self.sequence and not self.buffer and not self.partial_append_possible
        return {"io_profile": IO_PROFILE, "records_accepted": self.sequence,
            "events_accepted": self.event_records, "captures_accepted": self.capture_records,
            "records_written_without_durability_claim": self.written_sequence,
            "trace_bytes_written": self.written_bytes, "buffered_bytes": len(self.buffer),
            "segments": self.segment_records(),
            "last_sync_completed_sequence": self.synced_sequence, "last_successful_checkpoint": self.last_checkpoint,
            "records_after_last_successful_checkpoint": self.sequence-previous,
            "hard_termination_suffix_after_last_checkpoint": "unknown-not-zero",
            "partial_append_possible": self.partial_append_possible,
            "checkpoint_attempts": self.checkpoint_attempts, "checkpoint_returns": self.checkpoint_returns,
            "all_accepted_records_checkpointed": checkpointed,
            "normal_terminal_trace_complete": self.closed and checkpointed and self.readback["status"] == "verified",
            "terminal_readback": self.readback, "phases": self.phases,
            "nested_timing_values_must_not_be_added": True}
