"""Read a local Cargo provenance bundle and annotate an unchanged V10b test report."""
import argparse
import json
from pathlib import Path
import sys
import tomllib

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"v10b_workspace_cpu"))
import capture as c

NAME = "trnm-crypto-primitives"
EXAMPLE = "pq_message_oracle"
LIB = "ml-dsa"
BACK = "trillionnium/crates/" + NAME + "/tests/independent_backend/"
RUNNER = BACK + "mldsa_native_differential.py"
ADAPTER = BACK + "mldsa_native_oracle.c"
VECTOR = "trillionnium/crates/" + NAME + "/tests/fixtures/wycheproof/mldsa_65_verify_test.json"
SOURCE = "registry+https://github.com/rust-lang/crates.io-index"
LOCK = "trillionnium/Cargo.lock"
TREE = "61d589a3f3803d3a5d2cf4dde7c6987d912e8c51"
need = c.need


def one(values, label):
    rows = list(values)
    need(len(rows) == 1, label)
    return rows[0]


def label(version):
    return "RustCrypto ml-dsa " + version + "; pure, empty context"


def lock_version(lock):
    a = one((r for r in lock["package"] if r["name"] == NAME), "local crate")
    b = one((r for r in lock["package"] if r["name"] == LIB), "one locked dependency")
    need(LIB in a["dependencies"] and b["source"] == SOURCE, "direct dependency")
    return dict(crate=a["name"], crate_version=a["version"], dependency=b["name"],
                version=b["version"], checksum=b["checksum"], source=b["source"])


def edge(meta, lock):
    package = one((p for p in meta["packages"] if p["name"] == NAME), "crate")
    need(package["version"] == lock["crate_version"] and package["source"] is None
         and package["id"] in meta["workspace_members"], "member")
    node = one((n for n in meta["resolve"]["nodes"] if n["id"] == package["id"]), "workspace node")
    e = one((e for e in node["deps"] if e["name"] == "ml_dsa"), "resolved edge")
    dep = one((p for p in meta["packages"] if p["id"] == e["pkg"]), "resolved package")
    need(e["dep_kinds"] == [{"kind":None,"target":None}] and dep["source"] == lock["source"]
         and dep["name"] == LIB and dep["version"] == lock["version"], "normal direct version")
    need(dep["id"] == SOURCE + "#" + LIB + "@" + lock["version"], "package id")
    return package["id"], dep["id"]


def receipt(root, folder, key):
    row = c.read(folder/(key+".json"))
    log = folder/(key+".log")
    b = row["before"]
    need(row["schema"] == "trnm-pq-native-command-v1" and row["exit_code"] == 0
         and row["status"] == "command_succeeded" and row["whole_chain_quantum_security_qualified"] is False
         and Path(row["cwd"]).resolve() == root and b == row["after"] and b["tested_commit"] == c.REV
         and b["tested_tree"] == TREE and b["tracked_worktree_verified"] and b["kind"] == "head"
         and b["tracked_entries"] == 42511 and b["tracked_bytes"] == 4012499334, "original receipt")
    need(log.name == row["log_file"] and c.digest(log) == row["log_sha256"]
         and log.stat().st_size == row["log_bytes"], "original log")
    return row, log


def artifacts(log, member, dependency, root):
    rows = [json.loads(line) for line in log.read_text().splitlines() if line.startswith("{")]
    need([r for r in rows if r["reason"] == "build-finished"] ==
         [{"reason":"build-finished","success":True}] and rows[-1]["reason"] == "build-finished", "build")
    out = {}
    for name, package, kind in (("ml_dsa",dependency,"lib"),(NAME.replace("-","_"),member,"lib"),
                                (EXAMPLE,member,"example")):
        r = one((a for a in rows if a["reason"] == "compiler-artifact" and
                 a["target"]["name"] == name), name)
        need(r["package_id"] == package and r["target"]["kind"] == [kind]
             and not r["profile"]["test"], "build target")
        if kind == "example":
            path = Path(r["executable"]).resolve(strict=True)
            need(path.name == name and str(path) in r["filenames"], "live executable")
        else:
            path = Path(one((f for f in r["filenames"] if f.endswith(".rlib")),name)).resolve(strict=True)
        need(path.is_relative_to(root), "same target")
        out[name] = dict(kind=kind, filename=path.name, sha256=c.digest(path),
                         profile=r["profile"], features=r["features"], fresh=r["fresh"])
    return path, out

def project(source, folder):
    source = source.resolve()
    folder = folder.resolve()
    lock = lock_version(tomllib.loads((source/LOCK).read_text()))
    commands = {}
    paths = {}
    for key in ("metadata","artifacts","differential"):
        commands[key],paths[key] = receipt(source,folder,key)
    md, build, run = (commands[k] for k in ("metadata","artifacts","differential"))
    targets = {Path(v["environment"]["CARGO_TARGET_DIR"]).resolve() for v in commands.values()}
    root = one(targets,"target directory")
    need(md["argv"] == ["cargo","metadata","--locked","--manifest-path",
                         "trillionnium/Cargo.toml","--format-version","1"], "metadata")
    release = "--release" in build["argv"]
    need(build["argv"] == ["cargo","build"] + (["--release"] if release else []) +
         ["--locked","--manifest-path","trillionnium/Cargo.toml","-p",NAME,
          "--message-format","json","--example",EXAMPLE], "cargo command")
    meta = c.read(paths["metadata"])
    need(Path(meta["target_directory"]).resolve() == root, "graph directory")
    member, dep = edge(meta,lock)
    exe, cargo = artifacts(paths["artifacts"],member,dep,root)
    pre = (folder/"binary.sha256").read_text().rstrip().split("  ",1)
    need(pre == [c.digest(exe),str(exe)], "pre-execution image")
    args = run["argv"]
    need(args[:3] == ["python3",RUNNER,"--source"] and args[4:] ==
         ["--chain-oracle",str(exe),"--wycheproof",VECTOR,"--build-dir",str(folder/"c-build"),
          "--report",str(folder/"result.json")], "execution command")
    report = c.read(folder/"result.json")
    need(report == c.read(paths["differential"]) and report["result"] == "PASS"
         and report["production_activation"] is False and report["independent_security_accepted"] is False,
         "report")
    for k, rel in (("runner_sha256", RUNNER), ("adapter_sha256", ADAPTER), ("vector_sha256", VECTOR)):
        need(c.digest(source/rel) == report[k], "runner inputs")
    chain, independent = report["binaries"]
    need(chain == dict(path=str(exe),sha256=pre[0]), "used Rust executable")
    native = folder/"c-build/mldsa-native-oracle"
    need(independent == dict(path=str(native),sha256=c.digest(native)), "used independent executable")
    keep = ("schema","result","canonical_backend","production_activation","independent_security_accepted",
            "runner_sha256","adapter_sha256","upstream","vector_sha256","native_verification_cases",
            "rust_verification_cases","fixed_seed_signatures","categories","wycheproof")
    return dict(commit=c.REV, tree=TREE, mode="release" if release else "dev",
                lock_sha256=c.digest(source/LOCK), lock=lock, resolved=dep, cargo=cargo,
                binary=pre[0], c_binary=independent["sha256"], report_sha256=c.digest(folder/"result.json"),
                logs={k:v["log_sha256"] for k,v in commands.items()}, original={k:report[k] for k in keep},
                observation=label(lock["version"]), agrees=label(lock["version"])==report["canonical_backend"],
                production=False, hosted=False, independently_attested=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source",type=Path)
    ap.add_argument("folder",type=Path)
    args = ap.parse_args()
    print(json.dumps(project(args.source,args.folder),sort_keys=True,indent=2))
