"""Build the HIA-emitted current-readback owner around frozen snapshots and v8 replay."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
from hia.platform.generation_sqlite_readback_current_v11.binding import bind_sources
from hia.platform.generation_sqlite_readback_current_v11.emission import build_carrier
from hia.platform.generation_sqlite_readback_current_v11.link_readback import check_carrier
from hia.platform.generation_sqlite_owner_v7.observer_readback import check_observer_object, check_observer
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
ENTRY = "trnm_generation_current_v11_read"
EXPORTS = {"trnm_generation_current_v11_"+role for role in ("new","read","is_quarantined","close")}
OBSERVER = HIA_ROOT / "platform/generation_sqlite_owner_v3/observer.c"
UNITS = {
    "step": "platform/generation_sqlite_readback_current_v11/owner.hepta",
    "snapshot": "platform/generation_sqlite_snapshot_fenced_v2/snapshot.hepta",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def command(args, *, output, stages):
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
    if "TMPDIR" in os.environ:
        env["TMPDIR"] = os.environ["TMPDIR"]
    argv = [str(x) for x in args]
    label = "command-" + str(len(stages)).zfill(3)
    stdout = stderr = b""
    code = None
    timed_out = False
    problem = None
    try:
        result = subprocess.run(argv, capture_output=True, env=env,
                                stdin=subprocess.DEVNULL, timeout=40)
        stdout, stderr, code = result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        timed_out, problem = True, error
    except BaseException as error:
        problem = error
    finally:
        (output / (label + ".stdout.raw")).write_bytes(stdout)
        (output / (label + ".stderr.raw")).write_bytes(stderr)
        row = {"argv": argv, "returncode": code, "timed_out": timed_out,
               "timeout_seconds": 40, "stdout_path": label + ".stdout.raw",
               "stderr_path": label + ".stderr.raw",
               "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr)}
        if problem is not None:
            row["exception"] = repr(problem)
        stages.append(row)
        (output / (label + ".json")).write_text(json.dumps(row, sort_keys=True, indent=2) + "\n")
    if problem is not None:
        raise problem
    result.check_returncode()
    return stdout



class LinkedOwner:
    """Test artifact only; opaque invocation has no externally writable state."""

    def __init__(self, backend, provider, *, observed=False, output=None):
        pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols

        need(backend in ("direct", "selfhost") and observed is False, "Unknown native profile")
        provider = Path(provider).absolute()
        provenance = Reader()
        check_provider(provenance.read, provider, ROOT)
        inputs = bind_sources()
        for path in (Path(__file__).resolve(), HERE / "carrier_linux_x64.S", HERE / "exports.map"):
            inputs[path] = path.read_bytes()
        if observed:
            inputs[OBSERVER] = (OBSERVER).read_bytes()
        self._temporary = (tempfile.TemporaryDirectory(prefix="m12-readback-owner-link-")
                           if output is None else None)
        out = Path(self._temporary.name) if self._temporary else Path(output).absolute()
        if output is not None:
            out.mkdir(mode=0o700)
        self.library = out / "generation-current-readback.so"
        self.receipt = {"schema": "trnm.hia.generation-current-readback-linked.v11", "status": "FAIL",
                        "backend": backend, "observed": observed,
                        "production_node_qualified": False, "rust_owner_retired": False,
                        "runtime_c_carrier": False, "stages": []}
        tools = {name: Path("/usr/bin", name).resolve(strict=True)
                 for name in ("cc", "ld", "objcopy", "nm", "readelf", "as", "objdump")}
        tool_hashes = {name: sha(path.read_bytes()) for name, path in tools.items()}
        def execute(args):
            return command(args, output=out, stages=self.receipt["stages"])
        try:
            execute(["bash", ROOT / "scripts/project-preflight.sh", "--dev"])
            execute([os.sys.executable, "-I", "-S", "-B", HERE / "authoring/generate_owner.py",
                     "--reference-root", ROOT, "--check"])
            carrier = build_carrier(backend, observed, out, inputs, self.receipt, tools)
            carrier_bytes = carrier.read_bytes()
            objects, units = [], {}
            for role, relative in UNITS.items():
                raw, renamed = out / (role + ".o"), out / (role + "-private.o")
                options = {} if backend == "direct" else {
                    "compiler": os.environ.get("HIA_NATIVE_COMPILER"),
                    "compiler_sha256": os.environ.get("HIA_NATIVE_COMPILER_SHA256"),
                }
                receipt, program = build_native(HIA_ROOT / relative, raw, kind="object",
                                                byte_exports=("f0",), backend=backend, **options)
                need(not receipt.get("claims", {}).get("fallback_used"), "Native fallback refused")
                for captured in receipt["chain_migration"]["inputs"]:
                    path = HIA_ROOT / captured["path"]
                    value = path.read_bytes()
                    need(sha(value) == captured["sha256"] and
                         (path not in inputs or inputs[path] == value), "Native source changed between images")
                    inputs[path] = value
                before = inspect_object_symbols(raw.read_bytes(), "ELF64", 62)
                exports = frozenset(receipt["exports"])
                allowed = {"calloc", "free"} if backend == "selfhost" else {
                    "abort", "calloc", "free", "memcpy", "memset", "memmove",
                }
                need(before["defined"] == exports and "f0" in exports
                     and before["undefined"] <= allowed
                     and (backend != "selfhost" or exports == {"f0"}), "Bare native object surface differs")
                symbol = "trnm_generation_current_v11_" + role
                execute([tools["objcopy"], "--redefine-sym", "f0=" + symbol,
                         *("--localize-symbol=" + name for name in sorted(exports - {"f0"})), raw, renamed])
                after = inspect_object_symbols(renamed.read_bytes(), "ELF64", 62)
                need(after == {**before, "defined": frozenset({symbol})}, "Private binding changed ABI")
                for tag, path in (("before", raw), ("after", renamed)):
                    execute([tools["objcopy"], "--dump-section",
                             ".text=" + str(out / (role + "-" + tag + ".text")),
                             path, out / (role + "-" + tag + "-copy.o")])
                text = (out / (role + "-before.text")).read_bytes()
                need(text and text == (out / (role + "-after.text")).read_bytes(),
                     "Private binding changed machine instructions")
                units[role] = {"receipt": receipt, "symbol": symbol, "text_sha256": sha(text),
                               "private_sha256": sha(renamed.read_bytes()),
                               "functions": len(program["functions"]),
                               "operations": sum(len(b["ops"]) for f in program["functions"] for b in f["blocks"])}
                objects.append(renamed)
            common = [tools["cc"], "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", "-fPIC",
                      "-fvisibility=hidden", "-fno-strict-aliasing", "-fno-ident"]
            carrier_symbols = inspect_object_symbols(carrier.read_bytes(), "ELF64", 62)
            expected = {row["symbol"] for row in units.values()} | {
                "trnm_task_provider", "trnm_task_provider_new", "trnm_task_provider_reset", "trnm_task_provider_free",
            }
            if observed:
                expected.add("trnm_generation_owner_v3_observe")
            need(carrier_symbols["defined"] == EXPORTS
                 and carrier_symbols["undefined"] == expected | {"calloc", "free", "memcpy", "memset"},
                 "Mechanical carrier imports/exports differ")
            objects.insert(0, carrier)
            if observed:
                observer = out / "observer.o"
                execute([*common, "-c", OBSERVER, "-o", observer])
                symbols = inspect_object_symbols(observer.read_bytes(), "ELF64", 62)
                observer_bytes = observer.read_bytes()
                self.receipt["observer_object_readback"] = check_observer_object(observer_bytes, symbols)
                objects.append(observer)
            provider_objects = [provider / (name + ".o") for name in ("sqlite", "witness", "provider")]
            for path in provider_objects:
                original = provenance.read(str(path))
                inputs[path] = original
            execute([tools["cc"], "-shared", "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections,--no-relax",
                     "-Wl,--version-script=" + str(HERE / "exports.map"), *objects,
                     *provider_objects, "-lm", "-ldl", "-lpthread", "-o", self.library])
            dynamic = execute([tools["nm"], "-D", "--defined-only", self.library]).decode().splitlines()
            need({line.split()[-1] for line in dynamic if line.strip()} == EXPORTS, "Unexpected public native export")
            image = self.library.read_bytes()
            carrier_readback = check_carrier(image, carrier_bytes, observed=observed)
            observer_readback = check_observer(image, observer_bytes) if observed else None
            need(not observed or observer.read_bytes() == observer_bytes,
                 "Observer object changed during link")
            sqlite_targets = check_linked_provider(image, (provider / "provider.o").read_bytes(),
                                                   (provider / "witness.o").read_bytes(),
                                                   (provider / "sqlite.o").read_bytes())
            need(all(not path.is_symlink() and path.read_bytes() == data for path, data in inputs.items()),
                 "Source or provider artifact changed during link")
            need({name: sha(path.read_bytes()) for name, path in tools.items()} == tool_hashes,
                 "Platform build tool changed")
            bind_sources()
            self.artifact_sha256 = sha(image)
            self.receipt.update(status="PASS", artifact_sha256=self.artifact_sha256, units=units,
                                public_exports=sorted(EXPORTS), tools=tool_hashes,
                                sources={str(path): sha(data) for path, data in inputs.items()},
                                provider_report_sha256=sha((provider / "build.json").read_bytes()),
                                provider_machine_bytes_checked=True, sqlite_direct_targets=sqlite_targets,
                                carrier_machine_readback=carrier_readback,
                                observer_machine_readback=observer_readback,
                                private_rename_text_equal=True, frozen_readonly_snapshot_source=True,
                                runtime_c_carrier=False,
                                external_acceptance_input=False,
                                readonly_snapshot_transaction=True,
                                actual_close_before_native_projection=True,
                                provider_reset_and_free_before_publication=True,
                                full_history_before_query_selection=True,
                                historical_only=False,
                                checkpoint_comparison_in_hia=True,
                                external_authenticated_witness_client_retained=True,
                                original_v3_constructor_retired=False,
                                currentness_is_not_a_lease=True,
                                snapshot_provider_invocation_budget=196640,
                                database_initialization_qualified=False,
                                public_make_replay_migrated=False,
                                caller_supplied_journal_identity=True,
                                independently_pinned_context_required=True,
                                two_independent_readonly_snapshots=True,
                                persistent_private_hia_quarantine=True,
                                normal_execution_qualified=False)
        finally:
            (out / "build.json").write_text(json.dumps(self.receipt, indent=2, sort_keys=True) + "\n")

    def close(self):
        if self._temporary:
            self._temporary.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
