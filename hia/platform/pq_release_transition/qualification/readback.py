"""Independently reconstruct required retained execution from raw Cargo evidence.

Declared PASS/count fields and optional artifact inventories do not establish a
completed original run. This reader derives every mandatory test, dependency,
stage and emitted byte check from its actual retained inputs.
"""
from pathlib import Path
import json
import re

from hia.platform.pq_release_owner.contract import (
    file_identity, identity, require, require_identity,
)
from hia.platform.pq_release_transition.qualification import original
from hia.tools import ml_dsa_original, qualify_ml_dsa

EMITTER_CASES = (
    ("empty", b"", None, 100), ("short", b"RLSTRN0", None, 100),
    ("long", b"RLSTRN011", None, 100), ("wrong-magic", b"RLSTRN00", None, 100),
    ("invalid-before-capacity", b"wrong", 0, 100),
    ("no-output", b"RLSTRN01", 0, 101), ("prefix-only", b"RLSTRN01", 8, 101),
    ("one-byte-short", b"RLSTRN01", -1, 101),
    ("exact", b"RLSTRN01", None, 0), ("spare-tail", b"RLSTRN01", 16, 0),
)
NORMAL_ROWS = {
    "all-short-metadata-extents": {"cases": 184},
    "noncanonical-typed-metadata": {"cases": 43},
    "copied-metadata-and-independent-message": {},
    "argument-errors-preserve-entire-owner-allocation": {"cases": 8},
    "failed-business-and-real-signatures-preserve-entire-owner": {"cases": 4},
    "verified-result-outlives-authority-metadata-signatures": {},
    "error-display-outlives-error-and-authority": {},
    "independent-owner-concurrency": {"threads": 8, "authorities": 32},
    "ordinary-c11-caller-with-independent-result": {},
    "ordinary-cxx17-header": {},
    "distinct-sealed-images-never-alias-reused-descriptor-names": {},
}
STAGES = ("preflight", "rustc-version", "metadata", "original-build",
          "original-library-build", "list-00", "test-00", "doctests", "original-clippy",
          "observer-format", "observer-compile", "observer-clippy", "observer-execute")
OBSERVER = "hia/platform/pq_release_transition/rust_reference.rs"


def read(root, name):
    # Also rejects duplicate JSON keys and aliased/traversing retained paths.
    try:
        return qualify_ml_dsa.read(Path(root), name)
    except ValueError as error:
        raise ValueError(str(error) + ": " + name) from error


def document(root, name):
    return qualify_ml_dsa.document(read(root, name))


def original_execution(root, source_inputs):
    root = Path(root)
    full = document(root, "full-original/report.json")
    base = root / "original-public"
    proof = document(base, "report.json")
    require(proof["schema"] == "trnm.pq-release-transition-original.v1"
            and proof["status"] == "PASS" and proof["passed"] == 67
            and proof["doctests"] == 0 and proof["cases"] == 8309,
            "Incomplete retained original release run")
    require(proof["environment_guard"] == ml_dsa_original.ENVIRONMENT_GUARD
            and proof["fresh_public_observer_compiled"] is True
            and proof["original_production_bytes_preserved"] is True
            and proof["source_after"] == proof["artifacts_after"] == "PASS"
            and proof["whole_workspace_tests"] is False and proof["fault_injection"] is False,
            "Original release execution boundary differs")
    stages = proof["stages"]
    require([row["name"] for row in stages] == list(STAGES), "Original release stage roster differs")
    stage = {row["name"]: row for row in stages}
    for row in stages:
        name = row["name"]
        require(row == document(base, name + "/receipt.json"), "Original release stage receipt differs")
        require(row["exit_code"] == 0 and row["timed_out"] is False
                and 0 <= row["seconds"] <= row["timeout_seconds"], "Original release stage failed")
        for stream in ("stdout", "stderr"):
            require_identity(base / name / (stream + ".raw"), row[stream])

    repository = Path(proof["repository"])
    cwd = repository / "trillionnium"
    executed = Path(stage["observer-execute"]["argv"][0]).parent
    qualification_root = Path(stage["observer-execute"]["cwd"])
    rust = Path(proof["environment"]["RUSTC"]).parent
    require(all(path.is_absolute() and ".." not in path.parts for path in
                (repository, executed, qualification_root, rust, Path(proof["target"]))),
            "Noncanonical original execution paths")
    require(proof["actual_rust_tools"] == full["actual_rust_tools"]
            == full["actual_rust_tools_after"], "Original compiler identity differs from complete prerequisite")
    env = proof["environment"]
    for key, value in env.items():
        require(full["environment"].get(key) == value, "Original release environment changed: " + key)
    require(env["CARGO_TARGET_DIR"] == proof["target"], "Original release target differs")
    require_identity(base / "provider.env", proof["provider_environment"])
    provider = dict(line.split("=", 1) for line in read(base, "provider.env").decode().splitlines())
    require(len(provider) == 7 and all(env.get(key) == value for key, value in provider.items()),
            "Retained provider inputs differ from execution")
    require_identity(root / "full-original/report.json", proof["full_original_report"])
    original_names = {row["path"] for row in full["source"]} | {
        name for name in source_inputs if name.startswith("trillionnium/crates/trnm-release-bundle/")}
    require(set(proof["original_source"]) == original_names, "Original release source roster differs")
    for name in original_names:
        require(proof["original_source"][name] == source_inputs[name], "Original release source binding differs")
        require_identity(base / "original-source" / name, source_inputs[name])
    require(proof["observer_source"] == source_inputs[OBSERVER], "Original observer source differs")
    require_identity(base / "rust_reference.rs", source_inputs[OBSERVER])
    require_identity(base / "corpus.jsonl", proof["corpus"])
    require_identity(root / "fixtures/corpus.jsonl", proof["corpus"])

    metadata = document(base, "metadata/stdout.raw")
    packages = [row for row in metadata["packages"] if row["name"] == "trnm-release-bundle"]
    require(len(packages) == 1 and packages[0] == proof["package"]
            and packages[0]["manifest_path"] == str(cwd / "crates/trnm-release-bundle/Cargo.toml"),
            "Original release package differs from actual Cargo metadata")
    graph = {}
    for name in ("original-build", "original-library-build"):
        rows = [qualify_ml_dsa.document(line) for line in read(base, name + "/stdout.raw").splitlines()
                if line.startswith(b"{")]
        finished = [row for row in rows if row.get("reason") == "build-finished"]
        require(len(finished) == 1 and finished[0]["success"] is True, "Original release Cargo graph incomplete")
        graph[name] = rows
    all_rows = graph["original-build"] + graph["original-library-build"]
    artifacts = [row for row in all_rows if row.get("reason") == "compiler-artifact"]
    wanted_files = {name for row in artifacts for name in row["filenames"]
                    if Path(name).suffix in (".rlib", ".so")}
    native_files = set()
    for row in all_rows:
        if row.get("reason") != "build-script-executed" or not row["linked_libs"]:
            continue
        paths = {name[7:] for name in row["linked_paths"] if name.startswith("native=")}
        require(len(paths) == 1 and all(name.startswith("native=") for name in row["linked_paths"]),
                "Original native dependency search is ambiguous")
        directory = Path(next(iter(paths)))
        for name in row["linked_libs"]:
            require(name.startswith("static=") and re.fullmatch(r"[a-z0-9]+", name[7:]) is not None,
                    "Original native linkage differs")
            native_files.add(str(directory / ("lib" + name[7:] + ".a")))
    require({Path(name).name for name in native_files} == {"libssl.a", "libcrypto.a", "libsha256.a", "libsha512.a"},
            "Original native archive roster differs")
    require(set(proof["actual_library_inputs"]) == wanted_files | native_files,
            "Original actual dependency roster differs from Cargo graph")
    retained = {}
    for name in sorted(wanted_files | native_files):
        relative = ("dependencies/" if name in wanted_files else "native-dependencies/") + Path(name).name
        expected = proof["actual_library_inputs"][name]
        require(relative not in retained or retained[relative] == expected, "Original dependency basename collision")
        retained[relative] = expected
        require_identity(base / relative, expected)
    require(proof["retained_library_inputs"] == retained, "Original retained dependency roster differs")
    chosen = {}
    for row in graph["original-library-build"]:
        if (row.get("reason") == "compiler-artifact" and row["target"]["name"] in original.CRATES
                and row["target"]["kind"] == ["lib"] and not row["profile"]["test"]):
            name = row["target"]["name"]
            require(name not in chosen or chosen[name] == row, "Ambiguous original library selection")
            chosen[name] = row
    require(set(chosen) == set(original.CRATES) and chosen == proof["selected_artifacts"],
            "Original selected library graph differs")
    bindings = {name: {"package_id": row["package_id"], "target": row["target"],
                      "features": row["features"], "profile": row["profile"],
                      "files": {path: proof["actual_library_inputs"][path] for path in row["filenames"]
                                if Path(path).suffix in (".rlib", ".so")}}
                for name, row in chosen.items()}
    require(bindings == proof["selected_artifact_bindings"], "Original selected artifact binding differs")
    require(proof["public_library_selection_stage"] == "original-library-build"
            and proof["release_test_profile"] == original.RELEASE_TEST_PROFILE,
            "Original release compilation profile differs")
    for name, expected in original.LIBRARY_PROFILES.items():
        require(chosen[name]["profile"] == expected, "Original library profile differs: " + name)
    for name, expected in original.FEATURES.items():
        require(chosen[name]["features"] == expected, "Original library features differ: " + name)
    require(chosen["serde_json"]["features"] == ["default", "std"], "Original JSON features differ")

    tests = [row for row in graph["original-build"] if row.get("reason") == "compiler-artifact"
             and row["package_id"] == packages[0]["id"] and row["executable"] and row["profile"]["test"]]
    require(len(tests) == len(proof["binaries"]) == 1, "Original release test executable roster differs")
    event, binary = tests[0], proof["binaries"][0]
    require(event["target"]["name"] == "trnm_release_bundle" and event["target"]["kind"] == ["lib"]
            and event["target"]["src_path"] == str(cwd / "crates/trnm-release-bundle/src/lib.rs")
            and event["profile"] == binary["profile"] == original.RELEASE_TEST_PROFILE
            and event["features"] == binary["features"] == original.FEATURES["trnm_release_bundle"]
            and event["target"] == binary["target"]
            and binary["retained"] == "retained/00-trnm_release_bundle", "Original test artifact differs")
    require_identity(base / binary["retained"], binary["binary"])
    require(read(base, binary["retained"]).startswith(b"\x7fELF\x02\x01"), "Original test is not retained native ELF")
    listing = read(base, "list-00/stdout.raw")
    names = [line[:-6].decode() for line in listing.splitlines() if line.endswith(b": test")]
    require(len(set(names)) == len(names) == 67 and names == binary["roster"] and binary["passed"] == 67
            and not any(line.endswith(b": benchmark") for line in listing.splitlines()),
            "Original release test listing differs")
    observed = read(base, "test-00/stdout.raw")
    require(re.findall(original.SUMMARY, observed) == [(b"67", b"0", b"0", b"0", b"0")],
            "Original release tests were filtered or not fully executed")
    executed_names = [name.decode() for name in re.findall(rb"^test (.+) \.\.\. ok$", observed, re.MULTILINE)]
    require(executed_names == names, "Original release executed test roster differs")
    require(re.findall(original.SUMMARY, read(base, "doctests/stdout.raw")) == [(b"0",) * 5],
            "Original release doctests differ")

    observer = qualification_root / OBSERVER
    common = ["--edition=2021", "-D", "warnings", "-C", "opt-level=3", "-C", "debug-assertions=yes",
              "-C", "overflow-checks=yes", "-C", "debuginfo=2", "--crate-name", "trnm_release_transition_observer",
              str(observer), "-L", "dependency=" + str(executed / "dependencies"),
              "-L", "native=" + str(executed / "native-dependencies")]
    for name in ("trnm_release_bundle", "serde_json", "hex"):
        paths = [path for path in chosen[name]["filenames"] if path.endswith(".rlib")]
        require(len(paths) == 1, "Original observer rlib is ambiguous")
        common += ["--extern", name + "=" + str(executed / "dependencies" / Path(paths[0]).name)]
    remaining = proof["original_build_budget"]["remaining_before_library_stage"]
    require(proof["original_build_budget"] == {"seconds": 480,
                "stages": ["original-build", "original-library-build"], "remaining_before_library_stage": remaining}
            and 0 < remaining <= 480 - stage["original-build"]["seconds"]
            and stage["original-build"]["seconds"] + stage["original-library-build"]["seconds"] <= 480,
            "Original release shared build budget differs")
    expected_stages = (
        ("preflight", ml_dsa_original.PREFLIGHT_COMMAND, repository, 30),
        ("rustc-version", [rust / "rustc", "--version", "--verbose"], cwd, 30),
        ("metadata", [rust / "cargo", "metadata", "--locked", "--offline", "--all-features", "--format-version=1"], cwd, 180),
        ("original-build", [rust / "cargo", "test", "--locked", "--offline", "-p", "trnm-release-bundle",
                            "--all-features", "--all-targets", "--no-run", "--message-format=json-render-diagnostics"], cwd, 480),
        ("original-library-build", [rust / "cargo", "build", "--locked", "--offline", "-p", "trnm-release-bundle",
                                    "--all-features", "--profile", "test", "--lib", "--message-format=json-render-diagnostics"], cwd, remaining),
        ("list-00", [event["executable"], "--list", "--format=terse"], cwd, 180),
        ("test-00", [event["executable"], "--test-threads=1"], cwd, 360),
        ("doctests", [rust / "cargo", "test", "--locked", "--offline", "-p", "trnm-release-bundle", "--all-features", "--doc"], cwd, 180),
        ("original-clippy", [rust / "cargo-clippy", "clippy", "--locked", "--offline", "-p", "trnm-release-bundle",
                             "--all-features", "--all-targets", "--", "-D", "warnings"], cwd, 360),
        ("observer-format", [rust / "rustfmt", "--edition", "2021", "--check", observer], cwd, 30),
        ("observer-compile", [rust / "rustc", *common, "-o", executed / "original-public"], cwd, 180),
        ("observer-clippy", [rust / "clippy-driver", *common, "--emit=metadata", "-o", executed / "observer-clippy.rmeta"], cwd, 180),
        ("observer-execute", [executed / "original-public"], qualification_root, 240),
    )
    for row, (name, argv, directory, limit) in zip(stages, expected_stages, strict=True):
        require(row["name"] == name and row["argv"] == list(map(str, argv))
                and row["cwd"] == str(directory) and row["timeout_seconds"] == limit,
                "Original release command, flags or limits differ: " + name)
    version = read(base, "rustc-version/stdout.raw").decode()
    require("release: 1.95.0\n" in version and "host: x86_64-unknown-linux-gnu\n" in version,
            "Original release Rust version differs")
    require_identity(base / "original-public", proof["binary"])
    require(read(base, "original-public").startswith(b"\x7fELF\x02\x01"), "Original observer executable is absent")
    require((base / "observer-clippy.rmeta").is_file(), "Original observer Clippy output is absent")
    require(stage["observer-execute"]["stdin"] == proof["corpus"], "Original observer stdin differs")
    require_identity(base / "observations.jsonl", proof["observations"])
    require(proof["observations"] == stage["observer-execute"]["stdout"]
            and len(read(base, "observations.jsonl").splitlines()) == 8309,
            "Original observer raw results differ")
    qualify_ml_dsa.validate_original(full, root / "full-original",
                                    {name: value["sha256"] for name, value in source_inputs.items()})
    return {"status": "PASS", "original_crypto_tests": 343, "original_crypto_doctests": 2,
            "original_release_tests": 67, "original_release_doctests": 0,
            "release_stages": len(STAGES), "retained_libraries": len(retained),
            "release_executables": 1, "fresh_observer_cases": 8309}


def native_controls(root, image):
    root = Path(root)
    emitter = document(root, "emitter-controls/report.json")
    require(emitter["status"] == "PASS" and emitter["controls"] == 10
            and emitter["rows"] == [{"name": name, "status": status, "atomic_refusal_or_exact_output": True}
                                    for name, _, _, status in EMITTER_CASES], "Native emitter control roster differs")
    require(file_identity(root / "native/transition-emitter.so")["sha256"] == emitter["emitter_sha256"],
            "Native emitter image binding differs")
    obj = read(root, "native/transition-owned.o")
    needed = len(obj) + 8
    for name, incoming, _, status in EMITTER_CASES:
        prefix = "emitter-controls/" + name
        require(read(root, prefix + ".input.raw") == (incoming or b"\0"), "Emitter control input differs")
        before = b"\xa5" * (needed + 16) + b"\0"
        require(read(root, prefix + ".output-before.raw") == before, "Emitter original output guard differs")
        expected = before if status else len(obj).to_bytes(8, "little") + obj + before[needed:]
        require(read(root, prefix + ".output-after.raw") == expected, "Emitter refusal/output bytes differ")
        require(read(root, prefix + ".work-after.raw") == b"\x5a" * 64 + b"\0", "Emitter temporary bytes differ")
    native = document(root, "native-public/report.json")
    fixture = document(root, "fixtures/report.json")
    normal = document(root, "normal-controls/report.json")
    require(native["image_sha256"] == normal["image_sha256"] == fixture["native_image_sha256"] == image["sha256"],
            "Native fixture/replay/control image binding differs")
    expected_rows = [{"name": name, "status": "PASS", **details} for name, details in NORMAL_ROWS.items()]
    require(normal["rows"] == expected_rows and normal["controls"] == 11 and normal["status"] == "PASS"
            and normal["owned_handles_remaining"] == 0 and normal["runtime_fault_injection"] is False,
            "Normal native control roster differs")
    stages = normal["stages"]
    require([row["label"] for row in stages] == ["c-compile", "c-execute", "cxx-header", "distinct-loader"]
            and all(row["returncode"] == 0 for row in stages), "Normal caller stage roster differs")
    require(read(root, "normal-controls/c-execute.stdout.raw") == b"C ownership PASS\n"
            and read(root, "normal-controls/distinct-loader.stdout.raw") == b"distinct sealed image loader PASS\n",
            "Normal caller or distinct-loader output differs")
    for row in stages:
        require(not read(root, "normal-controls/" + row["label"] + ".stderr.raw"), "Normal caller diagnostic failure")
    concurrent = document(root, "normal-controls/concurrent.json")
    require(len(concurrent) == 32 and [row["index"] for row in concurrent] == list(range(32))
            and all(row["result"] == concurrent[0]["result"] for row in concurrent),
            "Independent native authority concurrency roster differs")
    observed = [qualify_ml_dsa.document(line) for line in read(root, "native-public/observations.jsonl").splitlines()]
    first = next(row for row in observed if row["id"] == "first-two-key-release")
    require(concurrent[0]["result"] == first, "Concurrent genuine accepted observation differs")
    require(read(root, "normal-controls/caller").startswith(b"\x7fELF\x02\x01"), "Ordinary C caller executable is absent")
    return {"status": "PASS", "emitter_controls": 10, "normal_controls": 11, "concurrent_authorities": 32}


def retained_inventory(root, manifest):
    root = Path(root)
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*")
              if path.is_file() and path != root / "report.json"
              and "target" not in path.relative_to(root).parts}
    require(type(manifest) is dict and set(manifest) == actual, "Complete retained file inventory differs")
    for name, expected in manifest.items():
        qualify_ml_dsa.relative(name)
        require_identity(root / name, expected)
