"""Re-emit six Node archives after the exact native Executor source transition."""
from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path
import re
import subprocess

from hia.platform.node_integrated_source_v1 import publish as prior
from hia.platform.mempool_durable_node_v1 import publish as durable
from hia.platform.node_integrated_source_v2 import publish as predecessor
from hia.platform.worker_proc_source_v1 import publish as physical_worker
from hia.platform.executor_schedule_source_v1 import publish as worker
from hia.platform.executor_schedule_native_v1 import publish as scheduler
from hia.platform.worker_proc_identity_consumer_v1 import publish as proc

ROOT = prior.ROOT
PREFIX = "hia/platform/node_integrated_source_v4/"
SELF = PREFIX + "publish.py"
ADDITIONAL = (
    SELF, PREFIX + "README.md", "hia/tests/test_node_integrated_publication_v4.py",
    *worker.EXTRA,
)
PIPE_PREFIX = "trillionnium/crates/trnm-worker-agent/"
PIPE_OUTPUTS = tuple(PIPE_PREFIX + "native/worker_pipe_drain_" + suffix
                     for suffix in ("archive.hex", "manifest.json", "binding.rs"))
PIPE_INPUTS = tuple(sorted((
    "hia/platform/worker_pipe_borrowed_v1/step.hepta",
    "hia/platform/worker_pipe_borrowed_v1/linux_x64.S",
    "hia/platform/worker_pipe_borrowed_v1/CONTRACT.md",
    "hia/platform/worker_pipe_borrowed_v1/static_build.py",
    "hia/tools/toolchain.py", "hia/toolchain.lock.json", "hia/components.json",
    *(PIPE_PREFIX + name for name in (
        "Cargo.toml", "build.rs", "build_worker_pipe.rs", "src/command_runtime_exec.rs",
        "src/command_runtime_pipe_hia.rs", "src/command_runtime_pipe_hia_tests.rs")),
)))
NODE_OUTPUTS = tuple(prior.NATIVE + name for name in prior.OUTPUT_NAMES)
TCP_OUTPUTS = tuple(prior.NATIVE + "tcp_frame_io_" + suffix
                    for suffix in ("archive.hex", "manifest.json", "binding.rs"))
TOOLCHAIN_COMMIT = "f33d8da316de8fdf27b504371f1a5310997ff548"


def source_names(root=ROOT):
    durable.require(Path(root) == ROOT, "one physical current source checkout required")
    names = set(predecessor.source_names(root)) | set(ADDITIONAL)
    arm = importlib.import_module("hia.platform.executor_schedule_arm_source_v1.publish")
    durable.require(Path(arm.__file__).resolve() == root / "hia/platform/executor_schedule_arm_source_v1/publish.py",
                    "ARM Executor successor imported outside this source checkout")
    publications = (worker.verify_existing(root), proc.verify_existing(root),
                    arm.verify_existing(root), scheduler.verify_existing(root))
    durable.require(publications[0]["native_archive_count"] == 18
                    and len(publications[0]["outputs"]) == 56
                    and len(publications[1]["outputs"]) == 2,
                    "eighteen retained x64 carriers and the proc publication required")
    durable.require(publications[2]["carrier_count"] == 9
                    and publications[2]["file_count"] == 30
                    and len(publications[2]["outputs"]) == 30
                    and len([name for name in publications[2]["outputs"] if name.endswith(".hex")]) == 9,
                    "all nine independently verified ARM carriers required")
    durable.require(set(publications[3]["outputs"]) == set(scheduler.OUTPUTS)
                    and len(publications[3]["outputs"]) == 2,
                    "the native Executor schedule publication required")
    for publication in publications:
        durable.require(publication["sources"] and publication["outputs"],
                        "complete current publication inputs required")
        names.update(publication["sources"])
        names.update(publication["outputs"])
    durable.require(not names.intersection(NODE_OUTPUTS),
                    "generated Node publication cannot bind itself")
    return tuple(sorted(durable.relative(name) for name in names))


def pipe_upstream(sources):
    """Prove the three pipe outputs depend only on the fixed thirteen inputs."""
    present = set(sources).intersection(PIPE_OUTPUTS)
    if not present:
        return
    durable.require(present == set(PIPE_OUTPUTS), "complete three-file upstream pipe publication required")
    from hia.platform.worker_pipe_borrowed_v1 import static_build as pipe
    producer = "hia/platform/worker_pipe_borrowed_v1/static_build.py"
    durable.require(Path(pipe.__file__).resolve() == ROOT / producer
                    and tuple(pipe.REQUIRED) == PIPE_INPUTS,
                    "fixed thirteen-input upstream pipe producer differs")
    durable.require(set(PIPE_INPUTS) <= set(sources)
                    and not set(PIPE_INPUTS).intersection(NODE_OUTPUTS + TCP_OUTPUTS + PIPE_OUTPUTS),
                    "upstream pipe source dependency roster differs")
    history = physical_worker.history.contract()
    captured = {name: pipe.read(ROOT / name) for name in PIPE_INPUTS + PIPE_OUTPUTS}
    durable.require(durable.identity(captured[producer][0]) == history["original_publishers"][producer],
                    "retained upstream pipe producer changed")
    durable.require(all(durable.identity(raw) == sources[name]
                        for name, (raw, _) in captured.items()),
                    "upstream pipe publication is not the captured physical source")
    archive_name, manifest_name, binding_name = PIPE_OUTPUTS
    raw = captured[manifest_name][0]
    current = prior.exact_json(raw)
    durable.require(isinstance(current, dict) and isinstance(current.get("source_map"), dict)
                    and set(current["source_map"]) == set(PIPE_INPUTS),
                    "upstream pipe manifest has a generated or incomplete dependency")
    durable.require(current["source_map"] == {name: captured[name][1] for name in PIPE_INPUTS},
                    "upstream pipe manifest source bytes or modes differ")
    before_raw = physical_worker.parent_output(manifest_name, PIPE_OUTPUTS)
    before = prior.exact_json(before_raw)
    for field in ("schema", "status", "archive", "objects", "members", "public_symbols",
                  "whole_worker_qualified", "actual_parent"):
        durable.require(current.get(field) == before.get(field),
                        "fixed upstream pipe native identity or scope differs: " + field)
    durable.require(current.get("schema") == "trnm.worker-pipe-borrowed.static-build.v1"
                    and current.get("status") == "PASS_STATIC_BUILD"
                    and current.get("whole_worker_qualified") is False,
                    "upstream pipe production scope differs")
    durable.require(captured[archive_name][0] == physical_worker.parent_output(archive_name, PIPE_OUTPUTS),
                    "upstream pipe archive differs from its real retained Git bytes")
    expected = physical_worker.physical_binding(physical_worker.parent_output(binding_name, PIPE_OUTPUTS),
                                       before, before_raw, current, raw)
    durable.require(captured[binding_name][0] == expected,
                    "upstream pipe binding is not the exact retained source-table projection")
    durable.require(all(pipe.read(ROOT / name) == value for name, value in captured.items()),
                    "upstream pipe source interval changed")


def source_map(sources):
    """Admit one explicit upstream relation without changing historical guards."""
    durable.require(isinstance(sources, dict) and sources, "complete source map required")
    for name, row in sources.items():
        durable.relative(name)
        durable.require(isinstance(row, dict) and set(row) == {"bytes", "sha256"}
                        and type(row["bytes"]) is int and row["bytes"] >= 0
                        and isinstance(row["sha256"], str)
                        and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None,
                        "source identity shape differs")
    durable.require(not set(sources).intersection(NODE_OUTPUTS + TCP_OUTPUTS),
                    "generated Node or TCP publication source cycle")
    pipe_upstream(sources)
    return sources


def render_source_rows(lines, sources):
    lines.append("pub const SOURCES: &[(&str, usize, &str)] = &[")
    for name, value in sorted(sources.items()):
        lines.extend(("    (", "        " + json.dumps(name, ensure_ascii=False) + ",",
                      "        " + str(value["bytes"]) + ",",
                      '        "' + value["sha256"] + '",', "    ),"))
    lines.extend(("];", ""))
    return re.sub(
        r'(?m)^(pub const [A-Z0-9_]+: &str =) ("[0-9a-f]{64}";)$',
        lambda match: match[1] + "\n    " + match[2] if len(match[0]) > 100 else match[0],
        "\n".join(lines)).encode("utf-8")


def render(group, validator, raw, sources):
    source_map(sources)
    header = ["// Generated by " + SELF + ".",
              "// Source/archive binding only; emission is not Node qualification."]
    if group == "initialization":
        manifest = prior.exact_json(raw)
        archive = {"bytes": validator.ARCHIVE_PIN[0], "sha256": validator.ARCHIVE_PIN[1]}
        archive_hex = {"bytes": validator.HEX_PIN[0], "sha256": validator.HEX_PIN[1]}
        durable.require(manifest["archive"] == archive and manifest["archive_hex"] == archive_hex,
                        "twenty-nine-member initialization binding archive differs")
        values = (("MANIFEST", durable.identity(raw)), ("ARCHIVE", archive), ("ARCHIVE_HEX", archive_hex))
        lines = header
    elif group == "directory":
        values = (("MANIFEST", durable.identity(raw)),
                  ("ARCHIVE", {"bytes": validator.DIRECTORY_ARCHIVE[0], "sha256": validator.DIRECTORY_ARCHIVE[1]}),
                  ("ARCHIVE_HEX", {"bytes": validator.DIRECTORY_HEX[0], "sha256": validator.DIRECTORY_HEX[1]}))
        lines = header + ['pub const COMPILER_SHA256: &str = "' + prior.COMPILER_ID["sha256"] + '";']
    else:
        lines = prior.render(group, validator, raw, sources).splitlines(keepends=True)
        lines[0] = (header[0] + "\n").encode()
        return b"".join(lines)
    for name, value in values:
        lines.extend(("pub const " + name + "_BYTES: usize = " + str(value["bytes"]) + ";",
                      'pub const ' + name + '_SHA256: &str = "' + value["sha256"] + '";'))
    if group == "initialization":
        lines.extend(('pub const COMPILER_SHA256: &str = "' + prior.COMPILER_ID["sha256"] + '";',
                      'pub const TOOLCHAIN_COMMIT: &str = "' + TOOLCHAIN_COMMIT + '";'))
    return render_source_rows(lines, sources)


def verify_existing(root=ROOT):
    durable.require(Path(root) == ROOT, "verify the executing physical Node source checkout")
    names = source_names(root)
    captured = {name: worker.read(root / name) for name in names}
    sources = {name: durable.identity(raw) for name, (raw, _) in captured.items()}
    source_map(sources)
    outputs = {name: worker.read(root / name) for name in NODE_OUTPUTS}
    members = 0
    for group, _, stem, validator_name in prior.GROUPS:
        validator = prior.validator_module(validator_name)
        raw = outputs[prior.NATIVE + stem + "_selfhost.manifest.json"][0]
        manifest = prior.exact_json(raw)
        archive_hex = outputs[prior.NATIVE + stem + "_selfhost.hex"][0]
        _, roster = prior.validate(group, validator, manifest, archive_hex, sources)
        members += len(roster)
        durable.require(outputs[prior.NATIVE + stem + "_binding.rs"][0] == render(group, validator, raw, sources),
                        "six-archive current Node binding differs")
    durable.require(members == 49 and source_names(root) == names
                    and all(worker.read(root / name) == value for name, value in captured.items())
                    and all(worker.read(root / name) == value for name, value in outputs.items()),
                    "Node source/output interval or complete native member roster differs")
    return {"sources": sources, "source_modes": {name: row["mode"] for name, (_, row) in captured.items()},
            "outputs": {name: durable.identity(raw) for name, (raw, _) in outputs.items()},
            "output_modes": {name: row["mode"] for name, (_, row) in outputs.items()},
            "native_archive_count": 6, "native_member_count": members,
            "ordinary_node_execution_claimed": False}


def build(compiler, output, *, install=False):
    root = ROOT; out = Path(output).absolute(); compiler = Path(compiler).absolute()
    durable.require(out.resolve() == out and not out.exists() and not out.is_symlink()
                    and not out.is_relative_to(root), "fresh canonical external six-archive output required")
    compiler_raw = durable.read_file(compiler)
    durable.require(durable.identity(compiler_raw) == prior.COMPILER_ID, "sealed native compiler differs")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=root, check=True,
                   capture_output=True, timeout=120)
    names = source_names()
    captured = {name: worker.read(root / name) for name in names}
    sources = {name: durable.identity(raw) for name, (raw, _) in captured.items()}
    source_map(sources)
    baseline = durable.previous_files(root, (prior.NATIVE + name for name in prior.OUTPUT_NAMES))
    durable.require(all(raw is not None for raw in baseline.values()), "retained six Node publication required")
    baseline_modes = {name: worker.read(root / name) for name in baseline}
    durable.require(all(row[0] == baseline[name] for name, row in baseline_modes.items()),
                    "Node destination changed during capture")
    validators = {group: prior.validator_module(name) for group, _, _, name in prior.GROUPS}
    out.mkdir(parents=True)
    result = {"schema": "trnm.node-integrated-source.publication.v4", "status": "FAIL",
              "installed": False, "compiler": prior.COMPILER_ID,
              "parent_source_roster": prior.ROSTER_ID, "source_count": len(sources),
              "source_map_identity": durable.identity(durable.encoded(sources)),
              "archives": {}, "whole_node_qualified": False, "whole_chain_native": False,
              "production_activation": False, "ordinary_arm_execution_claimed": False,
              "ordinary_executor_execution_claimed": False}
    (out / "source-map.json").write_bytes(durable.encoded(sources))
    files = {}
    try:
        for group, module_name, stem, _ in prior.GROUPS:
            folder = out / group
            producer = importlib.import_module("hia.platform." + module_name + ".static_build")
            validator = validators[group]
            if group == "initialization":
                manifest = producer.build(root, root, folder, compiler, prior.COMPILER_ID["sha256"], root, names)
            else:
                manifest = producer.build(root, folder, compiler, caller_sources=names)
            manifest_name = stem + "_selfhost.manifest.json"
            raw = durable.read_file(folder / manifest_name)
            durable.require(prior.exact_json(raw) == manifest, "actual producer manifest differs")
            archive_hex = durable.read_file(folder / (stem + "_selfhost.hex"))
            archive, members = prior.validate(group, validator, manifest, archive_hex, sources)
            durable.require(archive == durable.read_file(folder / ("libtrnm_" + stem + "_hia.a")),
                            "validated archive differs from actual native producer")
            durable.require(archive_hex == baseline[prior.NATIVE + stem + "_selfhost.hex"],
                            "source-only refresh changed retained native machine archive")
            public, locators = prior.public_manifest(manifest, folder, allow_system_tools=group == "path")
            durable.require(prior.validate(group, validator, public, archive_hex, sources) == (archive, members),
                            "verified locator projection changed native validation")
            public_raw = durable.encoded(public)
            files[prior.NATIVE + stem + "_selfhost.hex"] = archive_hex
            files[prior.NATIVE + manifest_name] = public_raw
            files[prior.NATIVE + stem + "_binding.rs"] = render(group, validator, public_raw, sources)
            result["archives"][group] = {
                "archive": durable.identity(archive), "member_count": len(members),
                "private_raw_manifest": durable.identity(raw), "public_manifest": durable.identity(public_raw),
                "verified_relative_receipts": locators, "retained_archive_byte_equal": True}
            print(json.dumps({"group": group, "status": "EMITTED_AND_VALIDATED",
                              "members": len(members), "bound_sources": len(sources)}), flush=True)
        durable.require(source_names() == names and all(worker.read(root / name) == value for name, value in captured.items())
                        and durable.read_file(compiler) == compiler_raw, "source/compiler changed during native emission")
        publication = out / "publication"; publication.mkdir()
        for name, raw in files.items():
            (publication / Path(name).name).write_bytes(raw)
        result["generated"] = {name: durable.identity(raw) for name, raw in sorted(files.items())}
        if install:
            verified = worker.install_files(files, baseline_modes, captured, verify_existing, root=root)
            durable.require(verified["sources"] == sources and verified["outputs"] == result["generated"],
                            "transactional final Node publication verification differs")
            result["installed"] = True
        result["status"] = "EMITTED_AND_VALIDATED"
        return result
    finally:
        (out / "result.json").write_bytes(durable.encoded(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    report = build(args.compiler, args.output, install=args.install)
    print(json.dumps({"status": report["status"], "sources": report["source_count"],
                      "archives": len(report["archives"]), "installed": report["installed"]}))
