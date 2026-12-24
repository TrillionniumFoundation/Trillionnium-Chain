"""Actual HIA Current with real ML-DSA, UnixStream and DurableWitness.
Both candidate scenarios finish before the independent original public Current
comparison process. Authority construction and ordinary CAS fixtures remain Rust.
"""
from __future__ import annotations
import argparse,hashlib,json,os,shutil,subprocess,sys,time,tomllib,traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from hia.tests.native_support import unlinked_path
from hia.platform.generation_witness_current_v13.binding import bind_sources
from hia.platform.generation_witness_current_v13.build import LinkedCurrent
REFERENCE=ROOT/"hia/tests/rust_generation_witness_current_v13_reference.rs"
TEST=ROOT/"hia/tests/test_settlement_generation_witness_current_v13.py"
COMPILER_SHA256="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
CASE_NAMES=("fresh","unchanged","advanced","unchanged_advanced","multi_advanced","cold","cold_unchanged")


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
             "trnm_protocol", "rusqlite", "serde_json", "libc", "hex", "zeroize")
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
    reference = output / "original-witness-current-reference"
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
    require(value["schema"]=="trnm.witness-current-normal.v13" and
            value["status"]=="NORMAL_SCENARIO_PASS","actual driver did not pass")
    require(value["candidate"] is candidate and
            tuple(r["case"] for r in value["cases"])==CASE_NAMES,"normal roster changed")
    require(value["actual_mldsa65_signing_selfverify_and_verification"] and
            value["actual_unix_stream"] and value["actual_durable_witness"] and
            value["actual_cold_reopen_with_authenticated_retained_point"],"actual authority missing")
    require(value["original_deadline_ns"]==250000000 and value["current_original_none_only"]
            and value["auth_constructor_retained"] and not value["inherited_deadline_migrated"]
            and not value["cas_matching_late_receipt_migrated"] and not value["current_is_a_lease"]
            and not value["external_independent_administration_qualified"],"Current boundary changed")
    require(value["native_current_calls"]==(7 if candidate else 0) and
            value["original_public_current_comparison_calls"]==(0 if candidate else 7) and
            value["separate_original_cold_pin_calls"]==1 and value["original_fixture_cas_calls"]==3,
            "original and candidate call census differs")
    transcript=json.loads((directory/"actual-witness-transcript.json").read_bytes())
    require(len(transcript)==value["actual_service_exchanges"]==11,"service census differs")
    requests=[]
    for row in transcript:
        require(row["actual_unix_stream"] and "error" not in row,"ordinary exchange failed")
        request=bytes.fromhex(row["request"]);reply=bytes.fromhex(row["reply"])
        require(len(request)==3554 and len(reply)==3481 and request[:4]==b"PWR1" and reply[:4]==b"PWS1",
                "actual signed witness extent/magic differs")
        require(request[4] in (1,2) and request[5:69]==reply[4:68]
                and request[213:245]==reply[140:172] and any(request[213:245]),
                "binding or actual fresh challenge differs")
        if row["client"] in ("current-hot","current-cold"):
            require(request[4]==1 and request[69:213]==bytes(144),"Current body differs")
            requests.append((request,reply))
    require(len(requests)==7,"seven actual scenario Current exchanges required")
    for index,(row,(request,reply)) in enumerate(zip(value["cases"],requests)):
        require(row["durable_bytes_unchanged"] and row["durable_before"]==row["durable_after"],
                "Current mutated complete durable state")
        wire=bytes.fromhex(row["checkpoint"])
        require(len(wire)==72 and wire==reply[68:140],"complete signed checkpoint projection differs")
        if not candidate:
            require(row["actual_original_public_current"] is True,"public original oracle replaced")
            continue
        require(row["code"]==0 and row["unavailable"]==0 and row["hia_calls"]==9 and
                row["physical_effects"]==8 and row["output_guard_unchanged"],"actual native stages missing")
        case=directory/(str(index).zfill(2)+"-"+row["case"])
        effects=json.loads((case/"effects.json").read_bytes())
        require([e["action"] for e in effects]==[1,1,2,3,1,4,5,1],"effect order changed")
        for effect in effects:
            require(effect["real_instant_epoch"] and "error" not in effect and
                    type(effect["start_ns"]) is int and type(effect["end_ns"]) is int and
                    0<=effect["start_ns"]<=effect["end_ns"] and
                    effect["elapsed_ns"]==effect["end_ns"]-effect["start_ns"],"real phase time missing")
        require(bytes.fromhex(effects[2]["response"])==request[213:245],"real entropy was replaced")
        require(bytes.fromhex(effects[3]["request"])==
                b"TRNM/PNQ2/external-owner-witness/request/v1\0"+request[:245] and
                bytes.fromhex(effects[3]["response"])==request[245:],"actual exact signing input differs")
        packet=bytes.fromhex(effects[5]["request"])
        require(packet[8:]==request and bytes.fromhex(effects[5]["response"])==reply,
                "actual exchange bytes differ from HIA requests")
        require(bytes.fromhex(effects[6]["request"])==
                b"TRNM/PNQ2/external-owner-witness/reply/v1\0"+reply and
                bytes.fromhex(effects[6]["response"])==bytes(8),"actual verifier call differs")
        clocks=[int.from_bytes(bytes.fromhex(e["response"]),"little") for e in effects if e["action"]==1]
        deadline=clocks[0]+250000000
        require(clocks==row["real_clock_readings"] and clocks==sorted(clocks) and
                all(v<deadline for v in clocks[1:]) and row["deadline_ns"]==deadline and
                int.from_bytes(packet[:8],"little")==deadline,"original deadline was changed")
        audit=json.loads((case/"audit.json").read_bytes())
        require(len(audit)==35 and sum(a["event"]==11 for a in audit)==9,"full audit census")
        for entry in audit:
            raw=(case/entry["raw_file"]).read_bytes();state=(case/entry["state_file"]).read_bytes()
            require(identity(raw)==entry["raw"] and identity(state)==entry["state"] and len(state)==16384,
                    "raw audit interval differs")
            require(entry["phase"]==int.from_bytes(state[:8],"little") and
                    entry["last_verified"]==state[256:328].hex(),"state telemetry differs from actual bytes")
    return identity((directory/"actual-witness-transcript.json").read_bytes())


def compare(candidate,original):
    rows=[]
    for left,right in zip(candidate["cases"],original["cases"]):
        require(left["case"]==right["case"] and left["checkpoint"]==right["checkpoint"],
                "independent original complete Current result differs")
        require(left["durable_before"]==right["durable_before"] and
                left["durable_after"]==right["durable_after"],"complete durable state differs")
        wire=bytes.fromhex(right["checkpoint"])
        rows.append({"case":left["case"],"full_checkpoint_equal":True,
                     "complete_durable_state_equal":True,"point":identity(wire)})
    require(candidate["final_durable_state"]==original["final_durable_state"],
            "final durable authority state differs")
    return rows


def qualify(output):
    output=Path(output)
    require(output.is_absolute() and output.resolve()==output and not output.exists()
            and output!=ROOT and ROOT not in output.parents,"fresh canonical external evidence directory")
    output.mkdir(mode=0o700,parents=True)
    began=time.monotonic();commands=Commands(output);problem=None
    report={"schema":"trnm.generation-witness-current-normal-gate.v13","status":"RUNNING",
        "scope":"public-current-original-none-only-with-actual-auth-crypto-transport",
        "backends":{},"commands":[],"runtime_c_carrier":False,"host_business_decision_proxy":False,
        "canonical_auth_constructor_retired":False,"inherited_deadline_migrated":False,
        "advance_or_cas_late_match_migrated":False,"v11_callback_composition_qualified":False,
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
        inputs=output/"normal-inputs";commands([reference,"--inputs",inputs],timeout=30)
        report["normal_input_before"]={p.name:file_identity(p) for p in inputs.iterdir() if p.is_file()}
        emitted={}
        for backend in ("selfhost","direct"):
            print(json.dumps({"witness_current_v13":"build_"+backend}),flush=True)
            destination=output/("native-"+backend)
            with LinkedCurrent(backend,output=destination) as image:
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
        # Only the common original input fixture enters this independent process.
        print(json.dumps({"witness_current_v13":"original_public_current_oracle"}),flush=True)
        oracle_dir=output/"original-normal"
        answer=commands([reference,"--original",inputs,oracle_dir],timeout=180)
        require(not answer.stderr,"original Current diagnostics")
        oracle=json.loads((oracle_dir/"result.json").read_bytes())
        require(oracle==json.loads(answer.stdout),"original durable/stdout result differs")
        report["oracle_transcript"]=validate_scenario(oracle,oracle_dir,False)
        report["oracle"]={"result":oracle,"receipt":file_identity(oracle_dir/"result.json")}
        report["comparisons"]={k:compare(v["result"],oracle) for k,v in report["backends"].items()}
        report["normal_input_after"]={p.name:file_identity(p) for p in inputs.iterdir() if p.is_file()}
        require(report["normal_input_before"]==report["normal_input_after"],"original input domain changed")
        require(file_identity(reference)==original["reference"],"executed original binary changed")
        require(file_identity(compiler)=={k:report["compiler"][k] for k in ("bytes","sha256")},
                "actual HIA compiler changed")
        for tool in original["tools"].values():
            require(file_identity(tool["path"])=={k:tool[k] for k in ("bytes","sha256")},"original build tool changed")
        rows=[r for v in report["backends"].values() for r in v["result"]["cases"]]
        report.update(status="NORMAL_DOMAIN_PENDING_SOURCE_INTERVAL",
            fresh_original_public_reference=True,normal_calls_per_backend=7,
            native_current_calls=len(rows),native_core_stage_calls=sum(r["hia_calls"] for r in rows),
            native_effect_calls=sum(r["physical_effects"] for r in rows),
            actual_clock_reads=sum(len(r["real_clock_readings"]) for r in rows),
            native_owner_constructors=4,original_public_current_calls=7,
            actual_sign_and_selfverify_calls=sum(r["actual_sign_and_selfverify"] for r in rows),
            actual_reply_verify_calls=sum(r["actual_reply_verify"] for r in rows),
            actual_current_transport_calls=sum(r["actual_transport"] for r in rows),
            actual_service_exchanges=sum(v["result"]["actual_service_exchanges"] for v in report["backends"].values())
                +oracle["actual_service_exchanges"],
            all_native_calls_completed_before_original_public_current=True,
            complete_checkpoint_and_durable_state_equal=True,
            actual_cold_witness_reopen=True,persistent_private_hia_last_verified=True,
            original_deadline_ns=250000000,actual_retained_auth_and_physical_effects=True)
    except BaseException as error:
        problem=error;report.update(status="FAIL",traceback=traceback.format_exc())
    finally:
        if "source_before" in report:
            try:
                report["source_after"]=source_snapshot(commands)
                report["git_after"]=commands(["git","rev-parse","HEAD","HEAD^{tree}"]).stdout.decode().splitlines()
                require(report["source_before"]==report["source_after"] and report["git_before"]==report["git_after"],
                        "Witness Current source interval changed")
                report["source_unchanged"]=True
            except BaseException as error:
                report.update(status="FAIL",source_interval_traceback=traceback.format_exc())
                if problem is None:problem=error
        if report["status"]=="NORMAL_DOMAIN_PENDING_SOURCE_INTERVAL":
            require(report.get("source_unchanged") is True,"missing final source interval")
            report["status"]="NORMAL_DOMAIN_PASS"
        report["commands"]=commands.rows;report["seconds"]=time.monotonic()-began
        save(output/"result.json",report)
    if problem is not None:raise problem
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args();value=qualify(args.output)
    print(json.dumps({k:value[k] for k in ("status","native_current_calls","native_core_stage_calls",
        "native_effect_calls","original_public_current_calls")},sort_keys=True))
if __name__=="__main__":main()
