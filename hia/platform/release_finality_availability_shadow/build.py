"""Shadow-only ELF with real native ordered load, availability prepare and check."""
import os
from pathlib import Path
import tempfile

from hia.platform.pq_auth.qualification.contract import check_platform_environment
from hia.platform.release_finality_shadow.build import command, sha
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ENTRY = "trnm_availability_shadow_v1"
UNITS = {
    "trnm_availability_load": "release_finality_load_precedence",
    "trnm_availability_prepare": "release_finality_availability_prepare",
    "trnm_availability_refuse": "release_finality_availability_refusal",
}
SYSTEM = frozenset({"abort", "calloc", "free", "memcpy", "memmove", "memset"})


class LinkedAvailability(NativeModule):
    def __init__(self, backend):
        check_platform_environment(os.environ)
        pinned_toolchain()
        from hia.platform.release_finality_shadow.c_platform_elf_profile import inspect_owned_shared_elf
        from hepta.object_symbols import inspect_object_symbols
        if backend not in ("direct", "selfhost"):
            raise ValueError("Unsupported backend")
        self._temporary = tempfile.TemporaryDirectory(prefix="trnm-availability-linked-")
        root = Path(self._temporary.name)
        self.library = root / "ordered.so"
        self.exports = frozenset({ENTRY})
        self.byte_exports = (ENTRY,)
        self.functions = {ENTRY: {"params": [{"type": "readbuf"}, {"type": "mutbuf"}],
                                  "returns": ["u32"]}}
        try:
            paths, units, unit_build_receipts = [], {}, {}
            source_paths = (HERE / "bridge.c", HERE / "exports.map", Path(__file__).resolve(),
                            HERE.parent / "release_finality_shadow/c_platform_elf_profile.py")
            bridge_inputs = {str(path): sha(path.read_bytes()) for path in source_paths}
            for name, stem in UNITS.items():
                obj, bound = root/f"{stem}.o", root/f"{stem}.bound.o"
                options = ({"compiler": os.environ.get("HIA_NATIVE_COMPILER"),
                            "compiler_sha256": os.environ.get("HIA_NATIVE_COMPILER_SHA256")}
                           if backend == "selfhost" else {})
                receipt, _ = build_native(HIA_ROOT/"src/consensus"/f"{stem}.hepta", obj,
                                           kind="object", byte_exports=("f0",), backend=backend, **options)
                original = obj.read_bytes()
                reported = set(receipt["exports"])
                mine = inspect_object_symbols(original, "ELF64", 62)
                if (not mine["undefined"] <= SYSTEM or mine["defined"] != reported
                        or "f0" not in reported or receipt["artifact_sha256"] != sha(original)
                        or receipt.get("claims", {}).get("fallback_used", False)):
                    raise ValueError(f"Unqualified object surface: {stem}")
                local = sorted(reported-{"f0"})
                command(["/usr/bin/objcopy", "--redefine-sym", "f0="+name,
                         *(f"--localize-symbol={sym}" for sym in local), obj, bound])
                if inspect_object_symbols(bound.read_bytes(), "ELF64", 62) != {
                    **mine, "defined": frozenset({name})
                }:
                    raise ValueError("Unexpected phase binding")
                text = []
                for index, piece in enumerate((obj, bound)):
                    dst = root/f"phase-{index}.text"
                    command(["/usr/bin/objcopy", "--dump-section", ".text="+str(dst),
                             piece, root/f"dump-{index}.o"])
                    text.append(dst.read_bytes())
                if not text[0] or text[0] != text[1]:
                    raise ValueError("Link preparation changed native text")
                unit_build_receipts[name] = receipt
                units[name] = {"sha256": sha(original), "text_sha256": sha(text[0]),
                               "imports": sorted(mine["undefined"])}
                paths.append(bound)
            bridge = root/"bridge.o"
            command(["/usr/bin/cc", "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror",
                     "-U_FORTIFY_SOURCE", "-D_FORTIFY_SOURCE=3", "-fstack-protector-strong",
                     "-fPIC", "-fvisibility=hidden", "-fno-ident", "-c", HERE/"bridge.c",
                     "-o", bridge])
            imports = inspect_object_symbols(bridge.read_bytes(), "ELF64", 62)
            if (imports["defined"] != {ENTRY} or not set(UNITS) <= imports["undefined"]
                    or not imports["undefined"] <= set(UNITS)|{"calloc","free","memcpy","__memcpy_chk","__stack_chk_fail"}):
                raise ValueError("Bridge did not bind exact native stages")
            command(["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                     "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                     "--version-script="+str(HERE/"exports.map"), bridge, *paths,
                     "-lc", "-o", self.library])
            image = self.library.read_bytes()
            self.artifact_sha256 = sha(image)
            if {str(path): sha(path.read_bytes()) for path in source_paths} != bridge_inputs:
                raise ValueError("Link inputs changed")
            self.receipt = {"schema": "trnm.hia.release-finality-availability-linked.v1",
                            "scope": "qualification-only", "backend": backend,
                            "dynamic_profile": "trnm.finality-c-platform-elf.v1",
                            "bridge_inputs": bridge_inputs, "units": units,
                            "unit_build_receipts": unit_build_receipts,
                            "artifact_sha256": self.artifact_sha256,
                            "dynamic": inspect_owned_shared_elf(image, (ENTRY,))}
        except BaseException:
            self._temporary.cleanup()
            raise
