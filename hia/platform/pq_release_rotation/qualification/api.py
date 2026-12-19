"""Ordinary qualification C calls into the actual composed native owner."""
from pathlib import Path
import ctypes as C
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_transition.qualification.api import (
    Api as TransitionApi, ERRORS, P, U, Result, Signature, View, buffer, data)


class Event(C.Structure):
    _fields_ = [("kind", U), ("at", U), ("candidate", P), ("first", P),
                ("first_count", U), ("second", P), ("second_count", U)]


def signatures(rows):
    keep = [buffer(bytes.fromhex(row["signature"])) for row in rows]
    values = (Signature * len(rows))()
    for index, row in enumerate(rows):
        values[index].key_id[:] = bytes.fromhex(row["key_id"])
        values[index].signature = C.cast(keep[index], P)
        values[index].size = len(bytes.fromhex(row["signature"]))
    return values, keep


class Api(TransitionApi):
    def __init__(self, image, expected_sha256=None):
        super().__init__(image, expected_sha256)
        self.rotation_live = set()
        self.r = self.declare("trnm_pq_rotation_", {
            "bootstrap_pinned": (Result, P, P, U),
            "rotate_root": (Result, P, P, P, U, P, U, U),
            "recover_pinned": (Result, P, P, U, P, U, P),
            "accept": (Result, P, P, P, U, U), "check_current": (Result, P, U, P, P, U),
            "authority_checkpoint": (View, P), "authority_root_digest": (View, P),
            "authority_root_generation": (U, P), "authority_role_version": (U, P, U),
            "authority_current_content": (View, P, U), "bytes": (View, P),
            "error_code": (U, P), "error_display": (Result, P), "kind": (U, P), "drop": (U, P)})
        self.release.update(self.declare("trnm_pq_release_", {
            "root_signing_message": (Result, P), "message_bytes": (View, P)}))

    def own_rotation(self, result, kind=None):
        assert result.status == 0 and result.value, (result.status, result.value)
        assert result.value not in self.rotation_live
        self.rotation_live.add(result.value)
        if kind is not None:
            assert self.r["kind"](result.value) == kind
        return result.value

    def drop_rotation(self, value):
        assert value in self.rotation_live
        assert self.r["drop"](value) == 0
        self.rotation_live.remove(value)

    def root(self, raw):
        value = self.release["root_from_rlr1"](buffer(raw), len(raw))
        assert value.status == 0 and value.value and self.release["kind"](value.value) == 1
        return value.value

    def root_message(self, raw):
        root = self.root(raw)
        try:
            value = self.release["root_signing_message"](root)
            assert value.status == 0 and value.value and self.release["kind"](value.value) == 4
            try:
                result = data(self.release["message_bytes"](value.value))
                assert len(result) == 94
                return result
            finally:
                assert self.release["drop"](value.value) == 0
        finally:
            assert self.release["drop"](root) == 0

    def bootstrap(self, root_wire, pin, now):
        root = self.root(root_wire)
        try:
            return self.own_rotation(self.r["bootstrap_pinned"](root, buffer(pin), now))
        finally:
            assert self.release["drop"](root) == 0

    def rotation_observation(self, value):
        kind = self.r["kind"](value)
        if kind == 255:
            code = self.r["error_code"](value)
            assert 1 <= code <= len(ERRORS)
            text = self.own_rotation(self.r["error_display"](value), 3)
            try:
                display = data(self.r["bytes"](text)).decode()
            finally:
                self.drop_rotation(text)
            assert display == "PQ release rejected: " + ERRORS[code - 1]
            return {"error": ERRORS[code - 1], "display": display}
        if kind == 1:
            return {"state": self.snapshot(value)}
        assert kind == 2
        result = data(self.r["bytes"](value))
        assert len(result) == 32
        return {"checkpoint": result.hex()}

    def rotation_result(self, result):
        value = self.own_rotation(result)
        try:
            return self.rotation_observation(value)
        finally:
            self.drop_rotation(value)

    def snapshot(self, authority):
        return {"root_digest": data(self.r["authority_root_digest"](authority)).hex(),
                "generation": self.r["authority_root_generation"](authority),
                "checkpoint": data(self.r["authority_checkpoint"](authority)).hex(),
                "versions": [self.r["authority_role_version"](authority, role) for role in range(1, 5)],
                "current": [data(self.r["authority_current_content"](authority, role)).hex() or None
                            for role in range(1, 5)]}

    def accept(self, authority, meta, rows, now):
        value = self.metadata(meta)
        batch, keep = signatures(rows)
        try:
            return self.result(self.r["accept"](authority, value, batch, len(batch), now))
        finally:
            self.drop(value)

    def check(self, authority, role, content, checkpoint, now):
        return self.result(self.r["check_current"](authority, role, buffer(bytes.fromhex(content)),
                                                   buffer(bytes.fromhex(checkpoint)), now))

    def rotate(self, authority, raw, old_rows, new_rows, now):
        root = self.root(raw)
        old, old_keep = signatures(old_rows)
        new, new_keep = signatures(new_rows)
        try:
            return self.rotation_result(self.r["rotate_root"](authority, root, old, len(old), new, len(new), now))
        finally:
            assert self.release["drop"](root) == 0

    def recover(self, initial_root, pin, initialized_at, events, checkpoint):
        root = self.root(initial_root)
        owned_roots, owned_metadata, keep = [], [], []
        rows = (Event * len(events))()
        try:
            for index, event in enumerate(events):
                if event["kind"] == "rotate":
                    candidate = self.root(bytes.fromhex(event["root"]))
                    owned_roots.append(candidate)
                    first, first_keep = signatures(event["old_signatures"])
                    second, second_keep = signatures(event["new_signatures"])
                    rows[index] = Event(1, event["at"], candidate, C.cast(first, P), len(first),
                                        C.cast(second, P), len(second))
                    keep.extend((first, second, first_keep, second_keep))
                else:
                    assert event["kind"] == "accept"
                    candidate = self.metadata(event["metadata"])
                    owned_metadata.append(candidate)
                    first, first_keep = signatures(event["signatures"])
                    rows[index] = Event(2, event["at"], candidate, C.cast(first, P), len(first), None, 0)
                    keep.extend((first, first_keep))
            return self.own_rotation(self.r["recover_pinned"](root, buffer(pin), initialized_at,
                                      rows, len(rows), buffer(checkpoint)))
        finally:
            for candidate in owned_metadata:
                self.drop(candidate)
            for candidate in owned_roots:
                assert self.release["drop"](candidate) == 0
            assert self.release["drop"](root) == 0
