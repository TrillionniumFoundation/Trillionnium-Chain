"""Qualification-only ordinary C calls. No runtime release policy lives here."""
from pathlib import Path
import ctypes as C
import fcntl
import hashlib
import os
import struct
import threading

P = C.c_void_p
U = C.c_uint64
class Result(C.Structure):
    _fields_ = [("status", U), ("value", P)]
class View(C.Structure):
    _fields_ = [("data", P), ("size", U)]
class Signature(C.Structure):
    _fields_ = [("key_id", C.c_ubyte * 32), ("signature", P), ("size", U)]
ERRORS = ["InvalidThreshold", "InvalidKey", "InvalidRoot", "MissingRole", "CrossRoleKey", "RootPin",
          "RootSequence", "RetiredKey", "ClockRollback", "Expired", "WrongAuthority", "CheckpointConflict",
          "NotCurrent", "VersionRollback", "InvalidContent", "RollbackApproval", "UnpublishedActivation",
          "HistoryFull", "InsufficientSignatures", "DuplicateSigner", "UnknownSigner", "SignatureRejected",
          "BundleBinding", "InvalidBundle"]
TRANSITION = {
    "metadata_from_rlm1": (Result, P, U), "metadata_signing_message": (Result, P),
    "bootstrap_pinned": (Result, P, P, U), "accept": (Result, P, P, P, U, U),
    "check_current": (Result, P, U, P, P, U),
    "authority_checkpoint": (View, P), "authority_root_digest": (View, P),
    "authority_root_generation": (U, P), "authority_role_version": (U, P, U),
    "authority_current_content": (View, P, U), "verified_role": (U, P),
    "verified_version": (U, P), "verified_content": (View, P), "verified_checkpoint": (View, P),
    "bytes": (View, P), "error_code": (U, P), "error_display": (Result, P),
    "kind": (U, P), "drop": (U, P),
}
PQ = {
    "seed_copy": (Result, P, U), "public_spki_from_seed": (Result, P),
    "identity_spki": (View, P), "identity_key_id": (View, P),
    "signing_from_owned_seed": (Result, P, P), "sign_exact_message": (Result, P, P, U),
    "signature_bytes": (View, P), "drop": (U, P), "kind": (U, P),
}

# dlopen caches a pathname even after its original descriptor is closed. Keep
# every sealed descriptor for this qualification process lifetime, and share an
# exact image only under its SHA-256 identity. A reused /proc/self/fd/N must never
# select a previously loaded different image after validating new input bytes.
_IMAGE_LOCK = threading.Lock()
_IMAGES = {}


def load_image(raw, name="release-transition"):
    digest = hashlib.sha256(raw).hexdigest()
    with _IMAGE_LOCK:
        if digest in _IMAGES:
            return _IMAGES[digest][1]
        fd = os.memfd_create(name, os.MFD_ALLOW_SEALING)
        try:
            position = 0
            while position < len(raw):
                count = os.write(fd, raw[position:])
                assert count > 0
                position += count
            fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
            library = C.CDLL("/proc/self/fd/" + str(fd))
        except BaseException:
            os.close(fd)
            raise
        _IMAGES[digest] = (fd, library)
        return library


def buffer(raw):
    return C.create_string_buffer(raw, max(1, len(raw)))


def data(view):
    assert view.data or view.size == 0
    return C.string_at(view.data, view.size) if view.size else b""


def metadata_wire(meta):
    previous = meta["previous"]
    return (b"RLPMETA1" + bytes.fromhex(meta["network"])
            + struct.pack("<4Q", meta["role"], meta["generation"], meta["version"], meta["expiry"])
            + bytes.fromhex(meta["checkpoint"]) + struct.pack("<Q", int(previous is not None))
            + (bytes.fromhex(previous) if previous is not None else bytes(32))
            + bytes.fromhex(meta["content"]) + struct.pack("<Q", int(meta["rollback"])))


class Api:
    def __init__(self, image, expected_sha256=None):
        raw = Path(image).read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        if expected_sha256 is not None:
            assert self.sha256 == expected_sha256
        self.library = load_image(raw)
        self.live = set()
        self.t = self.declare("trnm_pq_transition_", TRANSITION)
        self.pq = self.declare("trnm_pq_", PQ)
        self.release = self.declare("trnm_pq_release_", {
            "root_from_rlr1": (Result, P, U), "kind": (U, P), "drop": (U, P)})

    def declare(self, prefix, specs):
        functions = {}
        for name, signature in specs.items():
            function = getattr(self.library, prefix + name)
            function.restype, function.argtypes = signature[0], list(signature[1:])
            functions[name] = function
        return functions

    def own(self, result, kind=None):
        assert result.status == 0 and result.value, (result.status, result.value)
        assert result.value not in self.live
        self.live.add(result.value)
        if kind is not None:
            assert self.t["kind"](result.value) == kind
        return result.value

    def drop(self, value):
        assert value in self.live
        assert self.t["drop"](value) == 0
        self.live.remove(value)

    def bootstrap(self, root_wire, pin, now):
        root_buffer, pin_buffer = buffer(root_wire), buffer(pin)
        root = self.release["root_from_rlr1"](root_buffer, len(root_wire))
        assert root.status == 0 and self.release["kind"](root.value) == 1
        try:
            return self.own(self.t["bootstrap_pinned"](root.value, pin_buffer, now))
        finally:
            assert self.release["drop"](root.value) == 0

    def metadata(self, meta):
        raw = metadata_wire(meta)
        return self.own(self.t["metadata_from_rlm1"](buffer(raw), len(raw)), 2)

    def message(self, meta):
        value = self.metadata(meta)
        try:
            message = self.own(self.t["metadata_signing_message"](value), 4)
            try:
                result = data(self.t["bytes"](message))
                assert len(result) == 184
                return result
            finally:
                self.drop(message)
        finally:
            self.drop(value)

    def result(self, result):
        value = self.own(result)
        try:
            kind = self.t["kind"](value)
            if kind == 255:
                code = self.t["error_code"](value)
                assert 1 <= code <= len(ERRORS)
                text = self.own(self.t["error_display"](value), 6)
                try:
                    display = data(self.t["bytes"](text)).decode()
                finally:
                    self.drop(text)
                assert display == "PQ release rejected: " + ERRORS[code - 1]
                return {"error": ERRORS[code - 1], "display": display}
            if kind == 3:
                return {"role": self.t["verified_role"](value), "version": self.t["verified_version"](value),
                        "content": data(self.t["verified_content"](value)).hex(),
                        "checkpoint": data(self.t["verified_checkpoint"](value)).hex()}
            assert kind == 5
            return {"ok": True}
        finally:
            self.drop(value)

    def snapshot(self, authority):
        return {"root_digest": data(self.t["authority_root_digest"](authority)).hex(),
                "generation": self.t["authority_root_generation"](authority),
                "checkpoint": data(self.t["authority_checkpoint"](authority)).hex(),
                "versions": [self.t["authority_role_version"](authority, role) for role in range(1, 5)],
                "current": [data(self.t["authority_current_content"](authority, role)).hex() or None
                            for role in range(1, 5)]}

    def accept(self, authority, meta, signatures, now):
        value = self.metadata(meta)
        buffers = [buffer(bytes.fromhex(row["signature"])) for row in signatures]
        rows = (Signature * len(signatures))()
        for index, row in enumerate(signatures):
            rows[index].key_id[:] = bytes.fromhex(row["key_id"])
            rows[index].signature = C.cast(buffers[index], P)
            rows[index].size = len(bytes.fromhex(row["signature"]))
        try:
            return self.result(self.t["accept"](authority, value, rows, len(rows), now))
        finally:
            self.drop(value)

    def check(self, authority, role, content, checkpoint, now):
        return self.result(self.t["check_current"](authority, role, buffer(bytes.fromhex(content)),
                                                   buffer(bytes.fromhex(checkpoint)), now))

    def operation(self, authority, row):
        if row["kind"] == "accept":
            observed = self.accept(authority, row["metadata"], row["signatures"], row["at"])
            message = self.message(row["metadata"]).hex()
            assert message == row["message"]
            return {"id": row["id"], "message": message, "result": observed, "state": self.snapshot(authority)}
        assert row["kind"] == "check"
        result = self.check(authority, row["role"], row["content"], row["checkpoint"], row["at"])
        return {"id": row["id"], "result": result, "state": self.snapshot(authority)}
