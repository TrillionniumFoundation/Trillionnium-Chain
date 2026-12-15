"""Link actual HIA v11 and v13 owners through a private HIA packet bridge."""
from __future__ import annotations
import json
import os
from pathlib import Path
import tempfile

from hia.platform.generation_sqlite_readback_current_v11.build import LinkedOwner as Readback
from hia.platform.generation_sqlite_readback_current_v11.link_readback import check_carrier as check_readback
from hia.platform.generation_witness_current_v13.build import LinkedCurrent as Witness, command
from hia.platform.generation_witness_current_v13.link_readback import check_carrier as check_witness
from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.platform.generation_sqlite_readback_native_current_v14.binding import bind_sources, need, sha
from hia.platform.generation_sqlite_readback_native_current_v14.emission import build_carrier
from hia.platform.generation_sqlite_readback_native_current_v14.link_readback import check_carrier, EXPORTS, UNITS, LIBC
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
SYMBOL = "trnm_generation_native_current_v14_callback"


class LinkedOwner:
    """A single image; nested owner handles never leave its private wrapper."""

    def __init__(self, backend, provider, *, output=None):
        pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        need(backend in ("selfhost", "direct"), "Unknown native backend")
        inputs = bind_sources()
        provider = Path(provider).absolute()
        check_provider(Reader().read, provider, ROOT)
        self._temporary = (tempfile.TemporaryDirectory(prefix="generation-native-current-v14-")
                           if output is None else None)
        out = Path(self._temporary.name) if self._temporary else Path(output).absolute()
        if output is not None:
            out.mkdir(mode=0o700)
        self.library = out / "generation-native-current.so"
        self.receipt = {"schema": "trnm.hia.generation-native-current-linked.v14",
                        "status": "FAIL", "backend": backend, "stages": [],
                        "runtime_c_carrier": False, "normal_execution_qualified": False}
        tools = {name: Path("/usr/bin", name).resolve(strict=True)
                 for name in ("cc", "ld", "objcopy", "nm", "readelf", "as", "objdump")}
        tool_hashes = {name: sha(path.read_bytes()) for name, path in tools.items()}

        def execute(args):
            return command(args, output=out, stages=self.receipt["stages"])

        try:
            execute(["bash", ROOT / "scripts/project-preflight.sh", "--dev"])
            execute([os.sys.executable, "-I", "-S", "-B", HERE / "authoring/generate_callback.py",
                     "--reference-root", ROOT, "--check"])
            with Readback(backend, provider, output=out / "readback-v11") as readback, \
                    Witness(backend, output=out / "witness-v13") as witness:
                for nested in (readback, witness):
                    for name, expected in nested.receipt["sources"].items():
                        path = Path(name)
                        value = path.read_bytes()
                        need(sha(value) == expected and
                             (path not in inputs or inputs[path] == value),
                             "Nested native build changed a consumed input")
                        inputs[path] = value

                carrier = build_carrier(backend, False, out, inputs, self.receipt, tools)
                carrier_bytes = carrier.read_bytes()
                raw, renamed = out / "callback.o", out / "callback-private.o"
                options = {} if backend == "direct" else {
                    "compiler": os.environ.get("HIA_NATIVE_COMPILER"),
                    "compiler_sha256": os.environ.get("HIA_NATIVE_COMPILER_SHA256"),
                }
                receipt, program = build_native(HERE / "callback.hepta", raw, kind="object",
                                                byte_exports=("f0",), backend=backend, **options)
                need(not receipt.get("claims", {}).get("fallback_used"), "Native fallback refused")
                for captured in receipt["chain_migration"]["inputs"]:
                    path = HIA_ROOT / captured["path"]
                    value = path.read_bytes()
                    need(sha(value) == captured["sha256"] and
                         (path not in inputs or inputs[path] == value), "HIA callback input changed")
                    inputs[path] = value
                before = inspect_object_symbols(raw.read_bytes(), "ELF64", 62)
                exports = frozenset(receipt["exports"])
                allowed = {"calloc", "free"} if backend == "selfhost" else {
                    "abort", "calloc", "free", "memcpy", "memset", "memmove"}
                need(before["defined"] == exports and "f0" in exports
                     and before["undefined"] <= allowed
                     and (backend != "selfhost" or exports == {"f0"}), "Callback object ABI differs")
                execute([tools["objcopy"], "--redefine-sym", "f0=" + SYMBOL,
                         *("--localize-symbol=" + name for name in sorted(exports - {"f0"})),
                         raw, renamed])
                after = inspect_object_symbols(renamed.read_bytes(), "ELF64", 62)
                need(after == {**before, "defined": frozenset({SYMBOL})}, "Callback private binding differs")
                for tag, path in (("before", raw), ("after", renamed)):
                    execute([tools["objcopy"], "--dump-section",
                             ".text=" + str(out / ("callback-" + tag + ".text")),
                             path, out / ("callback-" + tag + "-copy.o")])
                text = (out / "callback-before.text").read_bytes()
                need(text and text == (out / "callback-after.text").read_bytes(),
                     "Callback private binding changed machine code")
                symbols = inspect_object_symbols(carrier_bytes, "ELF64", 62)
                need(symbols["defined"] == EXPORTS and symbols["undefined"] == UNITS | LIBC,
                     "Composed carrier acquired another entry or runtime dependency")
                v11 = out / "readback-v11"
                v13 = out / "witness-v13"
                objects = [carrier, renamed, v11 / "carrier.o", v11 / "step-private.o",
                           v11 / "snapshot-private.o", v13 / "carrier.o", v13 / "step-private.o"]
                provider_objects = [provider / (name + ".o") for name in ("sqlite", "witness", "provider")]
                artifacts = {path: path.read_bytes() for path in objects + provider_objects}
                execute([tools["cc"], "-shared",
                         "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections,--no-relax",
                         "-Wl,--version-script=" + str(HERE / "exports.map"),
                         *objects, *provider_objects, "-lm", "-ldl", "-lpthread", "-o", self.library])
                dynamic = execute([tools["nm"], "-D", "--defined-only", self.library]).decode().splitlines()
                need({line.split()[-1] for line in dynamic if line.strip()} == EXPORTS,
                     "Unexpected public composed-owner symbol")
                image = self.library.read_bytes()
                readbacks = {
                    "composition": check_carrier(image, carrier_bytes, observed=False),
                    "readback_v11": check_readback(image, artifacts[v11 / "carrier.o"], observed=False),
                    "witness_v13": check_witness(image, artifacts[v13 / "carrier.o"], observed=False),
                    "provider": check_linked_provider(image, artifacts[provider / "provider.o"],
                                                      artifacts[provider / "witness.o"],
                                                      artifacts[provider / "sqlite.o"]),
                }
                need(all(path.read_bytes() == value for path, value in artifacts.items()),
                     "A linked native object changed")
                need(all(not path.is_symlink() and path.read_bytes() == value
                         for path, value in inputs.items()), "Source or provider interval changed")
                need({name: sha(path.read_bytes()) for name, path in tools.items()} == tool_hashes,
                     "Native linker tools changed")
                bind_sources()
                self.artifact_sha256 = sha(image)
                self.receipt.update(
                    status="LINKED_NOT_EXECUTED", artifact_sha256=self.artifact_sha256,
                    public_exports=sorted(EXPORTS), sources={str(p): sha(v) for p, v in inputs.items()},
                    tools=tool_hashes, linked_objects={str(p): sha(v) for p, v in artifacts.items()},
                    machine_readbacks=readbacks,
                    nested_builds={"v11": sha((v11 / "build.json").read_bytes()),
                                   "v13": sha((v13 / "build.json").read_bytes())},
                    callback={"receipt": receipt, "symbol": SYMBOL, "text_sha256": sha(text),
                              "private_sha256": sha(renamed.read_bytes()),
                              "functions": len(program["functions"])},
                    single_linked_image=True, external_current_callback=False,
                    caller_supplied_nested_handles=False, actual_native_emitted_carrier=True,
                    genuine_hia_callback_packet=True, unchanged_native_subowners=True,
                    canonical_authentication_constructor_retained=True,
                    original_deadline_ns=250000000, runtime_c_carrier=False,
                    normal_execution_qualified=False, inherited_deadline_migrated=False,
                    all_error_equivalence=False, production_activation=False)
        finally:
            (out / "build.json").write_text(json.dumps(self.receipt, indent=2, sort_keys=True) + "\n")

    def close(self):
        if self._temporary:
            self._temporary.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
