"""Reviewed build helper; no build or runtime starts when this module is read.

A SourceBuild-based consumer calls compile_driver only after reviewing the
mechanical source. It assembles the readable carrier, emits the exact object
through the pinned HIA compiler, and compares actual bytes. This does not run the
snapshot driver, any request corpus, or any syscall-control qualification.
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

SOURCE_NAMES = (
    "adapter_linux_x64.S", "driver_private.h", "driver_private.map",
    "driver_abi.json", "driver_emitter.py", "build_driver.py", "README.md",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def compile_driver(builder, sources, provider_directory):
    """Return (actual HIA-emitted driver object path, actual compile record).

    builder is the existing task_kernel.build_boundary.SourceBuild interface,
    with .pinned and .assemble initialized by the enclosing component build.
    The enclosing build owns public wrappers, HIA image composition and final
    export map; this helper never supplies or modifies those business sources.
    """
    from hia.platform.task_kernel.build_provider import identity, environment_fence
    source = Path(sources).resolve(strict=True)
    provider = Path(provider_directory).resolve(strict=True)
    output = builder.output
    for name in SOURCE_NAMES:
        path = source/name
        require(path.is_file() and not path.is_symlink(), "Regular reviewed source required: "+name)
        builder.capture(path)
    root = Path(__file__).resolve()
    require(root == source/"build_driver.py", "Build helper is outside captured source")
    spec = importlib.util.spec_from_file_location("trnm_snapshot_driver_source_emitter",
                                                 source/"driver_emitter.py")
    require(spec is not None and spec.loader is not None, "Cannot load captured generator")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    builder.fence()

    build_path = provider/"build.json"
    builder.capture(build_path)
    provider_build = json.loads(build_path.read_text())
    require(provider_build["status"] == "PASS" and provider_build["finalized"] and
            provider_build["source_before"] == provider_build["source_after"],
            "Qualified unchanged production provider required")
    require(provider_build["fence"] ==
            "trnm-hia-task-kernel-sqlite-3.54.1-hia-provider-x86_64-v2",
            "Original C oracle provider cannot enter the production link")
    builder.verify_provider(provider)
    cc = Path(provider_build["compiler"]["path"]).resolve(strict=True)
    builder.capture(cc)
    require(identity(cc) == {key: provider_build["compiler"][key]
                             for key in ("bytes", "sha256")}, "Provider compiler changed")

    environment_fence(os.environ)
    reviewed = output/"snapshot-driver-reviewed.o"
    unnormalized = output/"snapshot-driver-assembly.o"
    builder.stage("assemble-snapshot-driver",
                  [cc, "-c", "-x", "assembler", "-fPIC", "-Wa,--fatal-warnings",
                   source/"adapter_linux_x64.S", "-o", unnormalized])
    raw = unnormalized.read_bytes()
    removed = module.empty_assembly_sections(raw)
    builder.stage("normalize-snapshot-driver",
                  ["objcopy", *["--remove-section="+name for name in removed],
                   unnormalized, reviewed])
    object_bytes = reviewed.read_bytes()
    object_record = module.validate_object(object_bytes)
    emitted_source = module.emitter_source(object_bytes)
    # The standard compiler budgets remain unchanged. No custom enlarged limit.
    checked = builder.assemble(emitted_source).as_dict()
    compiled_source = (b"hia-asm.v1 hepta.hia.program.v8 selfhost_elf\n"
                       + emitted_source.split(b"\n", 1)[1])
    builder.assemble(compiled_source)
    (output/"snapshot-driver-emitter.hepta").write_bytes(emitted_source)
    (output/"snapshot-driver-emitter-compiled.hepta").write_bytes(compiled_source)
    compiled = builder.pinned.stage(builder.pinned.compiler, compiled_source,
                                    "compile-snapshot-driver-emitter")
    compiled_path = output/"snapshot-driver-emitter.o"
    compiled_path.write_bytes(compiled)
    builder.stage("link-snapshot-driver-emitter",
                  ["ld", "-shared", "-z", "defs", "-z", "noexecstack",
                   "--build-id=none", compiled_path,
                   "-o", output/"snapshot-driver-emitter.so"])
    # This runs the build-time HIA emitter only. The resulting driver is not run.
    from hia.platform.task_kernel.build_boundary import QUALIFICATION
    import sys
    observer = QUALIFICATION/"emit_observer.py"
    builder.capture(observer)
    builder.stage("emit-snapshot-driver-object",
                  [sys.executable, observer, output, "snapshot-driver",
                   module.TAG.decode("ascii")])
    actual = output/"snapshot-driver.o"
    require(actual.read_bytes() == object_bytes,
            "Actual pinned HIA emission differs from reviewed assembly object")
    actual_record = module.validate_object(actual.read_bytes())
    builder.stage("inspect-snapshot-driver",
                  ["objdump", "-dr", actual])
    environment_fence(os.environ)
    builder.fence()
    return actual, {
        "schema": "trnm.hia.sqlite-snapshot-mechanical-build.v1",
        "reviewed_object": object_record,
        "actual_emitted_object": actual_record,
        "removed_empty_sections": removed,
        "source": module.identity(emitted_source),
        "functions": len(checked["functions"]),
        "operations": sum(len(block["ops"]) for fn in checked["functions"]
                          for block in fn["blocks"]),
        "actual_emitter_bytes_equal_reviewed_object": True,
        "snapshot_driver_executed": False,
        "snapshot_runtime_qualified": False,
        "physical_controls_qualified": False,
    }

