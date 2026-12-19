"""Independently reconstruct required retained execution from raw Cargo evidence.

Declared PASS/count fields and optional artifact inventories do not establish a
completed original run. This reader derives every mandatory test, dependency,
stage and emitted byte check from its actual retained inputs.
"""
from pathlib import Path
import ast
import json
import re
import struct

from hia.platform.pq_release_owner.contract import (
    file_identity, identity, require, require_identity,
)
from hia.platform.pq_release_rotation.qualification import original
from hia.tools import ml_dsa_original, qualify_ml_dsa

EMITTER_CASES = (
    ("empty", b"", None, 100), ("short", b"RLROT00", None, 100),
    ("long", b"RLROT0011", None, 100), ("wrong-magic", b"RLROT000", None, 100),
    ("invalid-before-capacity", b"wrong", 0, 100),
    ("no-output", b"RLROT001", 0, 101), ("prefix-only", b"RLROT001", 8, 101),
    ("one-byte-short", b"RLROT001", -1, 101),
    ("exact", b"RLROT001", None, 0), ("spare-tail", b"RLROT001", 16, 0),
)
NORMAL_ROWS = {
    "ordinary-sysv-event-result-layout": {"event_bytes": 56, "signature_bytes": 48, "result_bytes": 16, "view_bytes": 16},
    "argument-refusals-preserve-entire-owned-state": {"cases": 10},
    "wrong-live-handle-kind-is-not-consumed": {},
    "all-functional-refusals-preserve-wrapper-inner-root-and-map": {"cases": 48},
    "typed-event-refusal-and-count-before-bootstrap": {"malformed_events": 3, "excessive_events": 8193},
    "error-text-outlives-its-owned-error": {},
    "independent-owner-concurrency": {"threads": 8, "authorities": 32},
    "ordinary-c11-rotation-recovery-and-independent-checkpoint": {},
    "recovered-owner-outlives-all-event-inputs": {},
    "checkpoint-and-error-text-outlive-authorities": {},
    "ordinary-cxx17-header": {},
    "distinct-sealed-images-retain-descriptor-lifetimes": {},
}
STAGES = ("preflight", "rustc-version", "metadata", "original-build",
          "original-library-build", "list-00", "test-00", "doctests", "original-clippy",
          "observer-format", "observer-compile", "observer-clippy", "observer-execute")
OBSERVER = "hia/platform/pq_release_rotation/rust_reference.rs"
SOURCE_CONTROL_NAMES = (
    "image", "object", "missing-row", "reordered-history", "changed-checkpoint",
    "changed-version", "changed-current-content",
    "coincidentally-wrong-new-unknown-before-old-equation",
    "coincidentally-wrong-retired-capacity-rejects-one-more-before-signatures",
    "coincidentally-wrong-event-capacity-before-clock-and-invalid-next-root",
    "coincidentally-wrong-recovery-8193-before-bootstrap-and-pin",
    "truncated-natural-recovery-history", "absolute-memory-ds", "absolute-memory-plain",
)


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
    require(proof["schema"] == "trnm.pq-release-rotation-original.v1"
            and proof["status"] == "PASS" and proof["passed"] == 67
            and proof["doctests"] == 0 and proof["cases"] == 8266,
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
              "-C", "overflow-checks=yes", "-C", "debuginfo=2", "--crate-name", "trnm_release_rotation_observer",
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
            and len(read(base, "observations.jsonl").splitlines()) == 8266,
            "Original observer raw results differ")
    qualify_ml_dsa.validate_original(full, root / "full-original",
                                    {name: value["sha256"] for name, value in source_inputs.items()})
    return {"status": "PASS", "original_crypto_tests": 343, "original_crypto_doctests": 2,
            "original_release_tests": 67, "original_release_doctests": 0,
            "release_stages": len(STAGES), "retained_libraries": len(retained),
            "release_executables": 1, "fresh_observer_cases": 8266}


def rows(root, name):
    return [qualify_ml_dsa.document(line) for line in read(root, name).splitlines()]


def outer_execution(root):
    """Require actual fixture/replay/control command execution, not just reports."""
    from hia.platform.pq_release_rotation import contract
    root = Path(root)
    proof = document(root, "report.json")
    reused = proof["full_original"]["source_bound_reused"]
    require(type(reused) is bool, "Crypto prerequisite reuse mode differs")
    labels = ["preflight"] + ([] if reused else ["full-original-command"]) + ["fixture-command"]
    require([row["label"] for row in proof["stages"]] == labels, "Outer sequential stage roster differs")
    require(proof["parallel_outcomes"] == {name: {"status": "PASS"}
            for name in ("original-public", "native-public", "normal-controls")},
            "Outer complete parallel execution roster differs")
    fixture = document(root, "fixture-command/receipt.json")
    repository = Path(fixture["cwd"])
    executed = Path(fixture["argv"][-1]).parent
    here = repository / "hia/platform/pq_release_rotation"
    python = fixture["argv"][0]
    require(repository.is_absolute() and executed.is_absolute() and Path(python).is_absolute()
            and Path(python).name.startswith("python3"), "Outer execution paths differ")
    image, corpus = executed / "native/pq-release-rotation.so", executed / "fixtures/corpus.jsonl"
    expected = {
        "preflight": (ml_dsa_original.PREFLIGHT_COMMAND, 30),
        "fixture-command": ([python, "-I", "-S", "-B", here / "qualification/cases.py", "--image", image,
                             "--output", executed / "fixtures"], contract.LIMITS["fixture_wall_seconds"]),
        "native-public-command": ([python, "-I", "-S", "-B", here / "qualification/native_cases.py",
                "--image", image, "--corpus", corpus, "--output", executed / "native-public"],
                contract.LIMITS["native_replay_wall_seconds"]),
        "normal-controls-command": ([python, "-I", "-S", "-B", here / "qualification/controls.py",
                "--image", image, "--corpus", corpus, "--output", executed / "normal-controls"], 240),
    }
    if not reused:
        fresh = document(root, "full-original-command/receipt.json")
        full = document(root, "full-original/report.json")
        rust = Path(full["environment"]["RUSTC"]).parent
        provider = Path(fresh["argv"][-1])
        require(provider.is_absolute(), "Original provider argument is not absolute")
        expected["full-original-command"] = ([python, "-B", "-m", "hia.tools.ml_dsa_original",
            "--repository", repository, "--output", executed / "full-original", "--rust-bin", rust,
            "--provider-environment", provider], 1200)
    recorded = {}
    for name, (argv, limit) in expected.items():
        stage = document(root, name + "/receipt.json")
        require(stage["label"] == name and stage["argv"] == list(map(str, argv))
                and stage["cwd"] == str(repository) and stage["timeout_seconds"] == limit,
                "Outer command or budget differs: " + name)
        require(stage["exit_code"] == 0 and stage["timed_out"] is False and 0 <= stage["seconds"] <= limit,
                "Outer execution failed: " + name)
        for stream in ("stdout", "stderr"):
            require_identity(root / name / (stream + ".raw"), stage[stream])
        require(not read(root, name + "/stderr.raw"), "Outer execution emitted diagnostics: " + name)
        recorded[name] = stage
    require([recorded[name] for name in labels] == proof["stages"], "Outer declared stage receipts differ")
    preflight = document(root, "preflight/stdout.raw")
    require(preflight["result"] == "PASS" and preflight["mode"] == "--audit"
            and preflight["project"] == "trillionnium-chain" and preflight["packages"] == 28
            and preflight["remote_policy_mutated"] is False, "Outer project preflight differs")
    for name, inner in (("native-public-command", "native-public"), ("normal-controls-command", "normal-controls")):
        require(document(root, name + "/stdout.raw") == document(root, inner + "/report.json"),
                "Outer observed result differs from retained execution: " + name)
    progress = rows(root, "fixture-command/stdout.raw")
    require(len(progress) == 13 and progress[-1] == document(root, "fixtures/report.json"),
            "Outer complete fixture output differs")
    for row, count in zip(progress[:5], range(800, 4001, 800), strict=True):
        require(set(row) == {"retired_keys", "seconds"} and row["retired_keys"] == count
                and 0 < row["seconds"] <= recorded["fixture-command"]["seconds"], "Outer retirement progress differs")
    for row, count in zip(progress[5:-1], range(1076, 7221, 1024), strict=True):
        require(set(row) == {"accepted_events", "seconds"} and row["accepted_events"] == count
                and 0 < row["seconds"] <= recorded["fixture-command"]["seconds"], "Outer accepted-event progress differs")
    if not reused:
        full = document(root, "full-original/report.json")
        actual = rows(root, "full-original-command/stdout.raw")
        final = {key: value for key, value in full.items()
                 if key not in ("tests", "stages", "source", "traceback", "environment", "adapter_graph")}
        wanted = [{"label": row["label"], "exit_code": row["exit_code"], "seconds": row["seconds"],
                   "stdout_bytes": row["stdout"]["bytes"], "stderr_bytes": row["stderr"]["bytes"]}
                  for row in full["stages"]]
        require(actual == wanted + [final], "Outer complete original crypto execution output differs")
    return {"status": "PASS", "recorded_commands": len(expected), "full_crypto_source_bound_reuse": reused,
            "fresh_fixture_native_replay_and_normal_controls": True}


def source_controls(root):
    from hia.platform.pq_release_owner.contract import PINS as initial_pins
    root = Path(root)
    proof = document(root, "source-integrity-controls/report.json")
    pins = document(root, "source/hia/platform/pq_release_rotation/source-pins.json")
    expected = list(SOURCE_CONTROL_NAMES) + ["source:" + name for name in pins]
    require(proof["status"] == "PASS" and proof["names"] == expected and proof["controls"] == len(expected)
            and len(expected) == len(set(expected)) and proof["runtime_fault_injection"] is False,
            "Complete source/comparison control roster differs")
    image = read(root, "native/pq-release-rotation.so")
    require(read(root, "source-integrity-controls/changed-image.bin") == image[:-1] + bytes([image[-1] ^ 1]),
            "Retained native image mutation differs")
    require(read(root, "source-integrity-controls/changed-object.bin") == read(root, "native/rotation-owned.o") + b"\0",
            "Retained native object mutation differs")
    frozen = document(root, "source/hia/platform/pq_release_transition/source-pins.json")
    baseline = {**initial_pins, **frozen, **pins}
    directory = root / "source-integrity-controls/changed-source"
    require({path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file()} == set(baseline),
            "Complete source control baseline roster differs")
    for name, expected_sha in baseline.items():
        require(identity(read(root, "source-integrity-controls/changed-source/" + name))["sha256"] == expected_sha,
                "Source control did not restore its exact baseline")
    return {"status": "PASS", "controls": len(expected)}


def native_controls(root, image):
    root = Path(root)
    emitter = document(root, "emitter-controls/report.json")
    require(emitter["status"] == "PASS" and emitter["controls"] == 10
            and emitter["rows"] == [{"name": name, "status": status, "atomic_refusal_or_exact_output": True}
                                    for name, _, _, status in EMITTER_CASES], "Native emitter control roster differs")
    require(file_identity(root / "native/rotation-emitter.so")["sha256"] == emitter["emitter_sha256"],
            "Native emitter image binding differs")
    obj = read(root, "native/rotation-owned.o")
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
    require(normal["rows"] == expected_rows and normal["controls"] == 12 and normal["status"] == "PASS"
            and normal["owned_handles_remaining"] == 0 and normal["runtime_fault_injection"] is False,
            "Normal native control roster differs")
    stages = normal["stages"]
    require([row["label"] for row in stages] == ["c-compile", "c-execute", "cxx-header", "distinct-loader"],
            "Normal caller stage roster differs")
    for row in stages:
        name = row["label"]
        require(row == document(root, "normal-controls/" + name + ".receipt.json"), "Normal caller receipt differs")
        require(row["returncode"] == 0 and row["timeout_seconds"] == 120
                and 0 <= row["seconds"] <= 120, "Normal caller stage failed")
        for stream in ("stdout", "stderr"):
            require_identity(root / "normal-controls" / (name + "." + stream + ".raw"), row[stream])
        require(not read(root, "normal-controls/" + name + ".stderr.raw"), "Normal caller diagnostic failure")
    require(read(root, "normal-controls/c-execute.stdout.raw") == b"C rotation and recovery ownership PASS\n"
            and read(root, "normal-controls/distinct-loader.stdout.raw") == b"distinct sealed rotation loader PASS\n",
            "Normal caller or distinct-loader output differs")
    compile_stage, execute_stage, cpp_stage, loader_stage = stages
    repository = Path(compile_stage["cwd"])
    executed = Path(execute_stage["argv"][0]).parent
    image_path = executed.parent / "native/pq-release-rotation.so"
    here = repository / "hia/platform/pq_release_rotation"
    python = loader_stage["argv"][0]
    require(repository.is_absolute() and executed.is_absolute() and Path(python).is_absolute()
            and Path(python).name.startswith("python3"), "Normal caller paths differ")
    expected_commands = (
        ["/usr/bin/cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-I", here,
         executed / "caller.c", image_path, "-Wl,-rpath," + str(image_path.parent), "-o", executed / "caller"],
        [executed / "caller", executed / "c-fixture.bin"],
        ["/usr/bin/c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", here, executed / "caller.cpp"],
        [python, "-I", "-S", "-B", executed / "loader.py", repository, image_path.parent / "rotation-emitter.so", image_path],
    )
    for stage, expected in zip(stages, expected_commands, strict=True):
        require(stage["cwd"] == str(repository) and stage["argv"] == list(map(str, expected)),
                "Normal caller command differs: " + stage["label"])
    require(read(root, "normal-controls/caller").startswith(b"\x7fELF\x02\x01"), "Ordinary C caller executable is absent")
    source = "source/hia/platform/pq_release_rotation/qualification/"
    require(read(root, "normal-controls/caller.c") == read(root, source + "consumer.c"), "Actual C caller source differs")
    parsed = ast.parse(read(root, source + "controls.py"))
    constants = {}
    for statement in ast.walk(parsed):
        if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name) and statement.targets[0].id in ("cpp", "loader")
                and isinstance(statement.value, ast.Constant)):
            name = statement.targets[0].id
            require(name not in constants and isinstance(statement.value.value, str), "Ambiguous actual caller source")
            constants[name] = statement.value.value
    require(set(constants) == {"cpp", "loader"}
            and read(root, "normal-controls/caller.cpp") == constants["cpp"].encode()
            and read(root, "normal-controls/loader.py") == constants["loader"].encode(), "Actual C++ or loader source differs")

    inputs = rows(root, "fixtures/corpus.jsonl")
    functional = inputs[:64]
    require(len(functional) == 64 and inputs[64]["id"] == "complete-retired-key-history", "Functional case frontier differs")
    failures = [row for row in functional if row.get("expected_error") is not None]
    refusals = document(root, "normal-controls/refusals.json")
    require(len(refusals) == len(failures) == 48 and [row["id"] for row in refusals] == [row["id"] for row in failures],
            "Complete refusal-state roster differs")
    wanted = {str(index).zfill(2) + "." + kind + ".raw" for index in range(48) for kind in ("before", "after")}
    require({path.name for path in (root / "normal-controls/refusal-state").iterdir()} == wanted,
            "Complete refusal-state byte inventory differs")
    for index, (case, observed) in enumerate(zip(failures, refusals, strict=True)):
        require(observed["error"] == case["expected_error"], "Refusal-state error binding differs")
        prefix = "normal-controls/refusal-state/" + str(index).zfill(2)
        before = read(root, prefix + ".before.raw")
        after = read(root, prefix + ".after.raw")
        require(len(before) > 131136 + 164352 + 256 + 256 + 3328 and before == after,
                "Complete refused native owner bytes changed")
        require(observed["before"] == identity(before) == observed["after"] == identity(after),
                "Refusal-state raw identity differs")
    concurrent = document(root, "normal-controls/concurrent.json")
    require(len(concurrent) == 32 and [row["index"] for row in concurrent] == list(range(32))
            and all(row["result"] == concurrent[0]["result"] for row in concurrent),
            "Independent native authority concurrency roster differs")
    observations = {row["id"]: row for row in rows(root, "native-public/observations.jsonl")}
    rotated = observations["same-global-keys-may-move-roles"]
    require(concurrent[0]["result"] == rotated, "Concurrent genuine accepted observation differs")
    cases = {row["id"]: row for row in functional}
    initial, publication, rotation = (cases[name] for name in
        ("functional-initial", "before-role-move-release", "same-global-keys-may-move-roles"))
    from hia.platform.pq_release_transition.qualification.api import metadata_wire
    def signature_frame(values):
        return struct.pack("<Q", len(values)) + b"".join(
            bytes.fromhex(value["key_id"]) + bytes.fromhex(value["signature"]) for value in values)
    initial_bytes, next_bytes = bytes.fromhex(initial["root"]), bytes.fromhex(rotation["root"])
    expected_fixture = (struct.pack("<Q", len(initial_bytes)) + initial_bytes + bytes.fromhex(initial["pin"])
        + metadata_wire(publication["metadata"]) + signature_frame(publication["signatures"])
        + struct.pack("<Q", len(next_bytes)) + next_bytes
        + signature_frame(rotation["old_signatures"]) + signature_frame(rotation["new_signatures"])
        + bytes.fromhex(rotated["state"]["checkpoint"]) + bytes.fromhex(rotated["state"]["root_digest"])
        + bytes.fromhex(publication["metadata"]["content"]))
    require(read(root, "normal-controls/c-fixture.bin") == expected_fixture, "Actual C caller input differs")
    return {"status": "PASS", "emitter_controls": 10, "normal_controls": 12,
            "concurrent_authorities": 32, "complete_atomic_refusals": 48}


def corpus_execution(root, image):
    from hia.platform.pq_release_rotation import contract
    root = Path(root)
    fixture = document(root, "fixtures/report.json")
    native = document(root, "native-public/report.json")
    require(fixture["status"] == "PASS" and fixture["full_history"] is True
            and fixture["counts"] == contract.COUNTS and fixture["public_keys"] == 4201
            and fixture["private_state_injected"] is False and fixture["owned_handles_remaining"] == 0
            and fixture["independent_native_signing_threads"] == 8
            and fixture["development_only_until_independent_original_comparison"] is True,
            "Complete actual rotation fixture differs")
    require(native["status"] == "PASS" and native["cases"] == 8266 and native["owned_handles_remaining"] == 0
            and native["image_sha256"] == fixture["native_image_sha256"] == image["sha256"],
            "Complete independent native replay differs")
    require(0 < fixture["seconds"] <= contract.LIMITS["fixture_wall_seconds"]
            and 0 < native["seconds"] <= contract.LIMITS["native_replay_wall_seconds"], "Native corpus budget exceeded")
    public = rows(root, "fixtures/public-keys.jsonl")
    require(len(public) == 4201 and len({row["key_id"] for row in public}) == 4201,
            "Complete genuine public-key roster differs")
    inputs = rows(root, "fixtures/corpus.jsonl")
    original_rows = rows(root, "original-public/observations.jsonl")
    native_rows = rows(root, "native-public/observations.jsonl")
    comparison = contract.compare(original_rows, native_rows, inputs)
    require(document(root, "comparison.json") == comparison, "Retained complete comparison differs")
    return comparison


def retained_inventory(root, manifest):
    root = Path(root)
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*")
              if path.is_file() and path != root / "report.json"
              and "target" not in path.relative_to(root).parts}
    require(type(manifest) is dict and set(manifest) == actual, "Complete retained file inventory differs")
    for name, expected in manifest.items():
        qualify_ml_dsa.relative(name)
        require_identity(root / name, expected)

