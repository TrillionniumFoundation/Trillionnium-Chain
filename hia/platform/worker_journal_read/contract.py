"""Source-bound native journal reading and immutable owned-result ABI."""
import hashlib
import struct
from hia.platform.worker_journal_file import contract as file_contract

IMAGE_BYTES = 53248
RX_BYTES = 49152
ENTRY = 232
REQUEST = b"WJRIMAGE"
MAGIC = 0x31444145524a5754
SNAPSHOT_BYTES = 128
DATA_AT = 4096
RESULT_BYTES = 67117056
EMPTY_RESULT_BYTES = 8192
MAX_BYTES = 64 * 1024 * 1024
MAX_RECORDS = 100000
READ_CHUNK_BYTES = 65536
VALIDATOR_IMAGE_AT = 8192
VALIDATOR_TEXT_BYTES = 29719
VALIDATOR_TEXT_SHA256 = "9795228d4cfa95e3f8b03d27684bdb26b340a8278028b08deab59ff5f5e85581"
FILE_IMAGE_AT = 40960
FILE_IMAGE_SHA256 = "505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6"
FILE_METADATA_ENTRY = FILE_IMAGE_AT + 232 + 0x1500
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
IMAGE_SHA256 = "32030a2cd758efcce065662e94135f460c1c8ccfa7ac04f62fe371e29ffb95df"
ASSEMBLY_SHA256 = "cc23fdd6b71a716f0e34f3fe7738ec262afdc1ca80ae7d295eb24606cf874a14"
BODY_SHA256 = "a70c46b88a318286e9b8a3628dc3ec4e89bb17759e3fe039a01eac8caaf52297"
BODY_BYTES = 40728
ENTRIES = {"read_raw": ENTRY+0x800, "read_locked": ENTRY+0xb00, "read_fd": ENTRY+0x1000,
           "snapshot": ENTRY+0x1200, "view": ENTRY+0x1300,
           "copy_chunk": ENTRY+0x1400, "release": ENTRY+0x1600}
FILE_ENTRIES = {name: FILE_IMAGE_AT + value for name, value in file_contract.ENTRIES.items()}
FILE_COMPOSITION_ENTRIES = {name: FILE_IMAGE_AT + value
                            for name, value in file_contract.COMPOSITION_ENTRIES.items()}
NATIVE_FILES = (
    "adapter_linux_x64.S", "authoring/generate_emitter.py", "emitter.hepta",
    "build.py", "contract.py", "abi.json", "worker_journal_read.h", "README.md", "validator.py",
)
OWN_FILES = NATIVE_FILES + ("original.py", "rust_reference.rs", "observe.py",
                           "qualify.py", "verification.py", "controls.py", "caller.c")
BUILD_INPUTS = tuple("platform/worker_journal_read/"+name for name in NATIVE_FILES) + tuple(
    "platform/worker_journal_file/"+name for name in file_contract.NATIVE_FILES
) + (
    "platform/worker_proc_identity/authoring/generate_emitter.py",
    "platform/worker_proc_identity/build.py", "platform/build.py",
    "platform/qualification_preflight.py", "platform/bench/main_build.py",
    "tests/native_support.py", "tools/toolchain.py", "toolchain.lock.json",
    "qualification/compiler-binding.json",
    "src/worker_agent/journal_stream_validate.hepta", "src/worker_agent/journal_stream_validate.md",
    "tests/test_worker_journal_stream_validate.py",
)
ROOT_INPUTS = file_contract.ROOT_INPUTS


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inspect_image(raw):
    if (len(raw), digest(raw)) != (IMAGE_BYTES, IMAGE_SHA256):
        raise ValueError("Complete reviewed journal reader image differs")
    expected = (b"\x7fELF\x02\x01\x01"+bytes(9), 2, 62, 1, 0x400000+ENTRY,
                64, 0, 0, 64, 56, 3, 0, 0, 0)
    if struct.unpack_from("<16sHHIQQQIHHHHHH", raw) != expected:
        raise ValueError("Journal reader ELF header differs")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, 64+56*i) for i in range(3)]
    if segments != [
        (1, 5, 0, 0x400000, 0x400000, RX_BYTES, RX_BYTES, 4096),
        (1, 6, RX_BYTES, 0x400000+RX_BYTES, 0x400000+RX_BYTES, 4096, 4096, 4096),
        (0x6474E551, 6, 0, 0, 0, 0, 0, 16),
    ] or any(raw[RX_BYTES:]):
        raise ValueError("Journal reader image must have distinct RX/RW pages and zero initial state")
    validator = raw[VALIDATOR_IMAGE_AT:VALIDATOR_IMAGE_AT+VALIDATOR_TEXT_BYTES]
    if digest(validator) != VALIDATOR_TEXT_SHA256 or any(raw[VALIDATOR_IMAGE_AT+VALIDATOR_TEXT_BYTES:FILE_IMAGE_AT]):
        raise ValueError("Genuine HIA validator instructions or reserved span differ")
    dependency = raw[FILE_IMAGE_AT:]
    if digest(dependency) != FILE_IMAGE_SHA256:
        raise ValueError("Embedded qualified journal file image differs")
    file_contract.inspect_image(dependency)
    return {"format": "ELF64LE", "machine": "x86_64", "type": "ET_EXEC",
            "entry": 0x400000+ENTRY, "rx_bytes": RX_BYTES, "rw_bytes": 4096,
            "stack_flags": "RW", "interpreter": None, "dynamic_linker": False,
            "rwx": False, "statx_state_offset": RX_BYTES,
            "file_image_offset": FILE_IMAGE_AT, "file_image_sha256": FILE_IMAGE_SHA256,
            "validator_text_offset": VALIDATOR_IMAGE_AT, "validator_text_bytes": VALIDATOR_TEXT_BYTES,
            "validator_text_sha256": VALIDATOR_TEXT_SHA256,
            "instruction_semantics_verified_by_this_check": False}


validate_image = inspect_image
