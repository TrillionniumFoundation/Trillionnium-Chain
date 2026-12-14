"""Fresh v3 native identities; all prior v2 component identities stay unchanged."""
import struct

from hia.platform.worker_journal_typed_read.contract import (
    COMPILER_SHA256, PLANNER_SHA256, ERROR_BYTES, digest, require,
    offsets, sections, reader_holes, inspect_blob,
)
from hia.platform.worker_journal_read import contract as original_reader
from hia.platform.worker_journal_file import contract as original_file
from hia.platform.worker_journal_ingress_snapshot_v2.contract import (
    DIGEST_OBJECT_SHA256, CAPTURE_OBJECT_SHA256, inspect_diagnostic,
)

REQUEST = b"WJISIMG3"
READER_REQUEST = b"WJRIM003"
READER_SHA256 = "0b10f17830241d787b1df7797d7f34132d02b1dff95dedea8198a7b280054a0a"
OWNER_OBJECT_SHA256 = "191fc3778c8e0ab90291a9548080c5fdf47b16b19b7454b626f74f753d68001b"
READER_ASSEMBLY_SHA256 = "2e04e8075bc7c0e44a69e496ea3fab8599202dec80ec79b4cf6ae93b995a180f"
IMAGE_BYTES = 53248
RX_BYTES = 49152
ENTRY = 232
VALIDATOR_IMAGE_AT = 8192
FILE_IMAGE_AT = 40960
VALIDATOR_TEXT_BYTES = original_reader.VALIDATOR_TEXT_BYTES
VALIDATOR_TEXT_SHA256 = original_reader.VALIDATOR_TEXT_SHA256
PUBLIC = tuple(sorted("trnm_worker_journal_ingress_snapshot_" + name + "_v3"
                      for name in ("read", "digest", "metadata", "record", "release", "view",
                                   "diagnostic_view", "diagnostic_context", "diagnostic_release",
                                   "utf8_view", "utf8_context", "utf8_release")))


def reader(raw):
    require(len(raw) == IMAGE_BYTES and digest(raw) == READER_SHA256, "Fresh UTF-8 reader image differs")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(header == (b"\x7fELF\x02\x01\x01" + bytes(9), 2, 62, 1, 0x400000 + ENTRY,
                       64, 0, 0, 64, 56, 3, 0, 0, 0), "V3 reader ELF header differs")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, 64 + 56 * index) for index in range(3)]
    require(segments == [
        (1, 5, 0, 0x400000, 0x400000, RX_BYTES, RX_BYTES, 4096),
        (1, 6, RX_BYTES, 0x400000 + RX_BYTES, 0x400000 + RX_BYTES, 4096, 4096, 4096),
        (0x6474E551, 6, 0, 0, 0, 0, 0, 16),
    ] and not any(raw[RX_BYTES:]), "V3 reader RX/RW or stack layout differs")
    require(digest(raw[VALIDATOR_IMAGE_AT:VALIDATOR_IMAGE_AT + VALIDATOR_TEXT_BYTES]) == VALIDATOR_TEXT_SHA256
            and not any(raw[VALIDATOR_IMAGE_AT + VALIDATOR_TEXT_BYTES:FILE_IMAGE_AT]),
            "Unchanged genuine HIA journal validator bytes differ")
    require(digest(raw[FILE_IMAGE_AT:]) == original_reader.FILE_IMAGE_SHA256,
            "Unchanged real File owner image differs")
    original_file.inspect_image(raw[FILE_IMAGE_AT:])
    return {"image_sha256": READER_SHA256, "rx_bytes": RX_BYTES, "rw_bytes": 4096,
            "genuine_validator_text_sha256": VALIDATOR_TEXT_SHA256,
            "file_image_sha256": original_reader.FILE_IMAGE_SHA256, "rwx": False, "stack": "RW"}


def inspect_object(raw):
    require(digest(raw) == OWNER_OBJECT_SHA256, "Fresh v3 snapshot constructor object differs")
    return sections(raw)
