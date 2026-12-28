"""Opt-in immutable physical sharing for the original V2 checkpoint objects.

Native checkpoint/CAS remains the only mutable authority. This store has no
index, local HEAD, garbage collector, replayed authorization, or migration write.
All active writers must understand this representation. Mixed legacy writers
that create a second representation make that logical key unavailable.
"""

import os
import stat
import uuid

import useful_learning_gate as gate
import checkpoint_history_codec as codec
from checkpoint_owner import _TransitionPlan
from checkpoint_transport import (
    ImmutableObjects, MAX_OBJECT_BYTES, MAX_STORED_BYTES, canonical, decode,
    identity, object_digest,
)


class SharedHistoryObjectsV1(ImmutableObjects):
    """Same pinned directory, materialization lock, quotas and raw-object reader."""

    SUFFIXES = (".json", codec.DELTA_SUFFIX, codec.VIEW_SUFFIX)

    def _locate(self, key):
        gate.root(key)
        self.revalidate()
        found = []
        for suffix in self.SUFFIXES:
            try:
                meta = os.stat(key + suffix, dir_fd=self.fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            gate.require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.geteuid()
                         and stat.S_IMODE(meta.st_mode) == 0o600, "private regular representation required")
            found.append(suffix)
        self.revalidate()
        gate.require(len(found) <= 1, "ambiguous physical representations")
        return found[0] if found else None

    def _read_named(self, key, suffix):
        fd = os.open(key + suffix, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
                     dir_fd=self.fd)
        with os.fdopen(fd, "rb") as stream:
            meta = os.fstat(stream.fileno())
            gate.require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.geteuid()
                         and stat.S_IMODE(meta.st_mode) == 0o600, "private regular representation required")
            gate.require(meta.st_size <= MAX_OBJECT_BYTES, "owner object capacity")
            raw = stream.read(MAX_OBJECT_BYTES + 1)
        value = decode(raw)
        self.revalidate()
        return raw, value

    def _read_one(self, key):
        suffix = self._locate(key)
        if suffix is None:
            raise FileNotFoundError("logical object representation is absent: " + key)
        raw, value = self._read_named(key, suffix)
        if suffix == ".json":
            gate.require(object_digest(raw) == key, "owner object identity differs")
        else:
            codec.record_header(value, key, suffix)
        return suffix, raw, value

    def _raw_event(self, key):
        suffix, raw, value = self._read_one(key)
        gate.require(suffix == ".json", "physical event must retain original raw representation")
        return raw, value

    def get(self, key):
        """Verify the complete predecessor closure, then return independent JSON."""
        gate.root(key)
        current_key = key
        expected_generation = None
        frames, seen = [], set()
        consumed = 0

        def account(raw):
            nonlocal consumed
            consumed += len(raw)
            # A conforming chain is read twice; raw events and base are read once.
            # This is an input-byte bound, not a peak-RSS or elapsed-time promise.
            gate.require(consumed <= 2 * MAX_STORED_BYTES, "physical history read budget")

        while True:
            gate.require(current_key not in seen and len(seen) < codec.MAX_HISTORY_NODES + 1,
                         "physical predecessor cycle or depth")
            seen.add(current_key)
            suffix, raw, value = self._read_one(current_key)
            account(raw)
            if suffix == ".json":
                if frames:
                    codec.validate_state(value)
                    gate.require(value["generation"] == expected_generation, "physical raw base generation")
                break
            if suffix == codec.VIEW_SUFFIX:
                gate.require(not frames, "terminal view cannot be a state predecessor")
                expected_generation = value["base_generation"]
            else:
                if expected_generation is not None:
                    gate.require(value["generation"] == expected_generation, "physical chain generation")
                expected_generation = value["generation"] - 1
            predecessor = codec.record_header(value, current_key, suffix)
            frames.append((current_key, suffix, object_digest(raw)))
            current_key = predecessor
            del raw, value

        # Keep one logical state plus O(depth) fixed-size frame metadata. Encoding,
        # decoding and validation use additional bounded O(state-size) buffers.
        for logical_key, expected_suffix, physical_pin in reversed(frames):
            suffix, raw, record = self._read_one(logical_key)
            account(raw)
            gate.require(suffix == expected_suffix and object_digest(raw) == physical_pin,
                         "physical representation changed during read")
            if suffix == codec.DELTA_SUFFIX:
                event_raw, event = self._raw_event(record["event_root"])
                account(event_raw)
                codec.apply_delta_in_place(value, record, event)
                del event_raw, event
            else:
                value = codec.apply_view(value, record)
            del raw, record
        gate.require(identity(value) == key, "logical read identity differs")
        self.revalidate()
        # Never leak reconstruction aliases or a mutable private cache.
        return decode(canonical(value))

    def _write_record(self, key, suffix, raw, expected):
        temporary = ".pending-history-" + uuid.uuid4().hex
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600, dir_fd=self.fd)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, key + suffix, src_dir_fd=self.fd, dst_dir_fd=self.fd,
                        follow_symlinks=False)
            except FileExistsError:
                gate.require(canonical(self.get(key)) == expected, "existing logical object differs")
        finally:
            # Only this live attempt's temporary is removed. Crash leftovers and
            # orphaned immutable records remain retained and count against quota.
            os.unlink(temporary, dir_fd=self.fd)
            os.fsync(self.fd)
        self.revalidate()
        return key

    def _persist(self, value, suffix, make_record):
        expected = canonical(value)
        key = object_digest(expected)
        with self._materializing():
            # Only absence of the requested leaf permits a new write. A present
            # recipe with a missing dependency must fail, never trigger fallback.
            present = self._locate(key)
            if present is not None:
                gate.require(canonical(self.get(key)) == expected, "existing logical object differs")
                os.fsync(self.fd)
                return key
            record = make_record(key)
            raw = canonical(record)
            # Quota sums directory-entry st_size, not allocated blocks. A
            # link-before-unlink exit can retain temporary and final names.
            self._check_capacity(2 * len(raw))
            if suffix == ".json":
                gate.require(raw == expected, "raw representation mismatch")
                self._write_new(key, raw)
            else:
                codec.record_header(record, key, suffix)
                self._write_record(key, suffix, raw, expected)
            gate.require(canonical(self.get(key)) == expected, "materialized logical readback differs")
            self.revalidate()
            return key

    def put(self, value):
        # Existing delta/view is reused before capacity admission or raw creation.
        return self._persist(value, ".json", lambda key: value)

    def put_state_delta(self, value, base_key, event_key):
        gate.root(base_key)
        gate.root(event_key)

        def make(key):
            base = self.get(base_key)
            _, event = self._raw_event(event_key)
            record = codec.build_delta(base_key, base, event_key, event, value)
            gate.require(record["logical_root"] == key, "physical state builder identity")
            return record

        return self._persist(value, codec.DELTA_SUFFIX, make)

    def put_terminal_view(self, value, base_key):
        gate.root(base_key)

        def make(key):
            record = codec.build_view(value, base_key, self.get(base_key))
            gate.require(record["logical_root"] == key, "physical terminal builder identity")
            return record

        return self._persist(value, codec.VIEW_SUFFIX, make)


class SharedHistoryMaterializerV1:
    """Physical representation strategy; never an installed or current capability."""

    def __init__(self, objects):
        gate.require(isinstance(objects, SharedHistoryObjectsV1), "shared-history object store required")
        self.objects = objects

    def preflight(self, plans):
        """Check the whole planned closure before any missing leaf is created."""
        gate.require(type(plans) is tuple and 1 <= len(plans) <= 3, "planned closure tuple")
        for planned in plans:
            gate.require(type(planned) is _TransitionPlan, "original transition plan required")
            gate.require(type(planned.object_bytes) is tuple and len(planned.object_bytes) in (2, 3)
                         and all(type(raw) is bytes for raw in planned.object_bytes), "transition object tuple")
            for raw in planned.object_bytes:
                value = decode(raw)
                key = identity(value)
                if self.objects._locate(key) is not None:
                    gate.require(canonical(self.objects.get(key)) == raw,
                                 "existing planned logical object differs")

    def materialize(self, planned):
        gate.require(type(planned) is _TransitionPlan, "original transition plan required")
        gate.require(type(planned.object_bytes) is tuple and len(planned.object_bytes) in (2, 3)
                     and all(type(raw) is bytes for raw in planned.object_bytes), "transition object tuple")
        gate.require(planned.object_bytes[-1] == planned.state_bytes, "transition final state binding")
        event = decode(planned.object_bytes[-2])
        state = decode(planned.state_bytes)
        codec.validate_state(state)
        event_key = identity(event)
        gate.require(planned.request_bytes == canonical(event["request"])
                     and state["last_event"] == event_key
                     and state["generation"] == event["generation"], "transition materialization binding")
        operation = event["request"]["operation"]
        self.preflight((planned,))
        if len(planned.object_bytes) == 3:
            gate.require(operation == "close_study" and event["before_state"] is not None,
                         "terminal view transition")
            terminal = decode(planned.object_bytes[0])
            gate.require(self.objects.put_terminal_view(terminal, event["before_state"]) == identity(terminal),
                         "terminal view identity differs")
        else:
            gate.require(operation != "close_study", "missing terminal view")
        gate.require(self.objects.put(event) == event_key, "raw event identity differs")
        if event["generation"] == 0:
            gate.require(operation == "initialize" and event["before_state"] is None,
                         "raw genesis state boundary")
            state_key = self.objects.put(state)
        else:
            state_key = self.objects.put_state_delta(state, event["before_state"], event_key)
        gate.require(state_key == identity(state), "state representation identity differs")
