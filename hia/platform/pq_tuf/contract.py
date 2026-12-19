"""Source and image contract for the narrow native TUF message boundary."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREFIX = 4096
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
CORE_SHA256 = "4fb6e99a6abb95c4cbc150960446a6ea63b7f1d76b30826431f6622bd844d5e1"
FLAT_SHA256 = "214965229bb8f4027faa5d30130569435a9240dbb955810c6ba7781d26362d75"
EMITTER_SHA256 = "f12c17696bfa8ea9974a9533692ad8561757ae18aafe1f8603b8c7c8843f1210"
ASSEMBLY_SHA256 = "d63d05f11f95539d4cdaf733b723c04a27941d147093c93ddd6ecc83baba1e1e"
ADAPTER_SHA256 = "bc26d1dbde3565767546f7e4f164595d955d470f3f90df53db5bdf59c69d76cb"
IMAGE_SHA256 = "ea4b0d53b273a6e0c3a6173a6f53b25a2c582afb777236e90f1e1aba18ee8d0c"
IMAGE_BYTES = 187998
ORIGINAL = "trillionnium/crates/trnm-crypto-primitives/src/pq_auth/tuf.rs"
ORIGINAL_SHA256 = "f94910f4eefc7be98c0741a48140d59d3a638f4613fdc1e7d0f6f5137c3fca73"
RETAINED_TEST = "trillionnium/crates/trnm-crypto-primitives/tests/tuf_tap21.rs"
RETAINED_TEST_SHA256 = "ca4fcb7198dfcadf5ed0fa609594f7cb1e6104aeafe428fee57bfba169857052"
SHARED_INPUTS = (
    "hia/platform/build.py", "hia/tests/native_support.py", "hia/tools/toolchain.py",
    "hia/toolchain.lock.json", "hia/components.json", "hia/qualification/compiler-binding.json",
    "hia/qualification/compiler-cold.json", "hia/qualification/compiler-cold-full.json.xz",
    "hia/platform/README.md", "hia/platform/abi.json", "hia/platform/probe_policy.hepta",
    "hia/platform/linux_adapter_emitter.hepta", "hia/tools/qualify_platform.py",
    "hia/tests/test_platform_cleanup.py", "hia/platform/execution_state/build.py",
    "hia/platform/execution_state/rust_oracle.py", "hia/platform/execution_state/value.hepta",
    "hia/platform/execution_state/cases.py", "hia/src/codec/json_primitives.hepta",
    "hia/src/crypto/sha512_stream.hepta", "hia/src/crypto/sha512_arena.hepta",
    "hia/platform/model_state_owner/authoring/structured_ssa.py",
    "hia/platform/worker_proc_identity/authoring/generate_emitter.py",
    "hia/tools/ml_dsa_original.py", "hia/tests/rust_ml_dsa_reference.rs",
    "hia/tools/qualify_ml_dsa.py", "hia/tools/qualify.py", "hia/tools/component_partition.py",
    "hia/platform/pq_auth/qualification/contract.py",
    "scripts/project-preflight.sh", "scripts/ci/project_boundary.py", "PROJECT_BOUNDARY.json",
    "PROJECT_ID", "AGENTS.md", "rust-toolchain.toml", "hia/tests/test_pq_tuf.py",
    ORIGINAL, RETAINED_TEST, "trillionnium/crates/trnm-crypto-primitives/tests/fixtures/pq/tuf_tap21_mldsa65_v1.json",
)

OWNED_FILES = frozenset((
    "README.md", "abi.json", "adapter_linux_x64.S", "authoring/generate.py",
    "authoring/generate_owner.py", "authoring/presign.py", "build.py", "cases.py",
    "contract.py", "controls.py", "emitter.hepta", "original.py", "presign.hepta",
    "qualify.py", "rust_reference.rs",
))

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def file_identity(path):
    path = Path(path).absolute()
    if any(item.is_symlink() for item in (path, *path.parents)) or not path.is_file():
        raise ValueError("Missing or linked TUF qualification input: " + str(path))
    return identity(path.read_bytes())

def sources():
    rows = {}
    paths = [ROOT / name for name in SHARED_INPUTS]
    owned = set()
    for path in HERE.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("Linked or nonregular owned TUF input")
        if path.is_file():
            owned.add(path.relative_to(HERE).as_posix())
            paths.append(path)
    if owned != OWNED_FILES:
        raise ValueError("TUF owned source roster differs")
    for path in sorted(set(paths)):
        if "__pycache__" in path.parts:
            raise ValueError("Unexpected generated file in the TUF source closure")
        rows[path.relative_to(ROOT).as_posix()] = file_identity(path)
    return rows

def require_source_pins():
    for name, expected in (
        ("presign.hepta", CORE_SHA256), ("emitter.hepta", EMITTER_SHA256),
        ("adapter_linux_x64.S", ASSEMBLY_SHA256),
    ):
        if file_identity(HERE / name)["sha256"] != expected:
            raise ValueError("Reviewed TUF native source changed: " + name)
    if file_identity(ROOT / ORIGINAL)["sha256"] != ORIGINAL_SHA256:
        raise ValueError("Retained original TUF function changed")
    if file_identity(ROOT / RETAINED_TEST)["sha256"] != RETAINED_TEST_SHA256:
        raise ValueError("Retained original TUF tests changed")
