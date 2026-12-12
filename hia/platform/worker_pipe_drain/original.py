"""Compile the actual unchanged original helpers with real-file observers."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import tomllib
import time
from hia.platform.worker_subreaper_install import original as dependencies
from hia.platform.worker_pipe_drain import contract
from hia.tools import ml_dsa_original

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = dependencies.ORIGINAL
ORIGINAL_SHA256 = dependencies.ORIGINAL_SHA256


def require(value, message):
    if not value:
        raise ValueError(message)


def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(contract.digest(raw) == ORIGINAL_SHA256, "Complete retained Worker source changed")
    patterns = {
        "maximum": rb"(?m)^const MAX_OUTPUT_BYTES: usize = [^\n]+;\n",
        "nonblocking": rb"(?ms)^    fn nonblocking\(.*?^    \}\n",
        "drain": rb"(?ms)^    fn drain<R: Read>\(.*?^    \}\n",
    }
    driver = (HERE / "rust_reference.rs").read_bytes()
    declarations = {}
    for name, pattern in patterns.items():
        found = re.findall(pattern, raw)
        marker = ("include_original_" + name + "!();").encode()
        require(len(found) == 1 and driver.count(marker) == 1, "Ambiguous original helper: " + name)
        driver = driver.replace(marker, found[0])
        declarations[name] = contract.digest(found[0])
    for name, offset in contract.ENTRIES.items():
        marker = ("NATIVE_" + name.upper() + "!()").encode()
        if name == "nonblocking":
            require(marker not in driver, "Unexpected unused native entry marker")
            continue
        require(driver.count(marker) == 1, "Ambiguous native callable entry: " + name)
        driver = driver.replace(marker, str(offset).encode())
    return driver, declarations


def build_dependencies(directory,rustc,cargo,full_lock,packages):
    """Same exact locked library request, retaining both actual Cargo calls."""
    source=directory / "dependencies"
    (source / "src").mkdir(parents=True)
    (source / "Cargo.toml").write_text(dependencies.MANIFEST)
    (source / "src/lib.rs").write_text("#![forbid(unsafe_code)]\n")
    selected=[]
    for section in re.split(r"(?m)(?=^\[\[package\]\])",full_lock.decode())[1:]:
        row=tomllib.loads(section)["package"][0]
        if (row["name"],row["version"]) in packages:selected.append(section.rstrip()+"\n")
    root=('[[package]]\nname = "trnm-worker-install-oracle-deps"\nversion = "0.0.0"\n'
          'dependencies = [\n "anyhow",\n "rustix",\n]\n')
    lock=("version = 4\n\n"+"\n".join([*selected,root])).encode()
    dependencies.check_dependency_lock(lock,packages)
    (source / "Cargo.lock").write_bytes(lock)
    env=dict(os.environ)
    env.update(RUSTC=str(rustc),CARGO_HOME=str(Path(os.environ.get("CARGO_HOME",Path.home()/".cargo")).absolute()),
               CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="2",CARGO_NET_OFFLINE="true")
    observed_env={key:env[key] for key in ("PATH","RUSTC","CARGO_HOME","CARGO_INCREMENTAL","CARGO_BUILD_JOBS","CARGO_NET_OFFLINE")}
    commands=([str(cargo),"metadata","--offline","--locked","--format-version=1",
               "--filter-platform","x86_64-unknown-linux-gnu","--manifest-path",str(source / "Cargo.toml")],
              [str(cargo),"build","--offline","--locked","--lib","--manifest-path",str(source / "Cargo.toml"),
               "--target-dir",str(directory / "dependency-target"),"--message-format=json"])
    receipts=[]
    for index,command in enumerate(commands):
        started=time.monotonic()
        try:
            result=subprocess.run(command,capture_output=True,timeout=60,cwd=ROOT,env=env)
            stdout,stderr,exit_code,timed_out=result.stdout,result.stderr,result.returncode,False
        except subprocess.TimeoutExpired as error:
            stdout,stderr,exit_code,timed_out=error.stdout or b"",error.stderr or b"",None,True
        (directory / f"dependency-{index}.stdout").write_bytes(stdout)
        (directory / f"dependency-{index}.stderr").write_bytes(stderr)
        receipt={"argv":command,"cwd":str(ROOT),"environment":observed_env,"timeout_seconds":60,
                 "exit_code":exit_code,"timed_out":timed_out,"seconds":time.monotonic()-started,
                 "stdout_sha256":contract.digest(stdout),"stderr_sha256":contract.digest(stderr)}
        (directory / f"dependency-{index}.command.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
        receipts.append(receipt)
        require(exit_code==0 and not timed_out,"Actual original Cargo dependency command failed")
    dependencies.check_features((directory / "dependency-0.stdout").read_bytes())
    require((source / "Cargo.lock").read_bytes()==lock,"Actual locked dependency build changed lockfile")
    target=directory / "dependency-target/debug/deps"
    captured={path:contract.digest(path.read_bytes()) for path in target.glob("*.rlib")}
    captured.update({source/"Cargo.toml":contract.digest(dependencies.MANIFEST.encode()),source/"Cargo.lock":contract.digest(lock)})
    return target,captured,{"mode":"exact-offline-build","original_lock_sha256":contract.digest(full_lock),
                            "dependency_lock_sha256":contract.digest(lock)},receipts


def compile_original(directory, image):
    guard=ml_dsa_original.check_environment(ROOT,os.environ)
    directory = Path(directory)
    driver, declarations = fixture_source()
    source, binary = directory / "pipe-reference.rs", directory / "pipe-reference"
    source.write_bytes(driver)
    (directory / "native-pipe.elf").write_bytes(image)
    rustc_name = os.environ.get("RUSTC", "rustc")
    rustc = Path(shutil.which(rustc_name) or rustc_name).resolve(strict=True)
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version_raw = subprocess.check_output([rustc, "--version", "--verbose"], timeout=10)
    (directory / "rustc-version.stdout.raw").write_bytes(version_raw)
    version = version_raw.decode().splitlines()[0].split()
    require(version[:2] == ["rustc", pin], "Exact original Rust compiler required")
    require("release: "+pin+"\n" in version_raw.decode()
            and "host: x86_64-unknown-linux-gnu\n" in version_raw.decode(), "Original Rust host differs")
    cargo = Path(shutil.which(os.environ.get("CARGO", "cargo")) or "").resolve(strict=True)
    require(cargo.parent == rustc.parent, "Original Rust/Cargo tool families differ")
    tool_hashes = {name: contract.digest(path.read_bytes()) for name, path in (("rustc", rustc), ("cargo", cargo))}
    for name, path in (("rustc", rustc), ("cargo", cargo)):
        shutil.copyfile(path, directory / (name+"-retained"))
    full_lock, packages = dependencies.locked_packages()
    deps, closure, dependency_proof, dependency_commands = build_dependencies(directory,rustc,cargo,full_lock,packages)
    externs = []
    for name in ("anyhow", "rustix"):
        candidates = list(deps.glob("lib" + name + "-*.rlib"))
        require(len(candidates) == 1, "Ambiguous original helper dependency: " + name)
        externs += ["--extern", name + "=" + str(candidates[0])]
    command = [str(rustc), "--edition=2021", "-Dwarnings", str(source),
               "-L", "dependency="+str(deps), *externs, "-o", str(binary)]
    started = time.monotonic()
    try:
        result = subprocess.run(command, capture_output=True, timeout=30, cwd=ROOT)
        stdout,stderr,exit_code,timed_out=result.stdout,result.stderr,result.returncode,False
    except subprocess.TimeoutExpired as error:
        stdout,stderr,exit_code,timed_out=error.stdout or b"",error.stderr or b"",None,True
    (directory / "rustc.stdout.raw").write_bytes(stdout)
    (directory / "rustc.stderr.raw").write_bytes(stderr)
    compiler_receipt = {"argv": command, "cwd": str(ROOT), "exit_code": exit_code,
                        "timeout_seconds": 30, "timed_out": timed_out, "seconds": time.monotonic()-started,
                        "stdout_sha256": contract.digest(stdout), "stderr_sha256": contract.digest(stderr)}
    (directory / "rustc-command.json").write_text(json.dumps(compiler_receipt,sort_keys=True,indent=2)+"\n")
    require(exit_code == 0 and not timed_out and not stdout and not stderr,
            "Complete original helper observer compilation failed; see rustc.stderr.raw")
    require(contract.digest(ORIGINAL.read_bytes()) == ORIGINAL_SHA256
            and (directory / "native-pipe.elf").read_bytes() == image
            and all(not p.is_symlink() and contract.digest(p.read_bytes()) == value for p, value in closure.items()),
            "Original helper inputs changed during compilation")
    require(all(contract.digest(path.read_bytes()) == tool_hashes[name]
                and contract.digest((directory / (name+"-retained")).read_bytes()) == tool_hashes[name]
                for name,path in (("rustc",rustc),("cargo",cargo))), "Original compiler changed")
    proof = {"status": "PASS", "original_source_sha256": ORIGINAL_SHA256,
             "declarations_sha256": declarations, "driver_sha256": contract.digest(driver),
             "rustc_version": " ".join(version), "rustc_sha256": contract.digest(rustc.read_bytes()),
             "executed_directory": str(directory), "source_root": str(ROOT),
             "rustc_path": str(rustc), "cargo_path": str(cargo), "tool_hashes": tool_hashes,
             "environment_guard":guard,"dependency_commands":dependency_commands,
             "executable_sha256": contract.digest(binary.read_bytes()), "argv": command,
             "embedded_native_sha256": contract.digest(image), "original_operation_bodies_unchanged": True,
             "original_reads_delegate_to_actual_file": True,
             "dependency_construction": dependency_proof,
             "retained_dependency_inputs": {p.relative_to(directory).as_posix(): value for p, value in closure.items()},
             "dependency_inputs": {str(p): value for p, value in closure.items()}}
    (directory / "original-build.json").write_text(json.dumps(proof, indent=2, sort_keys=True)+"\n")
    return binary, proof
