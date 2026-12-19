"""Capture three stock HIA images and the real provider in one private ELF."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
ENTRY = "trnm_generation_sqlite_owner_v2"
UNITS = {
    "step": "platform/generation_sqlite_owner_v2/owner.hepta",
    "snapshot": "platform/generation_sqlite_snapshot_fenced_v2/snapshot.hepta",
    "append": "platform/generation_sqlite_fenced_append_v2/append.hepta",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def command(args):
    return subprocess.run([str(x) for x in args], check=True, capture_output=True,
                          env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, timeout=40).stdout


def bind_sources():
    """Only an exact, reviewed entry declaration may differ in each delegate."""
    binding = HERE / "bindings.json"
    body = json.loads(binding.read_bytes())
    need(set(body) == {"schema", "bindings"}
         and body["schema"] == "trnm.hia.generation-owner-bindings.v2"
         and len(body["bindings"]) == 2, "Wrong original entry binding inventory")
    snapshots = {binding: binding.read_bytes()}
    expected = {
        "gpo_dispatch": ("src/service_settlement/generation_replay_dispatch_v2.hepta", "dispatch"),
        "gpo_canonical_append": ("src/service_settlement/generation_journal_append_v2.hepta", "append"),
    }
    seen = set()
    for row in body["bindings"]:
        need(set(row) == {"source", "entry", "delegate", "function", "body_sha256"},
             "Binding field set differs")
        target = row["function"]
        need(target in expected and target not in seen, "Duplicate/foreign native delegate")
        seen.add(target)
        origin, stem = expected[target]
        need(row["source"] == origin and row["entry"] == "f0"
             and row["delegate"] == "platform/generation_sqlite_owner_v2/" + stem + "_binding.hepta",
             "Unexpected delegated source")
        source, delegate = HIA_ROOT / origin, HIA_ROOT / row["delegate"]
        need(not source.is_symlink() and not delegate.is_symlink(), "Linked binding input")
        original = source.read_bytes()
        matches = list(re.finditer(rb"(?ms)^fn f0\([^\n]*\n.*?^end(?:\n|$)", original))
        need(len(matches) == 1, "Missing/ambiguous original f0")
        exact = matches[0].group(0)
        need(sha(exact) == row["body_sha256"], "Reviewed original entry body changed")
        declared = ("hia-asm.v1 hepta.hia.program.v8 trnm_generation_owner_" + stem
                    + "_binding_v2\n").encode()
        admitted = declared + exact.replace(b"fn f0(", ("fn " + target + "(").encode(), 1)
        need(delegate.read_bytes() == admitted, "Delegate changed more than its declaration")
        snapshots[source], snapshots[delegate] = original, admitted
    return snapshots


class LinkedOwner:
    """Test artifact only; opaque invocation has no externally writable state."""

    def __init__(self, backend, provider, *, observed=False, output=None):
        pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols

        need(backend in ("direct", "selfhost") and type(observed) is bool, "Unknown native profile")
        provider = Path(provider).absolute()
        provenance = Reader()
        check_provider(provenance.read, provider, ROOT)
        inputs = bind_sources()
        for path in (Path(__file__).resolve(), HERE / "link_readback.py", HERE / "carrier.c", HERE / "exports.map"):
            inputs[path] = path.read_bytes()
        if observed:
            inputs[HERE / "observer.c"] = (HERE / "observer.c").read_bytes()
        self._temporary = (tempfile.TemporaryDirectory(prefix="m12-owner-link-")
                           if output is None else None)
        out = Path(self._temporary.name) if self._temporary else Path(output).absolute()
        if output is not None:
            out.mkdir(mode=0o700)
        self.library = out / "generation-owner.so"
        self.receipt = {"schema": "trnm.hia.generation-owner-linked.v2", "status": "FAIL",
                        "backend": backend, "observed": observed,
                        "production_node_qualified": False, "rust_owner_retired": False}
        tools = {name: Path("/usr/bin", name).resolve(strict=True)
                 for name in ("cc", "ld", "objcopy", "nm", "readelf")}
        tool_hashes = {name: sha(path.read_bytes()) for name, path in tools.items()}
        try:
            command(["bash", ROOT / "scripts/project-preflight.sh", "--audit"])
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
                symbol = "trnm_generation_owner_" + role
                command([tools["objcopy"], "--redefine-sym", "f0=" + symbol,
                         *("--localize-symbol=" + name for name in sorted(exports - {"f0"})), raw, renamed])
                after = inspect_object_symbols(renamed.read_bytes(), "ELF64", 62)
                need(after == {**before, "defined": frozenset({symbol})}, "Private binding changed ABI")
                for tag, path in (("before", raw), ("after", renamed)):
                    command([tools["objcopy"], "--dump-section",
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
            carrier = out / "carrier.o"
            common = [tools["cc"], "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", "-fPIC",
                      "-fvisibility=hidden", "-fno-strict-aliasing", "-fno-ident"]
            command([*common, *(["-DTRNM_GENERATION_OWNER_OBSERVER"] if observed else []),
                     "-c", HERE / "carrier.c", "-o", carrier])
            carrier_symbols = inspect_object_symbols(carrier.read_bytes(), "ELF64", 62)
            expected = {row["symbol"] for row in units.values()} | {
                "trnm_task_provider", "trnm_task_provider_new", "trnm_task_provider_reset", "trnm_task_provider_free",
            }
            if observed:
                expected.add("trnm_generation_owner_observe")
            need(carrier_symbols["defined"] == {ENTRY} and expected <= carrier_symbols["undefined"]
                 and carrier_symbols["undefined"] <= expected | {"calloc", "free", "memcpy", "memset"},
                 "Mechanical carrier imports/exports differ")
            objects.insert(0, carrier)
            if observed:
                observer = out / "observer.o"
                command([*common, "-c", HERE / "observer.c", "-o", observer])
                symbols = inspect_object_symbols(observer.read_bytes(), "ELF64", 62)
                need(symbols["defined"] == {"trnm_generation_owner_observe"} and
                     symbols["undefined"] <= {"getenv", "strtoul", "kill", "getpid", "_exit",
                                              "read", "write", "__errno_location"}, "Observer has foreign effects")
                objects.append(observer)
            provider_objects = [provider / (name + ".o") for name in ("sqlite", "witness", "provider")]
            for path in provider_objects:
                original = provenance.read(str(path))
                inputs[path] = original
            command([tools["cc"], "-shared", "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections,--no-relax",
                     "-Wl,--version-script=" + str(HERE / "exports.map"), *objects,
                     *provider_objects, "-lm", "-ldl", "-lpthread", "-o", self.library])
            dynamic = command([tools["nm"], "-D", "--defined-only", self.library]).decode().splitlines()
            need({line.split()[-1] for line in dynamic if line.strip()} == {ENTRY}, "Unexpected public native export")
            image = self.library.read_bytes()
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
                                public_exports=[ENTRY], tools=tool_hashes,
                                sources={str(path): sha(data) for path, data in inputs.items()},
                                provider_report_sha256=sha((provider / "build.json").read_bytes()),
                                provider_machine_bytes_checked=True, sqlite_direct_targets=sqlite_targets,
                                external_acceptance_input=False)
        finally:
            (out / "build.json").write_text(json.dumps(self.receipt, indent=2, sort_keys=True) + "\n")

    def close(self):
        if self._temporary:
            self._temporary.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
