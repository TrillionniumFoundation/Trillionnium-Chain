"""Exact large-bytes evidence pool. No scientific imports or execution."""
import hashlib
import os

RAW_THRESHOLD_BYTES = 64 * 1024
MAX_SINGLE_RAW_BYTES = 8 * 1024 * 1024
MAX_RAW_BYTES = 64 * 1024 * 1024
MAX_RAW_OBJECTS = 1024
MAX_RAW_REFERENCES = 50000


class RawPoolFailure(RuntimeError):
    pass


class BytePool:
    def __init__(self, root):
        self.root = root
        self.directory = root / "raw_objects"
        self.directory.mkdir(mode=0o700, exist_ok=False)
        self.entries, self.pending = {}, []
        self.references = self.observed_bytes = self.unique_bytes = 0
        self.reference_attempts = self.reference_failures = self.attempted_bytes = 0
        self.full_compare_bytes = self.write_readback_bytes = 0
        self.write_attempts = self.write_completed = self.partial_write_attempts = 0
        self.pending_admitted_bytes = 0
        self.failure = None

    def _read(self, path, maximum):
        with path.open("rb") as handle:
            data = handle.read(maximum + 1)
        if len(data) > maximum:
            raise RawPoolFailure("raw object exceeds its predeclared size")
        return data

    def _record_failure(self, phase, error, relative=None, input_bytes=None):
        if self.failure is None:
            self.failure = {"phase": phase, "type": type(error).__name__,
                            "message": str(error)[:4096], "path": relative,
                            "actual_input_bytes": input_bytes,
                            "partial_file_may_exist": self.pending_admitted_bytes > 0}

    def reference(self, value):
        self.reference_attempts += 1
        size = len(value) if type(value) is bytes else None
        if size is not None:
            self.attempted_bytes += size
        relative = None
        try:
            if type(value) is not bytes or not RAW_THRESHOLD_BYTES <= size <= MAX_SINGLE_RAW_BYTES:
                raise RawPoolFailure("exact large bytes within fixed raw-object cap required")
            if self.reference_attempts > MAX_RAW_REFERENCES:
                raise RawPoolFailure("raw-reference admission limit")
            digest = hashlib.sha256(value).hexdigest()
            relative = "raw_objects/" + digest + ".bin"
            path = self.root / relative
            if digest in self.entries:
                entry = self.entries[digest]
                if entry["bytes"] != size or entry["path"] != relative:
                    raise RawPoolFailure("raw digest metadata collision")
                saved = self._read(path, entry["bytes"])
                self.full_compare_bytes += len(saved)
                if saved != value:
                    raise RawPoolFailure("repeated raw object differs from complete original bytes")
                entry["references"] += 1
                entry["repeated_full_comparisons"] += 1
            else:
                if len(self.entries) >= MAX_RAW_OBJECTS or self.unique_bytes + size > MAX_RAW_BYTES:
                    raise RawPoolFailure("raw object count/total admission limit")
                self.write_attempts += 1
                self.pending_admitted_bytes = size
                try:
                    with path.open("xb") as handle:
                        if handle.write(value) != size:
                            raise OSError("short raw-object write")
                        handle.flush()
                    saved = self._read(path, size)
                    self.write_readback_bytes += len(saved)
                    if saved != value:
                        raise RawPoolFailure("new raw object readback differs")
                except BaseException:
                    self.partial_write_attempts += 1
                    raise
                self.write_completed += 1
                self.unique_bytes += size
                self.pending_admitted_bytes = 0
                self.entries[digest] = {"path": relative, "bytes": size, "sha256": digest,
                                        "references": 1, "repeated_full_comparisons": 0,
                                        "new_object_full_readback_verified": True}
                self.pending.append(path)
            self.references += 1
            self.observed_bytes += size
            return {"$": "bytes_ref", "length": size, "sha256": digest, "path": relative}
        except BaseException as error:
            self.reference_failures += 1
            self._record_failure("reference", error, relative, size)
            raise

    def flush(self):
        try:
            for path in self.pending:
                with path.open("rb") as handle:
                    os.fsync(handle.fileno())
            if self.pending:
                descriptor = os.open(str(self.directory), os.O_RDONLY)
                try:
                    os.fsync(descriptor)
                finally:
                    os.close(descriptor)
            self.pending.clear()
        except BaseException as error:
            self._record_failure("checkpoint_fsync", error)
            raise

    def snapshot(self):
        return {"schema": "hepta.sparse-once.raw-bytes-pool.v1",
                "raw_threshold_bytes": RAW_THRESHOLD_BYTES,
                "limits": {"single_raw_bytes": MAX_SINGLE_RAW_BYTES, "raw_total_bytes": MAX_RAW_BYTES,
                           "raw_objects": MAX_RAW_OBJECTS, "raw_references": MAX_RAW_REFERENCES},
                "objects": tuple(dict(entry) for entry in self.entries.values()),
                "object_count": len(self.entries), "references": self.references,
                "reference_attempts": self.reference_attempts, "reference_failures": self.reference_failures,
                "attempted_raw_bytes": self.attempted_bytes,
                "reference_attempts_eq_returns_plus_failures":
                    self.reference_attempts == self.references + self.reference_failures,
                "raw_unique_bytes": self.unique_bytes, "raw_observed_reference_bytes": self.observed_bytes,
                "repeated_full_compare_bytes": self.full_compare_bytes,
                "new_object_readback_bytes": self.write_readback_bytes,
                "write_attempts": self.write_attempts, "write_completed": self.write_completed,
                "partial_write_attempts": self.partial_write_attempts,
                "pending_admitted_bytes": self.pending_admitted_bytes,
                "pending_fsync_paths": tuple(path.relative_to(self.root).as_posix() for path in self.pending),
                "failure": self.failure,
                "content_deduplication_does_not_reduce_scientific_call_or_parse_counts": True,
                "byte_value_reconstruction_is_lossless": self.failure is None,
                "immutable_bytes_python_is_identity_not_claimed": True,
                "uncheckpointed_suffix_may_be_unknown": True}
