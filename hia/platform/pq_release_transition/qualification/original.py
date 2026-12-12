"""Complete original release crate and ordinary public API qualification.

The explicit source/target extend a completed source-bound original crypto graph.
All policy remains in original public methods; the observer only decodes typed
inputs and records results. No native runtime calls this module.
"""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, traceback

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_auth.build_owned import identity
from hia.tools import ml_dsa_original, qualify_ml_dsa

CRATES = ("trnm_release_bundle", "trnm_crypto_primitives", "trnm_protocol", "serde_json", "hex")
FEATURES = {
    "trnm_release_bundle": ["default", "pq-root-v3"],
    "trnm_crypto_primitives": ["default", "pq-native-openssl"],
}
# The release crate has no package-specific test-profile override.
# Keep its original Cargo default; crypto/protocol keep their own opt-level 3 overrides.
RELEASE_TEST_PROFILE = {"debug_assertions": True, "debuginfo": 2, "opt_level": "0",
                        "overflow_checks": True, "test": True}
RELEASE_LIBRARY_PROFILE = {**RELEASE_TEST_PROFILE, "test": False}
LIBRARY_PROFILES = {
    "trnm_release_bundle": RELEASE_LIBRARY_PROFILE,
    "trnm_crypto_primitives": {**ml_dsa_original.TEST_PROFILE, "test": False},
    "trnm_protocol": {**ml_dsa_original.TEST_PROFILE, "test": False},
}
SUMMARY = rb"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def regular(path):
    path = Path(path)
    require(path.is_file() and not any(p.is_symlink() for p in (path, *path.parents)),
            "Nonregular original source or artifact: " + str(path))
    return identity(path)

def run(repository, target, full_original, output, corpus, rust_bin, provider_environment):
    repository, target, base, out, corpus, rust, provider = map(
        lambda p: Path(p).absolute(),
        (repository, target, full_original, output, corpus, rust_bin, provider_environment))
    for path in (repository, target, base, out, corpus, rust, provider):
        require(path == path.resolve() and not path.is_symlink(), "Noncanonical input path")
    require(not out.exists(), "Use a fresh original release output directory")
    require(target.is_dir(), "The explicitly authorized original target must already exist")
    guard = ml_dsa_original.check_environment(repository, os.environ)
    ml_dsa_original.check_environment(ROOT, os.environ)
    out.mkdir(mode=0o700)
    started = time.monotonic()
    report = {
        "schema": "trnm.pq-release-transition-original.v1", "status": "FAIL",
        "repository": str(repository), "target": str(target), "full_original": str(base),
        "environment_guard": guard, "stages": [], "binaries": [],
        "release_test_profile": RELEASE_TEST_PROFILE,
        "original_production_bytes_preserved": False, "source_after": "INCOMPLETE",
        "fresh_public_observer_compiled": False, "whole_workspace_tests": False,
        "fault_injection": False,
    }
    env = dict(os.environ)
    env.update(PATH=str(rust) + ":" + env["PATH"],
               CARGO_HOME=os.environ.get("CARGO_HOME", str(Path.home() / ".cargo")),
               CARGO_TARGET_DIR=str(target), CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="8",
               CARGO_NET_OFFLINE="true", CARGO=str(rust / "cargo"),
               RUSTC=str(rust / "rustc"), RUSTDOC=str(rust / "rustdoc"))
    allowed = {"OPENSSL_DIR", "OPENSSL_STATIC", "TRNM_PQ_OPENSSL",
               "TRNM_PQ_OPENSSL_SHA256", "TRNM_PQ_OPENSSL_VERSION", "OPENSSL_CONF", "OPENSSL_MODULES"}
    for line in provider.read_text().splitlines():
        key, value = line.split("=", 1)
        require(key in allowed, "Unexpected provider environment input")
        env[key] = value
    require(env["TRNM_PQ_OPENSSL_VERSION"] == "3.5.9", "Original provider family differs")
    require(regular(Path(env["TRNM_PQ_OPENSSL"]))["sha256"] == env["TRNM_PQ_OPENSSL_SHA256"],
            "Original provider executable differs")
    report["environment"] = {key: env[key] for key in sorted(allowed | {
        "CARGO_HOME", "CARGO_TARGET_DIR", "CARGO_INCREMENTAL", "CARGO_BUILD_JOBS",
        "CARGO_NET_OFFLINE", "CARGO", "RUSTC", "RUSTDOC"})}
    report["provider_environment"] = regular(provider)
    tools = {name: {"path": str(rust / name), **regular(rust / name)}
             for name in ("rustc", "cargo", "rustdoc", "rustfmt", "cargo-clippy", "clippy-driver")}
    report["actual_rust_tools"] = tools
    def save():
        report["seconds"] = time.monotonic() - started
        (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    def command(name, argv, limit, *, cwd=None, stdin_path=None):
        stage = out / name
        stage.mkdir()
        argv = list(map(str, argv))
        cwd = repository / "trillionnium" if cwd is None else Path(cwd)
        receipt = {"name": name, "argv": argv, "cwd": str(cwd), "timeout_seconds": limit}
        if stdin_path is not None:
            receipt["stdin"] = regular(stdin_path)
        start = time.monotonic()
        with (stage / "stdout.raw").open("xb") as stdout, (stage / "stderr.raw").open("xb") as stderr:
            incoming = None
            try:
                if stdin_path is not None:
                    incoming = Path(stdin_path).open("rb")
                try:
                    result = subprocess.run(argv, cwd=cwd, env=env, stdin=incoming,
                                            stdout=stdout, stderr=stderr, timeout=limit)
                    receipt.update(exit_code=result.returncode, timed_out=False)
                except subprocess.TimeoutExpired:
                    receipt.update(exit_code=None, timed_out=True)
            finally:
                if incoming is not None:
                    incoming.close()
        receipt.update(seconds=time.monotonic() - start,
                       stdout=regular(stage / "stdout.raw"), stderr=regular(stage / "stderr.raw"))
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        report["stages"].append(receipt)
        save()
        print(json.dumps({"stage": name, "exit_code": receipt["exit_code"],
                          "seconds": receipt["seconds"]}), flush=True)
        require(receipt["exit_code"] == 0 and not receipt["timed_out"], "Original stage failed: " + name)
        return (stage / "stdout.raw").read_bytes()
    def source_map(full):
        names = {row["path"] for row in full["source"]}
        raw = subprocess.check_output(["git", "ls-tree", "-rz", "HEAD", "--",
                                       "trillionnium/crates/trnm-release-bundle"], cwd=repository)
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            metadata, name = entry.split(b"\t", 1)
            mode, kind, blob = metadata.decode().split()
            require(mode in ("100644", "100755") and kind == "blob", "Unexpected release source mode")
            relative = name.decode()
            current = (repository / relative).read_bytes()
            require(hashlib.sha1(b"blob " + str(len(current)).encode() + b"\0" + current).hexdigest() == blob,
                    "Original tracked release source differs from its commit")
            require(regular(ROOT / relative) == regular(repository / relative),
                    "Reviewed release source differs: " + relative)
            names.add(relative)
        require(any(name.endswith("pq_release/initial_root_material.rs") for name in names),
                "Initial material original source absent")
        return {name: regular(repository / name) for name in sorted(names)}
    try:
        command("preflight", ml_dsa_original.PREFLIGHT_COMMAND, 30, cwd=repository)
        full = json.loads((base / "report.json").read_text())
        qualify_ml_dsa.validate_original(full, base, qualify_ml_dsa.sources())
        require(full["passed"] == 343 and full["doc_passed"] == 2, "Incomplete crypto prerequisite")
        report["full_original_report"] = regular(base / "report.json")
        sources = source_map(full)
        for row in full["source"]:
            require(sources[row["path"]] == {key: row[key] for key in ("bytes", "sha256")},
                    "Original prerequisite source no longer present")
        report["original_source"] = sources
        for name, expected in sources.items():
            copied = out / "original-source" / name
            copied.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(repository / name, copied)
            require(regular(copied) == expected, "Original source copy differs")
        shutil.copyfile(provider, out / "provider.env")
        version = command("rustc-version", [rust / "rustc", "--version", "--verbose"], 30).decode()
        require("release: 1.95.0\n" in version and "host: x86_64-unknown-linux-gnu\n" in version,
                "Original Rust family differs")
        metadata = json.loads(command("metadata", [rust / "cargo", "metadata", "--locked", "--offline",
                                                   "--all-features", "--format-version=1"], 180))
        packages = [row for row in metadata["packages"] if row["name"] == "trnm-release-bundle"]
        require(len(packages) == 1 and Path(packages[0]["manifest_path"]) ==
                repository / "trillionnium/crates/trnm-release-bundle/Cargo.toml", "Release package differs")
        report["package"] = packages[0]
        build_started = time.monotonic()
        raw = command("original-build", [rust / "cargo", "test", "--locked", "--offline", "-p",
                                         "trnm-release-bundle", "--all-features", "--all-targets",
                                         "--no-run", "--message-format=json-render-diagnostics"], 480)
        def graph_records(raw, label):
            records = [json.loads(line) for line in raw.splitlines() if line.startswith(b"{")]
            finished = [row for row in records if row.get("reason") == "build-finished"]
            require(len(finished) == 1 and finished[0].get("success") is True,
                    "Cargo did not complete the real release graph: " + label)
            return records
        test_records = graph_records(raw, "original-build")
        # A lib-only crate's unit-test executable is not a public-callable rlib.
        # Ask Cargo for the normal library under the same original test profile.
        # Both commands share the existing 480-second build budget.
        remaining_build_seconds = 480 - (time.monotonic() - build_started)
        require(remaining_build_seconds > 0, "Original release build budget exhausted")
        library_raw = command("original-library-build", [
            rust / "cargo", "build", "--locked", "--offline", "-p", "trnm-release-bundle",
            "--all-features", "--profile", "test", "--lib",
            "--message-format=json-render-diagnostics"], remaining_build_seconds)
        library_records = graph_records(library_raw, "original-library-build")
        report["original_build_budget"] = {
            "seconds": 480, "stages": ["original-build", "original-library-build"],
            "remaining_before_library_stage": remaining_build_seconds,
        }
        report["public_library_selection_stage"] = "original-library-build"
        records = ([("test", row) for row in test_records]
                   + [("library", row) for row in library_records])
        chosen, chosen_bindings, artifacts, retained_artifacts = {}, {}, {}, {}
        native_paths = {Path(env["OPENSSL_DIR"]) / "lib"}
        libraries, native_directory = out / "dependencies", out / "native-dependencies"
        libraries.mkdir()
        native_directory.mkdir()
        tests = []
        def retain(path, directory):
            expected = regular(path)
            artifacts[str(path)] = expected
            destination = directory / path.name
            if destination.exists():
                require(regular(destination) == expected, "Dependency basename collision")
            else:
                shutil.copyfile(path, destination)
            require(regular(destination) == expected, "Dependency copy differs")
            retained_artifacts[destination.relative_to(out).as_posix()] = expected
        for graph_name, row in records:
            if row.get("reason") == "compiler-artifact":
                for name in row["filenames"]:
                    path = Path(name)
                    if path.suffix in (".rlib", ".so"):
                        retain(path, libraries)
                name = row["target"]["name"]
                if (graph_name == "library" and name in CRATES
                        and row["target"]["kind"] == ["lib"] and not row["profile"]["test"]):
                    binding = {
                        "package_id": row["package_id"], "target": row["target"],
                        "features": row["features"], "profile": row["profile"],
                        "files": {path: artifacts[path] for path in row["filenames"]
                                  if Path(path).suffix in (".rlib", ".so")},
                    }
                    require(binding["files"], "Normal library bytes absent: " + name)
                    require(name not in chosen_bindings or chosen_bindings[name] == binding,
                            "Distinct original release library variants: " + name)
                    if name not in chosen:
                        chosen[name], chosen_bindings[name] = row, binding
                if (graph_name == "test" and row["package_id"] == packages[0]["id"]
                        and row["executable"] and row["profile"]["test"]):
                    tests.append(row)
            elif row.get("reason") == "build-script-executed":
                for linked in row["linked_paths"]:
                    require(linked.startswith("native="), "Unexpected native linkage spelling")
                    native_paths.add(Path(linked[7:]))
        require(set(chosen) == set(CRATES), "Incomplete original library graph")
        for name, expected in LIBRARY_PROFILES.items():
            require(chosen[name]["profile"] == expected, "Original library profile differs: " + name)
        for name, expected in FEATURES.items():
            require(chosen[name]["features"] == expected, "Original feature graph differs: " + name)
        require(chosen["serde_json"]["features"] == ["default", "std"], "serde_json graph differs")
        for directory in sorted(native_paths):
            require(directory.is_dir(), "Actual linked native directory absent")
            for path in sorted(directory.iterdir()):
                if path.is_file() and not path.is_symlink() and path.suffix in (".a", ".so"):
                    retain(path, native_directory)
        report.update(selected_artifacts=chosen, selected_artifact_bindings=chosen_bindings,
                      actual_library_inputs=artifacts,
                      retained_library_inputs=retained_artifacts)
        save()
        require(tests, "No original release test artifacts")
        for index, row in enumerate(tests):
            binary = Path(row["executable"])
            require(row["profile"] == RELEASE_TEST_PROFILE, "Changed original test profile")
            expected = regular(binary)
            listing = command(f"list-{index:02d}", [binary, "--list", "--format=terse"], 180)
            names = [line[:-6].decode() for line in listing.splitlines() if line.endswith(b": test")]
            require(not any(line.endswith(b": benchmark") for line in listing.splitlines()), "Benchmark roster")
            retained = out / "retained" / (f"{index:02d}-" + row["target"]["name"])
            retained.parent.mkdir(exist_ok=True)
            shutil.copyfile(binary, retained)
            require(regular(retained) == expected, "Original test copy differs")
            observed = command(f"test-{index:02d}", [binary, "--test-threads=1"], 360)
            summaries = re.findall(SUMMARY, observed)
            require(len(summaries) == 1 and tuple(map(int, summaries[0])) == (len(names), 0, 0, 0, 0),
                    "Original release roster did not fully pass")
            report["binaries"].append({"target": row["target"], "features": row["features"],
                                      "profile": row["profile"], "binary": expected, "roster": names,
                                      "retained": retained.relative_to(out).as_posix(), "passed": len(names)})
            save()
        doc = command("doctests", [rust / "cargo", "test", "--locked", "--offline", "-p",
                                   "trnm-release-bundle", "--all-features", "--doc"], 180)
        summaries = re.findall(SUMMARY, doc)
        require(len(summaries) == 1 and tuple(map(int, summaries[0][1:])) == (0, 0, 0, 0),
                "Original release doctests did not fully pass")
        report["doctests"] = int(summaries[0][0])
        command("original-clippy", [rust / "cargo-clippy", "clippy", "--locked", "--offline", "-p",
                                    "trnm-release-bundle", "--all-features", "--all-targets",
                                    "--", "-D", "warnings"], 360)
        observer = HERE / "rust_reference.rs"
        observer_before = regular(observer)
        shutil.copyfile(observer, out / "rust_reference.rs")
        shutil.copyfile(corpus, out / "corpus.jsonl")
        require(regular(out / "corpus.jsonl") == regular(corpus), "Corpus copy differs")
        report.update(observer_source=observer_before, corpus=regular(corpus))
        command("observer-format", [rust / "rustfmt", "--edition", "2021", "--check", observer], 30)
        common = ["--edition=2021", "-D", "warnings", "-C", "opt-level=3",
                  "-C", "debug-assertions=yes", "-C", "overflow-checks=yes", "-C", "debuginfo=2",
                  "--crate-name", "trnm_release_transition_observer", str(observer),
                  "-L", "dependency=" + str(libraries), "-L", "native=" + str(native_directory)]
        for name in ("trnm_release_bundle", "serde_json", "hex"):
            paths = [Path(path) for path in chosen[name]["filenames"] if path.endswith(".rlib")]
            require(len(paths) == 1, "Ambiguous original observer dependency")
            common.extend(("--extern", name + "=" + str(libraries / paths[0].name)))
        binary = out / "original-public"
        command("observer-compile", [rust / "rustc", *common, "-o", binary], 180)
        command("observer-clippy", [rust / "clippy-driver", *common, "--emit=metadata",
                                    "-o", out / "observer-clippy.rmeta"], 180)
        report.update(fresh_public_observer_compiled=True, binary=regular(binary))
        save()
        observed = command("observer-execute", [binary], 240, cwd=ROOT, stdin_path=corpus)
        (out / "observations.jsonl").write_bytes(observed)
        inputs = [json.loads(line) for line in corpus.read_bytes().splitlines()]
        observations = [json.loads(line) for line in observed.splitlines()]
        require([row["id"] for row in observations] == [row["id"] for row in inputs], "Public roster differs")
        require(source_map(full) == sources, "Original sources changed")
        for path, expected in artifacts.items():
            require(regular(Path(path)) == expected, "Original dependency changed")
        for name, expected in retained_artifacts.items():
            require(regular(out / name) == expected, "Retained original dependency changed")
        for value in tools.values():
            require(regular(Path(value["path"])) == {key: value[key] for key in ("bytes", "sha256")},
                    "Original compiler changed")
        require(regular(observer) == observer_before and regular(corpus) == report["corpus"],
                "Original observer inputs changed")
        require(regular(provider) == report["provider_environment"], "Original provider input changed")
        report.update(status="PASS", cases=len(observations), observations=regular(out / "observations.jsonl"),
                      passed=sum(row["passed"] for row in report["binaries"]),
                      original_production_bytes_preserved=True, source_after="PASS", artifacts_after="PASS")
        return report
    except BaseException:
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        save()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repository", "target", "full-original", "output", "corpus", "rust-bin", "provider-environment"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = run(args.repository, args.target, args.full_original, args.output, args.corpus,
                 args.rust_bin, args.provider_environment)
    print(json.dumps({key: result[key] for key in ("status", "cases", "passed", "doctests", "seconds")}))
