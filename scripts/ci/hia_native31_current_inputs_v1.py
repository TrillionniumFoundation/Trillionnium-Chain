#!/usr/bin/env python3
"""Separate exact inputs for complete-current native31 execution.

Original preparation commands, source snapshots, archive admission and budgets
are retained.  Graph dispatch selects the complete-current namespace, and its
two explicit external admission roots are retained in the prepared environment.
No V64 or metadata-only receipt is relabelled as native qualification.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import sys
import tempfile
import tomllib
import traceback
import types

import hia_exact_ci_inputs_v42 as retained
import hia_exact_ci_inputs_current_v48 as previous_current

RETAINED = "scripts/ci/hia_exact_ci_inputs_v42.py"
RETAINED_IDENTITY = {
    "bytes": 27909,
    "sha256": "ac111b8b2dfd282d0abb517af51ff3715f3acf8d19201c68805cb9952eb94415",
}
SELF = "scripts/ci/hia_native31_current_inputs_v1.py"
GRAPH = "scripts/ci/hia_native31_current_graph_v1.py"
SCHEMA = "trnm.native31-complete-current-exact-inputs.v1"
GRAPH_SCHEMA = "trnm.native31-complete-current-producer-graph.v1"
HEPTA, COMPILER, RUST, ANCHORS = retained.HEPTA, retained.COMPILER, retained.RUST, retained.ANCHORS
require, identity, save, run = retained.require, retained.identity, retained.save, retained.run
environment, git = retained.environment, retained.git
hepta_snapshot, archive = retained.hepta_snapshot, retained.archive


def verify_retained_reader(root):
    root = Path(root).resolve(strict=True)
    path = root / RETAINED
    info = path.lstat()
    require(Path(retained.__file__).resolve(strict=True) == path
            and path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1 and identity(path) == RETAINED_IDENTITY,
            "Original preparation authority changed or belongs to another checkout")


verify_retained_reader(Path(__file__).resolve().parents[2])



PREVIOUS_CURRENT = "scripts/ci/hia_exact_ci_inputs_current_v48.py"
PREVIOUS_CURRENT_IDENTITY = {
    "bytes": 23742, "sha256": "eaa0a826b5ff03c8dc0837006cfa0c2900e23d077f4098bb4ab74ca76750bccf",
}
CURRENT_CAPTURE_KEY = "current_cargo_reader_capture_v63"
CURRENT_CAPTURE_SCHEMA = "trnm.current-v48-reader-source-capture.v63"
# Filled only from the final reviewed actual V63 graph generation.
CURRENT_CAPTURE_PATH = "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz"
CURRENT_CAPTURE_INPUTS = {
    CURRENT_CAPTURE_PATH: {
        "bytes": 523100,
        "sha256": "f02bd44c9d30c043f922d378efb54b4043bf66c9c6d6084ba02b4673ef0b68df",
        "git_blob": "b72a8f497534e03d5539363f0265ab0ae489db74",
        "git_mode": "100644",
        "physical_mode": "0644"
    }
}


def capture_extension_declaration():
    """A separate V63 artifact; the complete old V62 extension is retained."""
    require(set(CURRENT_CAPTURE_INPUTS) == {CURRENT_CAPTURE_PATH},
            "V63 capture path roster differs")
    row = CURRENT_CAPTURE_INPUTS[CURRENT_CAPTURE_PATH]
    require(type(row) is dict and set(row) ==
            {"bytes", "sha256", "git_blob", "git_mode", "physical_mode"}
            and type(row["bytes"]) is int and row["bytes"] > 0
            and type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", row["sha256"])
            and type(row["git_blob"]) is str and re.fullmatch("[0-9a-f]{40}", row["git_blob"])
            and row["git_mode"] == "100644" and row["physical_mode"] == "0644",
            "V63 capture artifact is not the final reviewed graph generation")
    return {
        "schema": CURRENT_CAPTURE_SCHEMA,
        "input_paths": list(CURRENT_CAPTURE_INPUTS),
        "sources": {name: {key: row[key] for key in ("bytes", "sha256")}
                    for name, row in CURRENT_CAPTURE_INPUTS.items()},
        "git_bindings": {name: {"mode": row["git_mode"], "blob": row["git_blob"]}
                         for name, row in CURRENT_CAPTURE_INPUTS.items()},
        "physical_modes": {name: row["physical_mode"]
                           for name, row in CURRENT_CAPTURE_INPUTS.items()},
        "all_sources_match_triggering_git_blobs": True,
        "retained_snapshot_fields_changed": False,
    }


def capture_current_reader_inputs(root, expected_head):
    """Read the finite artifact from ordinary files and its genuine Git tree."""
    root = Path(root).resolve(strict=True)
    require(isinstance(expected_head, str) and re.fullmatch(r"[0-9a-f]{40}", expected_head)
            and git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "Current reader capture requires the exact triggering Git head")
    result = capture_extension_declaration()

    def signature(info):
        return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
                info.st_mtime_ns, info.st_ctime_ns)

    for name, expected in CURRENT_CAPTURE_INPUTS.items():
        path = root / name
        before = path.lstat()
        require(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
                and before.st_nlink == 1 and before.st_size == expected["bytes"]
                and format(stat.S_IMODE(before.st_mode), "04o") == expected["physical_mode"],
                "Current reader capture has a linked, resized or nonordinary input: " + name)
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as stream:
            require(signature(os.fstat(stream.fileno())) == signature(before),
                    "Current reader input changed before descriptor admission: " + name)
            raw = stream.read(expected["bytes"] + 1)
            require(signature(os.fstat(stream.fileno())) == signature(before),
                    "Current reader input changed while reading: " + name)
        require(path.resolve(strict=True) == path and signature(path.lstat()) == signature(before),
                "Current reader pathname or file changed during capture: " + name)
        observed = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        require(observed == result["sources"][name],
                "Current reader capture bytes differ from the reviewed artifact: " + name)
        tree = git(root, "ls-tree", "-z", expected_head, "--", name)
        entries = [entry for entry in tree.split(b"\0") if entry]
        require(len(entries) == 1, "Current reader artifact has no unique tracked Git input")
        header, filename = entries[0].split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        actual_oid = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                                 usedforsecurity=False).hexdigest()
        require(filename.decode("utf-8") == name and kind == "blob"
                and mode == expected["git_mode"] and oid == expected["git_blob"] == actual_oid,
                "Current reader artifact differs from its triggering Git blob or mode: " + name)
        result["sources"][name] = observed
        result["git_bindings"][name] = {"mode": mode, "blob": oid}
        result["physical_modes"][name] = format(stat.S_IMODE(before.st_mode), "04o")
    require(git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "Triggering Git head changed during current reader capture")
    return result


def source_snapshot(root, expected_head):
    """Preserve every original field and V62 extension, then bind V63."""
    root = Path(root).resolve(strict=True)
    require(Path(previous_current.__file__).resolve(strict=True) == root / PREVIOUS_CURRENT
            and identity(root / PREVIOUS_CURRENT) == PREVIOUS_CURRENT_IDENTITY,
            "The complete preceding V48/V62 input reader changed")
    original = previous_current.source_snapshot(root, expected_head)
    require(original.get(previous_current.CURRENT_CAPTURE_KEY) ==
            previous_current.capture_extension_declaration(),
            "The complete preceding V48/V62 capture extension changed")
    require(CURRENT_CAPTURE_KEY not in original
            and not set(CURRENT_CAPTURE_INPUTS).intersection(original["sources"]),
            "Current reader capture would replace or alias a retained snapshot domain")
    extension = capture_current_reader_inputs(root, expected_head)
    require(identity(root / PREVIOUS_CURRENT) == PREVIOUS_CURRENT_IDENTITY,
            "Preceding V48/V62 reader changed during V63 capture")
    return {**original, CURRENT_CAPTURE_KEY: extension}


def producer_schema(graph):
    require(type(graph) is dict and graph.get("schema") == GRAPH_SCHEMA,
            "Unadmitted current V48 producer graph schema")
    return SCHEMA


def producer_graph(root, expected_head=None):
    root = Path(root).resolve(strict=True)
    verify_retained_reader(root)
    require(isinstance(expected_head, str) and re.fullmatch(r"[0-9a-f]{40}", expected_head)
            and git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "Producer graph admission requires the triggering immutable source head")
    script = root / SELF
    require(Path(__file__).absolute() == script, "Input reader came from another checkout")

    def tracked_source(path):
        info = path.lstat()
        require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                "Linked or nonregular input admission source")
        name = path.relative_to(root).as_posix()
        row = git(root, "ls-tree", "-z", expected_head, "--", name)
        entries = [entry for entry in row.split(b"\0") if entry]
        require(len(entries) == 1, "Missing tracked input admission source")
        header, filename = entries[0].split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        raw = path.read_bytes()
        observed = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                usedforsecurity=False).hexdigest()
        require(filename.decode() == name and kind == "blob" and mode in ("100644", "100755")
                and observed == oid and stat.S_IMODE(info.st_mode) == int(mode[-3:], 8),
                "Input admission source bytes/mode differ from the triggering Git object")
        return raw

    tracked_source(script)
    tracked_source(root / RETAINED)
    path = root / GRAPH
    raw = tracked_source(path)
    module = importlib.import_module("hia_native31_current_graph_v1")
    require(Path(module.__file__).resolve(strict=True) == path
            and path.read_bytes() == raw, "Foreign producer graph admission")
    return module.admit(root, expected_head), module


def prepare(root, hepta, expected_head, output, inputs):
    root, hepta = (Path(path).resolve(strict=True) for path in (root, hepta))
    output, inputs = Path(output).resolve(), Path(inputs).resolve()
    require(not output.exists() and not inputs.exists()
            and not any(path.is_relative_to(source) for path in (output, inputs) for source in (root, hepta))
            and not output.is_relative_to(inputs) and not inputs.is_relative_to(output),
            "Use fresh independent evidence/runtime directories outside both checkouts")
    output.mkdir(parents=True)
    inputs.mkdir(parents=True)
    result = {"schema": SCHEMA, "status": "FAIL", "expected_head": expected_head,
              "root": str(root), "hepta": str(hepta), "full_cold_qualification": False,
              "worker_qualification_executed": False, "production_activation": False}
    before = None
    try:
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "Original native ABI host differs")
        env = environment()
        before = source_snapshot(root, expected_head)
        save(output / "source-before.json", before)
        proof = run(output, "producer-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                    cwd=root, env=env, timeout=30)
        require(json.loads(proof.stdout)["result"] == "PASS" and not proof.stderr, "Actual preflight differs")
        for revision in ANCHORS:
            require(git(root, "cat-file", "-t", revision) == b"commit\n", "Missing original Git anchor: " + revision)
        require(git(root, "rev-parse", ANCHORS[1] + ":trillionnium").decode().strip()
                == "738781c06b435f19267409b39bbda6eefcc90ca3", "Original Rust tree differs")
        result["original_017_trees"] = {name: git(root, "rev-parse", ANCHORS[2] + ":" + name).decode().strip()
                                        for name in ("trillionnium", "config/pon")}
        # Hydrate only the two genuine original source trees. A whole-commit
        # archive can request unrelated history in a partial clone. The offline
        # reference builder still checks the complete original blob/mode roster.
        # Current config remains bound to the triggering head, separately.
        for prefix in ("trillionnium", "config/pon"):
            run(output, "hydrate-original-017-" + prefix.replace("/", "-"),
                ["git", "--no-replace-objects", "archive", "--format=tar",
                 "--prefix=" + prefix + "/", ANCHORS[2] + ":" + prefix],
                cwd=root, env=env, timeout=180)
        graph, graph_module = producer_graph(root, expected_head)
        if graph is not None:
            result.update(schema=producer_schema(graph), producer_graph=graph)
        save(output / "hepta-before.json", hepta_snapshot(hepta))
        for name in ("cc", "ld", "ar", "objcopy", "readelf", "nm"):
            run(output, "tool-" + name, [name, "--version"], cwd=root, env=env, timeout=15)
        rustup = Path(shutil.which("rustup", path=env.get("PATH")) or "").resolve(strict=True)
        cargo_home, rustup_home, temporary = inputs / "cargo-home", inputs / "rustup-home", inputs / "tmp"
        for directory in (cargo_home, rustup_home, temporary):
            directory.mkdir()
        env.update(CARGO_HOME=str(cargo_home), RUSTUP_HOME=str(rustup_home), TMPDIR=str(temporary))
        run(output, "install-exact-rust", [rustup, "toolchain", "install", "1.95.0", "--profile", "minimal",
            "--component", "clippy", "--component", "rustfmt", "--no-self-update"], cwd=root, env=env, timeout=900)
        selected = run(output, "select-real-rustc", [rustup, "which", "--toolchain", "1.95.0", "rustc"],
                       cwd=root, env=env, timeout=30)
        rustc = Path(selected.stdout.decode().strip())
        require(rustc.is_absolute() and rustc.is_file() and not rustc.is_symlink(), "Select the real pinned rustc file")
        env.update(TRNM_HIA_RUSTC=str(rustc), RUSTC=str(rustc), CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0",
                   CARGO_PROFILE_DEV_DEBUG="0", PATH=str(rustc.parent) + ":/usr/bin:/bin")
        for key in ("PYTHONPATH", "LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH"):
            os.environ.pop(key, None)
        os.environ.update({key: env[key] for key in ("CARGO_HOME", "RUSTUP_HOME", "TMPDIR", "TRNM_HIA_RUSTC")})
        rust_tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
        cargo, compile_env, _ = rust_tools.toolchain()
        compile_env.update(env)
        rust_tools.check_cargo_context(root / "trillionnium", compile_env)
        require(not any(value for key, value in compile_env.items()
                        if key.startswith("CARGO_SOURCE_") or key.startswith("CARGO_REGISTRIES_")),
                "Use the original official registry without ambient source overrides")
        version = run(output, "rust-identity", [rustc, "-Vv"], cwd=root, env=compile_env, timeout=15)
        require(("commit-hash: " + RUST + "\n").encode() in version.stdout
                and b"host: x86_64-unknown-linux-gnu\n" in version.stdout, "Actual Rust identity differs")
        tools = {name: {"path": str(rustc.parent / name), **identity(rustc.parent / name)}
                 for name in ("rustc", "cargo", "rustfmt", "clippy-driver", "cargo-clippy", "rustdoc")}
        run(output, "fetch-original-lock", [cargo, "fetch", "--locked", "--manifest-path",
            root / "trillionnium/Cargo.toml"], cwd=root / "trillionnium",
            env={**compile_env, "CARGO_NET_OFFLINE": "false"}, timeout=900)
        compile_env["CARGO_NET_OFFLINE"] = "true"
        metadata = json.loads(run(output, "locked-offline-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", root / "trillionnium/Cargo.toml"],
            cwd=root / "trillionnium", env=compile_env, timeout=60).stdout)
        if graph is None:
            require(metadata["workspace_root"] == str(root / "trillionnium")
                    and len(metadata["workspace_members"]) == 28, "Actual original workspace graph differs")
        else:
            result["producer_metadata"] = graph_module.validate_metadata(root, graph, metadata, cargo_home)
        archives = {}
        retained = output / "locked-crates"
        retained.mkdir()
        for package in tomllib.loads((root / "trillionnium/Cargo.lock").read_text())["package"]:
            if "source" not in package:
                continue
            require(package["source"] == "registry+https://github.com/rust-lang/crates.io-index",
                    "Original lock acquired a foreign dependency source")
            label = package["name"] + "-" + package["version"] + ".crate"
            matches = list((cargo_home / "registry/cache").glob("*/" + label))
            require(len(matches) == 1 and identity(matches[0])["sha256"] == package["checksum"],
                    "Actual official locked archive differs: " + label)
            shutil.copyfile(matches[0], retained / label)
            archives[label] = identity(retained / label)
        save(output / "locked-archives.json", archives)
        with tempfile.TemporaryDirectory(prefix="trnm-worker-v9-normal-space-", dir="/tmp") as probe:
            amount = 64 * 1024 * 1024 + 1
            with (Path(probe) / "ordinary-owned-file").open("xb") as stream:
                block = bytes(1024 * 1024)
                for _ in range(64):
                    stream.write(block)
                stream.write(b"\0")
                stream.flush()
                os.fsync(stream.fileno())
                require(stream.tell() == amount, "Actual /tmp capacity observation is incomplete")
        result["ordinary_tmp_observation"] = {"path": "/tmp", "written_bytes": amount,
            "fsync_succeeded": True, "owned_probe_removed": True, "whole_suite_capacity_proved": False}
        compiler_dir = output / "compiler"
        run(output, "ordinary-exact-compiler", [sys.executable, "-B", Path(__file__).with_name("hia_exact_ci_compiler.py"),
            "--hepta", hepta, "--output", compiler_dir], cwd=root, env=env, timeout=600)
        compiler = json.loads((compiler_dir / "result.json").read_text())
        require(compiler["status"] == "EXACT_COMPILER_RECOVERED" and compiler["source_unchanged"]
                and compiler["flat_fixed_point"] and compiler["executable_fixed_point"]
                and not compiler["full_cold_qualification"]
                and identity(compiler["executable"]) == {"bytes": 673903, "sha256": COMPILER},
                "Ordinary rebuilt compiler differs from the exact required image")
        selected_env = {key: env[key] for key in ("CARGO_HOME", "RUSTUP_HOME", "TMPDIR", "TRNM_HIA_RUSTC", "RUSTC",
            "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "PATH", "LC_ALL", "LANG", "LANGUAGE")}
        selected_env.update(HIA_TOOLCHAIN_ROOT=str(hepta), HIA_NATIVE_COMPILER=compiler["executable"],
                            HIA_NATIVE_COMPILER_SHA256=COMPILER, CARGO_NET_OFFLINE="true", PYTHONDONTWRITEBYTECODE="1")
        for key in ("HIA_ORACLE_V65_RETAINED_ROOT", "HIA_ORACLE_V65_EVIDENCE_ROOT"):
            require(key in env and env[key], "Complete current source admission environment is absent: " + key)
            selected_env[key] = env[key]
        selected_env["GIT_NO_LAZY_FETCH"] = "1"
        result.update(status="PASS", env=selected_env, rust_commit=RUST, tools=tools, compiler=compiler,
            locked_archive_count=len(archives), workspace_members=(28 if graph is None else graph["workspace_members"]),
            registry_sources_checked_by_qualification=False)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        if before is not None:
            try:
                after = source_snapshot(root, expected_head)
                save(output / "source-after.json", after)
                result["source_unchanged"] = before == after
                require(before == after, "Actual producer changed during preparation")
            except Exception as error:
                result.update(status="FAIL", source_failure=repr(error))
        save(output / "inputs.json", result)
    require(result["status"] == "PASS", "Exact public input preparation failed")
    return result


def load_inputs(path, root, expected_head):
    path, root = Path(path).resolve(strict=True), Path(root).resolve(strict=True)
    report = json.loads(path.read_text())
    graph, graph_module = producer_graph(root, expected_head)
    schema = producer_schema(graph)
    require(report["schema"] == schema and report.get("producer_graph") == graph
            and report["workspace_members"] == (28 if graph is None else graph["workspace_members"])
            and report["status"] == "PASS" and report["expected_head"] == expected_head
            and report["root"] == str(root) and report["source_unchanged"] is True and report["rust_commit"] == RUST,
            "Exact input receipt belongs to another source or incomplete preparation")
    require(source_snapshot(root, expected_head) == json.loads((path.parent / "source-before.json").read_text()),
            "Actual source changed after preparation")
    require(hepta_snapshot(Path(report["hepta"])) == json.loads((path.parent / "hepta-before.json").read_text()),
            "Actual Hepta source changed after preparation")
    for entry in report["tools"].values():
        require(identity(entry["path"]) == {key: entry[key] for key in ("bytes", "sha256")}, "Pinned Rust tool changed")
    require(identity(report["env"]["HIA_NATIVE_COMPILER"]) == {"bytes": 673903, "sha256": COMPILER},
            "Actual exact compiler changed after preparation")
    if graph is not None:
        folder = "commands/locked-offline-metadata/"
        stdout = graph_module.read_regular(path.parent, folder + "stdout.raw")
        stderr = graph_module.read_regular(path.parent, folder + "stderr.raw")
        command = json.loads(graph_module.read_regular(path.parent, folder + "command.json"))
        cargo = report["tools"]["cargo"]
        expected_tool = {key: cargo[key] for key in ("bytes", "sha256")}
        expected_argv = [str(Path(cargo["path"]).resolve(strict=True)), "metadata", "--locked", "--offline",
                         "--format-version=1", "--manifest-path", str(root / "trillionnium/Cargo.toml")]
        require(command["argv"] == expected_argv and command["cwd"] == str(root / "trillionnium")
                and command["exit_code"] == 0 and command["timed_out"] is False
                and command["tool_before"] == command["tool_after"] == expected_tool
                and command["stdout"] == graph_module.identity(stdout)
                and command["stderr"] == graph_module.identity(stderr),
                "Retained actual Cargo metadata command/output differs")
        observed = graph_module.validate_metadata(root, graph, json.loads(stdout), report["env"]["CARGO_HOME"])
        require(report.get("producer_metadata") == observed,
                "Versioned producer metadata receipt differs from its complete actual graph readback")
    locked = {package["name"] + "-" + package["version"] + ".crate": package["checksum"]
              for package in tomllib.loads((root / "trillionnium/Cargo.lock").read_text())["package"]
              if "source" in package}
    archives = json.loads((path.parent / "locked-archives.json").read_text())
    require(set(locked) == set(archives), "Prepared locked archive roster changed")
    cache = Path(report["env"]["CARGO_HOME"]) / "registry/cache"
    for name, expected in archives.items():
        matches = list(cache.glob("*/" + name))
        require(expected["sha256"] == locked[name] and len(matches) == 1
                and identity(matches[0]) == expected
                and identity(path.parent / "locked-crates" / name) == expected,
                "Actual or retained original locked archive changed: " + name)
    return report, {**environment(), **report["env"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    for name in ("root", "hepta", "output", "inputs"):
        prep.add_argument("--" + name, required=True, type=Path)
    prep.add_argument("--expected-head", required=True)
    pack = commands.add_parser("archive")
    pack.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare(args.root, args.hepta, args.expected_head, args.output, args.inputs)
        print(json.dumps({key: result[key] for key in ("status", "expected_head", "locked_archive_count")}, sort_keys=True))
    else:
        archive(args.output)


if __name__ == "__main__":
    main()
