"""Normal current readback using real native HIA, SQLite, Node V3 and signed witness.
Both native scenarios finish before the original public readback oracle runs.
Authentication, authority provisioning and fixture mutations remain original Rust.
"""
from __future__ import annotations
import argparse,hashlib,json,os,shutil,subprocess,sys,time,tomllib,traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from hia.tests.native_support import unlinked_path
from hia.platform.generation_sqlite_readback_current_v11.binding import bind_sources
from hia.platform.generation_sqlite_readback_current_v11.build import LinkedOwner
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader,check_provider
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
REFERENCE=ROOT/"hia/tests/rust_generation_sqlite_readback_current_v11_reference.rs"
TEST=ROOT/"hia/tests/test_settlement_generation_sqlite_readback_current_v11.py"
COMPILER_SHA256="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
CASE_NAMES=("prepared","repeat","append","cancel","cold","unknown","known_after_unknown")
FIELD_NAMES=("statement","dispatch_intent","job","verified","failure","cancellation","settlement","historical_payment","resource_charge")


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_identity(path):
    return identity(unlinked_path(path).read_bytes())


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


class Commands:
    def __init__(self, output):
        self.directory = output / "commands"
        self.directory.mkdir()
        self.rows = []

    def __call__(self, command, *, timeout=60, env=None):
        argv = [os.fspath(value) for value in command]
        label = f"{len(self.rows):03d}"
        started = time.monotonic()
        stdout = stderr = b""
        code = None
        problem = None
        timed_out = False
        try:
            result = subprocess.run(argv, cwd=ROOT, capture_output=True,
                                    stdin=subprocess.DEVNULL, timeout=timeout, env=env)
            stdout, stderr, code = result.stdout, result.stderr, result.returncode
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b"", error.stderr or b""
            timed_out, problem = True, error
        except BaseException as error:
            problem = error
        finally:
            (self.directory / (label + ".stdout.raw")).write_bytes(stdout)
            (self.directory / (label + ".stderr.raw")).write_bytes(stderr)
            row = {
                "argv": argv, "cwd": str(ROOT), "timeout_seconds": timeout,
                "returncode": code, "timed_out": timed_out,
                "seconds": time.monotonic() - started,
                "stdout": identity(stdout), "stderr": identity(stderr),
                "stdout_path": "commands/" + label + ".stdout.raw",
                "stderr_path": "commands/" + label + ".stderr.raw",
            }
            if problem is not None:
                row["exception"] = repr(problem)
            if env is not None:
                row["selected_environment"] = {
                    key: env[key] for key in (
                        "RUSTC", "CARGO_HOME", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
                        "CARGO_PROFILE_DEV_DEBUG", "TMPDIR",
                    ) if key in env
                }
            self.rows.append(row)
            save(self.directory / (label + ".json"), row)
        if problem is not None:
            raise problem
        result.check_returncode()
        return result



def source_snapshot(execute):
    inputs=bind_sources()
    sources={}
    for path,raw in inputs.items():
        require(path.read_bytes()==raw,"source changed while being captured")
        sources[path.relative_to(ROOT).as_posix()]=identity(raw)
    frozen=json.loads((HERE/"frozen-inputs.json").read_bytes())
    tree=execute(["git","rev-parse","HEAD:trillionnium"]).stdout.decode().strip()
    require(tree==frozen["rust_tree"],"original Rust tree differs")
    execute(["git","diff","--quiet",frozen["anchor"],"--","trillionnium","rust-toolchain.toml",".cargo"])
    names=execute(["git","ls-files","-z","--","trillionnium","rust-toolchain.toml",".cargo"]).stdout.split(b"\0")
    for raw in names:
        if raw:
            name=os.fsdecode(raw);sources[name]=file_identity(ROOT/name)
    require(not execute(["git","ls-files","--others","--exclude-standard","--","trillionnium",".cargo"]).stdout,
            "untracked original build input")
    return sources


def original_reference(output, execute):
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    channel = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = execute([rustc, "--version", "--verbose"]).stdout.decode()
    require(version.split()[1] == channel, "actual pinned Rust is required")
    cargo_version = execute([cargo, "--version"]).stdout.decode()
    require(cargo_version.split()[1] == channel, "actual pinned Cargo is required")
    tools = {}
    for name, command in (("rustc", rustc), ("cargo", cargo)):
        found = shutil.which(command)
        require(found is not None, "missing selected original tool: " + name)
        tools[name] = {"path": str(Path(found).resolve(strict=True)),
                       **file_identity(Path(found).resolve(strict=True))}
    # This new normal gate has its own fresh Node target. The pre-existing
    # two-package locked_cargo_target allowlist is deliberately left unchanged.
    target = output / "cargo-target"
    target.mkdir()
    env = {**os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "1",
           "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0"}
    config_inputs = {}
    cargo_home = Path(env.get("CARGO_HOME", str(Path.home() / ".cargo"))).absolute()
    roots = {cargo_home, *(path / ".cargo" for path in (ROOT, *ROOT.parents))}
    for directory in roots:
        for name in ("config", "config.toml"):
            path = directory / name
            if path.exists():
                config_inputs[str(path)] = file_identity(path)
    before_env = hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest()
    result = execute([
        cargo, "build", "--locked", "--offline", "--manifest-path",
        ROOT / "trillionnium/Cargo.toml", "--target-dir", target,
        "--lib", "-p", "trnm-pon-node", "--message-format=json",
    ], timeout=900, env=env)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    require(events and events[-1].get("reason") == "build-finished"
            and events[-1].get("success") is True, "original Node Cargo build did not finish")
    require(any(event.get("reason") == "compiler-artifact"
                and event.get("target", {}).get("name") == "trnm_pon_node"
                and event.get("fresh") is False for event in events),
            "fresh original Node build evidence is missing")

    def artifact(value):
        path = unlinked_path(value)
        require(path.is_relative_to(target), "Cargo artifact outside fresh private target")
        return path

    def library(name):
        candidates = [event for event in events if event.get("reason") == "compiler-artifact"
                      and event["target"]["name"] == name
                      and event["target"]["kind"] == ["lib"] and not event["profile"]["test"]]
        require(len(candidates) == 1, "ambiguous original library: " + name)
        event = candidates[0]
        paths = [artifact(path) for path in event["filenames"] if path.endswith(".rlib")]
        require(len(paths) == 1, "missing actual original rlib: " + name)
        return paths[0], event

    names = ("trnm_pon_node", "trnm_service_settlement", "trnm_crypto_primitives",
             "trnm_mvcc_fee", "trnm_protocol", "borsh", "rusqlite", "serde_json", "libc", "hex", "zeroize")
    libraries = {name: library(name) for name in names}
    node, node_event = libraries["trnm_pon_node"]
    require(Path(node_event["target"]["src_path"]) == ROOT / "trillionnium/crates/trnm-pon-node/src/lib.rs"
            and node_event["features"] == ["default"], "unexpected original Node library")
    dependency = target / "debug/deps"
    unlinked_path(dependency, directory=True)
    native_paths = set()
    static_libraries = {}
    sqlite = []
    for event in events:
        if event.get("reason") != "build-script-executed":
            continue
        if event["package_id"].endswith("libsqlite3-sys@0.39.1"):
            sqlite.append(event)
        for linked in event["linked_paths"]:
            require(linked.startswith("native="), "unexpected original native search path")
            directory = unlinked_path(linked[7:], directory=True)
            require(directory.is_relative_to(target), "native output outside fresh target")
            native_paths.add(linked)
            for path in directory.glob("*.a"):
                static_libraries[str(path.relative_to(target))] = file_identity(path)
    require(len(sqlite) == 1 and sqlite[0]["linked_libs"] == ["static=sqlite3"]
            and len(sqlite[0]["linked_paths"]) == 1,
            "locked bundled SQLite build evidence differs")
    sqlite_dir = Path(sqlite[0]["linked_paths"][0][7:])
    sqlite_library = file_identity(sqlite_dir / "libsqlite3.a")
    reference = output / "original-node-current-reference"
    command = [rustc, "--edition=2024", "-Dwarnings", "-C", "debuginfo=0",
               "-L", "dependency=" + str(dependency)]
    for name, (path, _) in libraries.items():
        command += ["--extern", name + "=" + str(path)]
    for linked in sorted(native_paths):
        command += ["-L", linked]
    execute([*command, REFERENCE, "-o", reference], timeout=180, env=env)
    require(hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest() == before_env,
            "selected original build environment changed")
    for path, expected in config_inputs.items():
        require(file_identity(path) == expected, "Cargo configuration changed during the build")
    record = {
        "rustc_version": version, "cargo_version": cargo_version,
        "tools": tools, "cargo_configuration_inputs": config_inputs,
        "reference": file_identity(reference), "reference_path": reference.name,
        "fresh_original_node_build": True, "cargo_locked": True, "cargo_offline": True,
        "cargo_build_jobs": 1, "cargo_incremental": False, "dev_debuginfo": 0,
        "libraries": {name: {"artifact": str(path.relative_to(target)), **file_identity(path)}
                      for name, (path, _) in libraries.items()},
        "native_libraries": static_libraries, "bundled_sqlite": sqlite_library,
        "target_removed_after_reference_link": True,
    }
    # Only this gate's fresh build products are removed. The actual executable,
    # complete compiler event stream, versions and artifact hashes are retained.
    shutil.rmtree(target)
    return reference, record



def validate_scenario(value,directory,candidate):
    require(value["schema"]=="trnm.current-readback-normal.v11" and value["status"]=="NORMAL_SCENARIO_PASS",
            "actual current driver did not pass")
    require(value["candidate"] is candidate and tuple(r["case"] for r in value["cases"])==CASE_NAMES,
            "current normal roster changed")
    require(value["proof_callbacks_executed"]==0 and value["actual_mldsa65_signing_and_verification"]
            and value["actual_unix_stream"] and value["actual_durable_witness"]
            and value["actual_cold_service_reopen_with_retained_authenticated_head"],
            "real authority/clock/normal boundaries missing")
    require(value["authenticated_client_retained"] and value["rust_v3_mutation_fixture_retained"]
            and not value["external_independent_administration_qualified"] and not value["current_is_a_lease"],
            "current boundary claims changed")
    transcript=json.loads((directory/"actual-witness-transcript.json").read_bytes())
    require(len(transcript)==value["actual_service_exchanges"],"durable service exchange census differs")
    for row in transcript:
        require(row["actual_unix_stream"] and "error" not in row,"real signed exchange failed")
        request=bytes.fromhex(row["request"]);reply=bytes.fromhex(row["reply"])
        require(len(request)==3554 and len(reply)==3481 and request[:4]==b"PWR1" and reply[:4]==b"PWS1",
                "original signed witness frames differ")
        require(request[4] in (1,2) and request[5:69]==reply[4:68]
                and request[213:245]==reply[140:172] and any(request[213:245]),
                "actual binding or fresh challenge echo differs")
    expected=(0,0,0,0,0,108,0)
    require(tuple(r["status"] for r in value["cases"])==expected,"normal current/unknown status differs")
    for row in value["cases"]:
        require(row["fenced"] in (0,False),"ordinary record observation quarantined")
        if candidate:
            require(row["input_and_output_guards"] and row["native_step_calls"]==4
                    and len(row["actual_witness_calls"])==1,"native stages or callback missing")
        else:
            require(row["actual_public_api"]=="NodeGenerationOwnerV3::readback_current",
                    "public readback oracle was replaced")
            if row["case"]=="unknown":
                require(row["error_variant"]=="NativeBudgetErrorV1::Invalid"
                        and row["error"]=="GENERATION_UNKNOWN","wrong original unknown error")
    require(value["native_current_calls"]==(7 if candidate else 0)
            and value["original_public_current_calls"]==(0 if candidate else 7),"actual public call census")
    return identity((directory/"actual-witness-transcript.json").read_bytes())

def compare(candidate,original):
    checked=[]
    for left,right in zip(candidate["cases"],original["cases"]):
        require(left["case"]==right["case"] and left["query"]==right["query"]
                and left["status"]==right["status"],"actual original current result differs")
        if left["status"]==108:
            require(left["publication_bytes"]==0 and not left["body"],"unknown published output")
            checked.append({"case":left["case"],"status":108,"quarantined":False,"output_untouched":True})
            continue
        raw=bytes.fromhex(left["body"])
        require(raw==bytes.fromhex(right["body"]),"complete original current body differs")
        require(set(right["fields"])==set(FIELD_NAMES),"nine original Borsh fields missing")
        at=0;field_rows={}
        for name in FIELD_NAMES:
            expected=bytes.fromhex(right["fields"][name])
            require(raw[at:at+len(expected)]==expected,"original public field differs: "+name)
            field_rows[name]=identity(expected);at+=len(expected)
        require(at==len(raw),"uncompared native suffix")
        checked.append({"case":left["case"],"status":0,"all_nine_fields_equal":True,"fields":field_rows})
    return checked


def qualify(output):
    output=Path(output)
    require(output.is_absolute() and output.resolve()==output and not output.exists()
            and output!=ROOT and ROOT not in output.parents,"fresh canonical external evidence directory")
    output.mkdir(mode=0o700,parents=True)
    began=time.monotonic();commands=Commands(output)
    report={"schema":"trnm.generation-current-readback-normal-gate.v11","status":"RUNNING",
        "scope":"normal-private-current-owner-with-retained-authenticated-witness-client",
        "backends":{},"commands":[],"runtime_c_carrier":False,"host_business_decision_proxy":False,
        "original_v3_constructor_retired":False,"authenticated_witness_client_retired":False,
        "all_error_equivalence":False,"rollback_or_fault_qualification":False,
        "stress_or_fuzz":False,"production_activation":False,"current_is_a_lease":False}
    try:
        commands(["bash",ROOT/"scripts/project-preflight.sh","--dev"],timeout=30)
        require(not sys.flags.optimize and os.environ.get("PYTHONOPTIMIZE") in (None,"","0"),
                "optimized Python refused")
        compiler=os.environ.get("HIA_NATIVE_COMPILER")
        require(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256")==COMPILER_SHA256
                and file_identity(compiler)["sha256"]==COMPILER_SHA256,"actual fixed HIA compiler required")
        report["compiler"]={"path":compiler,**file_identity(compiler)}
        report["source_before"]=source_snapshot(commands)
        report["git_before"]=commands(["git","rev-parse","HEAD","HEAD^{tree}"]).stdout.decode().splitlines()
        reference,original=original_reference(output,commands);report["original"]=original
        inputs=output/"normal-inputs"
        commands([reference,"--inputs",inputs],timeout=30)
        input_identity={p.name:file_identity(p) for p in inputs.iterdir() if p.is_file()}
        provider=ProviderBuild(provider_dependencies(),output/"provider").run()
        check_provider(Reader().read,provider.parent,ROOT)
        provider_report=file_identity(provider.parent/"build.json")
        report["provider"]={"origin":"fresh_build","directory":str(provider.parent),
                            "image":file_identity(provider),"build_receipt":provider_report}
        emitted={}
        for backend in ("selfhost","direct"):
            print(json.dumps({"current_readback_v11":"build_"+backend}),flush=True)
            destination=output/("native-"+backend)
            with LinkedOwner(backend,provider.parent,output=destination) as image:
                require(file_identity(reference)==original["reference"],"original reference changed")
                normal=output/(backend+"-normal")
                answer=commands([reference,"--native",image.library,image.artifact_sha256,inputs,normal],timeout=180)
                require(not answer.stderr,"native normal driver diagnostics")
                result=json.loads((normal/"result.json").read_bytes())
                require(result==json.loads(answer.stdout),"durable/native stdout result differs")
                transcript=validate_scenario(result,normal,True)
                require(file_identity(image.library)["sha256"]==image.artifact_sha256,"native image changed")
                emitted[backend]=(destination/"carrier.o").read_bytes()
                report["backends"][backend]={"image":file_identity(image.library),
                    "image_path":str(image.library.relative_to(output)),
                    "build":file_identity(destination/"build.json"),
                    "normal_result":file_identity(normal/"result.json"),
                    "normal_result_path":str((normal/"result.json").relative_to(output)),
                    "actual_witness_transcript":transcript,"result":result}
        require(emitted["selfhost"]==emitted["direct"],"HIA-emitted carrier ISA differs across backends")
        # This independent public readback process receives no HIA image/result.
        print(json.dumps({"current_readback_v11":"original_public_current_oracle"}),flush=True)
        oracle_dir=output/"original-normal"
        answer=commands([reference,"--original",inputs,oracle_dir],timeout=180)
        require(not answer.stderr,"original current readback diagnostics")
        oracle=json.loads((oracle_dir/"result.json").read_bytes())
        require(oracle==json.loads(answer.stdout),"original durable/stdout result differs")
        report["oracle_transcript"]=validate_scenario(oracle,oracle_dir,False)
        report["oracle"]={"result":oracle,"receipt":file_identity(oracle_dir/"result.json")}
        report["comparisons"]={k:compare(v["result"],oracle) for k,v in report["backends"].items()}


        require(input_identity=={p.name:file_identity(p) for p in inputs.iterdir() if p.is_file()},
                "original input domain changed")
        require(file_identity(reference)==original["reference"],"executed original binary changed")
        require(provider_report==file_identity(provider.parent/"build.json"),"provider receipt changed")
        check_provider(Reader().read,provider.parent,ROOT)
        report["source_after"]=source_snapshot(commands)
        report["git_after"]=commands(["git","rev-parse","HEAD","HEAD^{tree}"]).stdout.decode().splitlines()
        require(report["source_before"]==report["source_after"] and report["git_before"]==report["git_after"],
                "current readback source interval changed")
        require(file_identity(compiler)=={k:report["compiler"][k] for k in ("bytes","sha256")},
                "actual HIA compiler changed")
        for tool in original["tools"].values():
            require(file_identity(tool["path"])=={k:tool[k] for k in ("bytes","sha256")},"original build tool changed")
        rows=[r for v in report["backends"].values() for r in v["result"]["cases"]]
        report.update(status="NORMAL_DOMAIN_PASS",source_unchanged=True,
            fresh_original_public_reference=True,normal_groups_per_backend=6,normal_calls_per_backend=7,
            native_current_calls=len(rows),native_core_stage_calls=sum(r["native_step_calls"] for r in rows),
            native_leaf_calls=sum(r["native_leaf_calls"] for r in rows),native_owner_constructors=4,
            actual_native_witness_current_calls=sum(len(r["actual_witness_calls"]) for r in rows),
            original_public_current_calls=oracle["original_public_current_calls"],complete_original_fields=9,
            all_native_calls_completed_before_original_public_current=True,
            actual_cold_witness_reopen=True,two_real_closed_snapshots_per_call=True,
            checkpoint_match_before_query=True,private_persistent_hia_fence=True,
            valid_unknown_does_not_quarantine=True,proof_callbacks_executed=0)
    except BaseException:
        report.update(status="FAIL",traceback=traceback.format_exc());raise
    finally:
        report["commands"]=commands.rows;report["seconds"]=time.monotonic()-began
        save(output/"result.json",report)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    value=qualify(args.output)
    print(json.dumps({k:value[k] for k in ("status","native_current_calls","native_core_stage_calls",
                                         "native_leaf_calls","original_public_current_calls")},sort_keys=True))
if __name__=="__main__":main()
