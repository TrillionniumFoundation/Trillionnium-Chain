"""Full-budget real-pipe differentials against unchanged original helper bodies."""
from pathlib import Path
import argparse
import errno
import json
import os
import shutil
import struct
import subprocess
import time
from hia.platform.build import new_output
from hia.platform.worker_pipe_drain import contract, controls
from hia.platform.worker_pipe_drain.build import build
from hia.platform.worker_pipe_drain.original import compile_original, fixture_source, ROOT, ORIGINAL_SHA256
from hia.platform.worker_pipe_drain.verification import require_original, require_native, require_controls

HERE = Path(__file__).resolve().parent
BASE_INPUTS = (
    "rust-toolchain.toml", "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
    "hia/platform/worker_subreaper_install/original.py", "hia/platform/worker_proc_identity/build.py",
    "hia/platform/worker_proc_identity/authoring/generate_emitter.py", "hia/platform/build.py",
    "hia/tests/test_worker_proc_identity.py", "hia/tests/native_support.py",
    "hia/tests/test_worker_pipe_drain.py", "hia/tools/toolchain.py",
    "hia/tools/ml_dsa_original.py",
)
MUTANT_NAMES=("missing-original-executable", "missing-original-declaration", "changed-image-relabelled",
             "empty-case-roster", "wrong-bytes-both-observers", "empty-original-argv", "wrong-compiler-identity",
             "missing-compiler-streams", "wrong-case-argv", "missing-anyhow-dependency",
             "unrelated-callable-names", "failed-callable-row", "minimal-emitter-receipt",
             "empty-native-source-inputs", "renamed-emitter-refusals", "missing-protocol-raw",
             "missing-c-callers", "bogus-protocol-results", "missing-cargo-execution-evidence",
             "missing-native-compiler-execution", "changed-second-query-output")


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not any(p.is_symlink() for p in (path, *path.parents)),
            "Missing or linked evidence: " + str(path))
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": contract.digest(raw)}


def sources():
    names = set(BASE_INPUTS)
    names.update("hia/"+name for name in (*contract.BUILD_INPUTS,"components.json"))
    names.update(p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts)
    return {name: identity(ROOT / name) for name in sorted(names)}


def cases():
    rows = [(name, name, "none", 0) for name in (
        "empty", "absent", "one-absent", "eof", "binary", "fairness",
        "full-out", "full-mixed", "limit-order", "tail-limit")]
    for which, errors in (("out", (errno.EINTR, errno.EAGAIN, errno.EACCES, errno.EIO, errno.EBADF)),
                          ("err", (errno.EINTR, errno.EACCES, errno.EIO))):
        rows += [(f"read-{which}-{error}", "filtered", f"read-{which}", error) for error in errors]
    rows.append(("retained-prefix-before-io-error", "prefix-filtered", "read-out", errno.EIO))
    for kind, errors in (("getfl-out", (errno.EACCES, errno.EINTR)), ("getfl-err", (errno.EACCES,)),
                         ("setfl-out", (errno.EACCES, errno.EINTR)), ("setfl-err", (errno.EACCES, errno.EINTR))):
        rows += [(f"{kind}-{error}", "prepare-filtered", kind, error) for error in errors]
    return rows


def pattern(size, salt):
    block = bytes((value+salt)&255 for value in range(256))
    return block*(size//256)+block[:size%256]


def expected_output(scenario, kind, error):
    if scenario == "binary":
        return pattern(8192,19), pattern(8191,211)
    if scenario == "fairness":
        return pattern(73728,41), pattern(8192,99)
    if scenario in ("full-out", "full-mixed", "limit-order", "tail-limit"):
        count = 1023 if scenario == "tail-limit" else 1024
        chunks = [pattern(8192,index%251) for index in range(count)]
        if scenario == "full-out":
            return b"".join(chunks), b""
        if scenario == "tail-limit":
            return b"".join(chunks), pattern(8191,13)
        return b"".join(chunks[::2]), b"".join(chunks[1::2])
    if scenario == "prefix-filtered":
        return pattern(4097,33), b""
    if scenario == "filtered":
        if kind == "read-out":
            return b"", pattern(9,75) if error in (errno.EINTR,errno.EAGAIN) else b""
        return pattern(7,54), b""
    return b"", b""


def validate_pair(directory, case, executed_directory=None):
    name, scenario, kind, error = case
    directory = Path(directory)
    executed = directory if executed_directory is None else Path(executed_directory)
    pair = {backend: json.loads((directory / (backend+".stdout.raw")).read_text())
            for backend in ("original", "native")}
    expected_bytes = expected_output(scenario, kind, error)
    for backend, row in pair.items():
        receipt = json.loads((directory / (backend+".command.json")).read_text())
        expected_command = [str(executed.parent / "original/pipe-reference"),backend,scenario,kind,str(error),str(executed / backend)]
        require(receipt["argv"] == expected_command and receipt["cwd"] == str(ROOT),
                "Changed exact original/native case invocation: "+name)
        require(receipt["exit_code"] == 0 and receipt["timed_out"] is False and receipt["timeout_seconds"] == 15,
                "Incomplete real pipe execution: " + name)
        require(row["backend"] == backend and row["scenario"] == scenario
                and row["released"] is True and row["before_fds"] == row["after_fds"],
                "Wrong original/native pipe observation: " + name)
        require(row["output_lengths"] == list(map(len, expected_bytes)), "Actual captured extents differ")
        for stream, expected in zip(("stdout", "stderr"), expected_bytes, strict=True):
            require((directory / (backend+"."+stream+".bin")).read_bytes() == expected,
                    "Actual complete pipe bytes differ: " + name+":"+backend+":"+stream)
        require((directory / (backend+".stderr.raw")).read_bytes() == b"", "Unexpected original/native diagnostic")
    keys = ("scenario", "released", "output_lengths", "observations")
    require(all(pair["original"][key] == pair["native"][key] for key in keys),
            "Complete original/native helper differs: " + name)
    observations = pair["native"]["observations"]
    last = observations[-1]
    if scenario == "fairness":
        require(observations[1]["lengths"] == [65536,8192]
                and observations[1]["reads"] == [8,2] and observations[1]["pending"] == [8192,0],
                "Actual continuous stdout violated the eight-read fairness bound")
    if kind == "read-out" and error == errno.EINTR:
        require(last["reads"][0] == 8 and last["lengths"][0] == 0, "EINTR did not consume eight original attempts")
    if kind == "read-err" and error == errno.EINTR:
        require(last["reads"][1] == 8, "Stderr EINTR did not consume eight original attempts")
    if scenario == "limit-order":
        require(last["category"] == 3 and last["remaining"] == 0 and last["pending"] == [0,1],
                "Shared limit or stdout-before-stderr refusal changed")
    if scenario == "tail-limit":
        require(last["category"] == 3 and last["remaining"] == 1 and last["pending"] == [0,0],
                "Oversized read was appended, debited or not consumed")
    if scenario in ("full-out", "full-mixed"):
        require(last["category"] == 0 and last["remaining"] == 0 and last["alive"] == [False,False],
                "Exactly-full actual output did not close successfully at EOF")
    return {"name": name, "same_original_result": True, "original": pair["original"], "native": pair["native"]}


def retained(directory):
    directory = Path(directory)
    return {p.relative_to(directory).as_posix(): identity(p) for p in sorted(directory.rglob("*"))
            if p.is_file() and p != directory / "qualification.json"}


def validate(directory, *, current_source=True, negatives=True):
    out = Path(directory)
    proof = json.loads((out / "qualification.json").read_text())
    executed = Path(proof["executed_output"])
    require(executed.is_absolute() and ".." not in executed.parts, "Noncanonical original execution boundary")
    require(proof["schema"] == "trnm.worker-pipe-drain-qualification.v1" and proof["status"] == "PASS",
            "Incomplete pipe owner qualification")
    require(proof["source_inputs"] == proof["source_after"], "Pipe qualification sources changed")
    if current_source:
        require(proof["source_inputs"] == sources(), "Current pipe qualification source differs")
    for name, expected in proof["source_inputs"].items():
        require(identity(out / "source" / name) == expected, "Retained pipe source differs")
    require(proof["retained_files"] == retained(out), "Incomplete or changed complete retained file roster")
    image = (out / "native/worker-pipe-drain.elf").read_bytes()
    contract.validate_image(image)
    native = json.loads((out / "native/build.json").read_text())
    require(native["status"] == "PASS" and native["entries"] == contract.ENTRIES
            and native["source_inputs"] == native["source_after"]
            and native["artifact"]["sha256"] == contract.IMAGE_SHA256
            and native["emitter"]["claims"]["fallback_used"] is False
            and native["emitter"]["claims"]["python_emitter_used"] is False,
            "Missing actual HIA image construction")
    require(proof["image"] == native["artifact"] and native["artifact"]["bytes"] == contract.IMAGE_BYTES,
            "Native image summary differs")
    require_native(out / "native",native,image,proof["source_inputs"])
    require(len(native["emitter_refusals"]) == 7
            and len({row["name"] for row in native["emitter_refusals"]}) == 7
            and all(row["abi_status"] == 0 and row["return_code"] == 0xfffffffe and row["unchanged"] is True
                    for row in native["emitter_refusals"]), "Incomplete actual emitter refusals")
    original = json.loads((out / "original/original-build.json").read_text())
    require(proof["original"] == original, "Original execution summary differs from its retained report")
    require_original(out / "original",original,executed / "original")
    driver, declarations = fixture_source()
    require(original["status"] == "PASS" and original["original_source_sha256"] == ORIGINAL_SHA256
            and original["declarations_sha256"] == declarations
            and original["driver_sha256"] == contract.digest(driver)
            and original["original_operation_bodies_unchanged"] is True
            and original["original_reads_delegate_to_actual_file"] is True,
            "Unchanged complete original helper bodies absent")
    require((out / "original/pipe-reference.rs").read_bytes() == driver
            and (out / "original/native-pipe.elf").read_bytes() == image
            and identity(out / "original/pipe-reference")["sha256"] == original["executable_sha256"],
            "Original executable, embedded image or source absent/changed")
    for name, expected in original["retained_dependency_inputs"].items():
        require(identity(out / "original" / name)["sha256"] == expected, "Original retained dependency differs")
    roster = cases()
    require([row["name"] for row in proof["cases"]] == [row[0] for row in roster], "Incomplete real pipe case roster")
    for index, (row, case) in enumerate(zip(proof["cases"], roster, strict=True)):
        require(validate_pair(out / f"case-{index:02d}-{case[0]}", case,executed / f"case-{index:02d}-{case[0]}") == row,
                "Changed independent actual pipe comparison")
    for name, count in (("callable-controls",5),("protocol-controls",10),("c-callers",2)):
        value = json.loads((out / name / "report.json").read_text())
        require(value["status"] == "PASS" and value["controls"] == len(value["rows"]) == count
                and len({row["name"] for row in value["rows"]}) == count, "Incomplete ordinary controls: " + name)
        require(proof[name.replace("-","_")] == value, "Ordinary control summary differs")
    require_controls(out,executed)
    require(proof["runtime_host_business_proxy"] is False and proof["whole_worker_native"] is False
            and proof["production_activation"] is False, "Pipe owner scope changed")
    if negatives:
        negative=json.loads((out / "readback-controls.json").read_text())
        require(proof["readback_controls"]==negative and negative["status"] == "PASS"
                and negative["controls"] == len(negative["rows"]) == len(MUTANT_NAMES)
                and [row["name"] for row in negative["rows"]] == list(MUTANT_NAMES)
                and all(row["refused"] is True and row["error"] for row in negative["rows"])
                and negative["baseline_unchanged"] is True,
                "Missing real readback refusal controls")
    return proof


def mutation_controls(out):
    directory = out.parent / (out.name+"-readback-mutants")
    directory.mkdir()
    names = MUTANT_NAMES
    result = []
    baseline = retained(out)
    for name in names:
        clone = directory / name
        shutil.copytree(out, clone, copy_function=os.link)
        proof = json.loads((clone / "qualification.json").read_text())
        def replace(path, raw):
            path.unlink()
            path.write_bytes(raw)
        def document(path, value):
            replace(path,(json.dumps(value,sort_keys=True)+"\n").encode())
        def original_change(change):
            path=clone / "original/original-build.json"; value=json.loads(path.read_text());change(value)
            document(path,value);proof["original"]=value
        def native_change(change):
            path=clone / "native/build.json";value=json.loads(path.read_text());change(value);document(path,value)
        def control_change(label,change):
            path=clone / label / "report.json";value=json.loads(path.read_text());change(value);document(path,value)
            proof[label.replace("-","_")]=value
        if name == "missing-original-executable":
            (clone / "original/pipe-reference").unlink()
        elif name == "missing-original-declaration":
            original_change(lambda value:value["declarations_sha256"].pop("drain"))
        elif name == "changed-image-relabelled":
            path = clone / "native/worker-pipe-drain.elf"
            raw = path.read_bytes(); replace(path,raw[:-1]+bytes([raw[-1]^1]))
        elif name == "empty-case-roster":
            proof["cases"] = []
        elif name == "wrong-bytes-both-observers":
            case = clone / "case-04-binary"
            for backend in ("original","native"):
                path = case / (backend+".stdout.bin")
                raw = path.read_bytes(); replace(path,bytes([raw[0]^1])+raw[1:])
        elif name == "empty-original-argv":
            original_change(lambda value:value.update(argv=[]))
        elif name == "wrong-compiler-identity":
            original_change(lambda value:value.update(rustc_version="rustc 0.0.0",rustc_sha256="0"*64))
        elif name == "missing-compiler-streams":
            for stream in ("stdout","stderr"):(clone / ("original/rustc."+stream+".raw")).unlink()
        elif name == "wrong-case-argv":
            path=clone / "case-00-empty/original.command.json";value=json.loads(path.read_text());value["argv"]=["/bin/false"];document(path,value)
        elif name == "missing-anyhow-dependency":
            def omit(value):
                key=next(key for key in value["retained_dependency_inputs"] if Path(key).name.startswith("libanyhow-"))
                (clone / "original" / key).unlink();value["retained_dependency_inputs"].pop(key)
                value["dependency_inputs"].pop(str(Path(value["executed_directory"])/key))
            original_change(omit)
        elif name == "unrelated-callable-names":
            control_change("callable-controls",lambda value:[row.update(name=f"unrelated-{index}") for index,row in enumerate(value["rows"])])
        elif name == "failed-callable-row":
            control_change("callable-controls",lambda value:value["rows"][0].update(status="FAIL"))
        elif name == "minimal-emitter-receipt":
            native_change(lambda value:value.update(emitter={"claims":{"fallback_used":False,"python_emitter_used":False}}))
        elif name == "empty-native-source-inputs":
            native_change(lambda value:value.update(source_inputs={},source_after={}))
            shutil.rmtree(clone / "native/source")
        elif name == "renamed-emitter-refusals":
            native_change(lambda value:[row.update(name=f"unrelated-{index}") for index,row in enumerate(value["emitter_refusals"])])
        elif name == "missing-protocol-raw":
            for path in (clone / "protocol-controls").glob("*.raw"):path.unlink()
        elif name == "missing-c-callers":
            for path in (clone / "c-callers").iterdir():
                if path.name != "report.json":path.unlink()
        elif name == "bogus-protocol-results":
            control_change("protocol-controls",lambda value:[row.update(exit_code=77,responses=999) for row in value["rows"]])
        elif name == "missing-cargo-execution-evidence":
            for index in (0,1):
                for ending in ("stderr","command.json"):(clone / "original" / f"dependency-{index}.{ending}").unlink()
        elif name == "missing-native-compiler-execution":
            for ending in ("stdin.raw","stdout.raw","stderr.raw","receipt.json"):
                (clone / "native" / ("compiler-invocation."+ending)).unlink()
        elif name == "changed-second-query-output":
            path=clone / "protocol-controls/actual-pipes.stdout.raw"
            raw=bytearray(path.read_bytes());offset=0
            for _ in range(3):
                state=struct.unpack_from("<11Q",raw,offset+8)[1:]
                offset+=96+state[4]+state[5]
            raw[offset+96]^=1;replace(path,bytes(raw))
        proof["retained_files"] = retained(clone)
        replace(clone / "qualification.json",(json.dumps(proof,sort_keys=True)+"\n").encode())
        try:
            validate(clone, negatives=False)
        except (ValueError, KeyError, FileNotFoundError) as error:
            result.append({"name": name, "refused": True, "error": str(error)})
        else:
            raise ValueError("Changed actual pipe evidence was accepted: " + name)
    require(retained(out) == baseline, "Mutant control modified live baseline evidence")
    value = {"status": "PASS", "controls": len(result), "rows": result, "baseline_unchanged": True}
    (directory / "report.json").write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")
    return value


def qualify(output):
    out = new_output(Path(output).absolute())
    before = sources()
    for name, expected in before.items():
        path = out / "source" / name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes())
        require(identity(path) == expected, "Pipe source copy changed")
    started = time.monotonic()
    proof = {"schema":"trnm.worker-pipe-drain-qualification.v1","status":"FAIL",
             "executed_output":str(out),
             "source_inputs":before,"cases":[],"runtime_host_business_proxy":False,
             "whole_worker_native":False,"production_activation":False}
    def save():
        proof["seconds"] = time.monotonic()-started
        (out / "qualification.json").write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")
    save()
    try:
        image, native = build(out / "native")
        (out / "original").mkdir()
        binary, original = compile_original(out / "original",image.read_bytes())
        for index, case in enumerate(cases()):
            name, scenario, kind, error = case
            directory = out / f"case-{index:02d}-{name}"
            directory.mkdir()
            for backend in ("original","native"):
                command = [str(binary),backend,scenario,kind,str(error),str(directory / backend)]
                receipt = {"argv":command,"cwd":str(ROOT),"timeout_seconds":15}
                start = time.monotonic()
                try:
                    result = subprocess.run(command,capture_output=True,timeout=15,cwd=ROOT)
                    receipt.update(exit_code=result.returncode,timed_out=False)
                    (directory / (backend+".stdout.raw")).write_bytes(result.stdout)
                    (directory / (backend+".stderr.raw")).write_bytes(result.stderr)
                except subprocess.TimeoutExpired as error:
                    receipt.update(exit_code=None,timed_out=True)
                    (directory / (backend+".stdout.raw")).write_bytes(error.stdout or b"")
                    (directory / (backend+".stderr.raw")).write_bytes(error.stderr or b"")
                receipt["seconds"] = time.monotonic()-start
                (directory / (backend+".command.json")).write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
                require(receipt["exit_code"] == 0 and not receipt["timed_out"],"Real pipe fixture failed: "+name+":"+backend)
            proof["cases"].append(validate_pair(directory,case));save()
        proof["callable_controls"] = controls.run_callable(image,out / "callable-controls")
        proof["protocol_controls"] = controls.run_protocol(image,out / "protocol-controls")
        proof["c_callers"] = controls.run_c_callers(image,out / "c-callers")
        require(sources() == before,"Pipe source closure changed during qualification")
        proof.update(status="PASS",source_after=before,source_inputs=before,
                     image=native["artifact"],original=original,retained_files=retained(out))
        save(); validate(out,negatives=False)
        proof["readback_controls"] = mutation_controls(out)
        (out / "readback-controls.json").write_text(json.dumps(proof["readback_controls"],sort_keys=True,indent=2)+"\n")
        proof["retained_files"]=retained(out)
        save();validate(out)
        return proof
    except BaseException:
        import traceback
        proof.update(status="FAIL",traceback=traceback.format_exc());save()
        raise


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    proof=qualify(args.output)
    print(json.dumps({"status":proof["status"],"cases":len(proof["cases"]),"seconds":proof["seconds"]},sort_keys=True))
