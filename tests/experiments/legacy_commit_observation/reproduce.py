"""Standalone paired build and optional Linux replay. No repository writes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from build import build, cached_dependencies, check, sha
from measure import observe

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PRIOR = HERE.parent/"receiver_costs"
PATCH = HERE/"metrics.patch"
PIN = {PRIOR/"reproduce.py":"9a1923afc2a1ff28901d8d8e3108a791e8bb66feffe7182900d672f331be4697",
       PRIOR/"observer.rs":"69fbe2c491e4fdc8b9833c7bb1edd3ac2d6ebd9e78a58aa4a2be9ab6062923f0",
       HERE/"build.json":"074096ebe8ff185b6b10ce867f95ececb654f834eef9374e41eb8d00395f1aee",
       HERE/"build.py":"23d2bde9f66906cc043a19c47fc5e55996f0d5b01d81526dc8e81a47867c5fd4",
       HERE/"measure.py":"eeef166180b76751242930707c364220c3faa980435a2c1f9da204ea5a2ef693"}


def helpers():
    check(all(sha(p)==value for p,value in PIN.items()), "pinned helpers")
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("paired_source", PRIOR/"reproduce.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    native, _ = module.inputs()
    text = (PRIOR/"observer.rs").read_text()
    prefix = text[text.index("use serde_json"):text.index("const ORDER:")]
    body = text[text.index("struct Frame"):text.index("fn run(")]
    return {"common.rs":prefix+body, "cpu.rs":module.cpu().decode(),
            "transfers.rs":native.tx_source().decode(), "observer.rs":(HERE/"observer.rs").read_text()}


def fresh_dependencies(tmp):
    target = tmp/"cargo-target"
    cmd = ["cargo","build","--manifest-path","trillionnium/Cargo.toml","--locked","--offline",
           "--profile","test","-p","trnm-pon-node","--lib","--message-format=json-render-diagnostics"]
    env = dict(os.environ, CARGO_TARGET_DIR=str(target), CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="2",
               CARGO_PROFILE_TEST_DEBUG="0", CARGO_PROFILE_DEV_DEBUG="0", RAYON_NUM_THREADS="1")
    raw = subprocess.check_output(cmd,cwd=ROOT,env=env,text=True)
    rows = [json.loads(line) for line in raw.splitlines()]
    node, = [x for x in rows if x.get("reason")=="compiler-artifact"
             and x["target"]["name"]=="trnm_pon_node"]
    check(node["features"]==["default"] and node["profile"]["opt_level"]=="3"
          and node["profile"]["overflow_checks"] and node["profile"]["debug_assertions"],
          "fresh library profile")
    deps = target/"debug/deps"
    compiled, = deps.glob("libtrnm_pon_node-*.rlib")
    fp = deps.parent/".fingerprint"
    tag = compiled.stem.split("-")[-1]
    fingerprint = json.loads((fp/f"trnm-pon-node-{tag}/lib-trnm_pon_node.json").read_bytes())
    libs = {}
    for _,name,_,code in fingerprint["deps"]:
        key = code.to_bytes(8,"little").hex()
        inputs, = [x for x in fp.glob("*/lib-"+name) if x.read_text().strip()==key]
        libs[name] = deps/("lib"+name+"-"+inputs.parent.name.split("-")[-1]+".rlib")
    check(sorted(libs)==sorted(json.loads((HERE/"build.json").read_bytes())["dependencies"]),
          "dependency set")
    return libs


def reproduce(out, cached):
    check(sys.platform=="linux", "Linux reference")
    subprocess.run(["bash","scripts/project-preflight.sh"],cwd=ROOT,check=True)
    out = out.resolve()
    check(not out.is_relative_to(ROOT) and not out.exists(), "new external output directory")
    src = helpers()
    with tempfile.TemporaryDirectory(prefix="commit-observation-") as name:
        tmp = Path(name)
        libraries = cached_dependencies(cached.resolve()) if cached else fresh_dependencies(tmp)
        meta = build(ROOT,tmp,libraries,PATCH.read_text())
        receipt, data = observe(tmp,libraries,src,lambda r:print("Finished round",r,flush=True))
    out.mkdir()
    for filename, obj in (("build",meta),("receipt",receipt)):
        (out/(filename+".json")).write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n")
    for name,text in data.items():
        (out/(name+".jsonl")).write_text(text)
    from verify import calculate
    (out/"summary.json").write_text(json.dumps(calculate(out),sort_keys=True,indent=2)+"\n")
    print("Replayed both libraries, all control arms and ordered restart checks.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cached-deps", type=Path, help="original Cargo deps directory by digest")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    reproduce(a.out,a.cached_deps)
