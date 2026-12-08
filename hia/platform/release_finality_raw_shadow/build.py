"""Build one source-bound native object for the retained Node test executable."""
from pathlib import Path
import os
import subprocess

from hia.platform.pq_auth.qualification.contract import check_platform_environment
from hia.platform.release_finality_files.link_readback import verify_linked
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
SOURCE = HIA_ROOT / "src/consensus/release_finality_public_raw_order.hepta"
ADAPTER = HERE / "adapter.rs"


def build_shadow_object(directory, backend):
    check_platform_environment(os.environ)
    pinned_toolchain()
    from hepta.object_symbols import inspect_object_symbols

    raw = directory / "compiled-f0.o"
    final = directory / "raw-finality-f0.o"
    options = {}
    if backend == "selfhost":
        options = {"compiler": os.environ["HIA_NATIVE_COMPILER"],
                   "compiler_sha256": os.environ["HIA_NATIVE_COMPILER_SHA256"]}
    receipt, _ = build_native(SOURCE, raw, kind="object", byte_exports=("f0",),
                              backend=backend, **options)
    before = raw.read_bytes()
    symbols = inspect_object_symbols(before, "ELF64", 62)
    exports = set(receipt["exports"])
    allowed = ({"calloc", "free"} if backend == "selfhost" else
               {"abort", "calloc", "free", "memset", "memcpy", "memmove"})
    if ("f0" not in exports or symbols["defined"] != exports or
            not symbols["undefined"] <= allowed or
            receipt.get("claims", {}).get("fallback_used", False)):
        raise ValueError("Unexpected native object surface")

    objcopy = ["/usr/bin/objcopy"]
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
    subprocess.run([*objcopy, *(f"--localize-symbol={n}" for n in sorted(exports-{"f0"})),
                    raw, final], check=True, capture_output=True, timeout=30, env=env)
    private = inspect_object_symbols(final.read_bytes(), "ELF64", 62)
    if private != {**symbols, "defined": frozenset({"f0"})}:
        raise ValueError("Unexpected bound native object surface")
    for name, path in (("initial", raw), ("bound", final)):
        subprocess.run([*objcopy, "--dump-section", f".text={directory/(name+'.text')}",
                        path, directory/(name+"-discard.o")],
                       check=True, capture_output=True, timeout=30, env=env)
    if (raw.read_bytes() != before or
            (directory/"initial.text").read_bytes() != (directory/"bound.text").read_bytes()):
        raise ValueError("Native machine text changed in symbol binding")
    return final, receipt


def read_linked(executable, native_object):
    """Require the exact native .text and each relocated call in the real probe."""
    return verify_linked(executable.read_bytes(), [native_object.read_bytes()])
