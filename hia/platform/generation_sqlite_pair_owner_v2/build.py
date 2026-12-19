"""Link the bounded two-event coordinator with the unchanged v4 SQLite leaves."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
from hia.platform.generation_sqlite_owner_v4.build import bind_sources as bind_profile
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
ENTRY = "trnm_generation_sqlite_pair_owner_v2"
FROZEN_CARRIER = HIA_ROOT / "platform/generation_sqlite_owner_v4/carrier.c"
OBSERVER = HIA_ROOT / "platform/generation_sqlite_owner_v3/observer.c"
UNITS = {
    "step": "platform/generation_sqlite_pair_owner_v2/owner.hepta",
    "snapshot": "platform/generation_sqlite_owner_v4/snapshot.hepta",
    "append": "platform/generation_sqlite_owner_v3/append.hepta",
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
    return bind_profile()


def pair_transport(raw):
    """Only change the public symbol, bounded private input and hop count."""
    edits = {
        b"trnm_generation_sqlite_owner_v4": ENTRY.encode("ascii"),
        b"INPUT = 17040": b"INPUT = 31048",
        b"call < 7": b"call < 9",
    }
    for old, new in edits.items():
        need(raw.count(old) == 1, "Frozen single-event carrier transport changed")
        raw = raw.replace(old, new)
    return raw


class LinkedOwner:
    """Test artifact only; opaque invocation has no externally writable state."""

    def __init__(self, backend, provider, *, observed=False, output=None, custody_fixture=False):
        pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols

        need(backend in ("direct", "selfhost") and type(observed) is bool, "Unknown native profile")
        need(type(custody_fixture) is bool and (not custody_fixture or observed),
             "Custody must be an explicitly observed private artifact")
        provider = Path(provider).absolute()
        provenance = Reader()
        check_provider(provenance.read, provider, ROOT)
        inputs = bind_sources()
        for path in (Path(__file__).resolve(), FROZEN_CARRIER, HERE / "exports.map"):
            inputs[path] = path.read_bytes()
        if observed:
            inputs[OBSERVER] = (OBSERVER).read_bytes()
        if custody_fixture:
            for source in (HERE / "custody_observer.c", HERE / "custody_link.py"):
                inputs[source] = source.read_bytes()
        self._temporary = (tempfile.TemporaryDirectory(prefix="m12-owner-link-")
                           if output is None else None)
        out = Path(self._temporary.name) if self._temporary else Path(output).absolute()
        if output is not None:
            out.mkdir(mode=0o700)
        self.library = out / "generation-owner.so"
        self.receipt = {"schema": "trnm.hia.generation-pair-owner-linked.v2", "status": "FAIL",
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
                symbol = "trnm_generation_owner_v3_" + role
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
            carrier_source = out / "carrier.c"
            carrier_source.write_bytes(pair_transport(inputs[FROZEN_CARRIER]))
            common = [tools["cc"], "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", "-fPIC",
                      "-fvisibility=hidden", "-fno-strict-aliasing", "-fno-ident"]
            command([*common, *(["-DTRNM_GENERATION_OWNER_OBSERVER"] if observed else []),
                     "-c", carrier_source, "-o", carrier])
            carrier_symbols = inspect_object_symbols(carrier.read_bytes(), "ELF64", 62)
            expected = {row["symbol"] for row in units.values()} | {
                "trnm_task_provider", "trnm_task_provider_new", "trnm_task_provider_reset", "trnm_task_provider_free",
            }
            if observed:
                expected.add("trnm_generation_owner_v3_observe")
            need(carrier_symbols["defined"] == {ENTRY} and expected <= carrier_symbols["undefined"]
                 and carrier_symbols["undefined"] <= expected | {"calloc", "free", "memcpy", "memset"},
                 "Mechanical carrier imports/exports differ")
            objects.insert(0, carrier)
            if observed:
                observer_source = OBSERVER
                if custody_fixture:
                    observer_source = out / "observer-instrumented.c"
                    original = inputs[OBSERVER]
                    at = b"    uint64_t code = 0;"
                    need(original.count(at) == 1, "Original observer boundary changed")
                    prefix = (b"#include <stdint.h>\n"
                              b"extern void trnm_pair_custody_observe(uint64_t,uint64_t,uint64_t,"
                              b"uint64_t,const unsigned char *);\n")
                    need(original.count(b"#include <stdint.h>\n") == 1, "Original observer include changed")
                    observer_source.write_bytes(original.replace(b"#include <stdint.h>\n", prefix).replace(
                        at, b"    trnm_pair_custody_observe(action,phase,op,size,response);\n"+at))
                observer = out / "observer.o"
                command([*common, "-c", observer_source, "-o", observer])
                symbols = inspect_object_symbols(observer.read_bytes(), "ELF64", 62)
                need(symbols["defined"] == {"trnm_generation_owner_v3_observe"} and
                     symbols["undefined"] <= {"getenv", "strtoul", "kill", "getpid", "_exit",
                                              "read", "write", "__errno_location"} |
                                           ({"trnm_pair_custody_observe"} if custody_fixture else set()),
                     "Observer has foreign effects")
                objects.append(observer)
            provider_objects = [provider / (name + ".o") for name in ("sqlite", "witness", "provider")]
            for path in provider_objects:
                original = provenance.read(str(path))
                inputs[path] = original
            if custody_fixture:
                from hia.platform.generation_sqlite_pair_owner_v2.custody_link import promote
                from hia.platform.task_kernel.build_provider import HEADER

                report = json.loads((provider / "build.json").read_text())
                headers = [Path(path) for path, pin in report["source_before"].items()
                           if Path(path).name == "sqlite3.h" and pin["sha256"] == HEADER]
                need(len(headers) == 1, "Missing pinned private SQLite header")
                header = headers[0]
                value = provenance.read(str(header))
                need(sha(value) == HEADER, "Private SQLite header changed")
                inputs[header] = value
                custody = out / "custody-observer.o"
                command([*common, "-I", header.parent, "-c", HERE / "custody_observer.c", "-o", custody])
                syms = inspect_object_symbols(custody.read_bytes(), "ELF64", 62)
                need(syms["defined"] == {"trnm_pair_custody_observe"} and syms["undefined"] <= {
                    "sqlite3_file_control", "sqlite3_vfs_find", "trnm_io_witness_layout", "posixIoMethods",
                    "getenv", "fstat", "open", "close", "write", "_GLOBAL_OFFSET_TABLE_",
                }, "Private custody observer has foreign effects")
                promoted = out / "sqlite-custody.o"
                promote(tools["objcopy"], command, provider_objects[0], promoted)
                provider_objects[0] = promoted
                objects.append(custody)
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
            if custody_fixture:
                self.receipt["observational_custody_fixture"] = True
            self.receipt.update(status="PASS", artifact_sha256=self.artifact_sha256, units=units,
                                public_exports=[ENTRY], tools=tool_hashes,
                                sources={str(path): sha(data) for path, data in inputs.items()},
                                provider_report_sha256=sha((provider / "build.json").read_bytes()),
                                provider_machine_bytes_checked=True, sqlite_direct_targets=sqlite_targets,
                                external_acceptance_input=False,
                                held_write_transaction=True,
                                exact_precommit_readback=True,
                                ordered_proposals=2, durable_commits=1,
                                native_postcommit_prefix_and_suffix_replay=True,
                                existing_database_policy={"busy_timeout_ms": 5000, "synchronous": "FULL", "journal_mode": "WAL"},
                                database_initialization_qualified=False)
        finally:
            (out / "build.json").write_text(json.dumps(self.receipt, indent=2, sort_keys=True) + "\n")

    def close(self):
        if self._temporary:
            self._temporary.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
