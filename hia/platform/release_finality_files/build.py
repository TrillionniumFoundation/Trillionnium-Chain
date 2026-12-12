"""Bind a bounded HIA file owner to the frozen raw Selfhost verifier."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain
from hia.platform.release_finality_files.link_readback import verify_linked

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
ENTRY = "trnm_release_finality_files_v1"
RAW_SOURCE = "src/consensus/release_finality_bundle_wire.hepta"
RAW_SOURCE_SHA = "ea9d39b00366fc020b3832bbe168960268cbfbaa623d2e670ba1d168fffc127d"
RAW_OBJECT_SHA = "5f3ec65af7835fcd080853fb3a62371f6c2ea9119c0499ab4f6b45c312a293d6"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, reason):
    if not value:
        raise ValueError(reason)


def command(arguments):
    return subprocess.run([str(item) for item in arguments], check=True,
                          capture_output=True, timeout=45,
                          env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}).stdout


class LinkedFiles(NativeModule):
    """Reuse the sealed disposable worker; never host-load the linked image.

    ``backend`` selects the file state machine's emitter. Both variants bind
    the exact frozen Selfhost raw leaf, whose explicitly private input supports
    the original three 2 MiB documents. Direct's public 1 MiB wrapper is never
    widened or bypassed. The owner uses 160/64/16384-byte step arguments.
    """

    def __init__(self, backend, *, output=None, observed=False):
        pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols

        require(backend in ("selfhost", "direct"), "Unknown owner emitter")
        require(type(observed) is bool, "Invalid observation profile")
        self._temporary = (tempfile.TemporaryDirectory(prefix="trnm-finality-files-")
                           if output is None else None)
        out = Path(self._temporary.name) if self._temporary else Path(output).absolute()
        if output is not None:
            require(not out.is_relative_to(ROOT), "Build outside the checkout")
            out.mkdir(mode=0o700)
        self.library = out / "finality-files.so"
        self.executable = out / "finality-files"
        self.exports = frozenset({ENTRY})
        self.byte_exports = (ENTRY,)
        self.functions = {ENTRY: {"params": [{"type": "readbuf"}, {"type": "mutbuf"}],
                                  "returns": ["u32"]}}
        self.receipt = {"schema": "trnm.hia.release-finality-files-link.v1",
                        "result": "FAIL", "owner_backend": backend,
                        "raw_backend": "selfhost", "observed": observed}
        tools = {name: Path("/usr/bin", name).resolve(strict=True)
                 for name in ("cc", "ld", "objcopy", "nm", "readelf")}
        tools_before = {name: sha(path.read_bytes()) for name, path in tools.items()}
        sources = {path: path.read_bytes() for path in
                   (Path(__file__).resolve(), HERE / "carrier.c", HERE / "cli.c", HERE / "exports.map",
                    HERE / "link_readback.py", HIA_ROOT / "platform/task_kernel/readback_provider.py")}
        if observed:
            sources[HERE / "observer.c"] = (HERE / "observer.c").read_bytes()
        try:
            command(["bash", ROOT / "scripts/project-preflight.sh", "--audit"])
            units, objects = {}, []
            for role, relative, emitter in (
                ("step", "platform/release_finality_files/owner.hepta", backend),
                ("raw", RAW_SOURCE, "selfhost"),
            ):
                source = HIA_ROOT / relative
                if role == "raw":
                    require(sha(source.read_bytes()) == RAW_SOURCE_SHA, "Frozen raw source changed")
                original, private = out / (role + ".o"), out / (role + "-private.o")
                options = {} if emitter == "direct" else {
                    "compiler": os.environ.get("HIA_NATIVE_COMPILER"),
                    "compiler_sha256": os.environ.get("HIA_NATIVE_COMPILER_SHA256"),
                }
                receipt, program = build_native(source, original, backend=emitter,
                                                kind="object", byte_exports=("f0",), **options)
                require(not receipt.get("claims", {}).get("fallback_used"), "Native fallback refused")
                if role == "raw":
                    require(sha(original.read_bytes()) == RAW_OBJECT_SHA, "Frozen raw native object changed")
                for item in receipt["chain_migration"]["inputs"]:
                    path = HIA_ROOT / item["path"]
                    raw = path.read_bytes()
                    require(sha(raw) == item["sha256"] and
                            (path not in sources or sources[path] == raw), "Source changed between units")
                    sources[path] = raw
                before = inspect_object_symbols(original.read_bytes(), "ELF64", 62)
                exported = frozenset(receipt["exports"])
                permitted = {"calloc", "free"} if emitter == "selfhost" else {
                    "abort", "calloc", "free", "memcpy", "memset", "memmove"}
                require(before["defined"] == exported and "f0" in exported and
                        before["undefined"] <= permitted and
                        (emitter != "selfhost" or exported == {"f0"}), "Unexpected native symbol surface")
                symbol = "trnm_finality_files_" + role
                command([tools["objcopy"], "--redefine-sym", "f0=" + symbol,
                         *("--localize-symbol=" + name for name in sorted(exported - {"f0"})),
                         original, private])
                after = inspect_object_symbols(private.read_bytes(), "ELF64", 62)
                require(after == {**before, "defined": frozenset({symbol})}, "Private symbol binding differs")
                for tag, path in (("before", original), ("after", private)):
                    command([tools["objcopy"], "--dump-section",
                             ".text=" + str(out / (role + "-" + tag + ".text")),
                             path, out / (role + "-" + tag + "-copy.o")])
                text = (out / (role + "-before.text")).read_bytes()
                require(text and text == (out / (role + "-after.text")).read_bytes(),
                        "Private binding changed native instructions")
                units[role] = {"receipt": receipt, "private_symbol": symbol,
                               "private_object_sha256": sha(private.read_bytes()),
                               "text_sha256": sha(text), "backend": emitter,
                               "functions": len(program["functions"]),
                               "operations": sum(len(block["ops"]) for fn in program["functions"]
                                                 for block in fn["blocks"])}
                objects.append(private)
            common = [tools["cc"], "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror",
                     "-U_FORTIFY_SOURCE", "-D_FORTIFY_SOURCE=3", "-fstack-protector-strong",
                      "-fPIC", "-fvisibility=hidden", "-fno-strict-aliasing", "-fno-ident"]
            carrier = out / "carrier.o"
            command([*common, *(["-DTRNM_FINALITY_FILE_OBSERVER"] if observed else []),
                     "-c", HERE / "carrier.c", "-o", carrier])
            surface = inspect_object_symbols(carrier.read_bytes(), "ELF64", 62)
            effects = {"calloc", "free", "memcpy", "memset", "__errno_location",
                       "__memcpy_chk", "__stack_chk_fail"}
            io = {"openat", "fstat", "read", "close"}
            if observed:
                io = {"trnm_file_" + name for name in io} | {
                    "trnm_file_begin", "trnm_file_finish", "trnm_file_leaf", "trnm_file_owner_extent"}
            expected = {item["private_symbol"] for item in units.values()}
            require(surface["defined"] == {ENTRY} and expected <= surface["undefined"] and
                    surface["undefined"] <= expected | effects | io, "Carrier has foreign effects/exports")
            objects.insert(0, carrier)
            if observed:
                observer = out / "observer.o"
                command([*common, "-c", HERE / "observer.c", "-o", observer])
                objects.append(observer)
            linking = ["-Wl,-z,defs,-z,noexecstack,-z,relro,-z,now,--build-id=none"]
            command([tools["ld"], "-m", "elf_x86_64", "-shared", "-z", "defs",
                     "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
                     "--version-script=" + str(HERE / "exports.map"),
                     *objects, "-lc", "-o", self.library])
            image = self.library.read_bytes()
            symbols = command([tools["nm"], "-D", "--defined-only", self.library]).decode().splitlines()
            require({row.split()[-1] for row in symbols if row.strip()} == {ENTRY},
                    "Unexpected public file-owner export")
            imported = {row.split()[-1].split("@")[0] for row in
                        command([tools["nm"], "-D", "--undefined-only", self.library]).decode().splitlines()
                        if row.strip()}
            allowed_imports = effects | {"openat", "fstat", "read", "close", "abort"}
            if observed:
                # Checked formatting is confined to the qualification observer.
                allowed_imports |= {"getenv", "strcmp", "write", "snprintf", "__snprintf_chk",
                                    "fcntl", "ftruncate", "futimens", "strlen"}
            require(imported <= allowed_imports, "Unexpected dynamic I/O import")
            tags = command([tools["readelf"], "-dW", self.library]).decode().splitlines()
            needed = [row.rsplit("[", 1)[-1].removesuffix("]") for row in tags if "(NEEDED)" in row]
            forbidden = ("INIT", "FINI", "INIT_ARRAY", "FINI_ARRAY", "PREINIT_ARRAY", "RPATH", "RUNPATH",
                         "TEXTREL", "AUDIT", "DEPAUDIT", "FILTER", "AUXILIARY")
            require(needed == ["libc.so.6"] and
                    not any("("+tag+")" in row for tag in forbidden for row in tags),
                    "Unexpected loader dependency or constructor")
            dynamic = {"exports": [ENTRY], "imports": sorted(imported), "needed": needed}
            exact_objects = [out / "step-private.o", out / "raw-private.o"]
            shared_readback = verify_linked(image, [path.read_bytes() for path in exact_objects])
            cli = out / "cli.o"
            command([*common, "-c", HERE / "cli.c", "-o", cli])
            command([tools["cc"], "-pie", *linking, cli, *objects, "-o", self.executable])
            executable_readback = verify_linked(self.executable.read_bytes(),
                                                [path.read_bytes() for path in exact_objects])
            require(all(sha((out / (role+"-private.o")).read_bytes()) == unit["private_object_sha256"]
                        and sha((out / (role+".o")).read_bytes()) == unit["receipt"]["artifact_sha256"]
                        for role, unit in units.items()), "Native objects changed during link")
            require(all(not path.is_symlink() and path.read_bytes() == raw for path, raw in sources.items()),
                    "Source changed during link")
            require({name: sha(path.read_bytes()) for name, path in tools.items()} == tools_before,
                    "Build tools changed")
            self.artifact_sha256 = sha(image)
            self.receipt.update(
                result="PASS", artifact_sha256=self.artifact_sha256,
                executable_sha256=sha(self.executable.read_bytes()), units=units, dynamic=dynamic,
                shared_native_readback=shared_readback, executable_native_readback=executable_readback,
                sources={str(path.relative_to(ROOT)): sha(raw) for path, raw in sources.items()},
                tools_sha256=tools_before, raw_private_input_maximum=6291488,
                public_maximum_extent=1048576, step_extents=[160, 64, 16384],
                external_acceptance_input=False, full_u64_native_returns=True,
                retained_public_verifier="trillionnium/crates/trnm-pon-node/src/release_finality.rs::verify_certificate",
                retained_file_cli_exists=False, independent_pin_source_established=False,
                live_node_integrated=False, production_activation=False,
            )
        finally:
            (out / "build.json").write_text(json.dumps(self.receipt, sort_keys=True, indent=2) + "\n")

    def close(self):
        if self._temporary:
            self._temporary.cleanup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", required=True, choices=("selfhost", "direct"))
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    built = LinkedFiles(arguments.backend, output=arguments.output)
    print(json.dumps({"result": built.receipt["result"], "library": str(built.library),
                      "executable": str(built.executable), "sha256": built.artifact_sha256}, sort_keys=True))


if __name__ == "__main__":
    main()
