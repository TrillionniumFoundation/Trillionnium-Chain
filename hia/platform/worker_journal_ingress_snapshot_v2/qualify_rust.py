"""Fresh Rust consumers of a source-bound version 2 native snapshot image."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib

from hia.platform.worker_journal_ingress_snapshot_v2 import build, contract
from hia.platform.worker_journal_ingress_snapshot import original
from hia.platform.worker_journal_ingress_decode import original as ingress_original
from hia.platform.worker_journal_ingress_decode.qualification import cases
from hia.platform.worker_journal_typed_read import original as typed_original

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUST = tuple(HERE / name for name in ("rust_boundary.rs", "serde_error.rs", "rust_boundary_tests.rs"))
LIBRARY_SHA256 = "dd39097fe0a85b4852b621c629113e09ba5311bc4e19f8ee49bb8c6cdb79dd17"
TESTS = ["tests::" + name for name in (
    "complete_original_serde_errors_from_live_native_failures",
    "genuine_errors_survive_source_removal_native_release_and_reuse",
    "raw_utf8_and_reader_refusals_remain_explicitly_unmapped",
    "safe_parallel_reads_share_the_native_cache_gate",
    "snapshot_borrows_and_copied_metadata_digest_survive_source_change",
)]


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


class Commands:
    def __init__(self, output):
        self.output = output
        self.records = []

    def run(self, label, argv, *, env=None, success=True, timeout=60):
        started = time.monotonic()
        argv = list(map(str, argv))
        try:
            process = subprocess.run(argv, env=env, cwd=ROOT, capture_output=True, timeout=timeout)
            stdout, stderr, code, timed_out = process.stdout, process.stderr, process.returncode, False
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
        for name, raw in (("stdout", stdout), ("stderr", stderr)):
            (self.output / (label + "." + name + ".raw")).write_bytes(raw)
        record = {"label": label, "argv": argv, "exit_code": code, "timed_out": timed_out,
                  "timeout_seconds": timeout, "seconds": time.monotonic() - started}
        for name in ("stdout", "stderr"):
            record[name] = build.identity(self.output / (label + "." + name + ".raw"))
        self.records.append(record)
        save(self.output / (label + ".command.json"), record)
        contract.require(not timed_out and (code == 0 if success else code != 0),
                         label + " refused: " + stderr.decode(errors="replace"))
        return stdout, stderr


def corpus(path):
    roster, excluded = [], []
    # These are ordinary parser cases from the existing complete declaration
    # qualification. The omitted groups test valid field-order/option products,
    # not additional diagnostic branches; this is an error-boundary gate.
    for row in cases.cases(full_domain=False):
        if row["group"] in ("field-order", "optional-mask", "depth", "wide"):
            continue
        raw = row["raw"]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            excluded.append({"name": row["name"], "reason": "raw UTF-8 owner remains separate"})
            continue
        if "\n" in text or not text.strip():
            excluded.append({"name": row["name"], "reason": "one nonblank physical parser row required"})
            continue
        roster.append({"name": row["name"], "input": text + "\n"})
    # Reach every syntax family through a complete ordinary journal read.
    for index, raw in enumerate((b"{\"\"0", b"[\"r\"x", b"{\"ignored\":0x", b"{\"task_id\":",
                                 b"[\"r\",7,\"c\",\"u\",\"s\",\"t\",\"i\",\"accepted\",-")):
        roster.append({"name": "syntax-position-" + str(index), "input": raw.decode() + "\n"})
    # Physical row context differs while the actual Serde row line stays one.
    for index, raw in enumerate((b"null", b'""', b'"\\u0000x\\u2603"', b"[]", b"{}")):
        roster.append({"name": "physical-context-" + str(index),
                       "input": "\n \r\n" + cases.encoded(cases.BASE).decode() + "\r\n" + raw.decode() + "\n"})
    contract.require(len({row["name"] for row in roster}) == len(roster), "Repeated Rust corpus case")
    path.write_text("".join(json.dumps(row, ensure_ascii=True, separators=(",", ":")) + "\n" for row in roster))
    return {"cases": len(roster), "excluded": excluded, "artifact": build.identity(path),
            "valid_order_option_depth_products_not_repeated": True, "full_64mib_payload_run": False}


def registry_sources(native):
    project = native / "original/project"
    document = json.loads((native / "original/metadata.stdout.raw").read_bytes())
    lock = tomllib.loads((project / "Cargo.lock").read_text())
    locked = {(row["name"], row["version"]): row for row in lock["package"]}
    contract.require({(row["name"], row["version"]) for row in document["packages"]} == set(locked),
                     "Actual original dependency package set differs")
    result = {}
    for row in document["packages"]:
        record = locked[(row["name"], row["version"])]
        contract.require(row["source"] == record.get("source"), "Original registry source differs")
        if row["source"] is None:
            contract.require(Path(row["manifest_path"]).resolve() == project / "Cargo.toml",
                             "Unexpected local crate in original graph")
            continue
        source = Path(row["manifest_path"]).parent
        name = row["name"] + "-" + row["version"]
        archive = source.parents[2] / "cache" / source.parent.name / (name + ".crate")
        contract.require(build.identity(archive)["sha256"] == record["checksum"],
                         "Actual original package archive differs from Cargo.lock")
        files = {}
        with tarfile.open(archive, "r:gz") as members:
            for member in members:
                pure = Path(member.name)
                contract.require(not pure.is_absolute() and ".." not in pure.parts
                                 and pure.parts and pure.parts[0] == name, "Noncanonical registry archive member")
                if member.isdir():
                    continue
                contract.require(member.isfile() and len(pure.parts) > 1, "Unsupported registry member")
                relative = Path(*pure.parts[1:]).as_posix()
                actual = source / relative
                raw = members.extractfile(member).read()
                contract.require(relative not in files and actual.is_file() and not actual.is_symlink()
                                 and actual.read_bytes() == raw, "Actual registry source differs from locked archive")
                files[relative] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        result[name] = {"archive": build.identity(archive), "files": files}
    return result


def ownership_controls(commands, output, rustc, library):
    folder = output / "ownership"
    folder.mkdir()
    prefix = '#[path=' + json.dumps(str(HERE / "rust_boundary.rs")) + ']\npub mod rust_boundary;\n'
    rejected = ('let mut failure=match rust_boundary::read(std::path::Path::new("unused")).unwrap(){'
                'rust_boundary::ReadOutcome::Rejected(value)=>value,_=>return};'
                'let loan=failure.diagnostic().unwrap();')
    snapshot = ('let mut owner=match rust_boundary::read(std::path::Path::new("unused")).unwrap(){'
                'rust_boundary::ReadOutcome::Snapshot(value)=>value,_=>return};')
    cases = {
        "diagnostic_drop": (rejected + 'drop(failure);let _=loan.bytes();', "E0505"),
        "diagnostic_release": (rejected + 'let _=failure.try_release();let _=loan.bytes();', "E0502"),
        "diagnostic_send": (rejected + 'std::thread::scope(|scope|{scope.spawn(move||drop(loan));});', "E0277"),
        "diagnostic_clone": (rejected + 'let _=loan.clone();', "E0599"),
        "diagnostic_forge": (rejected + 'let _=rust_boundary::BorrowedDiagnostic{..loan};', "E0451"),
        "snapshot_release": (snapshot + 'let record=owner.record(0).unwrap();let _=owner.try_release();let _=record.encoded;', "E0502"),
        "snapshot_sync": (snapshot + 'fn require_sync<T:Sync>(_:&T){}require_sync(&owner);', "E0277"),
        "snapshot_forge": ('let _=rust_boundary::Snapshot{token:None,_thread_affine:Default::default()};', "E0451"),
    }
    result = []
    for name, (body, code) in cases.items():
        source = folder / (name + ".rs")
        source.write_text(prefix + 'pub fn ownership_control(){' + body + '}\n')
        target = folder / (name + ".rmeta")
        _, stderr = commands.run(name, [rustc, "--edition=2021", "--crate-type=lib", "--emit=metadata",
                                        source, "-o", target], success=False)
        contract.require(("error[" + code + "]").encode() in stderr and not target.exists(),
                         "Ownership control failed for an unrelated reason: " + name)
        result.append({"name": name, "expected_error": code, "source": build.identity(source),
                       "native_operation_executed": False, "refused": True})
    # Independent safe-wrapper inclusion must not create a second private gate
    # for the one native image. These are ordinary compiler/linker controls;
    # neither duplicate-owner program is executed.
    symbol = b"trnm_worker_journal_ingress_snapshot_rust_gate_v2"
    duplicate = folder / "duplicate_modules.rs"
    duplicate.write_text(prefix.replace("rust_boundary;", "first;")
                         + prefix.replace("rust_boundary;", "second;")
                         + 'pub fn call(path:&std::path::Path){let _=first::read(path);let _=second::read(path);}\n')
    target = folder / "duplicate_modules.o"
    _, stderr = commands.run("duplicate-modules", [rustc, "--edition=2021", "--crate-type=lib",
                                  "--emit=obj", duplicate, "-o", target], success=False)
    contract.require(symbol in stderr and b"already defined" in stderr and not target.exists(),
                     "Independent module owners were not refused by their strong identity")
    result.append({"name": "duplicate_modules", "expected_symbol": symbol.decode(),
                   "source": build.identity(duplicate), "native_operation_executed": False, "refused": True})
    crates = []
    for name in ("owner_first", "owner_second"):
        source = folder / (name + ".rs")
        source.write_text(prefix)
        crate = folder / ("lib" + name + ".rlib")
        commands.run(name + "-compile", [rustc, "--edition=2021", "--crate-type=rlib",
                     "--crate-name", name, source, "-o", crate])
        crates += ["--extern", name + "=" + str(crate)]
    duplicate = folder / "duplicate_crates.rs"
    duplicate.write_text('fn main(){let path=std::path::Path::new("unused");'
        'let _=owner_first::rust_boundary::read(path);let _=owner_second::rust_boundary::read(path);}\n')
    target = folder / "duplicate-crates"
    _, stderr = commands.run("duplicate-crates-link", [rustc, "--edition=2021", *crates,
                              duplicate, "-C", "link-arg=" + str(library), "-o", target], success=False)
    contract.require(symbol in stderr and (b"duplicate symbol" in stderr or b"multiple definition" in stderr)
                     and not target.exists(), "Independent crate owners were not refused at the actual final link")
    result.append({"name": "duplicate_crates", "expected_symbol": symbol.decode(),
                   "source": build.identity(duplicate), "native_operation_executed": False, "refused": True})
    return result


def qualify(output, native_evidence=None):
    output = Path(output).resolve()
    contract.require(not output.is_relative_to(ROOT), "Keep Rust observations outside source")
    output.mkdir(parents=True, exist_ok=False)
    commands = Commands(output)
    before = build.sources()
    save(output / "source-before.json", before)
    result = {"schema": "trnm.ingress-snapshot-v2-rust-boundary.v1", "status": "FAIL",
              "reader_utf8_error_bytes_retained": False, "ordinary_worker_selected": False,
              "backtrace_source_positions_equal": False, "allocator_failure_equivalent": False,
              "cleanup_failure_equivalent": False, "full_64mib_diagnostic_payload_qualified": False,
              "cross_target_qualified": False, "retirement_accepted": False}
    try:
        commands.run("preflight", ["bash", "scripts/project-preflight.sh"])
        if native_evidence is None:
            native_evidence = output / "native-qualification"
            env = dict(os.environ, TRNM_INGRESS_SNAPSHOT_V2_EVIDENCE=str(native_evidence))
            commands.run("fresh-native-qualification", [sys.executable, "-B", "-m", "unittest", "-v",
                         "hia.tests.test_worker_journal_ingress_snapshot_v2"], env=env)
            result["native_image_rebuilt_by_this_gate"] = True
        else:
            result["native_image_rebuilt_by_this_gate"] = False
        native = Path(native_evidence).resolve()
        proof = json.loads((native / "qualification.json").read_bytes())
        native_proof = json.loads((native / "native/build.json").read_bytes())
        original_proof = json.loads((native / "original/receipt.json").read_bytes())
        contract.require(proof["status"] == native_proof["status"] == original_proof["status"] == "PASS"
                         and proof["source_inputs"] == before == native_proof["source_inputs"]
                         and len(proof["methods"]) == 3, "Native image is not qualified on this exact source")
        library = native / "native/owner.so"
        contract.require(build.identity(library) == native_proof["artifact"]
                         and build.identity(library)["sha256"] == LIBRARY_SHA256,
                         "Native v2 image bytes changed")
        libraries = native / "original/project/target/release/deps"
        compiler = Path(original_proof["tools"]["rustc"]["path"])
        contract.require(build.identity(compiler) == {key: original_proof["tools"]["rustc"][key]
                         for key in ("bytes", "sha256")}, "Actual original Rust compiler changed")
        versions, stderr = commands.run("rustc-version", [compiler, "--version", "--verbose"])
        contract.require(versions.startswith(b"rustc 1.95.0 ")
                         and b"host: x86_64-unknown-linux-gnu\n" in versions and not stderr,
                         "Require pinned GNU Rust compiler")
        frozen = {str(path): build.identity(path) for path in
                  [library, compiler, compiler.parent / "clippy-driver", compiler.parent / "rustfmt",
                   *libraries.glob("*.rlib"), *libraries.glob("*.so"),
                   native / "qualification.json", native / "native/build.json", native / "original/receipt.json",
                   native / "original/project/Cargo.toml", native / "original/project/Cargo.lock",
                   native / "original/metadata.stdout.raw"]}
        save(output / "frozen-inputs-before.json", frozen)
        registry = registry_sources(native)
        save(output / "registry-before.json", registry)
        _, journal, _, _ = typed_original.fixture_source()
        contract.require(journal == (native / "original/project/src/worker_journal.rs").read_bytes(),
                         "Original journal bodies differ from actually compiled reference")
        declaration = ingress_original.declarations(ingress_original.MAIN.read_bytes())
        (output / "worker_journal.rs").write_bytes(journal)
        source = output / "consumer.rs"
        source.write_bytes(b'#![deny(warnings)]\nuse serde::{Deserialize, Serialize};\n' + declaration
            + b'\n#[allow(dead_code, unused_imports)]\n#[allow(clippy::all)]\nmod worker_journal;\n'
            + ''.join('#[path=' + json.dumps(str(path)) + ']\n' + visibility + 'mod ' + name + ';\n'
                      for path, visibility, name in ((RUST[0], 'pub ', 'rust_boundary'),
                          (RUST[1], 'pub ', 'serde_error'), (RUST[2], '', 'tests'))).encode())
        externs = []
        for name in ("anyhow", "serde", "serde_json", "rustix", "sha2"):
            matches = list(libraries.glob("lib" + name + "-*.rlib"))
            contract.require(len(matches) == 1, "Ambiguous actual locked Rust dependency: " + name)
            externs += ["--extern", name + "=" + str(matches[0])]
        common = ["--edition=2021", "--test", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
                  "--check-cfg=cfg(test)",
                  "-L", "dependency=" + str(libraries), *externs, source]
        executable = output / "consumer-tests"
        commands.run("rust-consumer-build", [compiler, *common, "-Copt-level=1", "-Cdebuginfo=0",
                     "-C", "link-arg=" + str(library), "-C", "link-arg=-Wl,-z,relro,-z,now,-z,noexecstack",
                     "-o", executable])
        listing, stderr = commands.run("rust-consumer-list", [executable, "--list", "--format=terse"])
        contract.require(not stderr and sorted(listing.decode().splitlines()) == sorted(name + ": test" for name in TESTS),
                         "Rust consumer test roster differs")
        corpus_proof = corpus(output / "corpus.jsonl")
        observations = output / "observations"
        observations.mkdir()
        env = dict(os.environ, RUST_BACKTRACE="0", RUST_LIB_BACKTRACE="0",
                   TRNM_INGRESS_BOUNDARY_CORPUS=str(output / "corpus.jsonl"),
                   TRNM_INGRESS_BOUNDARY_OBSERVATIONS=str(observations))
        for path in (executable, source, output / "worker_journal.rs", output / "corpus.jsonl"):
            frozen[str(path)] = build.identity(path)
        save(output / "runtime-inputs-before.json", frozen)
        execution, stderr = commands.run("rust-consumer-execute", [executable, "--test-threads=1", "--nocapture"], env=env)
        contract.require(not stderr and b"5 passed; 0 failed; 0 ignored" in execution,
                         "Rust boundary suite did not complete all actual methods")
        commands.run("strict-clippy", [compiler.parent / "clippy-driver", *common, "--emit=metadata",
                     "-Dclippy::all", "-o", output / "consumer.rmeta"])
        commands.run("rustfmt", [compiler.parent / "rustfmt", "--edition=2021", "--check",
                     "--config", "skip_children=true", *RUST])
        controls = ownership_controls(commands, output, compiler, library)
        pairs = json.loads((observations / "pairs/observations.json").read_bytes())
        lifetime = json.loads((observations / "lifetime/observations.json").read_bytes())
        contract.require(pairs["pairs"] + pairs["successes"] == corpus_proof["cases"]
                         and len(lifetime["cases"]) == 5
                         and all(row["actual_mapping_released"] for row in lifetime["cases"]),
                         "Rust original/native observation accounting differs")
        registry_after = registry_sources(native)
        save(output / "registry-after.json", registry_after)
        contract.require(registry == registry_after, "Original locked registry source changed")
        after_inputs = {name: build.identity(name) for name in frozen}
        save(output / "runtime-inputs-after.json", after_inputs)
        contract.require(after_inputs == frozen, "Frozen compiler/dependency/native image changed")
        result.update(status="PASS", native_evidence=str(native), native_qualification=build.identity(native / "qualification.json"),
                      native_artifact=build.identity(library), executable=build.identity(executable),
                      original_declarations_sha256=ingress_original.TYPE_SHA256,
                      full_original_lock_sha256=original_proof["full_lock_sha256"],
                      original_locked_features=original_proof["features"], corpus=corpus_proof,
                      rust_test_roster=TESTS, actual_original_serde_pairs=pairs["pairs"],
                      original_success_pairs=pairs["successes"], diagnostic_codes=pairs["codes"],
                      lifetime_histories=5, safe_parallel_reads=64, ownership_compile_refusals=controls,
                      genuine_owned_serde_error_factory_qualified=True, strict_changed_rust_clippy=True,
                      fixed_native_error_inline_size_lint_exception=True,
                      duplicate_module_and_crate_owners_refused=True, dynamic_multiple_rust_owners_qualified=False,
                      copied_original_module_clippy_suppressed=True, actual_native_error_bytes_unchanged=True,
                      source_file_removed_before_factory=True, actual_diagnostic_allocation_released=True,
                      owned_errors_survive_native_release=True, runtime_original_journal_redecode=False)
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
        save(output / "qualification.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "Rust boundary qualification failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--native-evidence", type=Path)
    args = parser.parse_args()
    result = qualify(args.output, args.native_evidence)
    print(json.dumps({key: result[key] for key in ("schema", "status", "actual_original_serde_pairs",
                      "original_success_pairs", "lifetime_histories", "source_unchanged")}, sort_keys=True))


if __name__ == "__main__":
    main()
