"""Compile the exact original SubmissionRecord derive with the locked original Serde graph."""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import tarfile
import tomllib

from hia.platform.worker_journal_next_task import original as graph
from hia.tools.ml_dsa_original import check_environment

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
MAIN = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
MAIN_SHA256 = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
TYPE_SHA256 = "9172b80d63fe8edb9c2b0e856f31aa4f653138e843f736eabf501b34fc614f5a"


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    with Path(path).open("x") as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2)+"\n")


def fixture():
    raw = MAIN.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MAIN_SHA256:
        raise ValueError("Original complete SubmissionRecord defining source differs")
    matches = re.findall(rb"(?ms)^#\[derive\(Debug, Serialize, Deserialize\)\]\npub\(crate\) struct SubmissionRecord \{.*?^\}\n", raw)
    if len(matches) != 1 or hashlib.sha256(matches[0]).hexdigest() != TYPE_SHA256:
        raise ValueError("Exact complete original SubmissionRecord declaration differs")
    driver = (HERE/"qualification/oracle.rs").read_bytes()
    marker = b"include_original_SubmissionRecord!();"
    if driver.count(marker) != 1:
        raise ValueError("Ambiguous original type insertion")
    return driver.replace(marker, matches[0]), matches[0]


PRIVATE_JOURNAL=MAIN.with_name("commit_salt.rs")
PRIVATE_JOURNAL_SHA256="843b1139818ba54085c8fb8b775f05ba3a74722344f36d93b877a1f342b75b08"
CALLSITE_SHA256="8b9bdcb4224c67035af45dea7e8473a18e42d4386515c779a1704b2d902871b0"


def automatic_callsite(raw):
    if len(raw)!=8679 or hashlib.sha256(raw).hexdigest()!=PRIVATE_JOURNAL_SHA256:
        raise ValueError("Complete original private submission journal source differs")
    found=re.findall(rb"(?ms)^pub\(crate\) fn journal_automatic_submission\(.*?^\}\n",raw)
    if len(found)!=1 or len(found[0])!=5640 or hashlib.sha256(found[0]).hexdigest()!=CALLSITE_SHA256 \
            or found[0].count(b"serde_json::from_str(line)")!=1 \
            or found[0].count(b"serde_json::to_vec(&record)")!=1 \
            or b"let existing: SubmissionRecord =" not in found[0]:
        raise ValueError("Exact active private-journal decode/encode callsite differs")
    return found[0]


def run(directory, label, argv, *, cwd=None, env=None, timeout=90, input=None):
    directory = Path(directory)
    argv = list(map(str, argv))
    started = time.monotonic()
    try:
        process = subprocess.run(argv, cwd=cwd or directory, env=env, input=input,
                                 capture_output=True, timeout=timeout)
        stdout, stderr, code, timed_out = process.stdout, process.stderr, process.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
    (directory/(label+".stdout.raw")).write_bytes(stdout)
    (directory/(label+".stderr.raw")).write_bytes(stderr)
    command = {"argv":argv,"cwd":str(cwd or directory),"exit_code":code,
               "timed_out":timed_out,"timeout_seconds":timeout,
               "seconds":time.monotonic()-started,
               "stdout":identity(directory/(label+".stdout.raw")),
               "stderr":identity(directory/(label+".stderr.raw"))}
    if input is not None:
        (directory/(label+".stdin.raw")).write_bytes(input)
        command["stdin"]=identity(directory/(label+".stdin.raw"))
    if env is not None:
        command["environment"] = {key:env.get(key) for key in
            ("PATH","RUSTC","CARGO_BUILD_JOBS","CARGO_INCREMENTAL","CARGO_NET_OFFLINE")}
    save(directory/(label+".command.json"), command)
    if code != 0 or timed_out:
        raise RuntimeError("Retained command failed: "+label)
    return stdout, stderr, command


def compile_original(directory):
    directory = Path(directory)
    guard = check_environment(ROOT, os.environ)
    directory.mkdir(parents=True, exist_ok=False)
    source, declaration = fixture()
    (directory/"oracle.rs").write_bytes(source)
    (directory/"SubmissionRecord.rs").write_bytes(declaration)
    private_source=PRIVATE_JOURNAL.read_bytes()
    callsite=automatic_callsite(private_source)
    (directory/"commit_salt.rs").write_bytes(private_source)
    (directory/"journal_automatic_submission.rs").write_bytes(callsite)
    tools = {name:Path(shutil.which(name)).resolve(strict=True) for name in ("rustc","cargo")}
    if tools["rustc"].parent != tools["cargo"].parent:
        raise ValueError("Original Rust/Cargo families differ")
    versions, stderr, _ = run(directory,"rustc-version",[tools["rustc"],"--version","--verbose"])
    pin = tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if pin != "1.95.0" or stderr or not versions.startswith(b"rustc 1.95.0 ") \
            or b"release: 1.95.0\n" not in versions or b"host: x86_64-unknown-linux-gnu\n" not in versions:
        raise ValueError("Exact original Rust 1.95.0 GNU compiler required")
    tool_inputs = {name:{"path":str(path),**identity(path)} for name,path in tools.items()}
    for name, path in tools.items():
        shutil.copyfile(path,directory/(name+"-retained"))
    env = {**os.environ,"RUSTC":str(tools["rustc"]),"CARGO_BUILD_JOBS":"2",
           "CARGO_INCREMENTAL":"0","CARGO_NET_OFFLINE":"true"}
    dep = directory/"dependencies"
    (dep/"src").mkdir(parents=True)
    (dep/"Cargo.toml").write_text(graph.MANIFEST)
    lock = graph.projected_lock()
    (dep/"Cargo.lock").write_bytes(lock)
    (dep/"src/lib.rs").write_text("#![forbid(unsafe_code)]\n")
    metadata, _, _ = run(directory,"cargo-metadata",
        [tools["cargo"],"metadata","--offline","--locked","--format-version=1",
         "--filter-platform","x86_64-unknown-linux-gnu","--manifest-path",dep/"Cargo.toml"],env=env)
    document = graph.check_metadata(metadata)
    if (dep/"Cargo.lock").read_bytes() != lock:
        raise ValueError("Original projected lock changed")
    primary = graph.primary_sources()["primary_inputs"]
    package_roots = {row["name"]:Path(row["manifest_path"]).parent for row in document["packages"]}
    captured = {}
    for name, expected in primary.items():
        package, relative = name.split("/",1)
        actual = package_roots[package]/relative
        if identity(actual) != expected:
            raise ValueError("Exact Serde parser/derive primary input differs: "+name)
        dst = directory/"parser-source"/name
        dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(actual,dst)
        captured[name] = identity(dst)
    locked = {(p["name"],p["version"]):p for p in tomllib.loads(lock.decode())["package"]}
    source_checks = {}
    for row in document["packages"]:
        name = row["name"]
        if name not in ("serde","serde_core","serde_derive","serde_json"):
            continue
        root = package_roots[name]
        expected = locked[(name,row["version"])]["checksum"]
        package = name+"-"+row["version"]
        registry = root.parent.name
        archive = root.parents[2]/"cache"/registry/(package+".crate")
        if identity(archive)["sha256"] != expected:
            raise ValueError("Original complete Serde package archive differs from Cargo.lock")
        retained_archive = directory/"package-archives"/archive.name
        retained_archive.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(archive,retained_archive)
        inputs = {}
        with tarfile.open(archive,"r:gz") as members:
            for member in members:
                pure = Path(member.name)
                if pure.is_absolute() or ".." in pure.parts or not pure.parts or pure.parts[0] != package:
                    raise ValueError("Noncanonical original Serde archive member")
                if member.isdir():
                    continue
                if not member.isfile() or len(pure.parts)<2:
                    raise ValueError("Unsupported original Serde archive member")
                relative = Path(*pure.parts[1:]).as_posix()
                if relative in inputs:
                    raise ValueError("Repeated original Serde archive member")
                expected_raw = members.extractfile(member).read()
                path = root/relative
                if path.is_symlink() or not path.is_file() or path.read_bytes() != expected_raw:
                    raise ValueError("Original Serde cached input differs from complete locked archive: "+name+"/"+relative)
                actual = {"bytes":len(expected_raw),"sha256":hashlib.sha256(expected_raw).hexdigest()}
                inputs[relative] = actual
                if relative.endswith(".rs") or relative == "Cargo.toml":
                    dst = directory/"complete-serde-source"/name/relative
                    dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,dst)
        source_checks[name] = {"version":row["version"],"package_checksum":expected,
                              "archive":identity(retained_archive),"files":inputs,
                              "cached_inputs_equal_complete_locked_archive":True}
    save(directory/"serde-source-checks.json",source_checks)
    run(directory,"cargo-build",
        [tools["cargo"],"build","--offline","--locked","--lib","--manifest-path",dep/"Cargo.toml",
         "--target-dir",directory/"dependency-target","--message-format=json"],env=env)
    if (dep/"Cargo.lock").read_bytes() != lock:
        raise ValueError("Original dependency build changed lock")
    libs = directory/"dependency-target/debug/deps"
    externs=[]
    for name in ("serde","serde_json"):
        matches=list(libs.glob("lib"+name+"-*.rlib"))
        if len(matches)!=1:
            raise ValueError("Ambiguous exact original dependency: "+name)
        externs += ["--extern",name+"="+str(matches[0])]
    stdout, stderr, _ = run(directory,"rustc-original",
        [tools["rustc"],"--edition=2021","-Dwarnings","--crate-type=cdylib",directory/"oracle.rs",
         "-L","dependency="+str(libs),*externs,"-o",directory/"oracle.so"],env=env)
    if stdout or stderr:
        raise ValueError("Unexpected original observer compiler output")
    if fixture() != (source,declaration) or PRIVATE_JOURNAL.read_bytes()!=private_source:
        raise ValueError("Original type/observer changed during compilation")
    for name, path in tools.items():
        if identity(path) != {key:tool_inputs[name][key] for key in ("bytes","sha256")}:
            raise ValueError("Original compiler changed during compilation")
    for name, expected in captured.items():
        package, relative = name.split("/",1)
        if identity(package_roots[package]/relative) != expected:
            raise ValueError("Original parser source changed during compilation")
    for package,record in source_checks.items():
        for relative,expected in record["files"].items():
            if identity(package_roots[package]/relative)!=expected:
                raise ValueError("Original package input changed during actual compilation")
    proof={"schema":"trnm.original-submission-record-build.v2","status":"PASS",
           "environment_guard":guard,"main":identity(MAIN),"original_type":identity(directory/"SubmissionRecord.rs"),
           "private_journal_source":identity(directory/"commit_salt.rs"),
           "automatic_submission_callsite":identity(directory/"journal_automatic_submission.rs"),
           "decoding_operation":"serde_json::from_str::<SubmissionRecord>",
           "serialization_operation":"serde_json::to_vec","utf8_str_precondition_checked":True,
           "private_journal_io_replaced":False,"clock_acquisition_replaced":False,
           "template_construction_replaced":False,"outer_error_context_composed":False,
           "fixture":identity(directory/"oracle.rs"),"library":identity(directory/"oracle.so"),
           "full_lock_sha256":graph.LOCK_SHA256,
           "dependency_profile":graph.dependency_profile.profile(),
           "projected_lock":identity(dep/"Cargo.lock"),"features":graph.FEATURES,
           "tools":tool_inputs,"rustc_version":versions.decode().splitlines()[0],
           "parser_sources":captured,"complete_serde_sources_checked":source_checks,
           "rlibs":{str(p.relative_to(directory)):identity(p) for p in sorted(libs.glob("*.rlib"))},
           "proc_macros":{str(p.relative_to(directory)):identity(p) for p in sorted(libs.glob("*.so"))},
           "original_complete_derived_type_unchanged":True,"full_worker_suite_run":False}
    save(directory/"build.json",proof)
    return directory/"oracle.so",proof
