#!/usr/bin/env python3
'Execute retained generation-streaming-prepare-v32 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
from __future__ import annotations
import argparse
from contextlib import contextmanager
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import struct
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"
for entry in (ROOT, CI_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
if __name__ == "__main__":
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI_ROOT / "hia_exact_ci_python.py":
        raise RuntimeError("Canonical Python entry belongs to another producer")
    python_entry.reexec_canonical_python()
import hia_exact_ci_inputs_v32 as inputs
import hia_current_profiles_current_v48_v64 as current_profile
inputs.require(Path(inputs.__file__).resolve(strict=True) == CI_ROOT / "hia_exact_ci_inputs_v32.py",
               "Input admission belongs to another producer")

REFERENCE = "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c"
REFERENCE_RUST_TREE = "80d569af0eda35f49c05a4425e9db5c9a8ce4be3"
REFERENCE_LOCK = "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f"
PROFILE = "hia/platform/generation_streaming_prepare_v32"
BOUNDARY = "trnm-generation-prepare-boundary"
PACKAGES = {"m12": ("trnm-service-settlement", "native_generation_budget_v2"),
            "node": ("trnm-pon-node", "async_w1_generation_v2")}
ORIGINAL_NODE_IGNORED = {
    "store::async_w1_generation_v2::tests::heavy::funded_fresh_full_w1_generation":
        "explicit resource-heavy fresh full-W1 proof; requires clean frozen source and TRNM_W1_FUNDED_CONFIG",
    "store::async_w1_generation_v2::tests::heavy::funded_fresh_full_w1_generation_owner_cancel_after_segment_start":
        "explicit owner cancellation of a real expensive W1 worker; requires a new research Node and original operation",
    "store::async_w1_generation_v2::tests::heavy::funded_fresh_full_w1_generation_timeout_then_refund_and_reorg":
        "explicit new research operation; actual r0vm original deadline, principal refund and real fork/cold round trip",
    "store::async_w1_generation_v2::tests::heavy::funded_w1_owner_cancellation_cold_reconcile":
        "read-only cold reconciliation of an existing owner-cancel attempt; never dispatches generation or cancellation",
}
ORIGINAL_NODE_IGNORED_SOURCE = "trillionnium/crates/trnm-pon-node/src/store/async_w1_generation_v2/tests/heavy.rs"
ORIGINAL_NODE_IGNORED_BLOB = "c285cf344adb93f297d65cd9188b9b74236e41ea"
EXTRA_COMPILED_INPUTS = (
    "formal/pon-nakamoto-v1/q4_reference_go/q4-reference-development-vector.json",
    "formal/pon-nakamoto-v1/vectors/accepted-block/expected.json",
    "formal/pon-nakamoto-v1/vectors/accepted-block/header.bin",
    "formal/pon-nakamoto-v1/vectors/accepted-block/post-state.json",
    "formal/pon-nakamoto-v1/vectors/accepted-block/transaction.bin",
    "formal/pon-nakamoto-v1/vectors/accepted-block/work.bin",
    "formal/pon-nakamoto-v1/vectors/cell-complete-version-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-dependency-closure-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-discovery-epoch-v3.json",
    "formal/pon-nakamoto-v1/vectors/cell-model-root-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-storage-owner-vectors-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json",
    "formal/pon-nakamoto-v1/vectors/cell-version-retention-v3.json",
    "formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json",
    "formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json",
    "formal/pon-nakamoto-v1/vectors/evaluation-quorum-v2.json",
    "formal/pon-nakamoto-v1/vectors/header.bin",
    "formal/pon-nakamoto-v1/vectors/model-evolution-v5.json",
    "formal/pon-nakamoto-v1/vectors/model-task-windows-v1.json",
    "formal/pon-nakamoto-v1/vectors/model-task-windows-v1.manifest.json",
    "formal/pon-nakamoto-v1/vectors/quantum-daa-asert-bchn-v1.json",
    "formal/pon-nakamoto-v1/vectors/work.bin",
)

PQ_VERSION = "3.5.9"
PQ_ARCHIVE = "603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a"
PQ_KEYS = ("OPENSSL_DIR", "OPENSSL_STATIC", "TRNM_PQ_OPENSSL", "TRNM_PQ_OPENSSL_SHA256",
           "TRNM_PQ_OPENSSL_VERSION", "OPENSSL_CONF", "OPENSSL_MODULES")
CI_FILES = ("scripts/ci/run_generation_streaming_prepare_v32.py",
            ".github/workflows/generation-streaming-prepare-v32.yml",
            "scripts/ci/hia_exact_ci_inputs_v32.py", "scripts/ci/hia_exact_ci_graph_v32.py",
            "scripts/ci/hia_exact_ci_python.py", "scripts/ci/test_hia_exact_ci_python.py",
            "scripts/ci/hia_registry_source_snapshot.py", "scripts/ci/test_hia_registry_source_snapshot.py",
            "scripts/ci/prepare_pq_provider.sh")
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-streaming-prepare-v32'))
ADDITIONS = {
    "m12": (
        ("trnm-service-settlement/src/native_generation_budget_v2/tests/native_prepare_v32.rs",
         "native_generation_budget_v2::tests::native_prepare_v32::"),
        ("trnm-service-settlement/src/native_generation_budget_v2/native_error_v32.rs",
         "native_generation_budget_v2::native_error_v32::tests::")),
    "node": (("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_prepare_v32.rs",
              "store::async_w1_generation_v2::tests::recovery_v3::native_prepare_v32::"),),
    "provider": (("trnm-generation-prepare-boundary/src/io.rs", "io::tests::"),
                 ("trnm-generation-prepare-boundary/src/errors.rs", "errors::tests::")),
}
STATE_CONTROLS = frozenset((
    "record_id", "statement", "funding", "record_presence", "intent_presence", "job_length", "job_last_byte",
    "receipt", "owned_execution", "consumed", "failure_kind", "failure_evidence", "failure_some",
    "failure_consumed", "failure_none", "cancel_reason", "settlement_operation", "settlement_length",
    "settlement_last_byte", "payment_anchor", "payment_source", "payment_subject", "payment_beneficiary",
    "payment_operation", "payment_gross", "payment_credit", "anchor_present", "anchor_last_byte",
    "record_count", "operations_count", "task_mapping"))


def exact(actual, expected, message):
    inputs.require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
                   json.dumps(expected, sort_keys=True, allow_nan=False), message)


def ordinary(path):
    path = Path(path)
    inputs.require(path.is_absolute() and path.resolve(strict=True) == path
                   and stat.S_ISREG(path.lstat().st_mode) and path.lstat().st_nlink == 1,
                   "Noncanonical regular file: " + str(path))
    return inputs.identity(path)


def retain(path, destination):
    before = ordinary(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    inputs.require(not destination.exists(), "Retained evidence already exists")
    shutil.copyfile(path, destination)
    exact(ordinary(destination), before, "Evidence copy differs")
    exact(ordinary(path), before, "Evidence changed while being retained")
    return {"path": str(path), "retained": str(destination), **before}


def compiled_blob(raw, mode, blob):
    inputs.require(mode in ("100644", "100755") and re.fullmatch(r"[0-9a-f]{40}", blob),
                   "Unexpected compiled input Git binding")
    observed = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                            usedforsecurity=False).hexdigest()
    inputs.require(observed == blob, "Actual compiled input differs from its genuine Git blob")
    return {"blob": blob, "mode": mode, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def extra_compiled_snapshot(root, head):
    # These real include_str!/include_bytes! inputs are outside the original
    # worker source-capture policy. Bind them separately without relaxing that
    # policy or treating merely present fixture bytes as authoritative.
    inputs.require(inputs.git(root, "rev-parse", "HEAD").decode().strip() == head,
                   "Compiled input checkout is not the expected immutable head")
    rows = inputs.git(root, "ls-tree", "-z", head, "--", *EXTRA_COMPILED_INPUTS)
    result = {}
    for row in rows.split(b"\0"):
        if not row:
            continue
        header, encoded = row.split(b"\t", 1)
        mode, kind, blob = header.decode().split()
        name = encoded.decode()
        inputs.require(kind == "blob" and name in EXTRA_COMPILED_INPUTS and name not in result,
                       "Compiled input Git roster is not exact")
        path = root / name
        before = ordinary(path)
        raw = path.read_bytes()
        result[name] = compiled_blob(raw, mode, blob)
        exact({key: result[name][key] for key in ("bytes", "sha256")}, before,
              "Compiled input changed while its bytes were captured")
        inputs.require(bool(path.stat().st_mode & 0o111) == (mode == "100755"),
                       "Actual compiled input mode differs from Git")
        exact(ordinary(path), before, "Compiled input changed during Git admission")
    exact(sorted(result), sorted(EXTRA_COMPILED_INPUTS), "A real compiled input is missing")
    return result


def compiled_dependencies(root, target, source, extra):
    # Rustc's actual dep-info includes expanded concat!/env! input paths. Check
    # the real compiler roster against the admitted source and extra-input sets,
    # so another compiled include cannot silently escape the source interval.
    admitted = {**source["sources"], **extra}
    observed, records = {}, []
    for path in sorted(target.rglob("*.d")):
        before = ordinary(path)
        raw = path.read_bytes()
        exact({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, before,
              "Compiler dep-info changed while its bytes were read")
        names = set()
        for line in raw.decode().replace("\\\n", " ").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            for token in shlex.split(line, comments=False, posix=True):
                token = token.rstrip(":")
                if not token:
                    continue
                dependency = Path(os.path.normpath(token if token.startswith("/") else
                                                   str(root / "trillionnium" / token)))
                if not dependency.is_relative_to(root):
                    continue
                name = dependency.relative_to(root).as_posix()
                inputs.require(name in admitted, "Actual compiled input was not admitted: " + name)
                if name not in observed:
                    observed[name] = ordinary(dependency)
                    exact(observed[name], {key: admitted[name][key] for key in ("bytes", "sha256")},
                          "Actual compiled input differs from the frozen source: " + name)
                names.add(name)
        exact(ordinary(path), before, "Compiler dep-info changed during admission")
        records.append({"path": str(path), **before, "source_inputs": sorted(names)})
    inputs.require(records and observed, "Actual Cargo compilation has no readable source dep-info")
    return {"schema": "trnm.v32.actual-compiled-source-inputs.v1", "dep_infos": records,
            "source_inputs": observed, "extra_inputs": sorted(set(observed).intersection(extra)),
            "all_actual_checkout_inputs_admitted": True}


def reference_snapshot(root, output, phase, env):
    # Independent imports prevent cached current hia modules admitting another checkout.
    destination = output / ("reference-" + phase + ".json")
    script = """import json,pathlib,sys
root=pathlib.Path(sys.argv[1]).resolve(strict=True)
sys.path[:0]=[str(root/'scripts/ci'),str(root)]
import hia_exact_ci_inputs as inputs
assert pathlib.Path(inputs.__file__).resolve(strict=True)==root/'scripts/ci/hia_exact_ci_inputs.py'
snapshot=inputs.source_snapshot(root,sys.argv[2])
inputs.save(pathlib.Path(sys.argv[3]),snapshot)
print(json.dumps({'head':sys.argv[2],'receipt':inputs.identity(pathlib.Path(sys.argv[3]))},sort_keys=True))
"""
    inputs.run(output, "reference-source-" + phase,
               [sys.executable, "-B", "-c", script, root, REFERENCE, destination],
               cwd=root, env=env, timeout=180)
    inputs.require(inputs.git(root, "rev-parse", "HEAD:trillionnium").decode().strip() == REFERENCE_RUST_TREE
                   and ordinary(root / "trillionnium/Cargo.lock")["sha256"] == REFERENCE_LOCK,
                   "Independent reference Rust tree or original lock differs")
    return json.loads(destination.read_bytes())


def provider_snapshot(path, env, source):
    provider_environment(env)
    report = json.loads(path.read_bytes())
    required = {"schema": "trnm-ci-pq-provider-v3", "result": "PREPARED_AND_SMOKE_VERIFIED",
                "exit_code": 0, "last_stage": "complete", "version": PQ_VERSION,
                "source_archive_sha256_expected": PQ_ARCHIVE, "source_digest_verified": True,
                "static_build": True, "backend_exported": True,
                "ml_dsa_65_sign_verify_and_wrong_message_rejection": True,
                "production_activation": False, "whole_chain_quantum_security_qualified": False}
    exact({key: report[key] for key in required}, required, "Static PQ provider preparation differs")
    inputs.require(report["preparation_script_sha256"] ==
                   source["sources"]["scripts/ci/prepare_pq_provider.sh"]["sha256"],
                   "Provider preparation used another script")
    prefix = Path(report["install_prefix"])
    inputs.require(prefix.is_absolute() and prefix.resolve(strict=True) == prefix
                   and not prefix.is_relative_to(ROOT), "Provider must be an independent runtime")
    expected_env = dict(zip(PQ_KEYS, (str(prefix), "1", str(prefix / "bin/openssl"),
        report["cli_sha256"], PQ_VERSION, "/dev/null", str(prefix / "lib/ossl-modules"))))
    exact({key: env.get(key) for key in PQ_KEYS}, expected_env, "Selected provider environment differs")
    expected_paths = {prefix / name for name in ("bin/openssl", "include/openssl/opensslv.h",
        "include/openssl/configuration.h", "lib/libcrypto.a", "lib/libssl.a")}
    records = report["native_backend_inputs"]
    inputs.require(len(records) == len(expected_paths)
                   and {Path(row["path"]) for row in records} == expected_paths,
                   "Static provider input roster differs")
    observed = {}
    for row in records:
        observed[row["path"]] = ordinary(Path(row["path"]))
        exact(observed[row["path"]], {key: row[key] for key in ("bytes", "sha256")},
              "Pinned provider input changed")
    archive = Path(report["build_directory"]) / ("openssl-" + PQ_VERSION + ".tar.gz")
    inputs.require(ordinary(archive)["sha256"] == PQ_ARCHIVE, "Provider source archive differs")
    inputs.require(observed[str(prefix / "bin/openssl")]["sha256"] == report["cli_sha256"],
                   "Selected provider CLI differs")
    return {"receipt": ordinary(path), "inputs": observed, "source_archive": ordinary(archive),
            "environment": expected_env}


def provider_environment(env):
    inputs.require(not any(value for name, value in env.items()
                           if name.startswith("X86_64_UNKNOWN_LINUX_GNU_OPENSSL_")),
                   "Target-prefixed OpenSSL inputs override the admitted static provider")
    allowed = set(PQ_KEYS) | {"OPENSSL_NO_VENDOR"}
    inputs.require(not any(value for name, value in env.items()
                           if name.startswith("OPENSSL_") and name not in allowed),
                   "Unadmitted OpenSSL environment input")


def build_python(env):
    canonical = Path(sys.executable).resolve(strict=True)
    inputs.require(Path(sys.executable) == canonical, "The runner interpreter is not canonical")
    inputs.require(env.get("TRNM_HIA_PYTHON") in (None, "", str(canonical)),
                   "The native build selected another Python interpreter")
    env["TRNM_HIA_PYTHON"] = str(canonical)
    return {"path": str(canonical), **ordinary(canonical)}


def cargo_environment(env):
    # Match the original pinned Rust build's normal loader setup. Cargo adds
    # its target/deps and rustlib directories itself; the actual toolchain's
    # top-level lib is the only parent-provided directory. Test processes use
    # the separate runtime env and do not inherit this build-only setting.
    inputs.require(not env.get("LD_LIBRARY_PATH"), "Unexpected parent Cargo loader override")
    rustc = Path(env["TRNM_HIA_RUSTC"])
    inputs.require(rustc == Path(env["RUSTC"]) and rustc.resolve(strict=True) == rustc
                   and rustc.name == "rustc" and rustc.parent.name == "bin",
                   "Cargo loader path requires the actual admitted Rust compiler")
    library = rustc.parent.parent / "lib"
    inputs.require(library.is_dir() and library.resolve(strict=True) == library,
                   "The actual Rust toolchain loader directory is missing or aliased")
    return {**env, "LD_LIBRARY_PATH": str(library)}


@contextmanager
def reader_environment(prepared, env):
    names = ("HIA_TOOLCHAIN_ROOT", "HIA_NATIVE_COMPILER", "HIA_NATIVE_COMPILER_SHA256")
    selected = {name: env[name] for name in names}
    exact(selected, {name: prepared["env"][name] for name in names}, "Reader toolchain differs")
    previous = {name: os.environ.get(name) for name in names}
    try:
        os.environ.update(selected)
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def declared_tests(kind):
    names = []
    for relative, prefix in ADDITIONS[kind]:
        source = (ROOT / "trillionnium/crates" / relative).read_text()
        inputs.require(re.search(r"#\[\s*ignore(?:\s|\]|=)", source) is None,
                       "A required V32 test was ignored")
        found = re.findall(r"(?m)^\s*#\[test\]\s*\n\s*fn ([A-Za-z_][A-Za-z0-9_]*)\s*\(", source)
        inputs.require(len(found) == source.count("#[test]"), "Unaccounted V32 test declaration")
        names.extend(prefix + name for name in found)
    inputs.require(names and len(names) == len(set(names)), "Empty or duplicate V32 test declarations")
    return sorted(names)


def registered_tests(raw, *, allow_empty=False):
    names = []
    for line in raw.decode("utf-8").splitlines():
        match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_:]*): test", line)
        if match:
            names.append(match[1])
        else:
            inputs.require(not line or re.fullmatch(r"\d+ tests?, 0 benchmarks?", line),
                           "Unaccounted libtest registry output")
    inputs.require((names or allow_empty) and len(names) == len(set(names)),
                   "Empty or duplicate actual libtest registry")
    return sorted(names)


def executed_tests(raw, expected, ignored=None):
    ignored = {} if ignored is None else ignored
    text = raw.decode("utf-8")
    rows = re.findall(r"(?m)^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. (.+)$", text)
    inputs.require(set(ignored) <= set(expected), "Ignored test is absent from the actual registry")
    inputs.require(len(rows) == len(expected) and all(
                       status == ("ignored, " + ignored[name] if name in ignored else "ok")
                       for name, status in rows)
                   and sorted(name for name, _ in rows) == expected,
                   "A registered test failed, gained a new ignore, changed its original ignore reason or was not observed")
    summaries = re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; (\d+) ignored; 0 measured; "
                           r"(\d+) filtered out; finished in .+$", text)
    inputs.require(len(summaries) == 1 and int(summaries[0][0]) == len(expected) - len(ignored)
                   and int(summaries[0][1]) == len(ignored),
                   "Actual libtest completion or exact test count is missing")
    return {"registered": len(expected), "passed": len(expected) - len(ignored), "failed": 0,
            "ignored": len(ignored), "tests": [name for name in expected if name not in ignored],
            "preexisting_ignored": ignored, "ignored_tests_qualified": False}


def public_symbols(output, label, path, env):
    raw = inputs.run(output, label, ["nm", "-g", "--defined-only", "--format=posix", path],
                     cwd=ROOT, env=env, timeout=60).stdout
    result = {}
    for line in raw.decode().splitlines():
        fields = line.split()
        inputs.require(len(fields) in (3, 4) and fields[0] not in result,
                       "Ambiguous actual defined symbol")
        result[fields[0]] = fields[1]
    return result


def normalization_matches(replayed, actual, claimed_sha):
    inputs.require(hashlib.sha256(actual).hexdigest() == claimed_sha and actual == replayed,
                   "Normalized object differs from the independent exact objcopy replay")


def rejected(call, label):
    try:
        call()
    except (ValueError, AssertionError):
        return label
    raise ValueError("An altered actual observation was accepted: " + label)


def native_archives(output, target, backend, source, env):
    reader = importlib.import_module("hia.platform.generation_witness_native_stack_v27.readback")
    inputs.require(reader.ROOT == ROOT and Path(reader.__file__).resolve(strict=True) ==
                   ROOT / "hia/platform/generation_witness_native_stack_v27/readback.py",
                   "Native source/Core reader belongs to another producer")
    receipts = sorted(target.glob("debug/build/trnm-generation-prepare-boundary-*/out/v32-native-build.json"))
    inputs.require(receipts, "The actual native Cargo build emitted no static archive receipt")
    captured = {ROOT / PROFILE / "build_static.py": (ROOT / PROFILE / "build_static.py").read_bytes()}
    for role in ("fold", "prepare"):
        _, _, _, _, rows = reader.toolchain.checked_source(ROOT / PROFILE / (role + ".hepta"))
        for path, raw in rows:
            inputs.require(path not in captured or captured[path] == raw, "Native input changed while captured")
            captured[path] = raw
    source_map = {path.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest()
                  for path, raw in captured.items()}
    result = []
    for index, path in enumerate(receipts):
        directory = path.parent
        built = json.loads(path.read_bytes())
        fixed = {"schema": "trnm.hia.generation-streaming-prepare-static.v32",
                 "status": "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED", "backend": backend,
                 "sqlite_objects_in_archive": 0, "production_activation": False}
        exact({key: built[key] for key in fixed}, fixed, "Native archive scope differs")
        exact(sorted(built["objects"]), ["fold", "prepare"], "Native archive object roster differs")
        exact(built["source_sha256"], source_map, "Native archive source roster is not the exact composition union")
        omitted = dict(built["source_sha256"])
        omitted.pop(next(iter(omitted)))
        controls = [rejected(lambda: exact(omitted, source_map, "Omitted native source"), "omitted_native_source")]
        for name, digest in built["source_sha256"].items():
            relative = Path(name)
            inputs.require(not relative.is_absolute() and ".." not in relative.parts
                           and relative.as_posix() == name, "Noncanonical native source")
            inputs.require(source["sources"][name]["sha256"] == digest
                           and ordinary(ROOT / name)["sha256"] == digest,
                           "Static native input differs from the triggering source")
        label = "archive-" + str(index)
        for role in ("fold", "prepare"):
            row = built["objects"][role]
            raw, normalized = directory / (role + "-raw.o"), directory / (role + ".o")
            reader.native_receipt(ROOT / PROFILE / (role + ".hepta"), raw,
                                  row["compiler_receipt"], backend, "object")
            inputs.require(ordinary(raw)["sha256"] == row["raw_sha256"]
                           and ordinary(normalized)["sha256"] == row["object_sha256"],
                           "Actual native object identity differs")
            raw_symbols = public_symbols(output, label + "-" + role + "-raw-nm", raw, env)
            normalized_symbols = public_symbols(output, label + "-" + role + "-nm", normalized, env)
            public = "trnm_g32_" + role + "_step"
            inputs.require(raw_symbols.get("f0") == "T" and all(x == "T" for x in raw_symbols.values()),
                           "Raw native export surface differs")
            exact(normalized_symbols, {public: "T"}, "Normalized native export surface differs")
            command = ["objcopy", "--redefine-sym=f0=" + public]
            command += ["--localize-symbol=" + name for name in raw_symbols if name != "f0"]
            command += [str(raw), str(normalized)]
            exact(row["normalization_argv"], command, "Native object normalization differs")
            exact(row["public"], public, "Native static entry differs")
            replayed = output / (label + "-" + role + "-replayed.o")
            inputs.require(not replayed.exists(), "Independent normalization output is not fresh")
            raw_before = ordinary(raw)
            inputs.run(output, label + "-" + role + "-normalization-replay",
                       [*command[:-1], str(replayed)], cwd=ROOT, env=env, timeout=60)
            exact(ordinary(raw), raw_before, "Independent normalization changed the original object")
            replay_bytes, object_bytes = replayed.read_bytes(), normalized.read_bytes()
            normalization_matches(replay_bytes, object_bytes, row["object_sha256"])
            from hia.platform.generation_sqlite_owner_v2.link_readback import Image
            obj = Image(object_bytes, 1)
            section, offset, _, _ = obj.function(public)
            changed = bytearray(object_bytes)
            changed[obj.sections[section][4] + offset] ^= 1
            changed = bytes(changed)
            controls.append(rejected(lambda: normalization_matches(replay_bytes, changed,
                hashlib.sha256(changed).hexdigest()), role + "_text_changed_with_matching_claimed_hash"))
        archive = directory / "libtrnm_generation_prepare_v32.a"
        inputs.require(ordinary(archive)["sha256"] == built["archive_sha256"], "Static archive changed")
        exact(built["archive_argv"], ["ar", "rcsD", str(archive), str(directory / "fold.o"),
                                     str(directory / "prepare.o")], "Static archive command differs")
        members = inputs.run(output, label + "-members", ["ar", "t", archive],
                             cwd=ROOT, env=env, timeout=30).stdout
        exact(members.decode().splitlines(), ["fold.o", "prepare.o"], "Unexpected static archive member")
        for role in ("fold", "prepare"):
            member = inputs.run(output, label + "-" + role + "-member", ["ar", "p", archive, role + ".o"],
                                cwd=ROOT, env=env, timeout=30).stdout
            inputs.require(member == (directory / (role + ".o")).read_bytes(),
                           "Archive member differs from its actual native object")
        result.append({"receipt_path": str(path), "receipt": ordinary(path), "archive": ordinary(archive),
                       "directory": str(directory), "source_core_and_actual_objects_rechecked": True,
                       "normalization_independently_replayed": True, "rejected_data_controls": controls})
    return result


def library_suite(context, root, package, selector, features, env, expected, native, label):
    cargo = Path(env["TRNM_HIA_RUSTC"]).with_name("cargo")
    argv = [cargo, "test", "--locked", "--offline", "--manifest-path", root / "trillionnium/Cargo.toml",
            "-p", package, "--lib", "--no-run", "--message-format=json"]
    if features:
        argv += ["--features", ",".join(features)]
    compiled = inputs.run(context, label + "-build", argv, cwd=root / "trillionnium",
                          env=cargo_environment(env), timeout=2400)
    events = [json.loads(line) for line in compiled.stdout.splitlines() if line]
    inputs.require(events and events[-1] == {"reason": "build-finished", "success": True},
                   "Incomplete real Cargo test build")
    artifacts = [row for row in events if row.get("reason") == "compiler-artifact"
                 and row["target"]["kind"] == ["lib"] and row["target"]["name"] == package.replace("-", "_")
                 and row["profile"]["test"] is True and row.get("executable")]
    inputs.require(len(artifacts) == 1, "Expected one actual library test executable")
    artifact = artifacts[0]
    executable, target = Path(artifact["executable"]), Path(env["CARGO_TARGET_DIR"])
    inputs.require(not artifact["fresh"] and executable.parent == target / "debug/deps"
                   and Path(artifact["target"]["src_path"]) == root / "trillionnium/crates" / package / "src/lib.rs"
                   and artifact["profile"]["debug_assertions"] is True
                   and artifact["profile"]["opt_level"] == ("3" if label == "node" else "0"),
                   "Actual test artifact source, freshness or original profile differs")
    if label != "provider":
        inputs.require(("hia-generation-prepare-native" in artifact["features"]) == native,
                       "Actual consumer feature selection differs")
    if label == "node":
        inputs.require("pq-native-openssl" in artifact["features"], "Original Node PQ feature was omitted")
        provider_environment(env)
        providers = [row for row in events if row.get("reason") == "build-script-executed"
                     and row["package_id"].endswith("#openssl-sys@0.9.117")]
        inputs.require(len(providers) == 1, "Actual openssl-sys build-script observation is missing")
        selected = providers[0]
        exact(selected["linked_paths"], ["native=" + str(Path(env["OPENSSL_DIR"]) / "lib")],
              "Actual openssl-sys link search selected another provider")
        inputs.require("static=ssl" in selected["linked_libs"] and "static=crypto" in selected["linked_libs"]
                       and not any(value in ("ssl", "crypto", "dylib=ssl", "dylib=crypto")
                                   for value in selected["linked_libs"]),
                       "Actual openssl-sys did not select both admitted static archives")
        inputs.save(context / "node-provider-build-script.json", selected)
    identity = ordinary(executable)
    with executable.open("rb") as stream:
        inputs.require(stream.read(4) == b"\x7fELF", "Actual test executable is not ELF")
    inputs.save(context / (label + "-artifact.json"), {"artifact": artifact, "identity": identity})
    package_cwd = root / "trillionnium/crates" / package
    listing = inputs.run(context, label + "-registry", [executable, selector, "--list", "--format", "terse"],
                         cwd=package_cwd, env=env, timeout=60)
    names = registered_tests(listing.stdout)
    ignored = ORIGINAL_NODE_IGNORED if label == "node" else {}
    ignored_listing = inputs.run(context, label + "-ignored-registry",
        [executable, selector, "--ignored", "--list", "--format", "terse"],
        cwd=package_cwd, env=env, timeout=60)
    exact(registered_tests(ignored_listing.stdout, allow_empty=True), sorted(ignored),
          "The exact original ignored registry changed or a new test was ignored")
    if expected is not None:
        exact(names, expected, "Original or required native tests disappeared or changed: " + label)
    if native and label in PACKAGES:
        symbols = public_symbols(context, label + "-elf-symbols", executable, env)
        inputs.require(all(symbols.get("trnm_g32_" + role + "_step") == "T" for role in ("fold", "prepare")),
                       "Native consumer ELF omitted a static HIA entry")
    if label == "node":
        dynamic = inputs.run(context, label + "-dynamic", ["readelf", "--dynamic", executable],
                             cwd=package_cwd, env=env, timeout=60).stdout.decode()
        inputs.require(not re.search(r"NEEDED.*\[(?:libssl|libcrypto)\.so", dynamic),
                       "Node used a dynamic system OpenSSL instead of the admitted static provider")
    run = inputs.run(context, label + "-execute",
                     [executable, selector, "--test-threads=1", "--format", "pretty"],
                     cwd=package_cwd, env=env, timeout=2400, check=False)
    inputs.require(run.returncode == 0, "Actual required Rust suite failed: " + label)
    observed = executed_tests(run.stdout, names, ignored)
    exact(ordinary(executable), identity, "Test ELF changed during real execution")
    return {"executable": str(executable), "identity": identity, "features": artifact["features"],
            "original_test_profile": artifact["profile"], "registry": names, "executed": observed}


def state_controls(context, archives, env):
    directory = Path(archives[0]["directory"])
    images = {}
    flags = "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions"
    for role in ("fold", "prepare"):
        image = context / ("state-" + role + ".so")
        raw = directory / (role + "-raw.o")
        before = ordinary(raw)
        inputs.run(context, "state-link-" + role, ["cc", "-shared", "-o", image, raw, flags],
                   cwd=ROOT, env=env, timeout=60)
        exact(ordinary(raw), before, "State control link changed the actual native object")
        images[role] = {"path": str(image), **ordinary(image)}
    process = inputs.run(context, "complete-state-controls", [
        sys.executable, "-B", "-m", "hia.platform.generation_streaming_prepare_v32.qualify_state",
        "--prepare-image", images["prepare"]["path"], "--fold-image", images["fold"]["path"]],
        cwd=ROOT, env=env, timeout=1200)
    observed = json.loads(process.stdout)
    fixed = {"status": "NATIVE_COMPLETE_STATE_CONTROLS_OBSERVED",
             "unchanged_count_root_controls": len(STATE_CONTROLS), "later_legal_suffix": True,
             "equivalent_record_permutation": True, "job_bytes": 512, "settlement_wire_bytes": 4096,
             "record_bytes": 5800, "private_record_banks": 46, "original_rust_compared": False,
             "public_node_qualified": False, "sha_collision_simulated": False, "production_activation": False}
    exact({key: observed[key] for key in fixed}, fixed, "Actual supplemental state controls differ")
    exact(sorted(observed["controls"]), sorted(STATE_CONTROLS), "A complete-state negative control is missing")
    inputs.require(type(observed["native_calls"]) is int and observed["native_calls"] > 0,
                   "State controls made no actual native calls")
    for role, image in images.items():
        inputs.require(observed[role + "_sha256"] == image["sha256"]
                       and ordinary(Path(image["path"])) == {key: image[key] for key in ("bytes", "sha256")},
                       "State controls executed a different native image")
    return {"observation": observed, "images": images, "linked_from_actual_consumer_objects": True,
            "substitute_for_node_execution": False}


def linked_consumers(context, suites, archives):
    module = importlib.import_module("hia.platform.generation_witness_constructor_v17.link_readback")
    inputs.require(Path(module.__file__).resolve(strict=True) ==
                   ROOT / "hia/platform/generation_witness_constructor_v17/link_readback.py",
                   "Actual machine-text reader belongs to another producer")
    Image, check = module.Image, module.check_object
    permitted = {"trnm_g32_fold_step", "trnm_g32_prepare_step"}
    directories = [Path(row["directory"]) for row in archives]
    objects = {role: (directories[0] / (role + ".o")).read_bytes() for role in ("fold", "prepare")}
    for directory in directories:
        for role, raw in objects.items():
            inputs.require((directory / (role + ".o")).read_bytes() == raw,
                           "Cargo builds supplied different native objects to the two consumers")
    result = {}
    for kind in ("m12", "node"):
        path = Path(suites[kind]["executable"])
        exact(ordinary(path), suites[kind]["identity"], "Executed native consumer ELF changed")
        raw = path.read_bytes()
        linked = Image(raw, 3)
        result[kind] = {"image": ordinary(path), "objects": {}, "rejected_data_controls": []}
        for role, object_bytes in objects.items():
            anchor = "trnm_g32_" + role + "_step"
            result[kind]["objects"][role] = check(raw, object_bytes, anchor, permitted)
            obj = Image(object_bytes, 1)
            object_section, offset, _, _ = obj.function(anchor)
            image_section, address, _, _ = linked.function(anchor)
            section = linked.sections[image_section]
            at = section[4] + address - section[3]
            changed = bytearray(raw)
            changed[at] ^= 1
            result[kind]["rejected_data_controls"].append(rejected(
                lambda: check(bytes(changed), object_bytes, anchor, permitted), role + "_linked_body_byte"))
            # Retarget only the declared entry address in copied symbol-table
            # bytes. No malformed ELF is written to disk or executed.
            changed = bytearray(raw)
            changed_symbols = 0
            for index, symbols in linked.tables.items():
                table = linked.sections[index]
                for position, symbol in enumerate(symbols):
                    name, info, target_section, value, _ = symbol
                    if name == anchor and target_section and info & 15 == 2:
                        struct.pack_into("<Q", changed, table[4] + 24 * position + 8, value + 1)
                        changed_symbols += 1
            inputs.require(changed_symbols > 0, "Entry-retargeting control had no actual symbol")
            result[kind]["rejected_data_controls"].append(rejected(
                lambda: check(bytes(changed), object_bytes, anchor, permitted), role + "_entry_retargeted"))
            relocations = [row for row in obj.sections if row[1] == 4 and row[7] == object_section and row[5]]
            inputs.require(relocations, "Native call-retargeting control had no actual relocation")
            location, info, addend = struct.unpack_from("<QQq", object_bytes, relocations[0][4])
            inputs.require(info & 0xffffffff == 4 and addend == -4,
                           "Unexpected control relocation shape")
            start = address - offset
            changed = bytearray(raw)
            relocated_at = section[4] + start - section[3] + location
            changed[relocated_at] ^= 1
            result[kind]["rejected_data_controls"].append(rejected(
                lambda: check(bytes(changed), object_bytes, anchor, permitted), role + "_call_retargeted"))
        exact(ordinary(path), suites[kind]["identity"], "Data controls changed the executed ELF")
        result[kind]["mutated_native_images_executed"] = False
    inputs.save(context / "linked-consumer-readback.json", result)
    return result


def qualify(input_receipt, expected_head, output, reference, provider):
    output = Path(output).resolve()
    reference, provider = Path(reference).resolve(strict=True), Path(provider).resolve(strict=True)
    inputs.require(not output.exists() and reference != ROOT and not reference.is_relative_to(ROOT)
                   and not ROOT.is_relative_to(reference)
                   and not any(output.is_relative_to(path) for path in (ROOT, reference)),
                   "Fresh independent current/reference/evidence directories are required")
    output.mkdir(parents=True)
    result = {"schema": 'trnm.hia-current-profile.generation-streaming-prepare-v32.v48-v64', "status": "FAIL",
              "expected_head": expected_head, "reference_head": REFERENCE, "contexts": {},
              "native_prepare_domain_qualified": False, "original_m12_registry_preserved": False,
              "original_node_generation_registry_preserved": False,
              "old_builds_or_results_reused": False, "whole_chain_native": False,
              "entire_node_native": False, "all_error_domains_qualified": False,
              "funded_full_w1_ignored_tests_qualified": False,
              "registry_sources_checked_by_qualification": False,
              "production_activation": False, "source_unchanged": False}
    before = reference_before = provider_before = extra_before = None
    registry_before = registry_module = registry_metadata = python_before = None
    env = None
    try:
        prepared, env = current_profile.load_inputs('generation-streaming-prepare-v32', input_receipt, ROOT, expected_head)
        graph_profiles = {("trnm.hia-public-exact-ci-inputs.current-v48-v64",
                           "trnm.generation-current-producer-graph.v48-v64"): "v48_v64"}
        graph_key = (prepared["schema"], prepared.get("producer_graph", {}).get("schema"))
        inputs.require(graph_key in graph_profiles and prepared["workspace_members"] == 30,
                       "V32 requires the separately admitted exact V32, V33 or V37 producer graph")
        graph_version = graph_profiles[graph_key]
        result["producer_input_schema"] = prepared["schema"]
        result["consumer_feature_domain"] = "hia-generation-prepare-native only"
        scoped = {"RUSTC": prepared["tools"]["rustc"]["path"], "CARGO_PROFILE_DEV_DEBUG": "0"}
        exact({name: env.get(name) for name in scoped}, scoped, "Prepared build-only scope differs")
        # The original SQLite I/O boundary requires the admitted absolute RUSTC.
        # Keep that identity; only remove the preparation-only debug override.
        del env["CARGO_PROFILE_DEV_DEBUG"]
        result["prepared_build_only_environment"] = {"CARGO_PROFILE_DEV_DEBUG": "0"}
        result["selected_rustc"] = prepared["tools"]["rustc"]
        python_before = build_python(env)
        result["native_build_python"] = python_before
        overrides = {"RUSTFLAGS", "RUSTDOCFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
            "CARGO_ENCODED_RUSTFLAGS", "CARGO_ENCODED_RUSTDOCFLAGS", "RUSTC_BOOTSTRAP",
            "CARGO_BUILD_TARGET", "CARGO_TARGET_DIR", "OPENSSL_LIB_DIR", "OPENSSL_INCLUDE_DIR",
            "OPENSSL_LIBS", "PKG_CONFIG_PATH", "PKG_CONFIG_LIBDIR", "CC", "CXX", "CFLAGS", "CXXFLAGS", "LDFLAGS"}
        inputs.require(not any(value for name, value in env.items() if name in overrides
                       or name.startswith(("CARGO_PROFILE_", "CARGO_SOURCE_", "CARGO_REGISTRIES_"))),
                       "Unadmitted Cargo/compiler/provider override")
        inputs.require(not any(value for name, value in env.items()
                               if name.startswith(("TRNM_V32_GRAPH_TEST_", "TRNM_V33_GRAPH_TEST_", "TRNM_V37_GRAPH_TEST_", "TRNM_V39_GRAPH_TEST_"))),
                       "Public graph controls must use actual Cargo metadata")
        env["OPENSSL_NO_VENDOR"] = "1"
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "producer-before.json", before)
        result["ci_sources"] = {name: before["sources"][name] for name in CI_FILES}
        graph_sources = ["scripts/ci/hia_current_cargo_graph_v48_v64.py",
                         "scripts/ci/test_hia_current_cargo_graph_v48_v64.py"]
        if graph_version in ("v37", "v39"):
            graph_sources.append("scripts/ci/test_hia_exact_ci_inputs_v37.py")
        if graph_version == "v39":
            graph_sources.append("scripts/ci/test_hia_exact_ci_inputs_v39.py")
        for name in graph_sources:
            result["ci_sources"][name] = before["sources"][name]
        reference_before = reference_snapshot(reference, output, "before", env)
        extra_before = {"producer": extra_compiled_snapshot(ROOT, expected_head),
                        "reference": extra_compiled_snapshot(reference, REFERENCE)}
        inputs.save(output / "compiled-inputs-before.json", extra_before)
        result["extra_compiled_input_count_per_source"] = len(EXTRA_COMPILED_INPUTS)
        exact(before["sources"][ORIGINAL_NODE_IGNORED_SOURCE],
              reference_before["sources"][ORIGINAL_NODE_IGNORED_SOURCE],
              "The original funded heavy-test definitions or ignore attributes changed")
        original_heavy = (reference / ORIGINAL_NODE_IGNORED_SOURCE).read_bytes()
        original_blob = hashlib.sha1(b"blob " + str(len(original_heavy)).encode() + b"\0" +
                                     original_heavy, usedforsecurity=False).hexdigest()
        inputs.require(original_blob == ORIGINAL_NODE_IGNORED_BLOB,
                       "The original ignored definitions do not match the exact a78 Git blob")
        result["original_ignored_tests"] = {
            "source": ORIGINAL_NODE_IGNORED_SOURCE, "git_blob": original_blob,
            "identity": reference_before["sources"][ORIGINAL_NODE_IGNORED_SOURCE],
            "names_and_reasons": ORIGINAL_NODE_IGNORED, "qualified": False,
            "current_file_identical_to_reference": True}
        inputs.save(output / "original-ignored-tests.json", result["original_ignored_tests"])
        inputs.require(reference_before["sources"]["scripts/ci/prepare_pq_provider.sh"]["sha256"] ==
                       before["sources"]["scripts/ci/prepare_pq_provider.sh"]["sha256"],
                       "The same original PQ preparation must serve all contexts")
        provider_before = provider_snapshot(provider, env, before)
        inputs.save(output / "provider-before.json", provider_before)
        retain(provider, output / "provider/provider.json")
        prefix = Path(env["OPENSSL_DIR"])
        for name in provider_before["inputs"]:
            retain(Path(name), output / "provider/inputs" / Path(name).relative_to(prefix))
        cargo = Path(env["TRNM_HIA_RUSTC"]).with_name("cargo")
        inputs.run(output, "source-fmt", [cargo, "fmt", "--all", "--", "--check"],
                   cwd=ROOT / "trillionnium", env=env, timeout=180)
        inputs.run(output, "source-graph-controls", [sys.executable, "-B",
                   CI_ROOT / "test_hia_current_cargo_graph_v48_v64.py", "-v"],
                   cwd=ROOT, env=env, timeout=180)
        inputs.run(output, "source-migration", [sys.executable, "-B", "-m", "hia.tools.check_migration"],
                   cwd=ROOT, env=env, timeout=300)
        registry_module = importlib.import_module("hia_registry_source_snapshot")
        inputs.require(Path(registry_module.__file__).resolve(strict=True) ==
                       CI_ROOT / "hia_registry_source_snapshot.py", "Foreign registry source admission")
        inputs.run(output, "registry-source-controls", [sys.executable, "-B",
                   CI_ROOT / "test_hia_registry_source_snapshot.py", "-v"], cwd=ROOT, env=env, timeout=180)
        # Resolve the explicit native/PQ graph before the immutable cache
        # interval. Cargo may unpack the five optional original archives here;
        # no source, lockfile, default-graph rule or compiled target is changed.
        metadata = inputs.run(output, "native-registry-metadata", [cargo, "metadata", "--locked",
            "--offline", "--format-version=1", "--manifest-path", ROOT / "trillionnium/Cargo.toml",
            "--features", "trnm-pon-node/pq-native-openssl,trnm-pon-node/hia-generation-prepare-native"],
            cwd=ROOT / "trillionnium", env=env, timeout=180)
        registry_metadata = json.loads(metadata.stdout)
        registry_before = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
        inputs.require(registry_before["locked_registry_packages"] == 162
                       and registry_before["active_registry_packages"] == 162
                       and registry_before["materialized_registry_packages"] == 162,
                       "The actual native/PQ source domain is incomplete")
        inputs.save(output / "registry-before.json", registry_before)
        rust_tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
        inputs.require(Path(rust_tools.__file__).resolve(strict=True) ==
                       ROOT / "hia/platform/auth_delta_candidate/run_signed_h1.py",
                       "Cargo-context admission belongs to another producer")
        additions = {name: declared_tests(name) for name in ("m12", "node", "provider")}
        result["declared_native_tests"] = additions
        baseline = {}
        for name, root, backend in (
                ("reference-default", reference, None), ("current-default", ROOT, None),
                ("native-direct", ROOT, "direct"), ("native-selfhost", ROOT, "selfhost")):
            context = output / name
            context.mkdir()
            target, temporary = context / "target", context / "tmp"
            inputs.require(not target.exists(), "A supposedly fresh Cargo target already exists")
            temporary.mkdir()
            runtime = {**env, "CARGO_TARGET_DIR": str(target), "TMPDIR": str(temporary)}
            if backend is not None:
                runtime.update(TRNM_HIA_PREPARE_BACKEND=backend,
                    TRNM_HIA_PREPARE_COMPILER=env["HIA_NATIVE_COMPILER"],
                    TRNM_HIA_PREPARE_COMPILER_SHA256=env["HIA_NATIVE_COMPILER_SHA256"])
            else:
                for key in ("TRNM_HIA_PREPARE_BACKEND", "TRNM_HIA_PREPARE_COMPILER",
                            "TRNM_HIA_PREPARE_COMPILER_SHA256"):
                    runtime.pop(key, None)
            rust_tools.check_cargo_context(root / "trillionnium", runtime)
            row = {"status": "RUNNING", "root": str(root), "backend": backend, "target": str(target),
                   "fresh_target": True, "provider_environment": {key: runtime[key] for key in PQ_KEYS},
                   "suites": {}}
            result["contexts"][name] = row
            extra_role = "reference" if name == "reference-default" else "producer"
            extra_head = REFERENCE if extra_role == "reference" else expected_head
            extra_start = extra_compiled_snapshot(root, extra_head)
            exact(extra_start, extra_before[extra_role], "Compiled inputs changed before a context")
            inputs.save(context / "compiled-inputs-before.json", extra_start)
            registry_start = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
            exact(registry_start, registry_before, "Actual registry sources changed before a context")
            inputs.save(context / "registry-before.json", registry_start)
            selected_environment = {key: runtime[key] for key in (
                "CARGO_HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
                "CARGO_NET_OFFLINE", "TMPDIR", "TRNM_HIA_RUSTC", "RUSTC", "TRNM_HIA_PYTHON",
                "HIA_TOOLCHAIN_ROOT", "HIA_NATIVE_COMPILER", "HIA_NATIVE_COMPILER_SHA256",
                "OPENSSL_NO_VENDOR", "PATH", *PQ_KEYS)}
            selected_environment.update({key: runtime[key] for key in (
                "TRNM_HIA_PREPARE_BACKEND", "TRNM_HIA_PREPARE_COMPILER",
                "TRNM_HIA_PREPARE_COMPILER_SHA256") if key in runtime})
            selected_environment["build_only_environment"] = {
                "LD_LIBRARY_PATH": cargo_environment(runtime)["LD_LIBRARY_PATH"]}
            inputs.save(context / "environment.json", selected_environment)
            if name != "reference-default":
                clippy = [cargo, "clippy", "--workspace", "--all-targets", "--locked", "--offline"]
                if backend is not None:
                    clippy += ["--features", "trnm-service-settlement/hia-generation-prepare-native,"
                               "trnm-pon-node/hia-generation-prepare-native,trnm-pon-node/pq-native-openssl"]
                clippy += ["--", "-D", "warnings"]
                inputs.run(context, "workspace-strict-clippy", clippy,
                           cwd=ROOT / "trillionnium", env=cargo_environment(runtime), timeout=2400)
            for kind, (package, selector) in PACKAGES.items():
                features = ["pq-native-openssl"] if kind == "node" else []
                if backend is not None:
                    features.append("hia-generation-prepare-native")
                expected = None if name == "reference-default" else sorted(
                    baseline[kind] + (additions[kind] if backend is not None else []))
                row["suites"][kind] = library_suite(context, root, package, selector, features,
                                                    runtime, expected, backend is not None, kind)
                if name == "reference-default":
                    baseline[kind] = row["suites"][kind]["registry"]
                    inputs.require(not set(baseline[kind]) & set(additions[kind]),
                                   "Native additions collide with an original test")
            if name != "reference-default":
                row["suites"]["provider"] = library_suite(context, root, BOUNDARY, "",
                    ["native"] if backend is not None else [], runtime, additions["provider"],
                    backend is not None, "provider")
            if backend is not None:
                audit = context / "native-readback"
                audit.mkdir()
                with reader_environment(prepared, runtime):
                    row["native_archives"] = native_archives(audit, target, backend, before, runtime)
                row["linked_consumers"] = linked_consumers(context, row["suites"], row["native_archives"])
                row["complete_state_controls"] = state_controls(context, row["native_archives"], runtime)
            else:
                inputs.require(not list(target.glob("debug/build/trnm-generation-prepare-boundary-*/out/*.a")),
                               "A default context unexpectedly built the native backend")
            rust_tools.check_cargo_context(root / "trillionnium", runtime)
            compiled = compiled_dependencies(root, target,
                reference_before if extra_role == "reference" else before, extra_start)
            inputs.save(context / "actual-compiled-inputs.json", compiled)
            row["actual_compiler_dependencies"] = {
                "dep_info_count": len(compiled["dep_infos"]),
                "admitted_input_count": len(compiled["source_inputs"]),
                "extra_inputs": compiled["extra_inputs"],
                "receipt": ordinary(context / "actual-compiled-inputs.json")}
            extra_end = extra_compiled_snapshot(root, extra_head)
            exact(extra_end, extra_start, "Actual compiled inputs changed during a context")
            inputs.save(context / "compiled-inputs-after.json", extra_end)
            row["extra_compiled_inputs_unchanged"] = True
            registry_end = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
            exact(registry_end, registry_start, "Actual compiled registry sources changed during a context")
            inputs.save(context / "registry-after.json", registry_end)
            row["registry_source_interval"] = {"before": ordinary(context / "registry-before.json"),
                                               "after": ordinary(context / "registry-after.json"),
                                               "locked_and_materialized_packages": 162}
            row["status"] = "EXECUTED"
            inputs.save(context / "result.json", row)
        for kind in ("m12", "node", "provider"):
            exact(result["contexts"]["native-direct"]["suites"][kind]["registry"],
                  result["contexts"]["native-selfhost"]["suites"][kind]["registry"],
                  "The two actual native backends ran different test registries")
        current_profile.load_inputs('generation-streaming-prepare-v32', input_receipt, ROOT, expected_head)
        result["status"] = "PENDING_SOURCE_INTERVAL"
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        intervals = []
        if extra_before is not None:
            try:
                extra_after = {"producer": extra_compiled_snapshot(ROOT, expected_head),
                               "reference": extra_compiled_snapshot(reference, REFERENCE)}
                inputs.save(output / "compiled-inputs-after.json", extra_after)
                exact(extra_after, extra_before, "Actual compiled inputs changed across qualification")
                intervals.append("compiled")
            except Exception as error:
                result.update(status="FAIL", compiled_input_interval_failure=repr(error))
                (output / "compiled-input-interval-failure.txt").write_text(traceback.format_exc())
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / "producer-after.json", after)
                exact(after, before, "Actual producer changed during the qualification")
                intervals.append("producer")
            except Exception as error:
                result.update(status="FAIL", producer_interval_failure=repr(error))
                (output / "producer-interval-failure.txt").write_text(traceback.format_exc())
        if reference_before is not None:
            try:
                after = reference_snapshot(reference, output, "after", env)
                exact(after, reference_before, "Independent original source changed")
                intervals.append("reference")
            except Exception as error:
                result.update(status="FAIL", reference_interval_failure=repr(error))
                (output / "reference-interval-failure.txt").write_text(traceback.format_exc())
        if provider_before is not None:
            try:
                after = provider_snapshot(provider, env, before)
                inputs.save(output / "provider-after.json", after)
                exact(after, provider_before, "Actual static PQ provider changed")
                intervals.append("provider")
            except Exception as error:
                result.update(status="FAIL", provider_interval_failure=repr(error))
                (output / "provider-interval-failure.txt").write_text(traceback.format_exc())
        if registry_before is not None:
            try:
                after = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
                inputs.save(output / "registry-after.json", after)
                exact(after, registry_before, "Actual registry sources changed across the qualification")
                intervals.append("registry")
            except Exception as error:
                result.update(status="FAIL", registry_interval_failure=repr(error))
                (output / "registry-interval-failure.txt").write_text(traceback.format_exc())
        if python_before is not None:
            try:
                after = {"path": python_before["path"], **ordinary(Path(python_before["path"]))}
                exact(after, python_before, "The actual native build interpreter changed")
                inputs.save(output / "native-build-python-after.json", after)
                intervals.append("python")
            except Exception as error:
                result.update(status="FAIL", python_interval_failure=repr(error))
                (output / "python-interval-failure.txt").write_text(traceback.format_exc())
        result["source_unchanged"] = sorted(intervals) == ["compiled", "producer", "provider", "python", "reference", "registry"]
        if result["status"] == "PENDING_SOURCE_INTERVAL" and result["source_unchanged"]:
            result.update(status="PASS", native_prepare_domain_qualified=True,
                          original_m12_registry_preserved=True, original_node_generation_registry_preserved=True,
                          registry_sources_checked_by_qualification=True)
        inputs.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "output", "reference-root", "pq-provider"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output, args.reference_root, args.pq_provider)
    print(json.dumps({key: result.get(key) for key in (
        "status", "expected_head", "native_prepare_domain_qualified", "original_m12_registry_preserved",
        "original_node_generation_registry_preserved", "source_unchanged", "failure")}, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
