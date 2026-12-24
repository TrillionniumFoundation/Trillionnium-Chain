"""Build and observe the complete original pq-root-v3 public accept_bundle API.

The two commands use fresh external output. They never execute a historical
qualification, extract original business functions, or substitute a signature
callback. Building the original crate and observing ordinary inputs are separate
claims; neither command qualifies a candidate implementation or whole runtime.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ORIGINAL = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
EXPORT_SOURCE = "hia/platform/release_unsigned_full_v1/run_reference.py"
EXPORT_SHA256 = "f49befbbefd798ba1dae2b33e78cbc5ab577eb7d6f8c4da11c2e733242a26639"
GUARDS = ("hia/platform/auth_delta_candidate/run_signed_h1.py",
          "hia/tests/test_worker_commitment_hash.py")
FEATURES = ["pq-root-v3"]
REQUIRED_LIBRARIES = ("trnm_release_bundle", "trnm_crypto_primitives", "trnm_protocol",
                      "serde_json", "hex", "openssl", "openssl_sys", "ml_dsa")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            size += len(chunk)
            digest.update(chunk)
    return {"bytes": size, "sha256": digest.hexdigest()}


def regular(path, *, single_link=True):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path
            and path.is_file() and not path.is_symlink()
            and (not single_link or path.stat().st_nlink == 1),
            "Use the required canonical regular file: " + str(path))
    return identity(path)


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve() == Path(path).resolve(), "Reference module source differs")
    return module


def original_export(producer):
    path = producer / EXPORT_SOURCE
    require(regular(path)["sha256"] == EXPORT_SHA256, "Exact original subtree export gate differs")
    module = load_module("pq_bundle_exact_source_export", path)
    require(module.ORIGINAL == ORIGINAL and module.ROOTS == ("trillionnium", "config/pon"),
            "Original reference source domain differs")
    return module


def command(output, name, argv, *, cwd, env, timeout, stdin_path=None):
    directory = output / "commands" / name
    directory.mkdir(parents=True)
    require(not any(directory.iterdir()), "Command evidence already exists: " + name)
    argv = list(map(str, argv))
    tool = Path(shutil.which(argv[0], path=env.get("PATH")) or argv[0]).resolve(strict=True)
    argv[0] = str(tool)
    before = identity(tool)
    receipt = {"argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
               "tool_before": before, "timed_out": False, "exit_code": None}
    if stdin_path is not None:
        receipt["stdin"] = regular(stdin_path)
    started = time.monotonic()
    try:
        with (directory / "stdout.raw").open("xb") as stdout, (directory / "stderr.raw").open("xb") as stderr:
            incoming = Path(stdin_path).open("rb") if stdin_path is not None else None
            try:
                try:
                    process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=incoming,
                        stdout=stdout, stderr=stderr, start_new_session=True)
                    receipt["exit_code"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    receipt["timed_out"] = True
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=10)
            finally:
                if incoming is not None:
                    incoming.close()
    finally:
        receipt.update(seconds=time.monotonic() - started, tool_after=identity(tool))
        for label in ("stdout", "stderr"):
            path = directory / (label + ".raw")
            if path.exists():
                receipt[label] = identity(path)
        save(directory / "command.json", receipt)
    require(receipt["exit_code"] == 0 and not receipt["timed_out"] and before == receipt["tool_after"],
            "Original command failed; retained evidence: " + str(directory))
    if stdin_path is not None:
        require(regular(stdin_path) == receipt["stdin"], "Original command input changed")
    return (directory / "stdout.raw").read_bytes()


def gate_modules(producer, common):
    sources = {}
    for name in GUARDS:
        path = producer / name
        require(path.read_bytes() == common.git(producer, "show", ORIGINAL + ":" + name),
                "Original compiler/dependency gate source changed")
        sources[name] = regular(path)
    sys.path.insert(0, str(producer))
    import importlib
    rust_tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
    registry_gate = importlib.import_module("hia.tests.test_worker_commitment_hash")
    for module, name in zip((rust_tools, registry_gate), GUARDS, strict=True):
        require(Path(module.__file__).resolve() == producer / name,
                "Original gate import came from another source")
    return rust_tools, registry_gate, sources


def toolchain(rust_tools, rustc, cargo_home, temporary):
    regular(rustc)
    require(cargo_home.is_dir() and cargo_home.resolve(strict=True) == cargo_home,
            "Use the actual original Cargo cache")
    temporary.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(temporary.resolve(strict=True) == temporary and not temporary.is_symlink(),
            "Use a canonical reference temporary directory")
    os.environ.update(TRNM_HIA_RUSTC=str(rustc), CARGO_HOME=str(cargo_home), TMPDIR=str(temporary))
    cargo, env, runtime = rust_tools.toolchain()
    env.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", LC_ALL="C", LANG="C", LANGUAGE="C")
    runtime.update(LC_ALL="C", LANG="C", LANGUAGE="C")
    env.pop("PYTHONPATH", None)
    runtime.pop("PYTHONPATH", None)
    return Path(cargo), env, runtime


def composition(producer, rustfmt):
    composer = load_module("pq_bundle_reference_composer", HERE / "compose_reference.py")
    source, binding = composer.compose(producer, rustfmt)
    require((HERE / "reference.rs").read_text() == source
            and json.loads((HERE / "reference-source-binding.json").read_text()) == binding,
            "Exact generated original public API transport differs")
    sources = {name: regular(HERE / name) for name in
               ("run_reference.py", "compose_reference.py", "corpus.py", "reference.rs",
                "reference-source-binding.json")}
    return binding, sources


def cargo_artifacts(raw, metadata, target, workspace):
    events = [json.loads(line) for line in raw.splitlines()]
    require(events and events[-1] == {"reason": "build-finished", "success": True},
            "The complete original feature build did not finish")
    packages = {package["id"]: package for package in metadata["packages"]}
    candidates, graph = {}, []
    for row in events:
        if row.get("reason") != "compiler-artifact":
            continue
        package = packages.get(row["package_id"])
        require(package is not None and row["manifest_path"] == package["manifest_path"],
                "Cargo artifact is outside original complete metadata")
        require(any(t["name"] == row["target"]["name"] and t["kind"] == row["target"]["kind"]
                    and t["src_path"] == row["target"]["src_path"] for t in package["targets"]),
                "Cargo artifact source target differs")
        files = []
        for name in row["filenames"]:
            path = Path(name)
            require(path.is_relative_to(target), "Original artifact escaped the fresh target")
            # Cargo legitimately hard-links the top-level rlib and deps copy.
            # Original source and adapter ownership checks remain single-link.
            files.append({"path": str(path), **regular(path, single_link=False)})
        record = {"package_id": row["package_id"], "manifest_path": row["manifest_path"],
            "target": row["target"], "profile": row["profile"], "features": row["features"],
            "fresh": row["fresh"], "files": files}
        graph.append(record)
        rlibs = [file for file in files if file["path"].endswith(".rlib")]
        if rlibs:
            name = row["target"]["name"]
            require(len(rlibs) == 1, "Original artifact has an ambiguous rlib")
            candidates.setdefault(name, []).append({"artifact": record, "library": rlibs[0]})
    require(all(len(candidates.get(name, [])) == 1 for name in REQUIRED_LIBRARIES),
            "Required original feature libraries are incomplete or ambiguous")
    libraries = {name: candidates[name][0] for name in REQUIRED_LIBRARIES}
    release = libraries["trnm_release_bundle"]["artifact"]
    crate = workspace / "crates/trnm-release-bundle"
    require(release["features"] == FEATURES and not release["fresh"]
            and release["manifest_path"] == str(crate / "Cargo.toml")
            and release["target"]["src_path"] == str(crate / "src/lib.rs")
            and not release["profile"]["test"], "Fresh original pq-root-v3 crate identity differs")
    require("pq-native-openssl" in libraries["trnm_crypto_primitives"]["artifact"]["features"],
            "The actual original feature graph lacks pq-native-openssl")
    return libraries, graph


def graph_unchanged(graph):
    for row in graph:
        for file in row["files"]:
            require(regular(Path(file["path"]), single_link=False)
                    == {key: file[key] for key in ("bytes", "sha256")},
                    "Original Cargo artifact graph changed")


def runtime_libraries(output, name, binary, cwd, env):
    raw = command(output, name, ["ldd", binary], cwd=cwd, env=env, timeout=30)
    values = {}
    for line in raw.decode().splitlines():
        line = line.strip()
        if not line:
            continue
        if re.fullmatch(r"linux-vdso\.so\.1 \(0x[0-9a-f]+\)", line):
            continue
        match = re.fullmatch(r"(?:\S+ => )?(/\S+) \(0x[0-9a-f]+\)", line)
        require(match is not None, "Unresolved or unrecognized original runtime dependency: " + line)
        path = Path(match[1]).resolve(strict=True)
        values[str(path)] = identity(path)
    require(values, "Original runtime dependency inventory is empty")
    return values


def fresh_output(path, producer):
    path = Path(path).resolve()
    require(not path.exists() and not path.is_relative_to(producer)
            and not path.is_relative_to(HERE.parents[2]), "Use fresh output outside all source trees")
    path.mkdir(parents=True)
    return path


def build_reference(args):
    producer = args.producer.resolve(strict=True)
    output = fresh_output(args.output, producer)
    report = {"schema": "trnm.pq-release-bundle-complete-original-build.v1", "status": "FAIL",
        "producer": str(producer), "original_anchor": ORIGINAL, "genuine_commit": args.commit,
        "complete_original_crate_built": False, "public_api_observer_linked": False,
        "crate_features": FEATURES, "default_features": False,
        "original_crate_function_extraction_used": False, "signature_acceptance_stub_used": False,
        "historical_complete_gate_used_as_prerequisite": False,
        "original_public_api_executed": False, "full_original_differential_passed": False,
        "crate_test_suite_executed": False, "whole_workspace_tested": False,
        "candidate_qualified": False, "production_activation": False}
    try:
        require(args.commit == ORIGINAL, "Use the genuine fixed original commit")
        common = original_export(producer)
        require(common.git(producer, "rev-parse", "--show-toplevel").decode().strip() == str(producer)
                and common.git(producer, "cat-file", "-t", ORIGINAL) == b"commit\n",
                "The original producer or commit is not genuine")
        require(not common.git(producer, "for-each-ref", "--format=%(refname)", "refs/replace/"),
                "Replacement source history is not admitted")
        graft = Path(common.git(producer, "rev-parse", "--git-path", "info/grafts").decode().strip())
        graft = graft if graft.is_absolute() else producer / graft
        require(not graft.exists() and not graft.is_symlink(), "Grafted source history is not admitted")
        origin = common.git(producer, "remote", "get-url", "origin").decode().strip()
        require(origin in ("https://github.com/TrillionniumFoundation/Trillionnium-Chain.git",
            "https://github.com/TrillionniumFoundation/Trillionnium-Chain",
            "git@github.com:TrillionniumFoundation/Trillionnium-Chain.git"), "Foreign original repository")
        trees = {name: common.git(producer, "rev-parse", ORIGINAL + ":" + name).decode().strip()
                 for name in common.ROOTS}
        preflight = command(output, "preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
            cwd=producer, env=dict(os.environ), timeout=30)
        require(json.loads(preflight)["result"] == "PASS", "Actual original producer preflight failed")
        expected = common.inventory(producer, ORIGINAL)
        require(len(expected) == 1830, "The original complete source inventory differs")
        save(output / "source-inventory.json", expected)
        source = output / "source"
        common.export_source(producer, ORIGINAL, source, expected)
        rustc, rustfmt, cargo_home = map(lambda p: p.resolve(strict=True),
                                       (args.rustc, args.rustfmt, args.cargo_home))
        require(args.rustc.absolute() == rustc and args.rustfmt.absolute() == rustfmt,
                "Select actual pinned compiler/formatter files, not aliases")
        temporary = args.tmpdir.resolve()
        require(not temporary.is_relative_to(producer), "Temporary output overlaps producer source")
        composition_binding, observer_sources = composition(producer, rustfmt)
        save(output / "composition.json", composition_binding)
        rust_tools, registry_gate, guard_sources = gate_modules(producer, common)
        cargo, env, runtime = toolchain(rust_tools, rustc, cargo_home, temporary)
        tools_before = {"rustc": regular(rustc), "cargo": regular(cargo), "rustfmt": regular(rustfmt)}
        workspace = source / "trillionnium"
        rust_tools.check_cargo_context(workspace, env)
        version = command(output, "rust-identity", [rustc, "-Vv"], cwd=source, env=env, timeout=15)
        require(("commit-hash: " + RUST_COMMIT + "\n").encode() in version,
                "Original Rust revision differs")
        metadata_raw = command(output, "locked-metadata", [cargo, "metadata", "--locked", "--offline",
            "--no-default-features", "--features", "trnm-release-bundle/pq-root-v3", "--format-version=1",
            "--manifest-path", workspace / "Cargo.toml"], cwd=workspace, env=env, timeout=60)
        metadata = json.loads(metadata_raw)
        require(metadata["workspace_root"] == str(workspace) and len(metadata["workspace_members"]) == 28,
                "Original complete workspace metadata differs")
        registry = output / "registry"
        registry.mkdir()
        lock = (workspace / "Cargo.lock").read_bytes()
        registry_before = registry_gate.registry_inputs(metadata, lock, registry)
        save(output / "registry-before.json", registry_before)
        target = output / "target"
        raw = command(output, "complete-feature-build", [cargo, "build", "--locked", "--offline",
            "--no-default-features", "--features", "pq-root-v3", "--lib", "-p", "trnm-release-bundle",
            "--manifest-path", workspace / "Cargo.toml", "--target-dir", target, "--message-format=json"],
            cwd=workspace, env=env, timeout=600)
        libraries, graph = cargo_artifacts(raw, metadata, target, workspace)
        save(output / "cargo-artifact-graph.json", graph)
        save(output / "cargo-library-bindings.json", libraries)
        binary = output / "original-reference"
        argv = [rustc, "--edition=2021", "-Dwarnings", HERE / "reference.rs", "-L",
                "dependency=" + str(target / "debug/deps")]
        for name in ("trnm_release_bundle", "serde_json", "hex"):
            argv.extend(("--extern", name + "=" + libraries[name]["library"]["path"]))
        argv.extend(("-o", binary))
        command(output, "link-original-observer", argv, cwd=source, env=env, timeout=60)
        dsos = runtime_libraries(output, "runtime-dependencies-before", binary, source, runtime)
        registry_after = registry_gate.registry_inputs(metadata, lock, registry)
        save(output / "registry-after.json", registry_after)
        require(registry_before == registry_after, "Original registry changed during feature build")
        graph_unchanged(graph)
        require(observer_sources == {name: regular(HERE / name) for name in observer_sources}
                and guard_sources == {name: regular(producer / name) for name in guard_sources}
                and tools_before == {"rustc": regular(rustc), "cargo": regular(cargo), "rustfmt": regular(rustfmt)},
                "Original observer, gate, or compiler changed")
        original_export(producer)
        rust_tools.check_cargo_context(workspace, env)
        common.verify_source(source, expected)
        report.update(status="PASS", complete_original_crate_built=True, public_api_observer_linked=True,
            source_files=len(expected), source_trees=trees, source_unchanged=True,
            source_inventory=identity(output / "source-inventory.json"),
            metadata=identity(output / "commands/locked-metadata/stdout.raw"),
            registry_before=identity(output / "registry-before.json"),
            registry_after=identity(output / "registry-after.json"), locked_registry_packages=len(registry_before),
            artifact_graph=identity(output / "cargo-artifact-graph.json"),
            library_bindings=identity(output / "cargo-library-bindings.json"),
            adapter_sources=observer_sources, original_guard_sources=guard_sources, tools=tools_before,
            rustc=str(rustc), rustfmt=str(rustfmt), cargo=str(cargo), cargo_home=str(cargo_home),
            temporary=str(temporary), runtime_libraries=dsos,
            binary={"path": str(binary), **regular(binary)}, export_gate=regular(producer / EXPORT_SOURCE),
            build_environment={key: env[key] for key in ("RUSTC", "CARGO_HOME", "CARGO_BUILD_JOBS",
                "CARGO_NET_OFFLINE", "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "TMPDIR")})
    except Exception as error:
        report.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        save(output / "result.json", report)
    return report


def revalidate_reference(base, report, output, phase):
    require(report.get("schema") == "trnm.pq-release-bundle-complete-original-build.v1"
            and report.get("status") == "PASS" and report.get("complete_original_crate_built") is True
            and report.get("public_api_observer_linked") is True and report.get("genuine_commit") == ORIGINAL
            and report.get("crate_features") == FEATURES and report.get("default_features") is False,
            "A complete real original feature-build receipt is required")
    producer = Path(report["producer"])
    common = original_export(producer)
    require(regular(producer / EXPORT_SOURCE) == report["export_gate"], "Original export gate changed")
    artifacts = {"source-inventory.json": "source_inventory",
        "commands/locked-metadata/stdout.raw": "metadata", "registry-before.json": "registry_before",
        "registry-after.json": "registry_after", "cargo-artifact-graph.json": "artifact_graph",
        "cargo-library-bindings.json": "library_bindings"}
    for name, key in artifacts.items():
        require(regular(base / name) == report[key], "Original build receipt changed: " + name)
    expected = json.loads((base / "source-inventory.json").read_text())
    require(len(expected) == 1830 and expected == common.inventory(producer, ORIGINAL),
            "Original source inventory is incomplete or changed")
    common.verify_source(base / "source", expected)
    rust_tools, registry_gate, guards = gate_modules(producer, common)
    require(guards == report["original_guard_sources"], "Original guard source changed")
    rustc, cargo, rustfmt = (Path(report[name]) for name in ("rustc", "cargo", "rustfmt"))
    require({"rustc": regular(rustc), "cargo": regular(cargo), "rustfmt": regular(rustfmt)} == report["tools"],
            "Original compiler, paired Cargo, or formatter changed")
    binding, observer = composition(producer, rustfmt)
    require(observer == report["adapter_sources"]
            and binding == json.loads((base / "composition.json").read_text()),
            "Original public API observer changed")
    actual_cargo, env, runtime = toolchain(rust_tools, rustc, Path(report["cargo_home"]),
                                         Path(report["temporary"]))
    require(actual_cargo == cargo, "Original paired Cargo changed")
    workspace = base / "source/trillionnium"
    rust_tools.check_cargo_context(workspace, env)
    metadata = json.loads((base / "commands/locked-metadata/stdout.raw").read_text())
    registry = output / "registry"
    registry.mkdir(exist_ok=True)
    observed = registry_gate.registry_inputs(metadata, (workspace / "Cargo.lock").read_bytes(), registry)
    require(observed == json.loads((base / "registry-before.json").read_text())
            == json.loads((base / "registry-after.json").read_text()), "Original registry interval changed")
    save(output / ("registry-" + phase + ".json"), observed)
    graph = json.loads((base / "cargo-artifact-graph.json").read_text())
    graph_unchanged(graph)
    binary = Path(report["binary"]["path"])
    require(binary == base / "original-reference"
            and regular(binary) == {key: report["binary"][key] for key in ("bytes", "sha256")},
            "Actual original reference executable changed")
    dsos = runtime_libraries(output, "runtime-dependencies-" + phase, binary, base / "source", runtime)
    require(dsos == report["runtime_libraries"], "Actual original runtime libraries changed")
    receipt = {"status": "PASS", "source_files": len(expected), "source_unchanged": True,
        "original_guard_sources": guards, "observer_sources": observer,
        "registry": identity(output / ("registry-" + phase + ".json")),
        "registry_packages": len(observed), "artifact_graph": report["artifact_graph"],
        "tools": report["tools"], "binary": report["binary"], "runtime_libraries": dsos}
    save(output / ("interval-" + phase + ".json"), receipt)
    return binary, runtime, receipt


def public_state(value):
    require(isinstance(value, dict) and set(value) ==
            {"root_digest", "checkpoint", "generation", "versions", "current"},
            "Original public owner observation is incomplete")
    require(len(bytes.fromhex(value["root_digest"])) == 32
            and len(bytes.fromhex(value["checkpoint"])) == 32
            and type(value["generation"]) is int and value["generation"] >= 0
            and len(value["versions"]) == 4 and len(value["current"]) == 4,
            "Original public owner observation extent differs")
    require(all(type(version) is int and version >= 0 for version in value["versions"])
            and all(content is None or len(bytes.fromhex(content)) == 32 for content in value["current"]),
            "Original public role observation differs")


def observe_reference(args):
    build_json = args.build_json.resolve(strict=True)
    base = build_json.parent
    build_before = regular(build_json)
    build = json.loads(build_json.read_text())
    output = fresh_output(args.output, Path(build["producer"]))
    report = {"schema": "trnm.pq-release-bundle-original-normal-observation.v1", "status": "FAIL",
        "build_receipt": {"path": str(build_json), **build_before},
        "original_public_api_executed": False, "normal_public_calls_accepted": False,
        "candidate_results_read": False, "signature_acceptance_stub_used": False,
        "full_original_differential_passed": False, "whole_crate_test_suite_executed": False,
        "whole_workspace_tested": False, "production_activation": False}
    admitted = False
    try:
        corpus = load_module("pq_bundle_input_only_transport", HERE / "corpus.py")
        encoded, requests, transport = corpus.adapt(args.corpus, args.corpus_sha256)
        require(args.corpus_sha256 == corpus.NORMAL_CORPUS_SHA256,
                "This normal observation command admits only the reviewed ordinary corpus")
        (output / "corpus.json").write_bytes(args.corpus.read_bytes())
        require(identity(output / "corpus.json") == transport["corpus"], "Input-only corpus copy changed")
        (output / "requests.jsonl").write_bytes(encoded)
        save(output / "input-binding.json", transport)
        binary, runtime, before = revalidate_reference(base, build, output, "before")
        admitted = True
        raw = command(output, "normal-public-api", [binary], cwd=base / "source", env=runtime,
                      timeout=300, stdin_path=output / "requests.jsonl")
        observed = [json.loads(line) for line in raw.splitlines()]
        require(len(observed) == len(requests), "Original public API output roster differs")
        for request, row in zip(requests, observed, strict=True):
            require(row.get("id") == request["id"], "Original public API event order differs")
            public_state(row["state"])
            if request["kind"] == "reset":
                continue
            result = row.get("result")
            require(isinstance(result, dict) and "error" not in result,
                    "Reviewed ordinary input was refused by original API: " + request["id"])
            if request["kind"] in ("accept", "bundle_accept"):
                size = 248 if request["kind"] == "bundle_accept" else 80
                require(len(bytes.fromhex(result["projection"])) == size
                        and len(bytes.fromhex(row["message"])) == 184,
                        "Original verified projection or signed message extent differs")
            elif request["kind"] == "recover":
                public_state(result["state"])
            elif request["kind"] == "rotate":
                require(len(bytes.fromhex(result["checkpoint"])) == 32,
                        "Original rotation checkpoint extent differs")
        require(regular(build_json) == build_before and identity(args.corpus) == transport["corpus"],
                "Original build receipt or input-only corpus changed")
        save(output / "observations.json", observed)
        report.update(status="PASS", original_public_api_executed=True, normal_public_calls_accepted=True,
            corpus=transport["corpus"], input_rows=transport["input_rows"], request_rows=len(requests),
            operations=transport["operations"], input_binding=identity(output / "input-binding.json"),
            observations=identity(output / "observations.json"), source_before=before,
            signature_verifier="unchanged complete original RustCrypto implementation",
            actual_original_method="PqReleaseAuthorityV1::accept_bundle")
    except Exception as error:
        report.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        if admitted:
            try:
                _, _, after = revalidate_reference(base, build, output, "after")
                report["source_after"] = after
                require(regular(build_json) == build_before, "Original build receipt changed after observation")
            except Exception as error:
                report.update(status="FAIL", interval_failure=repr(error))
                (output / "interval-failure.txt").write_text(traceback.format_exc())
        save(output / "result.json", report)
    require(report["status"] == "PASS", "Original observation interval failed; retain all evidence")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="Compile the complete original pq-root-v3 crate and observer")
    build.add_argument("--producer", type=Path, required=True)
    build.add_argument("--commit", default=ORIGINAL)
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--rustc", type=Path, required=True)
    build.add_argument("--rustfmt", type=Path, required=True)
    build.add_argument("--cargo-home", type=Path, required=True)
    build.add_argument("--tmpdir", type=Path, required=True)
    observe = commands.add_parser("observe", help="Run the reviewed input-only ordinary corpus")
    observe.add_argument("--build-json", type=Path, required=True)
    observe.add_argument("--corpus", type=Path, required=True)
    observe.add_argument("--corpus-sha256", required=True)
    observe.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = build_reference(args) if args.command == "build" else observe_reference(args)
    print(json.dumps({key: report[key] for key in ("schema", "status")}, sort_keys=True))


if __name__ == "__main__":
    main()
