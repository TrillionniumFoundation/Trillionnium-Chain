"""Strict byte-level native composition and typed manual input framing."""
from pathlib import Path
import hashlib
import struct
from hia.platform.worker_clock.elf_profile import inspect_owned_shared_elf
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_private_automatic_submission.contract import (
    verify_renamed_hia_object, verify_hia_text, IMPORTS, COMPILER_SHA256)

PUBLIC = ("trnm_worker_private_automatic_submission_v1", "trnm_worker_private_manual_append_v1",
          "trnm_worker_private_manual_submission_v1", "trnm_worker_private_owner_context_v1")
RESULT = struct.Struct("<32Q")
MAGIC = int.from_bytes(b"WPMSUB01", "little")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def request(task, worker, commitment, result, salt):
    fields = (worker, commitment, result, salt)
    return struct.pack("<8s5Q", b"WPMREQ01", task, *(len(value) for value in fields)) + b"".join(fields)


def inspect_product(library, objects, file_image):
    raw = Path(library).read_bytes()
    profile = inspect_owned_shared_elf(raw, PUBLIC)
    require(tuple(profile["unresolved_imports"]) == IMPORTS, "Typed owner introduced an unreviewed platform import")
    header, sections, symbols, _ = elf(raw)
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * header[9]) for index in range(header[10])]
    require(len([row for row in segments if row[0] == 0x6474e552]) == 1, "Typed owner requires GNU RELRO")
    rx, rw = sections[".wpm_file_rx"], sections[".wpm_file_rw"]
    require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (8192, 4096, 6, 3)
            and rw["address"] == rx["address"] + 8192 and rx["data"] + rw["data"] == file_image,
            "Typed owner changed the immutable File image or shared metadata cache")
    table = symbols(".symtab")
    shared = {}
    for name in ("wpm_context", "wpm_context_acquire", "wpm_context_release", "wpm_statx_state"):
        rows = [row for row in table if row["name"] == name and row["section"]]
        require(len(rows) == 1, "Expected exactly one shared owner symbol: " + name)
        shared[name] = rows[0]["value"]
    require(shared["wpm_statx_state"] == rw["address"], "Typed and automatic metadata caches differ")
    return {"profile": profile, "shared_symbols": shared, "immutable_file_sha256": digest(file_image),
            "genuine_hia_text": verify_hia_text(library, objects), "exactly_one_owner_for_three_submission_APIs": True,
            "emitted_object_literals_are_business_hia": False}
