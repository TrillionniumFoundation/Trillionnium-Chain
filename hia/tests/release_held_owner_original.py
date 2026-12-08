"""Build the complete locked original release crate and its independent oracle."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tomllib
ROOT = Path(__file__).resolve().parents[2]
ADAPTER = Path(__file__).with_name("rust_release_held_owner_reference.rs")
from hia.tools.ml_dsa_original import check_environment



def build(output):
    environment_guard = check_environment(ROOT, os.environ)
    out = Path(output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    target = Path(os.environ.get("TRNM_HIA_RELEASE_HELD_CARGO_TARGET", str(out / "rust-target"))).resolve()
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]


    def sha(raw):
        return hashlib.sha256(raw).hexdigest()


    def run(name, args, **kwargs):
        result = subprocess.run(list(map(str,args)), capture_output=True, check=False,
                                timeout=kwargs.pop("timeout",1800), **kwargs)
        (out / (name+".stdout")).write_bytes(result.stdout)
        (out / (name+".stderr")).write_bytes(result.stderr)
        if result.returncode:
            raise RuntimeError(f"{name} exited {result.returncode}; retained full stdout/stderr")
        return result


    rustc = Path(shutil.which("rustc") or "/missing").resolve()
    cargo = Path(shutil.which("cargo") or "/missing").resolve()
    tool_hashes = {str(path): sha(path.read_bytes()) for path in (rustc,cargo)}
    for name, executable in (("rustc",rustc),("cargo",cargo)):
        if run(name+"-version",[executable,"--version"]).stdout.decode().split()[1] != pin:
            raise ValueError("Actual original toolchain differs from repository pin")
    # Bind original crate data as well as Rust source. This includes the actual
    # included work-profile JSON and retained binary/JSON fixture inputs.
    entries = subprocess.check_output(["git","ls-tree","-rz","HEAD","--",
        "trillionnium","config","tests/fixtures"],cwd=ROOT).split(b"\0")
    tracked = set()
    for entry in entries:
        if not entry:
            continue
        metadata, relative = entry.split(b"\t",1)
        mode, kind, _ = metadata.decode().split()
        if kind != "blob" or mode not in ("100644","100755"):
            raise ValueError("Nonregular tracked original input")
        path = ROOT / relative.decode()
        if not path.is_file() or any(item.is_symlink() for item in (path,*path.parents)):
            raise ValueError("Missing or linked original source/data input: "+str(path))
        tracked.add(path)
    paths = sorted({*tracked, ROOT / "rust-toolchain.toml",
                    ROOT / "hia/tests/rust_release_unsigned_candidate_reference.rs",
                    ROOT / "hia/tools/ml_dsa_original.py", ADAPTER, Path(__file__).resolve()})
    before = {str(path): sha(path.read_bytes()) for path in paths}
    parser = (ROOT / "hia/tests/rust_release_unsigned_candidate_reference.rs").read_bytes()
    helpers = parser[parser.index(b"fn le16("):parser.index(b"fn main(")]
    start, stop = b"        let art_begin =", b"        let boundary = StopAtSignature::default();"
    if parser.count(start) != 1 or parser.count(stop) != 1:
        raise ValueError("Changed exact original typed fixture parser boundaries")
    decoder = parser[parser.index(start):parser.index(stop)]
    source = (ADAPTER).read_bytes() + helpers
    source += b"\nfn decode(frame: &[u8]) -> (ReleaseBundleV0, Vec<(Vec<u8>, Vec<u8>)>, usize) {\n"
    source += decoder + b"assert_eq!(frame.len(), full_end);\n(release, required, fixed + 288)\n}\n"
    source_path = out / "complete_reference.rs"
    source_path.write_bytes(source)
    built = run("locked-original-build", [cargo,"build","--locked","--offline","-p","trnm-release-bundle",
        "--lib","--message-format=json","--target-dir",target],cwd=ROOT / "trillionnium")
    names = {"trnm_release_bundle","trnm_crypto_primitives","trnm_protocol","zeroize","sha2"}
    libraries, artifacts = {}, {}
    complete_graph = []
    for raw in built.stdout.splitlines():
        row = json.loads(raw)
        if row.get("reason") == "compiler-artifact":
            complete_graph.append({key:row[key] for key in
                ("package_id","target","profile","features","filenames")})
        name = row.get("target",{}).get("name")
        if row.get("reason") != "compiler-artifact" or name not in names:
            continue
        if name == "sha2" and not row["package_id"].endswith("#0.10.9") and not row["package_id"].endswith("@0.10.9"):
            continue
        files = [Path(p) for p in row["filenames"] if p.endswith(".rlib")]
        if len(files) != 1 or name in libraries:
            raise ValueError("Ambiguous original package graph artifact: "+name)
        libraries[name], artifacts[name] = files[0], row
    if set(libraries) != names:
        raise ValueError("Missing complete original crate: "+repr(names-set(libraries)))
    expected_profile = {"debug_assertions":True,"debuginfo":2,"opt_level":"0",
                        "overflow_checks":True,"test":False}
    if any(row["profile"] != expected_profile for row in artifacts.values()):
        raise ValueError("Changed complete original library compilation profile")
    (out / "complete-cargo-graph.json").write_text(json.dumps(complete_graph,sort_keys=True,indent=2)+"\n")
    binary = out / "original-release-held"
    argv = [rustc,"--edition=2024","-Dwarnings",source_path,"-L",f"dependency={target / 'debug/deps'}","-o",binary]
    for name, path in sorted(libraries.items()): argv += ["--extern",f"{name}={path}"]
    run("original-reference-build",argv)
    if any(path.is_symlink() or sha(path.read_bytes()) != before[str(path)] for path in paths):
        raise ValueError("Original source closure changed during build")
    if any(sha(Path(path).read_bytes()) != digest for path,digest in tool_hashes.items()):
        raise ValueError("Actual Rust compiler or Cargo changed during build")
    receipt = {"status":"ORIGINAL_BUILT_NOT_DIFFERENTIALLY_QUALIFIED", "rust_pin":pin,
        "binary_sha256":sha(binary.read_bytes()), "bound_source_sha256":sha(source),
        "source_inputs":before, "libraries":{name:{"path":str(path),"sha256":sha(path.read_bytes()),
            "package_id":artifacts[name]["package_id"],"features":artifacts[name]["features"],
            "profile":artifacts[name]["profile"]} for name,path in libraries.items()},
        "target":str(target), "Cargo.lock_sha256":sha((ROOT / "trillionnium/Cargo.lock").read_bytes()),
        "environment_guard":environment_guard,"compiler_files_sha256":tool_hashes,
        "complete_cargo_graph_sha256":sha((out / "complete-cargo-graph.json").read_bytes()),
        "host_crypto_replacement":False, "historical_result_reused":False}
    (out / "receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    return binary, receipt
