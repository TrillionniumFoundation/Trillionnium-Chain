"""Build the repository binding primitive with actual unchanged pinned HIA tooling."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.generation_witness_binding_v15.binding import (
    COMPILER_SHA256, bind_sources, frozen_inputs, identity, read, require)
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain


def build(backend, output):
    output = Path(output)
    require(backend in ("direct", "selfhost"), "Explicit real native backend required")
    require(output.is_absolute() and output.resolve() == output and not output.exists()
            and output != ROOT and ROOT not in output.parents,
            "Fresh canonical native output outside the source repository required")
    output.mkdir(mode=0o700, parents=True)
    report = {"schema": "trnm.generation-witness-binding-build.v15", "status": "FAIL",
              "backend": backend, "source_layout": "repository", "commands": [],
              "fresh_native_emission": True, "runtime_hashes_in_hia": True,
              "normal_execution_qualified": False, "full_constructor_retired": False,
              "native_constructor_authentication_retired": False,
              "verifier_expansion_and_custody_retained": True,
              "whole_chain_native": False, "production_activation": False}

    def execute(argv):
        label = str(len(report["commands"])).zfill(2)
        args = [os.fspath(value) for value in argv]
        observed = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=60)
        (output / (label + ".stdout.raw")).write_bytes(observed.stdout)
        (output / (label + ".stderr.raw")).write_bytes(observed.stderr)
        report["commands"].append({"argv": args, "returncode": observed.returncode,
            "stdout": identity(observed.stdout), "stderr": identity(observed.stderr),
            "stdout_file": label + ".stdout.raw", "stderr_file": label + ".stderr.raw"})
        observed.check_returncode()

    try:
        execute(["bash", ROOT / "scripts/project-preflight.sh", "--dev"])
        require(not sys.flags.optimize and not os.environ.get("PYTHONOPTIMIZE"),
                "Ordinary Python semantics required")
        inputs = bind_sources()
        frozen = frozen_inputs()
        pinned_toolchain()
        execute([sys.executable, "-I", "-S", "-B", HERE / "authoring/generate_owner.py", "--check"])
        options = {}
        if backend == "selfhost":
            compiler = os.environ.get("HIA_NATIVE_COMPILER")
            require(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256") == COMPILER_SHA256
                    and identity(read(Path(compiler)))["sha256"] == COMPILER_SHA256,
                    "Actual fixed HIA compiler bytes and explicit pin required")
            options = {"compiler": compiler, "compiler_sha256": COMPILER_SHA256}
        library = output / "generation-witness-binding-v15.so"
        native, program = build_native(HERE / "owner.hepta", library,
            kind="shared", byte_exports=("f0",), backend=backend, **options)
        (output / "native-build.json").write_text(json.dumps(native, sort_keys=True, indent=2) + "\n")
        migration = native["chain_migration"]
        require(native["claims"]["fallback_used"] is False
                and migration["composed_source_sha256"] == frozen["qualified_draft_composed_source_sha256"]
                and migration["core_sha256"] == frozen["qualified_draft_core_sha256"],
                "Repository integration changed the qualified HIA program or used fallback")
        for captured in migration["inputs"]:
            path = HIA_ROOT / captured["path"]
            raw = read(path)
            require(identity(raw)["sha256"] == captured["sha256"]
                    and (path not in inputs or inputs[path] == raw), "Actual composed input changed")
            inputs[path] = raw
        functions = len(program["functions"])
        operations = sum(len(block["ops"]) for fn in program["functions"] for block in fn["blocks"])
        require((functions, operations) == (38, 3335), "Qualified HIA function/operation census changed")
        from hepta.elf_shared_abi import inspect_owned_shared_elf
        image = read(library)
        inventory = inspect_owned_shared_elf(image, tuple(native["exports"]))
        require(all(read(path) == raw for path, raw in inputs.items()), "Build source interval changed")
        bind_sources()
        report.update(status="NATIVE_EMITTED_NOT_QUALIFIED", native_build=native,
            library=str(library), image=identity(image), actual_binary_inventory=inventory,
            functions=functions, operations=operations,
            source_interval_unchanged=True, qualified_hia_program_preserved=True,
            qualified_draft_image_equal=identity(image)["sha256"] == frozen["qualified_draft_images"][backend],
            qualified_draft_image_sha256=frozen["qualified_draft_images"][backend],
            source_identity_changes={"current_component_manifest": identity(read(HIA_ROOT / "components.json")),
                "qualified_draft_manifest_sha256": frozen["qualified_draft_manifest_sha256"],
                "repository_layout_changes": frozen["layout_changes"]},
            sources={path.relative_to(ROOT).as_posix(): identity(raw) for path, raw in inputs.items()})
    except BaseException as error:
        report["error"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        (output / "build.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return library, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    _, result = build(args.backend, args.output)
    print(json.dumps({key: result[key] for key in ("status", "backend", "image", "qualified_hia_program_preserved")}))


if __name__ == "__main__":
    main()
