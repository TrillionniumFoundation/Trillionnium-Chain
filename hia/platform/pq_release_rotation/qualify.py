"""Full original release tests and natural native root rotation and event recovery qualification."""
from pathlib import Path
import argparse
import concurrent.futures
import copy
import json
import os
import shutil
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_rotation import contract
from hia.platform.pq_release_rotation.build import Build
from hia.platform.pq_release_transition.build import Build as TransitionBuild
from hia.platform.pq_release_rotation.qualification import original, emitter_controls, readback, readback_controls
from hia.platform.pq_release_rotation.qualification import native_readback as native_readback_module
from hia.platform.pq_release_owner.build import Build as InitialBuild, require_owner_addressing
from hia.platform.pq_auth.build_owned import Build as PqBuild
from hia.tools import ml_dsa_original, qualify_ml_dsa


def integrity_controls(output, first, second, inputs, native_build):
    out = Path(output)
    out.mkdir()
    names = []
    def rejected(name, action):
        try:
            action()
        except (ValueError, AssertionError):
            names.append(name)
        else:
            raise ValueError("Changed evidence was accepted: " + name)
    image = Path(native_build) / "pq-release-rotation.so"
    changed = out / "changed-image.bin"
    raw = image.read_bytes()
    changed.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    rejected("image", lambda: contract.require_identity(changed, contract.IMAGE))
    changed_object = out / "changed-object.bin"
    changed_object.write_bytes((Path(native_build) / "rotation-owned.o").read_bytes() + b"\0")
    rejected("object", lambda: contract.require_identity(changed_object, contract.OBJECT))
    rejected("missing-row", lambda: contract.compare(first, second[:-1], inputs))
    rejected("reordered-history", lambda: contract.compare(first, list(reversed(second)), inputs))
    for name, key, value in (("changed-checkpoint", "checkpoint", "00" * 32),
                             ("changed-version", "versions", [0, 0, 0, 0]),
                             ("changed-current-content", "current", [None] * 4)):
        altered = copy.deepcopy(second)
        next(row for row in altered if row["id"] == "before-role-move-release")["state"][key] = value
        rejected(name, lambda: contract.compare(first, altered, inputs))
    for case_name in ("new-unknown-before-old-equation", "retired-capacity-rejects-one-more-before-signatures",
                      "event-capacity-before-clock-and-invalid-next-root", "recovery-8193-before-bootstrap-and-pin"):
        a, b = copy.deepcopy(first), copy.deepcopy(second)
        for observed in (a, b):
            next(row for row in observed if row["id"] == case_name)["result"] = {"ok": True}
        rejected("coincidentally-wrong-" + case_name, lambda: contract.compare(a, b, inputs))
    changed_inputs = copy.deepcopy(inputs)
    next(row for row in changed_inputs if row["id"] == "full-8192-event-recovery")["events"].pop()
    rejected("truncated-natural-recovery-history", lambda: contract.compare(first, second, changed_inputs))
    rejected("absolute-memory-ds", lambda: require_owner_addressing("add rax,QWORD PTR ds:0x16"))
    rejected("absolute-memory-plain", lambda: require_owner_addressing("mov eax,DWORD PTR 0x1d"))
    require_owner_addressing("mov edx,0x1d\nmov rax,QWORD PTR [rip+0x16]")
    pins = json.loads((HERE / "source-pins.json").read_text())
    sandbox = out / "changed-source"
    frozen = json.loads((contract.transition.HERE / "source-pins.json").read_text())
    for name in set(contract.transition.initial.PINS) | set(frozen) | set(pins):
        target = sandbox / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    for name in pins:
        target = sandbox / name
        raw = target.read_bytes()
        target.write_bytes(raw + b"\n")
        rejected("source:" + name, lambda: contract.require_source_pins(sandbox))
        target.write_bytes(raw)
    result = {"status": "PASS", "controls": len(names), "names": names, "runtime_fault_injection": False}
    (out / "report.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return {"status": "PASS", "controls": len(names)}


def qualify(output, *, rust_bin, provider_environment, full_original_base=None,
            original_repository=None, original_target=None):
    ml_dsa_original.check_environment(ROOT, os.environ)
    contract.require_source_pins()
    out = Path(output).absolute()
    contract.require(not out.exists() and out == out.resolve() and not out.is_symlink(),
                     "Use a fresh absolute nonsymbolic evidence directory")
    if full_original_base is None:
        contract.require(original_repository is None and original_target is None, "Unexpected reused original target")
    else:
        contract.require(original_repository is not None and original_target is not None, "Incomplete prerequisite reuse")
    out.mkdir(mode=0o700)
    before = contract.sources()
    started = time.monotonic()
    report = {"schema": "trnm.pq-release-rotation-qualification.v1", "status": "FAIL",
              "source_inputs": before, "limits": contract.LIMITS, "open_scope": contract.OPEN,
              "actual_public_original_and_native": False, "runtime_host_business_proxy": False, "stages": []}
    def save():
        report["seconds"] = time.monotonic() - started
        (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    def command(label, argv, timeout):
        directory = out / label
        directory.mkdir()
        argv = list(map(str, argv))
        receipt = {"label": label, "argv": argv, "cwd": str(ROOT), "timeout_seconds": timeout}
        start = time.monotonic()
        with (directory / "stdout.raw").open("xb") as stdout, (directory / "stderr.raw").open("xb") as stderr:
            try:
                result = subprocess.run(argv, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout)
                receipt.update(exit_code=result.returncode, timed_out=False)
            except subprocess.TimeoutExpired:
                receipt.update(exit_code=None, timed_out=True)
        receipt.update(seconds=time.monotonic() - start,
                       stdout=contract.file_identity(directory / "stdout.raw"),
                       stderr=contract.file_identity(directory / "stderr.raw"))
        (directory / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        contract.require(receipt["exit_code"] == 0 and not receipt["timed_out"], "Stage failed: " + label)
        return receipt
    save()
    try:
        report["stages"].append(command("preflight", ml_dsa_original.PREFLIGHT_COMMAND, 30))
        for name, expected in before.items():
            target = out / "source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
            contract.require_identity(target, expected)
        (out / "source-before.json").write_text(json.dumps(before, indent=2, sort_keys=True) + "\n")
        full_target = out / "full-original"
        if full_original_base is None:
            report["stages"].append(command("full-original-command", [sys.executable, "-B", "-m",
                "hia.tools.ml_dsa_original", "--repository", ROOT, "--output", full_target,
                "--rust-bin", rust_bin, "--provider-environment", provider_environment], 1200))
            source_repository, source_target = ROOT, full_target / "target"
            reused = False
        else:
            source = Path(full_original_base).absolute()
            full = json.loads((source / "report.json").read_text())
            qualify_ml_dsa.validate_original(full, source, qualify_ml_dsa.sources())
            shutil.copytree(source, full_target, ignore=shutil.ignore_patterns("target"), symlinks=False)
            source_repository, source_target = Path(original_repository), Path(original_target)
            reused = True
        full = json.loads((full_target / "report.json").read_text())
        qualify_ml_dsa.validate_original(full, full_target, qualify_ml_dsa.sources())
        report["full_original"] = {"tests": 343, "doctests": 2, "source_bound_reused": reused,
                                   "report": contract.file_identity(full_target / "report.json")}
        save()
        prerequisite = out / "transition-prerequisite"
        prerequisite.mkdir()
        PqBuild(prerequisite / "pq-native").run()
        InitialBuild(prerequisite / "initial-native", prerequisite / "pq-native").run()
        TransitionBuild(prerequisite / "native", prerequisite / "pq-native", prerequisite / "initial-native").run()
        build = Build(out / "native", prerequisite / "pq-native", prerequisite / "native").run()
        contract.require(build["final_image"] == contract.IMAGE, "Rotation native image differs")
        emitter_controls.run(out / "native", out / "emitter-controls")
        image = out / "native/pq-release-rotation.so"
        report["stages"].append(command("fixture-command", [sys.executable, "-I", "-S", "-B",
            HERE / "qualification/cases.py", "--image", image, "--output", out / "fixtures"],
            contract.LIMITS["fixture_wall_seconds"]))
        corpus = out / "fixtures/corpus.jsonl"
        fixture = json.loads((out / "fixtures/report.json").read_text())
        contract.require(fixture["status"] == "PASS" and fixture["full_history"] is True
                         and fixture["counts"] == contract.COUNTS, "Incomplete actual history fixture")
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            jobs = {
                "original-public": pool.submit(original.run, source_repository, source_target, full_target,
                    out / "original-public", corpus, rust_bin, provider_environment),
                "native-public": pool.submit(command, "native-public-command", [sys.executable, "-I", "-S", "-B",
                    HERE / "qualification/native_cases.py", "--image", image, "--corpus", corpus,
                    "--output", out / "native-public"], contract.LIMITS["native_replay_wall_seconds"]),
                "normal-controls": pool.submit(command, "normal-controls-command", [sys.executable, "-I", "-S", "-B",
                    HERE / "qualification/controls.py", "--image", image, "--corpus", corpus,
                    "--output", out / "normal-controls"], 240),
            }
            outcomes, failures = {}, {}
            for name, future in jobs.items():
                try:
                    outcomes[name] = future.result()
                except BaseException as error:
                    failures[name] = repr(error)
            report["parallel_outcomes"] = {name: {"status": "PASS"} for name in outcomes}
            if failures:
                report["parallel_failures"] = failures
                save()
                raise ValueError("Complete rotation/recovery stage failed: " + repr(failures))
        save()
        inputs = [json.loads(line) for line in corpus.read_bytes().splitlines()]
        a = [json.loads(line) for line in (out / "original-public/observations.jsonl").read_bytes().splitlines()]
        b = [json.loads(line) for line in (out / "native-public/observations.jsonl").read_bytes().splitlines()]
        comparison = contract.compare(a, b, inputs)
        (out / "comparison.json").write_text(json.dumps(comparison, indent=2, sort_keys=True) + "\n")
        integrity = integrity_controls(out / "source-integrity-controls", a, b, inputs, out / "native")
        contract.require(readback.source_controls(out) == integrity, "Exact source-control readback differs")
        outer_readback = readback.outer_execution(out)
        original_readback = readback.original_execution(out, before)
        native_readback = readback.native_controls(out, contract.IMAGE)
        contract.require(readback.corpus_execution(out, contract.IMAGE) == comparison, "Complete corpus readback differs")
        build_readback = native_readback_module.validate(out, before, contract.IMAGE, contract.OBJECT)
        negative_readback = readback_controls.run(out, out / "readback-controls", before, contract.IMAGE, contract.OBJECT)
        after = contract.sources()
        contract.require(after == before, "Source changed during complete qualification")
        (out / "source-after.json").write_text(json.dumps(after, indent=2, sort_keys=True) + "\n")
        retained = {path.relative_to(out).as_posix(): contract.file_identity(path)
                    for path in sorted(out.rglob("*")) if path.is_file() and path != out / "report.json"
                    and "target" not in path.relative_to(out).parts}
        report.update(status="PASS", source_after=after, source_integrity_controls=integrity,
                      actual_public_original_and_native=True, comparison=comparison,
                      retained_files=retained, image=contract.IMAGE,
                      retained_original_execution=original_readback,
                      retained_outer_execution=outer_readback,
                      retained_native_controls=native_readback, retained_native_build=build_readback,
                      readback_controls=negative_readback)
        save()
        contract.validate(out)
        return report
    except BaseException:
        report.update(status="FAIL", traceback=traceback.format_exc())
        save()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "rust-bin", "provider-environment"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("full-original-base", "original-repository", "original-target"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    result = qualify(args.output, rust_bin=args.rust_bin, provider_environment=args.provider_environment,
                     full_original_base=args.full_original_base, original_repository=args.original_repository,
                     original_target=args.original_target)
    print(json.dumps({key: result[key] for key in ("status", "comparison", "seconds")}, sort_keys=True))
