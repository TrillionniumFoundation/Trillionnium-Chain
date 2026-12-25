"""Exact inverse for four native sources normalized during publication.

The fixed native qualification remains a separate record. Current source maps
always bind physical bytes, including this reader and every complete inverse.
"""
import hashlib

PROJECTIONS = {
    "hia/platform/worker_journal_ack_append_aarch64_v1/directory_helpers.inc": {
        "before": {
            "bytes": 6709,
            "sha256": "77891497c2f5f76c0406a356eeee79803537294b73ec93eb89f3f789c9d7c6b3"
        },
        "after": {
            "bytes": 6708,
            "sha256": "eb83a470e611e233758bf2ad06692fef460750079e4df61c079573b2ad23adc9"
        },
        "kind": "remove_one_terminal_lf"
    },
    "hia/platform/worker_journal_ack_append_aarch64_v1/directory_macros.inc": {
        "before": {
            "bytes": 662,
            "sha256": "0fe9e8dad872b4d25495596911da74d7e5864edd9d0ac4cce4e24fbcadde3c6c"
        },
        "after": {
            "bytes": 661,
            "sha256": "a57df6f6c076de0ce2a857529e7e7ff16ceea728fa4c6db9f5ecc9b159d98883"
        },
        "kind": "remove_one_terminal_lf"
    },
    "hia/platform/worker_journal_read_aarch64_v1/authoring/generate_emitter.py": {
        "before": {
            "bytes": 5236,
            "sha256": "e090c23d2b4e483f5e5f1260714c3d212db6f5d42a027a63a1a8a616fc18c0fc"
        },
        "after": {
            "bytes": 5256,
            "sha256": "09d17c2d8ad32e4a5abb28508b98cd0fde60291038a39827e70d56eff8185f13"
        },
        "kind": "authoring_final_lf_normalization",
        "before_span_hex": "2072657475726e20756e697175655f76616c75657328736f75726365292e656e636f646528290a",
        "after_span_hex": "2072657475726e20756e697175655f76616c75657328736f75726365292e656e636f646528292e72656d6f76657375666669782862225c6e22290a"
    },
    "hia/platform/worker_journal_read_aarch64_v1/emitter.hepta": {
        "before": {
            "bytes": 111451,
            "sha256": "250b243c7cfa77f15e640eb64165fe36fb350d996c8652f9d4926673fad25787"
        },
        "after": {
            "bytes": 111450,
            "sha256": "1e1e3bb5e76c7ce17081451cb361711264f3ce8fe8ea98a7f4237d0d2201e440"
        },
        "kind": "remove_one_terminal_lf"
    }
}

def need(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def qualified_bytes(name, raw):
    row = PROJECTIONS.get(name)
    if row is None:
        return raw, None
    current = identity(raw)
    if current == row["before"]:
        return raw, None
    need(current == row["after"], "exact normalized native source required: " + name)
    if row["kind"] == "remove_one_terminal_lf":
        need(raw.endswith(b"\n"), "original terminal newline retained")
        restored = raw + b"\n"
        forward = restored[:-1]
    else:
        need(row["kind"] == "authoring_final_lf_normalization",
             "only the fixed complete authoring return span")
        old = bytes.fromhex(row["before_span_hex"])
        new = bytes.fromhex(row["after_span_hex"])
        need(raw.count(new) == 1, "unique normalized authoring return")
        restored = raw.replace(new, old, 1)
        need(restored.count(old) == 1, "unique original authoring return")
        forward = restored.replace(old, new, 1)
    need(identity(restored) == row["before"] and forward == raw,
         "complete qualified native source inverse and forward identity")
    return restored, {
        "kind": row["kind"], "qualified": row["before"], "current": row["after"],
        "complete_inverse_and_forward_equal": True,
    }
