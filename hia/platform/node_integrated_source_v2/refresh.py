"""Actually regenerate affected active QoS/transport/Worker source publications."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

from hia.platform.mempool_durable_node_v1 import publish as checked

ROOT = checked.ROOT
BASE = checked.BASE
CONSUMERS = (
    ("qos", "mempool_qos_consumer_v1", "trnm-mempool", "mempool_qos"),
    ("nonblocking", "socket_nonblocking_v1", "trnm-transport", "socket_nonblocking"),
    ("nodelay", "socket_nodelay_v1", "trnm-transport", "socket_nodelay"),
    ("peer-addr", "socket_peer_addr_v1", "trnm-transport", "socket_peer_addr"),
    ("timeout", "socket_timeout_v1", "trnm-transport", "socket_timeout"),
    ("transport-frame", "tcp_frame_io_v1", "trnm-transport", "tcp_frame"),
)
WORKER_PUBLISHER = "hia.platform.worker_collector_source_v1.publish"


def git_blob(name):
    return subprocess.run(["git", "show", BASE + ":" + checked.relative(name)], cwd=ROOT,
                          check=True, capture_output=True, timeout=60).stdout


def retained_producer(name):
    raw = checked.read_file(ROOT / name)
    checked.require(raw == git_blob(name), "retained original producer changed: " + name)
    return checked.identity(raw)


def execute(output, name, argv, *, cwd=ROOT, pythonpath=ROOT, timeout=2400):
    env = dict(os.environ, PYTHONPATH=str(pythonpath), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
    argv = list(map(str, argv))
    proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
    row = {"name": name, "argv": argv, "cwd": str(cwd), "returncode": proc.returncode}
    for stream in ("stdout", "stderr"):
        raw = getattr(proc, stream); filename = name + "." + stream + ".raw"
        (output / filename).write_bytes(raw)
        row[stream] = {"path": filename, **checked.identity(raw)}
    (output / (name + ".command.json")).write_bytes(checked.encoded(row))
    checked.require(proc.returncode == 0, "actual native producer failed; original streams retained: " + name)
    return row


def consumers(output, compiler, install):
    """Preserve original create-only publishers by running an exact source mirror."""
    modules = {name: importlib.import_module("hia.platform." + module + ".consumer_publish")
               for name, module, _, _ in CONSUMERS}
    declarations = {name: tuple(module.SOURCES) for name, module in modules.items()}
    source_names = set().union(*declarations.values())
    # compose_source may open the explicit component closure beyond the old
    # consumer's declared direct input roster. Copy every immutable HIA program,
    # retaining each copied byte identity instead of guessing missing includes.
    source_names.update(path.relative_to(ROOT).as_posix() for path in (ROOT / "hia").rglob("*.hepta"))
    source_names.update(("hia/tools/toolchain.py", "hia/components.json", "hia/toolchain.lock.json"))
    before = checked.capture(ROOT, sorted(source_names))
    originals = {"hia/platform/" + module + "/consumer_publish.py":
                 retained_producer("hia/platform/" + module + "/consumer_publish.py")
                 for _, module, _, _ in CONSUMERS}
    mirror = output / "source-mirror"; mirror.mkdir()
    for name in sorted(source_names):
        dest = mirror / name; dest.parent.mkdir(parents=True, exist_ok=True)
        raw = checked.read_file(ROOT / name)
        checked.require(checked.identity(raw) == before[name], "source changed while mirroring")
        dest.write_bytes(raw); dest.chmod(0o644)
    checked.require(checked.capture(mirror, sorted(source_names)) == before, "exact source mirror differs")
    paths = [f"trillionnium/crates/{crate}/native/{stem}_selfhost{suffix}"
             for _, _, crate, stem in CONSUMERS for suffix in (".hex", ".manifest")]
    baseline = checked.previous_files(ROOT, paths)
    checked.require(all(raw is not None for raw in baseline.values()), "retained consumer publication missing")
    def emit(row):
        name, module, _, _ = row
        return execute(output, name, [sys.executable, "-B", "-m", "hia.platform." + module + ".consumer_publish",
                       "--compiler", compiler, "--out", output / name], cwd=mirror, pythonpath=mirror)
    with ThreadPoolExecutor(max_workers=4) as pool:
        commands = list(pool.map(emit, CONSUMERS))
    files, reports = {}, {}
    for name, _, crate, stem in CONSUMERS:
        prefix = f"trillionnium/crates/{crate}/native/{stem}_selfhost"
        raw_hex = checked.read_file(mirror / (prefix + ".hex"))
        checked.require(raw_hex == git_blob(prefix + ".hex") == baseline[prefix + ".hex"],
                        "actual rebuilt consumer archive differs from retained native bytes")
        archive = bytes.fromhex(raw_hex.decode()); pin = checked.identity(archive)
        raw_manifest = checked.read_file(mirror / (prefix + ".manifest"))
        old_header = baseline[prefix + ".manifest"].splitlines()[0].decode()
        expected = [old_header, "compiler " + checked.COMPILER["sha256"],
                    f"archive {pin['bytes']} {pin['sha256']}"]
        expected.extend(f"source {before[source]['bytes']} {before[source]['sha256']} {source}"
                        for source in declarations[name])
        checked.require(raw_manifest == ("\n".join(expected) + "\n").encode(),
                        "actual consumer output lost exact current source roster")
        receipt = json.loads(checked.read_file(output / name / "receipt.json"))
        checked.require(receipt["archive"] == [pin["bytes"], pin["sha256"]], "original archive receipt differs")
        source_field = "source_identites" if name == "transport-frame" else "source_identities"
        checked.require(receipt[source_field] == {key: [before[key]["bytes"], before[key]["sha256"]]
                        for key in declarations[name]}, "original producer source receipt differs")
        claims = receipt["build_receipt"]["claims"]
        checked.require(claims["self_hosted"] and not claims["fallback_used"] and not claims["python_emitter_used"],
                        "actual Selfhost compiler emission required")
        files[prefix + ".hex"] = raw_hex; files[prefix + ".manifest"] = raw_manifest
        reports[name] = {"archive": pin, "retained_archive_byte_equal": True,
                         "source_count": len(declarations[name]),
                         "receipt": checked.identity(checked.read_file(output / name / "receipt.json"))}
    checked.require(checked.capture(ROOT, sorted(source_names)) == before
                    and checked.capture(mirror, sorted(source_names)) == before,
                    "consumer source interval changed")
    if install:
        checked.install_files(ROOT, files, baseline)
    return {"sources": before, "original_producers": originals, "commands": commands,
            "archives": reports, "generated": {name: checked.identity(raw) for name, raw in files.items()},
            "installed": install, "ordinary_consumer_execution_qualified": False}


def tcp_composition(output, compiler, install):
    from hia.platform.tcp_frame_composition_v1 import static_build as original
    producer_path = "hia/platform/tcp_frame_composition_v1/static_build.py"
    retained = retained_producer(producer_path)
    before = checked.capture(ROOT, original.REQUIRED)
    paths = [original.NATIVE + name for name in ("tcp_frame_io_manifest.json", "tcp_frame_io_archive.hex", "tcp_frame_io_binding.rs")]
    baseline = checked.previous_files(ROOT, paths)
    command = execute(output, "tcp-composition", [sys.executable, "-B", "-m",
                      "hia.platform.tcp_frame_composition_v1.static_build", "--source-root", ROOT,
                      "--output", output / "tcp-composition", "--compiler", compiler])
    receipt = json.loads(checked.read_file(output / "tcp-composition/result.json"))
    checked.require(receipt["status"] == "PASS" and receipt["emission"]["claims"]["self_hosted"],
                    "actual TCP composition native emission required")
    files = {name: checked.read_file(Path(receipt["metadata"][name]["path"])) for name in paths}
    for name, raw in files.items():
        checked.require(checked.identity(raw) == {key: receipt["metadata"][name][key] for key in ("bytes", "sha256")},
                        "TCP composition producer metadata readback differs")
    archive_name = original.NATIVE + "tcp_frame_io_archive.hex"
    checked.require(files[archive_name] == git_blob(archive_name) == baseline[archive_name],
                    "source-only TCP refresh changed native archive")
    checked.require(checked.capture(ROOT, original.REQUIRED) == before, "TCP composition source interval changed")
    if install:
        checked.install_files(ROOT, files, baseline)
    return {"sources": before, "original_producer": retained, "command": command,
            "archive": receipt["archive"], "retained_archive_byte_equal": True,
            "generated": {name: checked.identity(raw) for name, raw in files.items()}, "installed": install,
            "ordinary_consumer_execution_qualified": False}


def worker(output, compiler, install):
    from hia.platform.worker_collector_source_v1 import publish as original
    _, captured, _, names = original.snapshot()
    originals = {name: retained_producer(name) for name in (
        "hia/platform/worker_collector_source_v1/publish.py",
        "hia/platform/worker_profiles_dual_arch_v1/rebind.py",
        "hia/platform/worker_profiles_successor_v6/rebind.py")}
    baseline = checked.previous_files(ROOT, names)
    checked.require(len(baseline) == 44 and all(raw is not None for raw in baseline.values()),
                    "complete fourteen-carrier retained publication required")
    source_map = {name: pin for name, (_, pin) in captured.items()}
    (output / "source-before.json").write_bytes(checked.encoded(source_map))
    produced = output / "collector-production"
    command = execute(output, "worker-current", [sys.executable, "-B", "-m", WORKER_PUBLISHER,
                      "--output", produced, "--compiler", compiler,
                      "--toolchain-root", os.environ["HIA_TOOLCHAIN_ROOT"], "--workers", "3"], timeout=3600)
    report = json.loads(checked.read_file(produced / "result.json"))
    checked.require(report["status"] == "FOURTEEN_X64_CARRIERS_EMITTED_COLLECTOR_CLOSURE_BOUND"
                    and report["native_archives_byte_identical"] and report["all_prior_source_names_preserved"]
                    and not report["installed"] and set(report["files"]) == set(names),
                    "complete genuine original Worker native publication required")
    files = {name: checked.read_file(produced / "publication" / name) for name in names}
    archives = {}
    for name, raw in files.items():
        checked.require(checked.identity(raw) == report["files"][name], "fresh Worker output receipt differs")
        if name.endswith(".hex") or name.endswith(".ld"):
            checked.require(raw == git_blob(name) == baseline[name], "retained Worker machine bytes changed")
        if name.endswith(".hex"):
            archives[name] = checked.identity(bytes.fromhex(raw.decode()))
    checked.require(len(archives) == 14, "fourteen actual native archive outputs required")
    original.unchanged(captured)
    if install:
        checked.install_files(ROOT, files, baseline)
    return {"source_count": len(captured), "source_map_identity": checked.identity(checked.encoded(source_map)),
            "original_producers": originals, "command": command, "archives": archives,
            "original_publication_receipt": checked.identity(checked.read_file(produced / "result.json")),
            "generated": {name: checked.identity(raw) for name, raw in files.items()},
            "all_fourteen_archives_byte_identical": True, "installed": install,
            "ordinary_worker_execution_qualified": False}


def run(output, compiler, *, install=False, only="all"):
    out = Path(output).absolute(); compiler = Path(compiler).absolute()
    checked.require(out.resolve() == out and not out.exists() and not out.is_symlink()
                    and not out.is_relative_to(ROOT), "fresh canonical external refresh output required")
    raw_compiler = checked.read_file(compiler)
    checked.require(checked.identity(raw_compiler) == checked.COMPILER, "sealed native compiler differs")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT,
                   check=True, capture_output=True, timeout=120)
    subprocess.run(["git", "merge-base", "--is-ancestor", BASE, "HEAD"], cwd=ROOT,
                   check=True, capture_output=True, timeout=30)
    out.mkdir(parents=True)
    result = {"schema": "trnm.node-integrated-source.refresh.v2", "status": "FAIL", "base_commit": BASE,
              "compiler": checked.COMPILER, "only": only, "stages": {},
              "ordinary_node_qualified": False, "ordinary_worker_qualified": False,
              "whole_chain_native": False, "production_activation": False}
    try:
        if only in ("all", "consumers"):
            folder = out / "consumers"; folder.mkdir()
            result["stages"]["consumers"] = consumers(folder, compiler, install)
            result["stages"]["tcp_composition"] = tcp_composition(out, compiler, install)
        if only in ("all", "worker"):
            folder = out / "worker"; folder.mkdir()
            result["stages"]["worker"] = worker(folder, compiler, install)
        checked.require(checked.read_file(compiler) == raw_compiler, "compiler changed during refresh")
        result["status"] = "EMITTED_AND_VALIDATED_ACTIVE_PUBLICATIONS"
        return result
    except BaseException:
        (out / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        (out / "result.json").write_bytes(checked.encoded(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--only", choices=("all", "consumers", "worker"), default="all")
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    report = run(args.output, args.compiler, install=args.install, only=args.only)
    print(json.dumps({"status": report["status"], "stages": list(report["stages"])}))
