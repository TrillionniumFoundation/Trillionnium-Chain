"""Source-bound v3 UTF-8 ownership, original errors, and unchanged JSON consumers."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time

from hia.platform.worker_journal_ingress_snapshot_v3 import build, contract, derive_rust
from hia.platform.worker_journal_ingress_snapshot_v2 import qualify_rust as previous
from hia.platform.worker_journal_ingress_snapshot import original
from hia.platform.worker_journal_ingress_decode import original as ingress_original
from hia.tests.original_locked_graph import project_original_lock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
save, Commands = previous.save, previous.Commands
LIBRARY_SHA256 = "2759d68403c83b2c5ba863016d850664d8c76d0cb8fb27f3ed0799b5a2608201"
RUST = tuple(HERE / name for name in (
    "rust_boundary.rs", "utf8_error.rs", "rust_regression_tests.rs", "rust_utf8_tests.rs",
))
SERDE = HERE.parent / "worker_journal_ingress_snapshot_v2/serde_error.rs"
TESTS = ["regression::" + name for name in (
    "complete_original_serde_errors_from_live_native_failures",
    "genuine_errors_survive_source_removal_native_release_and_reuse",
    "safe_parallel_reads_share_the_native_cache_gate",
    "snapshot_borrows_and_copied_metadata_digest_survive_source_change",
)] + ["tests::" + name for name in (
    "actual_utf8_owner_survives_source_unlink_and_errors_survive_release_reuse",
    "admitted_maximum_raw_history_and_original_failure_precedence_remain_intact",
    "original_utf8_widths_offsets_and_chunk_boundaries_match_owned_errors",
)]


def checked_sources(compiler):
    contract.require((HERE / "rust_boundary.rs").read_bytes() == derive_rust.generate(),
                     "V3 safe Rust boundary differs from the checked frozen-v2 extension")
    proof = json.loads((HERE / "regression-source.json").read_bytes())
    raw = (ROOT / proof["source"]).read_bytes()
    contract.require(contract.digest(raw) == proof["source_sha256"], "Frozen v2 regression source differs")
    pattern = rb"(?ms)^#\[test\]\nfn raw_utf8_and_reader_refusals_remain_explicitly_unmapped\(\) \{.*?^\}\n"
    selected = re.findall(pattern, raw)
    contract.require(len(selected) == 1 and contract.digest(selected[0]) == proof["removed_declaration_sha256"],
                     "The single v2-only unmapped-UTF8 declaration differs")
    expected = raw.replace(selected[0], b"")
    completed = subprocess.run([compiler.parent / "rustfmt", "--edition=2021", "--emit=stdout",
                                "--config", "skip_children=true"], input=expected, capture_output=True, timeout=30)
    contract.require(completed.returncode == 0 and not completed.stderr
                     and completed.stdout == (HERE / "rust_regression_tests.rs").read_bytes(),
                     "Four applicable regression bodies differ from frozen v2")
    return proof


def original_inputs(native):
    """Bind reused reference libraries to their actual source and complete lock.

    Reusing the original Rust dependency build is separate from native v3 source
    qualification. A prior whole-native receipt is never promoted to new source.
    """
    folder = native / "original"
    project = folder / "project"
    proof = json.loads((folder / "receipt.json").read_bytes())
    driver, journal, types, declarations = original.fixture_source()
    graph = original.graph
    lock = project_original_lock((ROOT / "trillionnium/Cargo.lock").read_bytes(), graph.LOCK_SHA256,
                                 original.NAME, graph.PACKAGES,
                                 inactive_edges=(("hashbrown 0.16.1", "foldhash 0.2.0"),))
    contract.require(proof["status"] == "PASS" and proof["original_operation_bodies_unchanged"]
                     and proof["original_journal_sha256"] == graph.ORIGINAL_SHA256
                     and proof["original_main_sha256"] == graph.MAIN_SHA256
                     and proof["full_lock_sha256"] == graph.LOCK_SHA256
                     and proof["projected_lock_sha256"] == contract.digest(lock)
                     and proof["declarations"] == declarations
                     and (project / "Cargo.toml").read_text() == graph.MANIFEST.replace(graph.NAME, original.NAME)
                     and (project / "Cargo.lock").read_bytes() == lock
                     and (project / "src/main.rs").read_bytes() == driver
                     and (project / "src/worker_journal.rs").read_bytes() == journal
                     and (folder / "OriginalTypes.rs").read_bytes() == types,
                     "Original reference inputs differ from the actual active locked source")
    contract.require(proof["driver"] == build.identity(project / "src/main.rs")
                     and proof["projected_journal"] == build.identity(project / "src/worker_journal.rs")
                     and proof["artifact"] == build.identity(project / "target/release" / original.NAME),
                     "Original reference receipt differs from its retained actual artifact")
    metadata = json.loads((folder / "metadata.stdout.raw").read_bytes())
    packages = {row["id"]: row for row in metadata["packages"]}
    features = {packages[row["id"]]["name"]: row["features"] for row in metadata["resolve"]["nodes"]}
    contract.require(features == proof["features"]
                     and len(metadata["resolve"]["nodes"]) == len(packages)
                     and all(set(row["dependencies"]) <= set(packages) for row in metadata["resolve"]["nodes"]),
                     "Actual original complete feature/resolve graph differs")
    compiler = Path(proof["tools"]["rustc"]["path"])
    contract.require(build.identity(compiler) == {key: proof["tools"]["rustc"][key]
                     for key in ("bytes", "sha256")}, "Actual original Rust compiler changed")
    libraries = project / "target/release/deps"
    paths = [compiler, compiler.parent / "clippy-driver", compiler.parent / "rustfmt",
             folder / "receipt.json", folder / "metadata.stdout.raw", folder / "OriginalTypes.rs",
             project / "Cargo.toml", project / "Cargo.lock", project / "src/main.rs",
             project / "src/worker_journal.rs", project / "target/release" / original.NAME,
             *libraries.glob("*.rlib"), *libraries.glob("*.so")]
    return proof, compiler, libraries, {str(path): build.identity(path) for path in paths}, journal


def ownership_controls(commands, output, compiler, library):
    folder = output / "ownership"
    folder.mkdir()
    prefix = '#[path=' + json.dumps(str(HERE / "rust_boundary.rs")) + ']\npub mod rust_boundary;\n'
    failure = ('let mut failure=match rust_boundary::read(std::path::Path::new("unused")).unwrap(){'
               'rust_boundary::ReadOutcome::Rejected(value)=>value,_=>return};')
    snapshot = ('let mut owner=match rust_boundary::read(std::path::Path::new("unused")).unwrap(){'
                'rust_boundary::ReadOutcome::Snapshot(value)=>value,_=>return};')
    cases = {}
    for kind, method, token in (("diagnostic", "diagnostic", "BorrowedDiagnostic"),
                               ("utf8", "utf8_failure", "BorrowedUtf8Failure")):
        loan = failure + 'let loan=failure.' + method + '().unwrap();'
        cases[kind + "_drop"] = (loan + 'drop(failure);let _=loan.bytes();', "E0505")
        cases[kind + "_release"] = (loan + 'let _=failure.try_release();let _=loan.bytes();', "E0502")
        cases[kind + "_send"] = (loan + 'std::thread::scope(|scope|{scope.spawn(move||drop(loan));});', "E0277")
        cases[kind + "_clone"] = (loan + 'let _=loan.clone();', "E0599")
        cases[kind + "_forge"] = (loan + 'let _=rust_boundary::' + token + '{..loan};', "E0451")
    cases.update({
        "utf8_bytes_release": (failure + 'let bytes=failure.utf8_failure().unwrap().bytes().unwrap();'
                               'let _=failure.try_release();let _=bytes.len();', "E0502"),
        "snapshot_release": (snapshot + 'let record=owner.record(0).unwrap();let _=owner.try_release();'
                             'let _=record.encoded;', "E0502"),
        "snapshot_sync": (snapshot + 'fn require_sync<T:Sync>(_:&T){}require_sync(&owner);', "E0277"),
        "snapshot_forge": ('let _=rust_boundary::Snapshot{token:None,_thread_affine:Default::default()};', "E0451"),
    })
    result = []
    for name, (body, code) in cases.items():
        source = folder / (name + ".rs")
        source.write_text(prefix + 'pub fn ownership_control(){' + body + '}\n')
        target = folder / (name + ".rmeta")
        _, stderr = commands.run(name, [compiler, "--edition=2021", "--crate-type=lib", "--emit=metadata",
                                        source, "-o", target], success=False)
        contract.require(("error[" + code + "]").encode() in stderr and not target.exists(),
                         "Ownership control failed for an unrelated reason: " + name)
        result.append({"name": name, "expected_error": code, "source": build.identity(source),
                       "native_operation_executed": False, "refused": True})
    symbol = b"trnm_worker_journal_ingress_snapshot_rust_gate_v3"
    duplicate = folder / "duplicate_modules.rs"
    duplicate.write_text(prefix.replace("rust_boundary;", "first;")
                         + prefix.replace("rust_boundary;", "second;")
                         + 'pub fn call(path:&std::path::Path){let _=first::read(path);let _=second::read(path);}\n')
    target = folder / "duplicate_modules.o"
    _, stderr = commands.run("duplicate-modules", [compiler, "--edition=2021", "--crate-type=lib",
                                  "--emit=obj", duplicate, "-o", target], success=False)
    contract.require(symbol in stderr and b"already defined" in stderr and not target.exists(),
                     "Independent v3 module owners were not refused")
    result.append({"name": "duplicate_modules", "expected_symbol": symbol.decode(),
                   "source": build.identity(duplicate), "native_operation_executed": False, "refused": True})
    crates = []
    for name in ("owner_first", "owner_second"):
        source = folder / (name + ".rs")
        source.write_text(prefix)
        crate = folder / ("lib" + name + ".rlib")
        commands.run(name + "-compile", [compiler, "--edition=2021", "--crate-type=rlib",
                     "--crate-name", name, source, "-o", crate])
        crates += ["--extern", name + "=" + str(crate)]
    duplicate = folder / "duplicate_crates.rs"
    duplicate.write_text('fn main(){let path=std::path::Path::new("unused");'
        'let _=owner_first::rust_boundary::read(path);let _=owner_second::rust_boundary::read(path);}\n')
    target = folder / "duplicate-crates"
    _, stderr = commands.run("duplicate-crates-link", [compiler, "--edition=2021", *crates, duplicate,
                              "-C", "link-arg=" + str(library), "-o", target], success=False)
    contract.require(symbol in stderr and (b"duplicate symbol" in stderr or b"multiple definition" in stderr)
                     and not target.exists(), "Independent v3 crate owners were not refused at final link")
    result.append({"name": "duplicate_crates", "expected_symbol": symbol.decode(),
                   "source": build.identity(duplicate), "native_operation_executed": False, "refused": True})
    contract.require(len(result) == 16, "V3 ownership-control roster differs")
    return result


def c_consumers(commands, output, library):
    folder = output / "c-consumers"
    folder.mkdir()
    result = []
    for language, compiler, standard in (("c", "/usr/bin/cc", "c11"), ("cxx", "/usr/bin/c++", "c++17")):
        for optimization in ("O0", "O2"):
            name = language + "-" + optimization
            executable = folder / name
            commands.run(name + "-compile", [compiler, "-x", "c++" if language == "cxx" else "c",
                         "-std=" + standard, "-" + optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                         HERE / "caller.c", "-x", "none", library, "-Wl,-z,relro,-z,now,-z,noexecstack",
                         "-o", executable])
            path = folder / (name + ".jsonl")
            raw = b"{}\n\xe2\x82\n"
            path.write_bytes(raw)
            path.chmod(0o600)
            (folder / (name + ".input.raw")).write_bytes(raw)
            stdout, stderr = commands.run(name + "-execute", [executable, path])
            contract.require(stdout == b"snapshot-v3 same-read UTF-8 consumer PASS\n" and not stderr
                             and not path.exists(), "Ordinary C/C++ UTF-8 consumer differed")
            result.append({"language": standard, "optimization": optimization,
                           "compiler": build.identity(compiler), "executable": build.identity(executable)})
    return result


def rust_consumers(commands, output, library, compiler, libraries, journal, frozen):
    versions, stderr = commands.run("rustc-version", [compiler, "--version", "--verbose"])
    contract.require(versions.startswith(b"rustc 1.95.0 ")
                     and b"host: x86_64-unknown-linux-gnu\n" in versions and not stderr,
                     "Require pinned GNU Rust compiler")
    regression_source = checked_sources(compiler)
    declaration = ingress_original.declarations(ingress_original.MAIN.read_bytes())
    (output / "worker_journal.rs").write_bytes(journal)
    source = output / "consumer.rs"
    source.write_bytes(b'#![deny(warnings)]\nuse serde::{Deserialize, Serialize};\n' + declaration
        + b'\n#[allow(dead_code, unused_imports)]\n#[allow(clippy::all)]\nmod worker_journal;\n'
        + ''.join('#[path=' + json.dumps(str(path)) + ']\n' + visibility + 'mod ' + name + ';\n'
                  for path, visibility, name in ((RUST[0], 'pub ', 'rust_boundary'),
                      (RUST[1], 'pub ', 'utf8_error'), (SERDE, 'pub ', 'serde_error'),
                      (RUST[2], '', 'regression'), (RUST[3], '', 'tests'))).encode())
    externs = []
    for name in ("anyhow", "serde", "serde_json", "rustix", "sha2"):
        matches = list(libraries.glob("lib" + name + "-*.rlib"))
        contract.require(len(matches) == 1, "Ambiguous actual locked Rust dependency: " + name)
        externs += ["--extern", name + "=" + str(matches[0])]
    common = ["--edition=2021", "--test", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
              "--check-cfg=cfg(test)", "-L", "dependency=" + str(libraries), *externs, source]
    executable = output / "consumer-tests"
    commands.run("rust-consumer-build", [compiler, *common, "-Copt-level=1", "-Cdebuginfo=0",
                 "-C", "link-arg=" + str(library), "-C", "link-arg=-Wl,-z,relro,-z,now,-z,noexecstack",
                 "-o", executable])
    listing, stderr = commands.run("rust-consumer-list", [executable, "--list", "--format=terse"])
    contract.require(not stderr and sorted(listing.decode().splitlines()) == sorted(name + ": test" for name in TESTS),
                     "V3 Rust test roster differs")
    corpus = previous.corpus(output / "corpus.jsonl")
    # This reused corpus supplies the unchanged JSON comparison, while the
    # three new actual-UTF8 methods below own all UTF8 pairs and capacity cases.
    corpus["scope"] = "unchanged JSON diagnostics only; UTF8 cases are independently executed"
    observations = output / "observations"
    observations.mkdir()
    env = dict(os.environ, RUST_BACKTRACE="0", RUST_LIB_BACKTRACE="0",
               TRNM_INGRESS_BOUNDARY_CORPUS=str(output / "corpus.jsonl"),
               TRNM_INGRESS_BOUNDARY_OBSERVATIONS=str(observations))
    for path in (executable, source, output / "worker_journal.rs", output / "corpus.jsonl"):
        frozen[str(path)] = build.identity(path)
    save(output / "runtime-inputs-before.json", frozen)
    execution, stderr = commands.run("rust-consumer-execute", [executable, "--test-threads=1", "--nocapture"], env=env)
    contract.require(not stderr and b"7 passed; 0 failed; 0 ignored" in execution,
                     "V3 Rust suite did not complete all seven actual methods")
    commands.run("strict-clippy", [compiler.parent / "clippy-driver", *common, "--emit=metadata",
                 "-Dclippy::all", "-o", output / "consumer.rmeta"])
    commands.run("rustfmt", [compiler.parent / "rustfmt", "--edition=2021", "--check",
                 "--config", "skip_children=true", *RUST])
    pairs = json.loads((observations / "pairs/observations.json").read_bytes())
    lifetime = json.loads((observations / "lifetime/observations.json").read_bytes())
    utf8_pairs = json.loads((observations / "utf8_pairs/observations.json").read_bytes())
    utf8_lifetime = json.loads((observations / "utf8_lifetime/observations.json").read_bytes())
    utf8_capacity = json.loads((observations / "utf8_capacity/observations.json").read_bytes())
    contract.require(pairs["pairs"] + pairs["successes"] == corpus["cases"]
                     and len(lifetime["cases"]) == 5
                     and all(row["actual_mapping_released"] for row in lifetime["cases"])
                     and utf8_pairs["pairs"] == len(utf8_pairs["cases"]) == 816
                     and utf8_pairs["widths"] == [1, 2, 3]
                     and len(utf8_lifetime["cases"]) == 3
                     and all(row["actual_mapping_released"] for row in utf8_lifetime["cases"])
                     and utf8_capacity["exact_64mib"]["raw_bytes"] == 64 * 1024 * 1024
                     and len(utf8_capacity["original_precedence_refusals"]) == 3,
                     "Original/native observation accounting differs")
    return {"executable": build.identity(executable), "rust_test_roster": TESTS,
            "regression_source": regression_source, "corpus": corpus,
            "actual_original_serde_pairs": pairs["pairs"], "original_success_pairs": pairs["successes"],
            "diagnostic_codes": pairs["codes"], "json_lifetime_histories": 5, "safe_parallel_reads": 64,
            "actual_original_utf8_pairs": utf8_pairs["pairs"], "utf8_error_lengths": utf8_pairs["widths"],
            "utf8_lifetime_histories": 3, "actual_64mib_utf8_history_qualified": True,
            "utf8_precedes_record_capacity_qualified": True, "original_failure_precedence_refusals": 3,
            "genuine_owned_utf8_error_factory_qualified": True, "genuine_owned_serde_error_factory_qualified": True,
            "strict_changed_rust_clippy": True, "fixed_native_error_inline_size_lint_exception": True,
            "copied_original_module_clippy_suppressed": True, "original_path_removed_before_utf8_factory": True,
            "actual_file_closed_before_failure_publication": True, "actual_raw_mapping_read_only": True,
            "actual_raw_mapping_released": True, "owned_errors_survive_native_release_and_reuse": True}


def qualify(output, original_evidence=None):
    output = Path(output).resolve()
    contract.require(not output.is_relative_to(ROOT), "Keep v3 observations outside source")
    output.mkdir(parents=True, exist_ok=False)
    commands = Commands(output)
    before = build.sources()
    frozen_v2 = build.frozen_v2()
    save(output / "source-before.json", before)
    started = time.monotonic()
    result = {"schema": "trnm.ingress-snapshot-v3-utf8-boundary.v1", "status": "FAIL",
              "ordinary_worker_selected": False, "unchanged_v2_combined_deadline_closed": False,
              "backtrace_source_positions_equal": False, "allocator_failure_equivalent": False,
              "cleanup_failure_equivalent": False, "dynamic_multiple_rust_owners_qualified": False,
              "original_error_path_timing_equal": False, "per_syscall_read_buffer_equivalent": False,
              "cross_target_qualified": False, "retirement_accepted": False}
    try:
        commands.run("preflight", ["bash", "scripts/project-preflight.sh"])
        native = output / "native"
        commands.run("fresh-v3-native-build", [sys.executable, "-B", "-m",
                     "hia.platform.worker_journal_ingress_snapshot_v3.build", "--output", native])
        native_proof = json.loads((native / "build.json").read_bytes())
        library = native / "owner.so"
        contract.require(native_proof["status"] == "PASS" and native_proof["source_inputs"] == before
                         and native_proof["source_unchanged"] and native_proof["frozen_v2"] == frozen_v2
                         and build.identity(library) == native_proof["artifact"]
                         and build.identity(library)["sha256"] == LIBRARY_SHA256,
                         "V3 native build is not exact on this source")
        if original_evidence is None:
            original_evidence = output / "original-reference"
            original.compile_original(original_evidence / "original")
            result["original_dependency_build_reused"] = False
        else:
            original_evidence = Path(original_evidence).resolve()
            result["original_dependency_build_reused"] = True
        proof, compiler, libraries, frozen, journal = original_inputs(original_evidence)
        frozen[str(library)] = build.identity(library)
        frozen[str(native / "build.json")] = build.identity(native / "build.json")
        save(output / "frozen-inputs-before.json", frozen)
        registry = previous.registry_sources(original_evidence)
        save(output / "registry-before.json", registry)
        rust = rust_consumers(commands, output, library, compiler, libraries, journal, frozen)
        controls = ownership_controls(commands, output, compiler, library)
        clients = c_consumers(commands, output, library)
        registry_after = previous.registry_sources(original_evidence)
        save(output / "registry-after.json", registry_after)
        contract.require(registry == registry_after, "Actual original locked registry source changed")
        after_inputs = {name: build.identity(name) for name in frozen}
        save(output / "runtime-inputs-after.json", after_inputs)
        contract.require(after_inputs == frozen and build.frozen_v2() == frozen_v2,
                         "Frozen original inputs, native v3 product, or v2 source changed")
        result.update(status="PASS", **rust, native_artifact=build.identity(library),
                      native_build=build.identity(native / "build.json"), frozen_v2_inputs=frozen_v2,
                      original_evidence=str(original_evidence), full_original_lock_sha256=proof["full_lock_sha256"],
                      original_locked_features=proof["features"], original_declarations_sha256=ingress_original.TYPE_SHA256,
                      ownership_compile_refusals=controls, c_consumers=clients,
                      duplicate_module_and_crate_owners_refused=True,
                      same_failed_native_read_allocation_retained=True, raw_bytes_copied_at_publication=False,
                      real_utf8_error_uses_actual_retained_bytes=True, error_factory_validates_utf8_again=True,
                      native_reader_validation_repeated=False, runtime_original_path_reread=False,
                      runtime_original_journal_redecode=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = build.sources()
        save(output / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        result["commands"] = commands.records
        result["seconds"] = time.monotonic() - started
        save(output / "qualification.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "V3 ownership qualification failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--original-evidence", type=Path)
    args = parser.parse_args()
    result = qualify(args.output, args.original_evidence)
    print(json.dumps({key: result[key] for key in ("schema", "status", "actual_original_utf8_pairs",
                      "actual_original_serde_pairs", "original_success_pairs", "source_unchanged", "seconds")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
