"""Reproduce the two CLI cohorts and independent generic append executable for the current source lock."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tomllib

from hia.platform.worker_decisions import audit_journal_framing_current_v5 as current

ROOT = current.ROOT

def build(output, rustc, cargo_home):
    output = Path(output).absolute()
    current.require(not output.is_relative_to(ROOT) and not output.exists()
                    and not any(p.is_symlink() for p in output.parents),
                    "Worker build output must be a fresh external directory")
    rustc = Path(rustc).resolve()
    cargo = rustc.with_name("cargo")
    pin = tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.check_output([str(rustc),"--version"],text=True)
    current.require(version.split()[:2]==["rustc",pin], "Worker build Rust pin differs")
    manifest = current.current_lock()
    binding_before = current.strict_binding()
    output.mkdir(mode=0o700)
    env = os.environ.copy()
    # Native selection is opt-in for exactly the eleven declared profiles. Reject
    # inherited compiler/linker controls; do not allow default mode to inherit
    # a selected archive or custom flags.
    for key in list(env):
        if ((key.startswith("TRNM_") and key.endswith("_PROFILE"))
                or key.startswith("CARGO_PROFILE_") or key.startswith("CARGO_TARGET_")
                or key in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER",
                           "RUSTC_WORKSPACE_WRAPPER","RUSTUP_TOOLCHAIN","CARGO_BUILD_TARGET",
                           "LD_PRELOAD","LD_AUDIT")):
            env.pop(key)
    env.update(PATH=str(rustc.parent)+":/usr/bin:/bin",RUSTC=str(rustc),
               CARGO_HOME=str(Path(cargo_home).resolve()),CARGO_NET_OFFLINE="true",
               CARGO_TARGET_DIR=str(output/"target"),CARGO_BUILD_JOBS="2",
               CARGO_INCREMENTAL="0",CARGO_PROFILE_DEV_DEBUG="0",PYTHONDONTWRITEBYTECODE="1")
    source_before={name:current.identity(current.regular(ROOT/name)) for name in manifest["build_sources"]}
    current.require(source_before==manifest["build_sources"],"Worker build source differs")
    (output/"build-source-before.json").write_text(json.dumps(source_before,sort_keys=True,indent=2))
    (output/"rustc-version.txt").write_text(version)
    receipts={}
    for mode in current.BUILD_MODES:
        mode_env=env.copy();options=[]
        if mode=="selfhost":
            mode_env.update({key:"selfhost" for key in current.PROFILES})
            options=["--features",current.FEATURES]
        elif mode==current.INDEPENDENT_MODE:
            mode_env.update({key:"selfhost" for key in current.INDEPENDENT_PROFILES})
            options=["--features",current.INDEPENDENT_FEATURES]
        args=[str(cargo),"build","--locked","--offline","--manifest-path","trillionnium/Cargo.toml",
              "-p","trnm-worker-agent","--bin","trnm-worker-agent","--message-format=json"]+options
        stdout=output/(mode+"-cargo.jsonl");stderr=output/(mode+"-cargo.stderr")
        with stdout.open("xb") as so,stderr.open("xb") as se:
            result=subprocess.run(args,cwd=ROOT,env=mode_env,stdout=so,stderr=se,timeout=900)
        current.require(result.returncode==0,"Actual Worker build failed; inspect "+str(stderr))
        events=[json.loads(line) for line in stdout.read_bytes().splitlines() if line.startswith(b"{")]
        artifacts=[item for item in events if item.get("reason")=="compiler-artifact"
                   and item.get("target",{}).get("name")=="trnm-worker-agent" and item.get("executable")]
        current.require(len(artifacts)==1,"Worker compile artifact roster differs")
        dst=output/(mode+"-worker")
        shutil.copyfile(artifacts[0]["executable"],dst);dst.chmod(0o700)
        receipts[mode]={"argv":args,
            "env":{name:mode_env.get(name) for name in
                   ("RUSTC","CARGO_NET_OFFLINE","CARGO_BUILD_JOBS","CARGO_INCREMENTAL",
                    "CARGO_PROFILE_DEV_DEBUG",*current.PROFILES)},
            "returncode":result.returncode,"binary":current.identity(dst.read_bytes()),
            "compiler_messages":current.identity(stdout.read_bytes()),"stderr":current.identity(stderr.read_bytes())}
    source_after={name:current.identity(current.regular(ROOT/name)) for name in manifest["build_sources"]}
    current.require(source_before==source_after and current.strict_binding()==binding_before,
                    "Worker build source or active binding changed during compilation")
    (output/"build-source-after.json").write_text(json.dumps(source_after,sort_keys=True,indent=2))
    (output/"build-receipts.json").write_text(json.dumps(receipts,sort_keys=True,indent=2))
    _,verified=current.bind_builds(output,manifest)
    (output/"binary-verification.json").write_text(json.dumps(verified,sort_keys=True,indent=2))
    return verified

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--rustc",type=Path,required=True)
    parser.add_argument("--cargo-home",type=Path,required=True)
    args=parser.parse_args();print(json.dumps(build(args.output,args.rustc,args.cargo_home),sort_keys=True))
