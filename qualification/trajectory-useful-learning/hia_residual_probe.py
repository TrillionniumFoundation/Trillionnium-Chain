"""Execute the pinned HIA QRR1 kernel on a real, bounded Rust head fit.

All samples are generated locally. This is a numerical interoperability probe,
not a new owner, production loader, consensus verifier or speed benchmark.
Only the original four-coordinate kernel is compiled; no HIA tree is copied into
main. The native compiler is mandatory, with no Python-emitter fallback.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
from fractions import Fraction


CHAIN_REVISION = "f11f84e83efb62e46dd8e1b23fc58fb041af00ec"
TOOLCHAIN_REVISION = "f33d8da316de8fdf27b504371f1a5310997ff548"
SOURCE_PATH = "hia/src/verification/q24_ridge_residual.hepta"
SOURCE_SHA256 = "119ad27b202b264a6ff0cc2c236219e77bed7246e11b3db910f7c3d080837fba"
SOURCE_GIT_BLOB = "24b06341ac255eba900059876580e3827e7fa537"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
Q = 1 << 24
FRAME = struct.Struct("<4sI4i4qQiIq")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def command(argv, **kwargs):
    return subprocess.run(argv, check=True, capture_output=True, timeout=30, **kwargs)


def git_bytes(repository, *args):
    return command(
        ["git", "--no-optional-locks", "-C", str(repository), *args],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    ).stdout


def pinned_source(repository, toolchain, compiler):
    require(platform.system() == "Linux" and platform.machine() == "x86_64",
            "This pinned native profile requires Linux x86-64")
    raw = git_bytes(repository, "show", CHAIN_REVISION + ":" + SOURCE_PATH)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(sha256(raw) == SOURCE_SHA256 and blob == SOURCE_GIT_BLOB,
            "Original HIA source bytes differ")
    lock_raw = git_bytes(repository, "show", CHAIN_REVISION + ":hia/toolchain.lock.json")
    binding_raw = git_bytes(repository, "show", CHAIN_REVISION + ":hia/qualification/compiler-binding.json")
    lock, binding = json.loads(lock_raw), json.loads(binding_raw)
    require(lock["revision"] == TOOLCHAIN_REVISION and lock["target"] == "x86_64-linux-gnu",
            "Candidate toolchain lock differs")
    require(binding["compiler_sha256"] == COMPILER_SHA256
            and binding["toolchain_revision"] == TOOLCHAIN_REVISION,
            "Candidate compiler binding differs")
    require(git_bytes(toolchain, "rev-parse", "HEAD").decode().strip() == TOOLCHAIN_REVISION,
            "Toolchain revision differs")
    require(not git_bytes(toolchain, "status", "--porcelain=v1", "--untracked-files=no"),
            "Toolchain has tracked modifications")
    executable = compiler.read_bytes()
    require(sha256(executable) == COMPILER_SHA256, "Native compiler bytes differ")
    sys.path.insert(0, str(toolchain))
    import hepta
    require(Path(hepta.__file__).resolve().parent == toolchain / "hepta",
            "Different Hepta Python package loaded")
    provenance = {
        "candidate_revision": CHAIN_REVISION, "source_path": SOURCE_PATH,
        "source_sha256": sha256(raw), "source_git_blob": blob,
        "toolchain_revision": TOOLCHAIN_REVISION,
        "toolchain_tracked_clean": True, "toolchain_lock_sha256": sha256(lock_raw),
        "compiler_binding_sha256": sha256(binding_raw),
        "compiler_sha256": sha256(executable),
        "compiler_binding_scope": "original candidate binding; not rerun full compiler qualification",
    }
    return raw, executable, provenance


def build_kernel(raw, executable, directory):
    import fcntl
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    from hepta.object_symbols import inspect_object_symbols
    from hepta.elf_shared_abi import inspect_owned_shared_elf

    checked = assemble_program(raw)
    value = checked.as_dict()
    require(value["schema"] == "hepta.hia.program.v8", "Core schema differs")
    first = value["functions"][0]
    require(first["name"] == "f0" and first["returns"] == ["u32"]
            and [p["type"] for p in first["params"]] == ["readbuf", "mutbuf", "mutbuf"],
            "Original borrowed entry profile differs")
    # Exact stock backend selection from hia/tools/toolchain.py. No body changes.
    value["module"] = "selfhost_elf"
    wire = render_assembly(value).encode()
    captured = os.memfd_create("qrr1-pinned-compiler", os.MFD_ALLOW_SEALING)
    try:
        offset = 0
        while offset < len(executable):
            written = os.write(captured, executable[offset:])
            require(written > 0, "Short compiler capture")
            offset += written
        os.fchmod(captured, 0o500)
        fcntl.fcntl(captured, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        emitted = command(["/proc/self/fd/" + str(captured)], input=wire,
                          env={"PATH": ""}, pass_fds=(captured,))
    finally:
        os.close(captured)
    require(not emitted.stderr, "Compiler emitted diagnostics")
    inventory = inspect_object_symbols(emitted.stdout, "ELF64", 62)
    require(inventory["defined"] == frozenset({"f0"})
            and inventory["undefined"] <= {"calloc", "free"}, "Object ABI differs")
    obj, library = directory / "residual.o", directory / "residual.so"
    obj.write_bytes(emitted.stdout)
    linker = shutil.which("ld")
    require(linker is not None, "External stock linker unavailable")
    command([linker, "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
             "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
             str(obj), "-lc", "-o", str(library)])
    artifact = library.read_bytes()
    inspect_owned_shared_elf(artifact, ("f0",))
    return library, {
        "backend": "pinned-native-selfhost", "compiler_wire_sha256": sha256(wire),
        "core_sha256": checked.sha256, "object_sha256": sha256(emitted.stdout),
        "artifact_sha256": sha256(artifact), "artifact_bytes": len(artifact),
        "linker_sha256": sha256(Path(linker).read_bytes()),
        "linker_version": command([linker, "--version"]).stdout.decode().splitlines()[0],
        "python_emitter_used": False, "fallback_used": False,
    }


def fixture():
    numerators = [
        (4, 0, 0), (0, 4, 0), (0, 0, 4), (4, 4, 4), (-4, 4, 0),
        (2, -2, 4), (-4, -4, 4), (1, 3, -2), (3, -1, 1),
        (-2, 1, -3), (2, 2, 0), (0, -4, -4),
    ]
    rows = []
    for index, triple in enumerate(numerators):
        x = [a * (Q // 4) for a in triple]
        y = [(3 * x[0] - 2 * x[1] + x[2]) // 4 + Q // 8,
             (-x[0] + x[1] + 2 * x[2]) // 4 - Q // 4]
        rows.append({"sample_id": sha256(f"qrr1-synthetic-row-{index}".encode()),
                     "features_q24": x, "targets_q24": y})
    return {
        "cell_id": "synthetic.qrr1.bridge", "generation": 1,
        "encoder_digest": "11" * 32, "feature_schema_digest": "22" * 32,
        "normalization_digest": "33" * 32, "target_units_digest": "44" * 32,
        "action_ids": ["action.first", "action.second"], "feature_width": 3,
        "prior_weights_q24": [Q // 16, -Q // 16, 0, 0, Q // 16, -Q // 16,
                              Q // 100, Q // 100, Q // 100, 0, 0, 0],
        "prior_bias_q24": [Q // 8, -Q // 8, Q // 8, Q // 8],
        "abstain_threshold_q24": Q // 2, "regularization_q24": Q,
        "shards": [rows[:5], rows[5:]],
    }


def moments(request):
    gram = [[0] * 4 for _ in range(4)]
    rhs = [[0] * 4 for _ in range(2)]
    for shard in request["shards"]:
        for row in shard:
            x = [*row["features_q24"], Q]
            for i in range(4):
                for j in range(4):
                    gram[i][j] += x[i] * x[j]
                for action in range(2):
                    rhs[action][i] += x[i] * row["targets_q24"][action]
    require(any(gram[i][j] for i in range(4) for j in range(4) if i != j),
            "Fixture must exercise a full, nondiagonal Gram")
    return gram, rhs


def residual(weights, column, ridge, prior, target, index):
    return sum(w * s for w, s in zip(weights, column, strict=True)) + Q * (
        ridge * (weights[index] - prior) - target)


def make_frame(index, weights, column, ridge, prior, target, claim=None):
    require(len(weights) == len(column) == 4 and 0 <= index < 4, "QRR1 only supports four coordinates")
    require(all(abs(w) <= 8 * Q for w in [*weights, prior]), "QRR1 weight range")
    require(all(abs(s) <= 1 << 62 for s in [*column, target]), "QRR1 moment range")
    require(1 <= ridge <= 1_000_000 * Q, "QRR1 positive ridge range")
    actual = residual(weights, column, ridge, prior, target, index)
    claim = actual if claim is None else claim
    return (FRAME.pack(b"QRR1", index, *weights, *column, ridge, prior, 0, target)
            + claim.to_bytes(16, "little", signed=True)), actual


def solve_exact(matrix, vector):
    """Independent small Fraction elimination, not the Rust Cholesky solver."""
    a = [[Fraction(x) for x in row] + [Fraction(y)] for row, y in zip(matrix, vector, strict=True)]
    for j in range(4):
        pivot = next(i for i in range(j, 4) if a[i][j])
        a[j], a[pivot] = a[pivot], a[j]
        divisor = a[j][j]
        a[j] = [x / divisor for x in a[j]]
        for i in range(4):
            if i != j:
                multiplier = a[i][j]
                a[i] = [x - multiplier * y for x, y in zip(a[i], a[j], strict=True)]
    return [a[i][-1] for i in range(4)]


def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate": float(value)}


def prepare_cases(request, fitted):
    gram, rhs = moments(request)
    ridge = request["regularization_q24"]
    matrix = [[Fraction(gram[i][j], Q**2) + (Fraction(ridge, Q) if i == j else 0)
               for j in range(4)] for i in range(4)]
    cases, exact_residuals, total_gap = [], [], Fraction(0)
    coefficient_errors = []
    for action in range(2):
        weights = fitted["weights_q24"][action * 3:(action + 1) * 3] + [fitted["bias_q24"][action]]
        priors = request["prior_weights_q24"][action * 3:(action + 1) * 3] + [request["prior_bias_q24"][action]]
        vector = [Fraction(rhs[action][i] + ridge * priors[i], Q**2) for i in range(4)]
        optimum = solve_exact(matrix, vector)
        error = [Fraction(w, Q) - want for w, want in zip(weights, optimum, strict=True)]
        coefficient_errors.extend(abs(x) * Q for x in error)
        total_gap += sum(error[i] * matrix[i][j] * error[j] for i in range(4) for j in range(4))
        for i in range(4):
            column = [gram[j][i] for j in range(4)]
            wire, actual = make_frame(i, weights, column, ridge, priors[i], rhs[action][i])
            cases.append({"name": f"rust-action-{action}-coordinate-{i}", "wire_hex": wire.hex(),
                          "expected_status": 0, "residual_q72": str(actual)})
            exact_residuals.append(actual)
    require([str(x) for x in exact_residuals] == fitted["exact_normal_residual_q72"],
            "Rust exact residuals differ from Python integers")
    require(max(coefficient_errors) <= Fraction(1, 2), "Native head differs by more than half a Q24 step")
    require(any(exact_residuals), "Rounded fixture must exhibit a nonzero residual")
    bound = Fraction(sum(r * r for r in exact_residuals), Q**5 * ridge)
    require(0 <= total_gap <= bound, "Exact objective-gap inequality failed")

    # A separate, exactly solvable diagonal normal equation: G=I, lambda=1,
    # prior=w and RHS=w. Its Q72 residual is exactly zero in all coordinates.
    exact_weights = [Q // 4, -Q // 2, Q, 0]
    for i in range(4):
        column = [Q**2 if j == i else 0 for j in range(4)]
        wire, actual = make_frame(i, exact_weights, column, Q, exact_weights[i], Q * exact_weights[i])
        require(actual == 0, "Exact-solution control construction failed")
        cases.append({"name": f"exact-solution-{i}", "wire_hex": wire.hex(),
                      "expected_status": 0, "residual_q72": "0"})

    # A deliberately unsolved, ordinary in-range equation. Truthful residual
    # reporting must pass; claiming zero for the same equation must refuse.
    unsolved, actual = make_frame(0, [Q, 0, 0, 0], [Q**2, 0, 0, 0], Q, 0, 0)
    cases.append({"name": "truthful-large-nonzero-residual", "wire_hex": unsolved.hex(),
                  "expected_status": 0, "residual_q72": str(actual)})
    wrong, _ = make_frame(0, [Q, 0, 0, 0], [Q**2, 0, 0, 0], Q, 0, 0, claim=0)
    cases.append({"name": "incorrect-zero-residual-declaration", "wire_hex": wrong.hex(),
                  "expected_status": 103, "residual_q72": str(actual)})
    return cases, {
        "gram_q48": [[str(x) for x in row] for row in gram],
        "rhs_q48": [[str(x) for x in row] for row in rhs],
        "normal_residual_q72": [str(x) for x in exact_residuals],
        "maximum_coefficient_error_q24_units": fraction_record(max(coefficient_errors)),
        "exact_regularized_objective_gap": fraction_record(total_gap),
        "exact_objective_gap_upper_bound": fraction_record(bound),
        "nonzero_kernel_acceptance_does_not_certify_optimality": True,
        "full_nondiagonal_gram_exercised": True,
    }


def native_worker():
    """Fresh standard-library-only process; no HIA interpreter/compiler loaded."""
    import ctypes
    import fcntl
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    request = json.load(sys.stdin)
    raw = Path(request["library"]).read_bytes()
    require(sha256(raw) == request["artifact_sha256"], "Artifact changed before invocation")
    captured = os.memfd_create("qrr1-native-artifact", os.MFD_ALLOW_SEALING)
    try:
        offset = 0
        while offset < len(raw):
            written = os.write(captured, raw[offset:])
            require(written > 0, "Short artifact capture")
            offset += written
        fcntl.fcntl(captured, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        library = ctypes.CDLL("/proc/self/fd/" + str(captured))
    finally:
        os.close(captured)
    call = library.f0
    call.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    call.restype = ctypes.c_uint64
    guard, answers = b"qrr1-buffer-guard", []
    for case in request["cases"]:
        wire = bytes.fromhex(case["wire_hex"])
        require(len(wire) == 96, "This probe only invokes the exact regular QRR1 layout")
        payloads = [wire, b"\xa5" * 32, b"scratch-stays"]
        buffers = [ctypes.create_string_buffer(guard + value + guard) for value in payloads]
        arguments = []
        for buffer, payload in zip(buffers, payloads, strict=True):
            arguments.extend([ctypes.addressof(buffer) + len(guard), len(payload)])
        status = call(*arguments)
        observed = []
        for buffer, payload in zip(buffers, payloads, strict=True):
            require(buffer.raw[:len(guard)] == guard
                    and buffer.raw[len(guard) + len(payload):] == guard + b"\0",
                    "Native output guard changed")
            observed.append(buffer.raw[len(guard):len(guard) + len(payload)])
        require(observed[0] == wire and observed[2] == payloads[2], "Read-only/scratch data changed")
        answers.append({"name": case["name"], "abi_status": status >> 32,
                        "status": status & 0xffffffff, "output_hex": observed[1].hex(),
                        "input_scratch_and_guards_unchanged": True})
    print(json.dumps({"artifact_sha256": sha256(raw), "cases": answers,
                      "hepta_modules_loaded": [x for x in sys.modules if x.startswith("hepta")]}))


def run(args):
    raw, executable, provenance = pinned_source(args.candidate_repository, args.toolchain_root, args.compiler)
    native_bytes = args.head_fitter.read_bytes()
    request = fixture()
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    response = command([str(args.head_fitter)], input=encoded)
    require(not response.stderr, "Rust head fitter emitted diagnostics")
    fitted = json.loads(response.stdout)
    require(fitted["profile"] == "hepta.head-ridge.offline-research.v1"
            and fitted["training_or_publication_permission"] is False,
            "Research head fitter profile differs")
    require(fitted["sample_count"] == 12, "Rust sample count differs")
    require(fitted["weights_q24"][6:] == request["prior_weights_q24"][6:]
            and fitted["bias_q24"][2:] == request["prior_bias_q24"][2:],
            "Nonaction rows changed")
    cases, arithmetic = prepare_cases(request, fitted)
    with tempfile.TemporaryDirectory(prefix="qrr1-bridge-") as temporary:
        library, build = build_kernel(raw, executable, Path(temporary))
        wire = json.dumps({"library": str(library), "artifact_sha256": build["artifact_sha256"],
                           "cases": [{"name": c["name"], "wire_hex": c["wire_hex"]} for c in cases]})
        observed = command([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
                            "--native-worker"], input=wire.encode())
        require(not observed.stderr, "Native worker emitted diagnostics")
        result = json.loads(observed.stdout)
        require(result["artifact_sha256"] == build["artifact_sha256"]
                and result["hepta_modules_loaded"] == []
                and len(result["cases"]) == len(cases), "Native worker identity differs")
        for expected, actual in zip(cases, result["cases"], strict=True):
            require(actual["name"] == expected["name"] and actual["abi_status"] == 0
                    and actual["status"] == expected["expected_status"], "Native arithmetic status differs")
            output = bytes.fromhex(actual["output_hex"])
            desired = (int(expected["residual_q72"]).to_bytes(16, "little", signed=True)
                       + b"\xa5" * 16) if expected["expected_status"] == 0 else b"\xa5" * 32
            require(output == desired, "Native signed residual/output suffix differs")
    require(args.head_fitter.read_bytes() == native_bytes and args.compiler.read_bytes() == executable,
            "Native executable changed during probe")
    require(git_bytes(args.candidate_repository, "show", CHAIN_REVISION + ":" + SOURCE_PATH) == raw,
            "Candidate source changed during probe")
    provenance["rust_head_fitter_sha256"] = sha256(native_bytes)
    if args.head_source_manifest:
        manifest_raw = args.head_source_manifest.read_bytes()
        provenance["rust_source_manifest_sha256"] = sha256(manifest_raw)
        provenance["rust_source_manifest"] = json.loads(manifest_raw)
        provenance["rust_source_manifest_scope"] = "supplied build record; source map alone is not a compiler proof"
    return {
        "schema": "trnm.hia.rust-head-qrr1-bridge.v1", "status": "PASS",
        "harness_sha256": sha256(Path(__file__).read_bytes()),
        "python": platform.python_version(), "system": platform.system(), "machine": platform.machine(),
        "provenance": provenance, "hia_build": build,
        "input_sha256": sha256(encoded), "rust_input": request, "rust_output": fitted,
        "arithmetic": arithmetic, "case_count": len(cases),
        "successful_residual_checks": sum(c["expected_status"] == 0 for c in cases),
        "incorrect_claim_refusals": sum(c["expected_status"] != 0 for c in cases),
        "cases": [{**c, **a} for c, a in zip(cases, result["cases"], strict=True)],
        "claims": {"synthetic_inputs_only": True, "actual_rust_fitter_executed": True,
                   "actual_hia_native_code_executed": True, "q48_moments_preserved_exactly": True,
                   "q72_outputs_match_rust_and_python": True, "only_three_features_plus_bias": True,
                   "full_head_dimension_coverage": False, "training_speed_advantage_established": False,
                   "model_quality_established": False, "production_or_consensus_admission": False},
    }


def main():
    if sys.argv[1:] == ["--native-worker"]:
        native_worker()
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-repository", type=Path, required=True)
    parser.add_argument("--toolchain-root", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--head-fitter", type=Path, required=True)
    parser.add_argument("--head-source-manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for key in ("candidate_repository", "toolchain_root", "compiler", "head_fitter", "head_source_manifest"):
        value = getattr(args, key)
        if value is not None:
            setattr(args, key, value.resolve(strict=True))
    require(not args.output.exists(), "Output already exists; retain prior observation under its original name")
    try:
        report = run(args)
    except Exception as error:
        failure = {"schema": "trnm.hia.rust-head-qrr1-bridge.v1", "status": "FAILED",
                   "error_type": type(error).__name__, "error": str(error),
                   "harness_sha256": sha256(Path(__file__).read_bytes())}
        args.output.write_text(json.dumps(failure, indent=2) + "\n")
        raise
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "cases": report["case_count"],
                      "artifact_sha256": report["hia_build"]["artifact_sha256"],
                      "output": str(args.output)}))


if __name__ == "__main__":
    main()
