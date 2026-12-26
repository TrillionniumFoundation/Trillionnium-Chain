"""Rebuild the isolated public V10b M09 release and a no-account cache observer."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
SOURCE = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
BUNDLE = "1f869f0d9cb99e9f31aa45fdb3db1d93d51a254fd94c5c642ae662836c943956"


def require(v, name):
    if not v:
        raise ValueError(name)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(v):
    return json.dumps(v,sort_keys=True,separators=(",",":")).encode()


def projected(path):
    if path in ("trillionnium/Cargo.toml","trillionnium/Cargo.lock","config/pon/work-profile-v1.json",
                "trillionnium/crates/trnm-crypto-primitives/examples/pq_root_v3_cost_observation.rs"):
        return True
    parts = path.split("/")
    if len(parts)<4 or parts[:2] != ["trillionnium","crates"]:
        return False
    rest = "/".join(parts[3:])
    if rest in ("Cargo.toml", "src/lib.rs", "src/main.rs"):
        return True
    return (parts[2] in ("trnm-data-availability", "trnm-protocol", "trnm-crypto-primitives")
            and rest.startswith("src/") and rest.endswith(".rs"))


def sources(root, work, reuse):
    if not reuse:
        subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
        require(subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip() == SOURCE,
                "candidate")
        files = subprocess.check_output(["git","ls-files","trillionnium","config/pon/work-profile-v1.json"],
                                        cwd=root,text=True).splitlines()
        target = work/"snapshot"
        for name in files:
            if projected(name):
                file = target/name
                file.parent.mkdir(parents=True,exist_ok=True)
                require(not file.exists() and not (root/name).is_symlink(), "create-only public source")
                shutil.copyfile(root/name, file)
    base = work/"snapshot"
    inputs = {str(p.relative_to(base)):sha(p.read_bytes()) for p in base.rglob("*") if p.is_file()}
    require(len(inputs)==382 and all(projected(path) for path in inputs)
            and sha(encode(inputs)) == BUNDLE, "exact candidate source input")
    return inputs


def build(work, inputs, reuse):
    cargo = ["cargo","build","--locked","--offline","-j1","--release","-p","trnm-data-availability",
             "--lib","--target-dir",work/"target","--message-format=json-render-diagnostics"]
    if not reuse:
        with (work/"libs.jsonl").open("xb") as output:
            subprocess.run(cargo,cwd=work/"snapshot/trillionnium",check=True,stdout=output)
    deps = work/"target/release/deps"
    libs = {}
    for line in (work/"libs.jsonl").read_text().splitlines():
        m = json.loads(line)
        if m["reason"]!="compiler-artifact" or m["target"]["name"] not in ("trnm_data_availability","serde_json","hex"):
            continue
        for p in map(Path,m["filenames"]):
            if p.parent.resolve() in (deps,deps.parent) and p.suffix==".rlib":
                require(libs.setdefault(m["target"]["name"],p) == p, "unique release input")
    rust = subprocess.check_output(["rustc","--version"],text=True).strip()
    require(len(libs)==3 and rust.startswith("rustc 1.95.0 "), "local build")
    src = HERE/"inspector.rs"
    binary = work/"inspector"
    require(not binary.exists(), "new driver location")
    cmd = ["rustc","--edition=2021","-Copt-level=1","-Cstrip=debuginfo","-Ccodegen-units=1",
           "-Coverflow-checks=yes","-L",f"dependency={deps}",src,"-o",binary]
    for name, path in sorted(libs.items()):
        cmd += ["--extern",f"{name}={path}"]
    subprocess.run(cmd,check=True)
    record = dict(source=SOURCE, count=len(inputs), projection=sha(encode(inputs)), compiler=rust,
                  driver=sha(src.read_bytes()), libs={k:sha(p.read_bytes()) for k,p in libs.items()},
                  binary=sha(binary.read_bytes()), lock=inputs["trillionnium/Cargo.lock"])
    with (work/"build.json").open("x") as output:
        json.dump(record,output,sort_keys=True,indent=2)
        output.write("\n")
    print(json.dumps(record,sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", type=Path)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--reuse",action="store_true",
                   help="Use an already built and locally verified projected snapshot in the work directory.")
    a = p.parse_args()
    if not a.reuse:
        require(a.candidate, "candidate root")
        a.work.mkdir(mode=0o700)
    build(a.work.resolve(),sources(a.candidate,a.work.resolve(),a.reuse),a.reuse)
