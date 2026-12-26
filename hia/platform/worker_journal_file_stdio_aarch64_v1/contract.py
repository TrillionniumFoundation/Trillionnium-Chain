"""Exact Linux AArch64 File image with the complete ordinary stdio protocol."""
import hashlib
import struct
from hia.platform.worker_journal_file_aarch64_v1 import contract as callable_file

IMAGE_BYTES = 12288
RX_BYTES = 8192
REQUEST = b"WJFSTD01"
IMAGE_SHA256 = "c34e51f914ff25a39ce102ed56e6fcb3c29bcd0abf940bd101ffc65f6624a3aa"
BODY_BYTES = 7961
BODY_SHA256 = "bd49cd8b920e9620026c230ff7345b035bec47dd66306b396ba1d46f90c664fe"
ENTRIES = dict(callable_file.ENTRIES)
COMPOSITION_ENTRIES = dict(callable_file.COMPOSITION_ENTRIES)
STDIO_ENTRIES = {"ordinary": 4096, "read_exact": 4736, "stdin_read": 4892,
                 "stdout_write": 5072, "stdout_exact": 5224,
                 "ordinary_init": 5292, "open_null": 5588}
STDIO_END = 5660
STDIN_STATE_BYTES = 8208
STATX_STATE_OFFSET = 8192
SNAPSHOT_BYTES = 128
MAGIC = 0x31454C49464A5754


def inspect_image(raw):
    """Bind the entire image and recover the exact earlier callable image."""
    if len(raw) != IMAGE_BYTES or hashlib.sha256(raw).hexdigest() != IMAGE_SHA256:
        raise ValueError("Complete ordinary ARM File image differs")
    expected = (b"\x7fELF\x02\x01\x01" + bytes(9), 3, 183, 1, 4096, 64, 0, 0, 64, 56, 3, 0, 0, 0)
    if struct.unpack_from("<16sHHIQQQIHHHHHH", raw) != expected:
        raise ValueError("Ordinary ARM File ELF header differs")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, 64 + 56 * i) for i in range(3)]
    if segments != [(1, 5, 0, 0, 0, 8192, 8192, 4096),
                    (1, 6, 8192, 8192, 8192, 4096, 4096, 4096),
                    (0x6474E551, 6, 0, 0, 0, 0, 0, 16)] or any(raw[8192:]):
        raise ValueError("Separate RX/RW pages, stack or cache state differs")
    previous = bytearray(raw)
    previous[24:32] = bytes(8)
    previous[STDIO_ENTRIES["ordinary"]:STDIO_END] = bytes(STDIO_END - STDIO_ENTRIES["ordinary"])
    previous = bytes(previous)
    old = callable_file.inspect_image(previous)
    if (old["entry"] != 0 or callable_file.ENTRIES != ENTRIES
            or callable_file.COMPOSITION_ENTRIES != COMPOSITION_ENTRIES):
        raise ValueError("The complete retained callable File interface differs")
    return {"format": "ELF64LE", "machine": "aarch64", "elf_type": "ET_DYN",
            "entry": 4096, "rx_bytes": 8192, "rw_bytes": 4096, "stack": "RW",
            "rwx": False, "shared_statx_state_offset": 8192,
            "standalone_executable": True, "legacy_callable_bytes_exact": True,
            "legacy_image_sha256": hashlib.sha256(previous).hexdigest(),
            "ordinary_payload_image_interval": [4096, STDIO_END],
            "instruction_semantics_verified_by_this_check": False}
