"""Private snapshot framing and qualified native-call addresses, source bound by build."""
import hashlib
from hia.platform.worker_subreaper_install.libc_profile import current_profile

BORROWED_ENTRY = 176 + 0x90B
BORROWED_RELEASE = 176 + 0x95C
SCAN_ENTRY = 176 + 0xAF
RESULT_BUILDER = 176 + 0x7DC
BASE_MAPPING_BYTES = 0x311000
HEADER_BYTES = 112
MAX_PROC_BYTES = 1048576
IMAGE_BYTES = 127896
IMAGE_SHA256 = "2b7520867358b4612247ae429d47b736c390b768e65902b21eaefa519629dc52"
IMAGE_SHA256_BY_PROFILE = {
    "cleanup-errno": IMAGE_SHA256,
    "construction-errno": "a5904638daba89022fc3eaaec0483f657abd82f225c58566d2addfe101fc2250",
}

BUILD_INPUTS = (
    "platform/worker_child_snapshot/build.py",
    "platform/worker_subreaper_install/libc_profile.py",
    "platform/worker_child_snapshot/contract.py",
    "platform/worker_child_snapshot/abi.json",
    "platform/worker_child_snapshot/adapter_linux_x64.S",
    "platform/worker_child_snapshot/authoring/generate_emitter.py",
    "platform/worker_proc_identity/authoring/generate_emitter.py",
    "platform/worker_proc_identity/build.py", "platform/bench/main_build.py",
    "platform/build.py", "tests/native_support.py", "tools/toolchain.py",
    "toolchain.lock.json", "qualification/compiler-binding.json",
)
REQUIRED_NATIVE_INPUTS = frozenset(BUILD_INPUTS + (
    "platform/worker_child_snapshot/emitter.hepta",
    "platform/worker_child_snapshot/task_name.hepta", "components.json",
    "src/worker_agent/proc_children.hepta", "src/worker_agent/proc_identity.hepta",
    "src/worker_agent/audit_metadata_normalize.hepta", "src/codec/json_primitives.hepta",
))


def validate_image(raw, *, profile=None):
    """A transferred proof cannot authorize a different image by changing its own hash."""
    if profile is None:
        profile = current_profile()["profile"]
    expected = IMAGE_SHA256_BY_PROFILE.get(profile)
    if expected is None or len(raw) != IMAGE_BYTES or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Reviewed actual snapshot image differs")
