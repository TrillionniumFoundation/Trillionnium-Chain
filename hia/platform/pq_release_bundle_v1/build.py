"""Compile new HIA phases; link only an independently bound actual old owner."""
from __future__ import annotations
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
GRAPH_SHA = "ddac130097d10d3cde9a4e4ceb3b78d0d15a787595834978003aad3a5157d8cd"
PHASES = {"identity": "pq_role_identity.hepta", "locator": "pq_signature_set.hepta",
          "message": "pq_signing_message.hepta", "quorum": "pq_bundle_callback_quorum.hepta"}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def file_identity(path):
    return identity(Path(path).read_bytes())

def require(condition, message):
    if not condition:
        raise ValueError(message)

def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

class Builder:
    def __init__(self, repository, output, compiler, backend, rotation_build=None):
        self.repository = Path(repository).resolve(strict=True)
        self.output = Path(output).absolute()
        self.output.mkdir(parents=True, exist_ok=False)
        self.here = Path(__file__).resolve().parent
        self.staged = self.here.parents[2]
        self.compiler = Path(compiler).resolve(strict=True) if compiler else None
        self.backend = backend
        self.rotation = Path(rotation_build).resolve(strict=True) if rotation_build else None
        self.inputs, self.counter = {}, 0
        self.started = time.monotonic()
        self.report = {"schema": "trnm.pq-release-bundle-v1-build.v1", "status": "INCOMPLETE",
            "backend": backend, "commands": [], "phases": {},
            "native_lifetime_bridge_language": "C17", "pure_hia_owner": False,
            "same_call_quorum_executed": False, "accept_bundle_qualified": False,
            "whole_original_crate_qualified": False, "node_integration_complete": False,
            "production_activation": False, "retirement_accepted": False,
            "ordinary_object_symbol_binding": True, "runtime_image_mutation": False}

    def capture(self, path):
        path = Path(path).resolve(strict=True)
        data = path.read_bytes()
        if path in self.inputs:
            require(self.inputs[path] == data, "Build input changed during capture")
        self.inputs[path] = data
        return data

    def command(self, label, argv, *, stdin=None, pass_fds=(), environment=None):
        self.counter += 1
        directory = self.output / f"command-{self.counter:02d}-{label}"
        directory.mkdir()
        argv = list(map(str, argv))
        started = time.monotonic()
        result = subprocess.run(argv, input=stdin, capture_output=True, timeout=30, pass_fds=pass_fds,
                                env=environment or {"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (directory / "stdout.raw").write_bytes(result.stdout)
        (directory / "stderr.raw").write_bytes(result.stderr)
        command = {"label": label, "argv": argv, "exit_code": result.returncode,
            "seconds": time.monotonic() - started, "stdout": identity(result.stdout),
            "stderr": identity(result.stderr), "stdin": None if stdin is None else identity(stdin),
            "directory": directory.relative_to(self.output).as_posix()}
        save(directory / "command.json", command)
        self.report["commands"].append(command)
        require(result.returncode == 0 and not result.stderr, "Build command failed: " + label)
        return result.stdout

    def generated(self, stem, generator_name, binding_path):
        generator = self.staged / "hia/tools" / generator_name
        self.capture(generator)
        spec = importlib.util.spec_from_file_location("bundle_generator_" + stem, generator)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        text, binding = module.generate(self.repository / "hia")
        raw = self.capture(self.staged / "hia/src/release_bundle" / (stem + ".hepta"))
        require(raw == text.encode(), "Generated component differs: " + stem)
        require(json.loads(self.capture(self.staged / binding_path)) == binding,
                "Generated source binding differs")
        for name, expected in binding["inputs"].items():
            require(identity(self.capture(self.repository / name)) == expected,
                    "Generator dependency differs: " + name)
        return raw

    def unit(self, phase, source):
        from hepta.hia_agent_assembly import assemble_program, render_assembly
        from hepta.object_symbols import inspect_object_symbols
        directory = self.output / phase
        directory.mkdir()
        (directory / "source.hepta").write_bytes(source)
        program = assemble_program(source.decode())
        original, private = directory / "original.o", directory / "private.o"
        row = {"source": identity(source), "core_sha256": program.sha256,
            "function_count": len(program.as_dict()["functions"]), "symbol": "trnm_bundle_v1_" + phase,
            "backend": self.backend, "ordinary_execution_qualified": False}
        if self.backend == "direct":
            from hepta.hia_program_native import build_program_machine
            row["native_build"] = build_program_machine(program, original, kind="object", linker="ld",
                foreign_buffer_exports=(("f0", 1 << 20),))
            row["borrowed_buffer_extent_limit"] = 1 << 20
            expected = {"f0", *program.scalar_entrypoints}
            imports = {"abort", "memset", "memcpy", "calloc", "free"}
        else:
            native = self.capture(self.compiler)
            require(identity(native)["sha256"] == COMPILER_SHA, "Exact native compiler changed")
            value = program.as_dict()
            value["module"] = "selfhost_elf"
            wire = render_assembly(value).encode()
            (directory / "compiler-input.hia").write_bytes(wire)
            held = os.memfd_create("trnm-bundle-v1-compiler", os.MFD_ALLOW_SEALING)
            try:
                with os.fdopen(os.dup(held), "wb") as stream:
                    stream.write(native)
                os.fchmod(held, 0o500)
                fcntl.fcntl(held, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
                emitted = self.command(phase + "-compile", ["/proc/self/fd/" + str(held)],
                    stdin=wire, pass_fds=(held,), environment={"PATH": ""})
            finally:
                os.close(held)
            original.write_bytes(emitted)
            row.update(compiler=identity(native), compiler_input=identity(wire), borrowed_buffer_extent_limit=None)
            expected, imports = {"f0"}, {"calloc", "free"}
        symbols = inspect_object_symbols(original.read_bytes(), "ELF64", 62)
        require(symbols["defined"] == expected and symbols["undefined"] <= imports,
                "Unexpected genuine phase object symbols: " + phase)
        locals_ = sorted(expected - {"f0"})
        self.command(phase + "-bind", [self.tools["objcopy"], "--redefine-sym", "f0=" + row["symbol"],
            *("--localize-symbol=" + name for name in locals_), original, private])
        after = inspect_object_symbols(private.read_bytes(), "ELF64", 62)
        require(after == {**symbols, "defined": frozenset({row["symbol"]})}, "Static symbol binding differs")
        before_text, after_text = directory / "original.text", directory / "private.text"
        for obj, text in ((original, before_text), (private, after_text)):
            self.command(phase + "-text", [self.tools["objcopy"], "-O", "binary", "--only-section=.text", obj, text])
        require(before_text.read_bytes() and before_text.read_bytes() == after_text.read_bytes(),
                "Static symbol binding changed actual instruction bytes")
        row.update(original_object=file_identity(original), private_object=file_identity(private),
            text=file_identity(before_text), localized_scalar_symbols=locals_,
            imports=sorted(symbols["undefined"]), fallback_used=False)
        self.report["phases"][phase] = row
        save(directory / "build.json", row)
        return private

    def retained_rotation(self):
        from hia.platform.pq_release_rotation import contract as rotation_contract
        from hia.platform.pq_release_rotation.build import require_transition_receipt
        from hia.platform.pq_tuf_owner.build import PQ_OBJECTS
        directory = self.rotation
        report = json.loads(self.capture(directory / "build.json"))
        require(report["schema"] == "trnm.pq-release-rotation-build.v1" and report["status"] == "PASS"
                and report["source_before"] == report["source_after"]
                and report["final_image"] == rotation_contract.IMAGE
                and report["emitted_object"] == report["reference_object"] == rotation_contract.OBJECT,
                "A real unchanged original rotation build is required")
        require(file_identity(directory / "pq-release-rotation.so") == rotation_contract.IMAGE,
                "Retained native rotation image differs")
        for name, expected in report["source_before"].items():
            require(identity(self.capture(self.repository / name)) == expected
                    and identity(self.capture(directory / "inputs" / name)) == expected,
                    "Retained original source interval differs: " + name)
        for name, expected in report["artifacts"].items():
            require(file_identity(directory / name) == expected, "Retained original object differs")
        rotation_contract.require_source_pins()
        os.environ["HIA_NATIVE_COMPILER_SHA256"] = COMPILER_SHA
        require_transition_receipt(directory / "transition-dependency")
        objects = [directory / "rotation-owned.o",
                   directory / "transition-dependency/transition-owned.o"]
        initial = directory / "transition-dependency/initial-dependency"
        objects += [initial / name for name in ("release-owned.o", "sha256-private.o", "sha512-private.o")]
        objects += [directory / "pq-dependency" / name for name in PQ_OBJECTS]
        retained = self.output / "retained-original"
        retained.mkdir()
        copied = []
        for path in objects:
            raw = self.capture(path)
            destination = retained / path.name
            require(not destination.exists(), "Retained object basenames conflict")
            destination.write_bytes(raw)
            copied.append(destination)
        self.report["reused_rotation_build"] = {
            "directory": str(directory), "report": file_identity(directory / "build.json"),
            "image": rotation_contract.IMAGE, "freshly_rebuilt_here": False,
            "full_qualification_replayed_here": False,
            "objects": {path.name: file_identity(path) for path in copied}}
        exports = json.loads(self.capture(self.repository / "hia/platform/pq_release_rotation/owned_exports.json"))["exports"]
        return copied, exports

    def native_owner_image(self, image, exports):
        def symbols(label, path):
            raw = self.command(label, [self.tools["readelf"], "--dyn-syms", "--wide", path]).decode()
            definitions, imports = {}, set()
            for line in raw.splitlines():
                row = line.split()
                if len(row) < 8 or not row[0].rstrip(":").isdigit():
                    continue
                require(row[3:6] == ["FUNC", "GLOBAL", "DEFAULT"],
                        "Unexpected native owner dynamic symbol type")
                name = row[7].split("@", 1)[0]
                require(name not in definitions and name not in imports, "Duplicate owner dynamic symbol")
                if row[6] == "UND":
                    imports.add(name)
                else:
                    require(row[6].isdigit() and int(row[1], 16) > 0, "Non-code native export")
                    definitions[name] = int(row[2])
            return definitions, imports
        previous, previous_imports = symbols("original-owner-symbols", self.rotation / "pq-release-rotation.so")
        current, current_imports = symbols("linked-owner-symbols", image)
        require(set(current) == set(exports) and all(current.get(name) == size for name, size in previous.items()),
                "Retained native owner exports differ from the exact original image")
        require(set(current) - set(previous) == {"trnm_pq_bundle_accept_v1"}
                and current["trnm_pq_bundle_accept_v1"] > 0,
                "New native bridge export differs")
        require(current_imports <= previous_imports | {"calloc", "free", "memcmp", "memcpy", "memset"},
                "Unexpected native owner import")
        dynamic = self.command("linked-owner-dynamic", [self.tools["readelf"], "-dW", image]).decode()
        needed = [line for line in dynamic.splitlines() if "(NEEDED)" in line]
        require(len(needed) == 1 and "[libc.so.6]" in needed[0], "Unexpected linked dependency")
        require(not any(tag in dynamic for tag in ("(RPATH)", "(RUNPATH)", "(TEXTREL)")),
                "Unexpected native loader configuration")
        self.report["native_owner_symbol_profile"] = {
            "legacy_exports": previous, "new_export_bytes": current["trnm_pq_bundle_accept_v1"],
            "imports": sorted(current_imports), "needed": ["libc.so.6"],
            "legacy_zero_symbol_sizes_preserved": True,
            "borrowed_function_size_inspector_applicable": False}

    def run(self):
        try:
            sys.path.insert(0, str(self.repository))
            from hia.tools.toolchain import compose_source, pinned_toolchain
            _, pin = pinned_toolchain()
            from hepta.object_symbols import inspect_object_symbols
            self.report["toolchain"] = pin
            require(identity(self.capture(self.repository / "hia/components.json"))["sha256"] == GRAPH_SHA,
                    "Frozen component graph differs")
            for name in ("build.py", "owner_bridge.c", "pq_release_bundle_v1.h", "layout-pins.json"):
                self.capture(self.here / name)
            layout = json.loads((self.here / "layout-pins.json").read_text())
            for name, expected in layout["inputs"].items():
                require(identity(self.capture(self.repository / name)) == expected,
                        "Frozen native owner layout source changed: " + name)
            self.report["private_owner_layout"] = layout
            self.tools = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("cc", "ld", "objcopy", "readelf")}
            self.report["platform_tools"] = {name: {"path": str(path), **identity(self.capture(path))}
                                             for name, path in self.tools.items()}
            unsigned = self.generated("release_unsigned_full_v1", "generate_release_unsigned_full_v1.py",
                "hia/platform/release_unsigned_full_v1/source-binding.json")
            state = self.generated("pq_bundle_owned_state_v1", "generate_pq_bundle_owned_state_v1.py",
                "hia/platform/pq_release_bundle_v1/state-source-binding.json")
            guard = self.generated("pq_bundle_guard_v1", "generate_pq_bundle_guard_v1.py",
                "hia/platform/pq_release_bundle_v1/guard-source-binding.json")
            sources = {"unsigned": unsigned}
            for phase, stem in PHASES.items():
                raw, dependencies = compose_source(self.repository / "hia/src/release_bundle" / stem)
                for path, data in dependencies:
                    require(self.capture(path) == data, "Composed source changed")
                sources[phase] = raw
            sources.update(state=state, guard=guard)
            objects = [self.unit(name, raw) for name, raw in sources.items()]
            bridge = self.output / "owner-bridge.o"
            for name in ("pq_release_rotation/pq_release_rotation.h", "pq_release_transition/pq_release_transition.h",
                         "pq_release_owner/pq_release_owner.h", "pq_auth/pq_auth.h"):
                self.capture(self.repository / "hia/platform" / name)
            self.command("bridge", [self.tools["cc"], "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror",
                "-fPIC", "-fvisibility=hidden", "-fno-strict-aliasing", "-fno-ident", "-I", self.repository,
                "-c", self.here / "owner_bridge.c", "-o", bridge])
            symbols = inspect_object_symbols(bridge.read_bytes(), "ELF64", 62)
            required = {"trnm_bundle_v1_" + name for name in sources}
            required |= {"trnm_pq_rotation_kind", "trnm_pq_transition_kind"}
            require(symbols["defined"] == {"trnm_pq_bundle_accept_v1"} and required <= symbols["undefined"]
                    and symbols["undefined"] <= required | {"calloc", "free", "memcmp", "memcpy", "memset"},
                    "Bridge does not import the exact private phases/owner APIs")
            self.report["bridge"] = {"object": file_identity(bridge),
                "symbols": {name: sorted(value) for name, value in symbols.items()}}
            if self.rotation is None:
                self.report.update(status="NEW_OBJECTS_BUILT", new_objects_built=True,
                    linked_owner_built=False, pending="unchanged actual rotation build and original signed differential")
            else:
                original, exports = self.retained_rotation()
                exports = sorted([*exports, "trnm_pq_bundle_accept_v1"])
                require(len(exports) == len(set(exports)), "Duplicate final public symbol")
                export_map = self.output / "owned.map"
                export_map.write_text("{\n  global:\n" + "".join("    " + item + ";\n" for item in exports)
                                      + "  local: *;\n};\n")
                image = self.output / "pq-release-bundle-v1.so"
                self.command("link", [self.tools["ld"], "-m", "elf_x86_64", "-shared", "-z", "defs",
                    "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                    "-Bsymbolic-functions", "--version-script=" + str(export_map), bridge, *objects, *original,
                    "-lc", "-o", image])
                self.native_owner_image(image, exports)
                self.report.update(status="LINKED_NOT_EXECUTED", new_objects_built=True,
                    linked_owner_built=True, image=file_identity(image), exports=exports,
                    pending="original signed same-call differential and complete integration gate")
            require(all(path.read_bytes() == value for path, value in self.inputs.items()),
                    "Input bytes changed during actual native build")
            self.report.update(source_unchanged=True,
                inputs={str(path): identity(value) for path, value in sorted(self.inputs.items())},
                artifacts={path.relative_to(self.output).as_posix(): file_identity(path)
                    for path in self.output.rglob("*") if path.is_file() and path.suffix in (".o", ".so", ".hepta")})
            return self.report
        except BaseException:
            self.report["status"] = "FAIL"
            self.report["traceback"] = traceback.format_exc()
            raise
        finally:
            self.report["seconds"] = time.monotonic() - self.started
            save(self.output / "build.json", self.report)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), default="selfhost")
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--rotation-build", type=Path)
    args = parser.parse_args()
    if args.backend == "selfhost" and args.compiler is None:
        parser.error("Selfhost requires the exact compiler path")
    result = Builder(args.repository, args.output, args.compiler, args.backend, args.rotation_build).run()
    print(json.dumps({key: result[key] for key in ("status", "new_objects_built", "linked_owner_built", "seconds")}))

if __name__ == "__main__":
    main()
