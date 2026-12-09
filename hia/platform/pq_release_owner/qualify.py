"""Fresh native owner, complete original release tests and public API comparison."""
from pathlib import Path
import argparse, concurrent.futures, copy, json, os, shutil, subprocess, sys, time, traceback

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_owner import contract
from hia.platform.pq_release_owner.build import Build, require_owner_addressing
from hia.platform.pq_release_owner.qualification import original, emitter_controls
from hia.platform.pq_auth.build_owned import Build as PqBuild
from hia.platform.pq_tuf_owner.build import require_pq_receipt
from hia.tools import ml_dsa_original, qualify_ml_dsa

def integrity_controls(output, original_rows, native_rows, inputs, native_build):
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
    temporary = out / "changed-source"
    for name in contract.PINS:
        target = temporary / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    for name in contract.PINS:
        target = temporary / name
        raw = target.read_bytes()
        target.write_bytes(raw + b"\n")
        rejected("source:" + name, lambda: contract.require_source_pins(temporary))
        target.write_bytes(raw)
    image = Path(native_build) / "pq-release-owned.so"
    changed = out / "changed-image.bin"
    raw = image.read_bytes()
    changed.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    rejected("image", lambda: contract.require_identity(changed, contract.IMAGE))
    changed_object = out / "changed-object.bin"
    changed_object.write_bytes((Path(native_build) / "release-owned.o").read_bytes() + b"\0")
    rejected("object", lambda: contract.require_identity(changed_object, contract.OWNER_OBJECT))
    rejected("missing-row", lambda: contract.compare(original_rows, native_rows[:-1], inputs))
    rejected("reordered-rows", lambda: contract.compare(original_rows, list(reversed(native_rows)), inputs))
    for name, method, changed_value in (
        ("changed-root-message", "message", {"ok": "00"}),
        ("changed-checkpoint", "direct", {"checkpoint": "00"}),
        ("changed-business-error", "with_material", {"error": "RootPin", "display": "wrong"}),
    ):
        changed_rows = copy.deepcopy(native_rows)
        changed_rows[0][method] = changed_value
        rejected(name, lambda: contract.compare(original_rows, changed_rows, inputs))
    first, second = copy.deepcopy(original_rows), copy.deepcopy(native_rows)
    for rows in (first, second):
        item = next(row for row in rows if row["id"] == "time-1000")
        item["with_material"] = {"root_digest": "00", "checkpoint": "00"}
    rejected("coincidentally-wrong-expiry", lambda: contract.compare(first, second, inputs))
    receipt = json.loads((Path(native_build) / "pq-dependency/build.json").read_text())
    compiler = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
    for name in ("native-exit", "native-timeout", "compiler-identity",
                 "missing-native", "stage-exit", "missing-stage"):
        changed_receipt = copy.deepcopy(receipt)
        row = next(item for item in changed_receipt["native_invocations"] if "executable_sha256" in item)
        if name == "native-exit":
            row["exit_code"] = 2
        elif name == "native-timeout":
            row["timed_out"] = True
        elif name == "compiler-identity":
            row["executable_sha256"] = "0" * 64
        elif name == "missing-native":
            changed_receipt["native_invocations"].remove(row)
        elif name == "stage-exit":
            changed_receipt["stages"][0]["exit_code"] = 1
        else:
            changed_receipt["stages"].pop()
        (out / ("pq-" + name + ".json")).write_text(json.dumps(changed_receipt, indent=2, sort_keys=True) + "\n")
        rejected("pq-" + name, lambda: require_pq_receipt(changed_receipt, compiler))
    rejected("absolute-memory-ds", lambda: require_owner_addressing("add rax,QWORD PTR ds:0x16"))
    rejected("absolute-memory-plain", lambda: require_owner_addressing("mov eax,DWORD PTR 0x1d"))
    require_owner_addressing("mov edx,0x1d\nmov rax,QWORD PTR [rip+0x16]")
    assert len(names) == 21 and len(set(names)) == 21
    result = {"status": "PASS", "controls": 21, "names": names, "runtime_fault_injection": False}
    (out / "report.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return {"status": "PASS", "controls": 21}

def qualify(output, *, rust_bin, provider_environment, full_original_base=None,
            original_repository=None, original_target=None):
    ml_dsa_original.check_environment(ROOT, os.environ)
    contract.require_source_pins()
    out = Path(output).absolute()
    contract.require(not out.exists() and out == out.resolve() and not out.is_symlink(),
                     "Use a fresh absolute nonsymbolic qualification directory")
    if full_original_base is None:
        contract.require(original_repository is None and original_target is None,
                         "A reused target requires the complete original prerequisite")
    else:
        contract.require(original_repository is not None and original_target is not None,
                         "Reuse requires explicit authorized source and actual target")
    out.mkdir(mode=0o700)
    before = contract.sources()
    started = time.monotonic()
    report = {
        "schema": "trnm.pq-release-initial-owner-qualification.v1", "status": "FAIL",
        "limits": contract.LIMITS, "open_scope": contract.OPEN, "source_inputs": before,
        "actual_public_original_and_native": False, "runtime_host_business_proxy": False,
        "stages": [],
    }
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
            report["stages"].append(command("full-original-command", [
                sys.executable, "-B", "-m", "hia.tools.ml_dsa_original",
                "--repository", ROOT, "--output", full_target, "--rust-bin", rust_bin,
                "--provider-environment", provider_environment], 1200))
            source_repository, source_target = ROOT, full_target / "target"
            reused = False
        else:
            source = Path(full_original_base).absolute()
            proof = json.loads((source / "report.json").read_text())
            qualify_ml_dsa.validate_original(proof, source, qualify_ml_dsa.sources())
            shutil.copytree(source, full_target, ignore=shutil.ignore_patterns("target"), symlinks=False)
            source_repository, source_target = Path(original_repository), Path(original_target)
            reused = True
        full = json.loads((full_target / "report.json").read_text())
        qualify_ml_dsa.validate_original(full, full_target, qualify_ml_dsa.sources())
        report["full_original"] = {"tests": 343, "doctests": 2, "source_bound_reused": reused,
                                   "report": contract.file_identity(full_target / "report.json")}
        save()
        PqBuild(out / "pq-native").run()
        build = Build(out / "native", out / "pq-native").run()
        contract.require(build["final_image"] == contract.IMAGE, "Combined native image differs")
        emitter_controls.run(out / "native", out / "emitter-controls")
        image = out / "native/pq-release-owned.so"
        report["stages"].append(command("fixture-command", [
            sys.executable, "-I", "-S", "-B", HERE / "qualification/cases.py",
            "--image", image, "--output", out / "fixtures"], 240))
        corpus = out / "fixtures/corpus.jsonl"
        keys = out / "fixtures/public-keys.json"
        contract.require_identity(corpus, contract.CORPUS)
        contract.require_identity(keys, contract.KEYS)
        inputs = [json.loads(line) for line in corpus.read_bytes().splitlines()]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            jobs = {
                "original-public": pool.submit(original.run, source_repository, source_target,
                                               full_target, out / "original-public", corpus,
                                               rust_bin, provider_environment),
                "native-public": pool.submit(command, "native-public-command", [
                    sys.executable, "-I", "-S", "-B", HERE / "qualification/native_cases.py",
                    image, corpus, out / "native-public"], 240),
                "normal-controls": pool.submit(command, "normal-controls-command", [
                    sys.executable, "-I", "-S", "-B", HERE / "qualification/controls.py",
                    "--image", image, "--image-sha256", contract.IMAGE["sha256"],
                    "--keys", keys, "--output", out / "normal-controls"], 240),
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
                raise ValueError("Public qualification stage failed: " + repr(failures))
        a = [json.loads(line) for line in (out / "original-public/observations.jsonl").read_bytes().splitlines()]
        b = [json.loads(line) for line in (out / "native-public/observations.jsonl").read_bytes().splitlines()]
        comparison = contract.compare(a, b, inputs)
        (out / "comparison.json").write_text(json.dumps(comparison, indent=2, sort_keys=True) + "\n")
        integrity = integrity_controls(out / "source-integrity-controls", a, b, inputs, out / "native")
        after = contract.sources()
        contract.require(after == before, "Source changed during qualification")
        (out / "source-after.json").write_text(json.dumps(after, indent=2, sort_keys=True) + "\n")
        retained = {path.relative_to(out).as_posix(): contract.file_identity(path)
                    for path in sorted(out.rglob("*")) if path.is_file() and path != out / "report.json"
                    and "target" not in path.relative_to(out).parts}
        report.update(status="PASS", source_after=after, source_integrity_controls=integrity,
                      actual_public_original_and_native=True, comparison=comparison,
                      retained_files=retained, image=contract.IMAGE,
                      original_observations=contract.file_identity(out / "original-public/observations.jsonl"),
                      native_observations=contract.file_identity(out / "native-public/observations.jsonl"))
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
    print(json.dumps({"status": result["status"], "comparison": result["comparison"],
                      "seconds": result["seconds"]}, sort_keys=True))
