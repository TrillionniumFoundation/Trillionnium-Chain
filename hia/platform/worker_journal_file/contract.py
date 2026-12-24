"""Immutable native journal file owner and its source-bound ABI."""
import hashlib
import struct
IMAGE_BYTES = 12288
RX_BYTES = 8192
ENTRY = 232
REQUEST = b"WJFIMAGE"
MAGIC = 0x31454c49464a5754
SNAPSHOT_BYTES = 128
PATH_AT = 256
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
IMAGE_SHA256 = "505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6"
ASSEMBLY_SHA256 = "7b65ae06fadb65c3653951577fa72d39211c0e791155c751eadb93b79b1c59a3"
BODY_SHA256 = "4758a635ac68b2f81657d5a6ceac0293b54bb4df9a35f7cb3809dce54e64e37f"
BODY_BYTES = 7961
ENTRIES = {"open": ENTRY+0x600, "try_lock": ENTRY+0xa00,
           "lock_for_io": ENTRY+0xc00, "check_named": ENTRY+0xf00,
           "snapshot": ENTRY+0x1200, "release": ENTRY+0x1300,
           "check_named_at": ENTRY+0x1a00}
# Bound internal composition functions are distinct from caller-owned APIs.
COMPOSITION_ENTRIES = {"metadata": ENTRY+0x1500,
                       "ordinary_stdout_write": ENTRY+0x1700,
                       "checked_close": ENTRY+0x1900,
                       "ordinary_init": ENTRY+0x1c00,
                       "ordinary_stdin_read": ENTRY+0x1e00}
NATIVE_FILES = (
    "adapter_linux_x64.S", "authoring/generate_emitter.py", "emitter.hepta",
    "build.py", "contract.py", "abi.json", "worker_journal_file.h", "README.md",
)
OWN_FILES = NATIVE_FILES + (
    "original.py", "rust_reference.rs", "observe.py", "qualify.py", "verification.py",
)
BUILD_INPUTS = tuple("platform/worker_journal_file/"+name for name in NATIVE_FILES) + (
    "platform/worker_proc_identity/authoring/generate_emitter.py",
    "platform/worker_proc_identity/build.py", "platform/build.py",
    "platform/qualification_preflight.py", "platform/bench/main_build.py",
    "tests/native_support.py", "tools/toolchain.py", "toolchain.lock.json",
    "qualification/compiler-binding.json",
)
ROOT_INPUTS = (
    "scripts/project-preflight.sh", "scripts/ci/project_boundary.py",
    "PROJECT_ID", "PROJECT_BOUNDARY.json", "config/portability-inventory-v1.json",
    "trillionnium/Cargo.toml",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inspect_image(raw):
    if (len(raw), digest(raw)) != (IMAGE_BYTES, IMAGE_SHA256):
        raise ValueError("Complete reviewed journal image differs")
    expected = (b"\x7fELF\x02\x01\x01"+bytes(9), 2, 62, 1, 0x400000+ENTRY,
                64, 0, 0, 64, 56, 3, 0, 0, 0)
    if struct.unpack_from("<16sHHIQQQIHHHHHH", raw) != expected:
        raise ValueError("Journal ELF header differs")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, 64+56*i) for i in range(3)]
    if segments != [
        (1, 5, 0, 0x400000, 0x400000, RX_BYTES, RX_BYTES, 4096),
        (1, 6, RX_BYTES, 0x400000+RX_BYTES, 0x400000+RX_BYTES, 4096, 4096, 4096),
        (0x6474E551, 6, 0, 0, 0, 0, 0, 16),
    ] or any(raw[RX_BYTES:]):
        raise ValueError("Journal image must have separate RX/RW pages and zero initial state")
    return {"format": "ELF64LE", "machine": "x86_64", "type": "ET_EXEC",
            "entry": 0x400000+ENTRY, "rx_bytes": RX_BYTES, "rw_bytes": 4096,
            "stack_flags": "RW", "interpreter": None, "dynamic_linker": False,
            "rwx": False, "statx_state_offset": RX_BYTES,
            "instruction_semantics_verified_by_this_check": False}


validate_image = inspect_image
