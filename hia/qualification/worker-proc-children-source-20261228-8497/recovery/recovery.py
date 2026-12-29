"""Recover the reviewed 13-file patch into a fresh external directory, never edit the input checkout."""
from __future__ import annotations
import argparse
import ast
import difflib
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

BASE = "c27883a1f33f76c5dfde82d4743d051f853a0f67"
TREE = "42bd9e0f56f2ca832bf68b1794f1e4f9a5a28e50"
LEGACY = "hia/platform/worker_proc_source_v1/source-transition.json"
VALIDATOR = "hia/platform/worker_proc_source_v1/source_history.py"
HERE = "hia/platform/worker_proc_children_source_v1/"
MATERIALS = {
    "-recovered-history.py": "6fc66f98f1977bb2123824936f3ca1e977f44de605d8814a386c4bc3079a6d0e",
    "-recovered-tests.py": "377475c688033d8cafdd3ccc8094783b4785db2c662bc38cf684f52c28ce93c6",
    "-recovered-code-edits.json": "411c036213a3e8fb7e1dd6e8fb2a64f98e9c0d4999d742440f1577995571aa76",
    "-recovered-doc-edits.json": "e793e5e915252b0e6a9f2dab95d6a3c34f01539bbc2a8149e32401474509efaa",
    "-observed-result.json": "15a8e9071ad2c4b67566b4538e0bac85acfe926baffc7535a21fbc8c96997966",
}
CHILDREN = {
    "trillionnium/crates/trnm-worker-agent/Cargo.toml": {"bytes":2532,"sha256":"d1466905f40e1dee2d9a8b82314703789791947f2a27e4cc02d1facb3c5ff028"},
    "trillionnium/crates/trnm-worker-agent/build.rs": {"bytes":26302,"sha256":"d2de58a3bd14688b22bedc3afa82febd2e6c111a90a1cf5308a3747a0ab5c436"},
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs": {"bytes":36569,"sha256":"3213d2fea4214951de125d025283e53d378d0303009c0526384ed660dc32454a"},
}
ADDITIONS = [
    ".github/workflows/hia-worker-proc-children-v1.yml",
    "hia/platform/model_state_owner/authoring/structured_ssa.py",
    "hia/platform/worker_proc_children_callable_v1/CONTRACT.md",
    "hia/platform/worker_proc_children_callable_v1/binding.rs",
    "hia/platform/worker_proc_children_callable_v1/static_build.py",
    "hia/platform/worker_proc_children_callable_v1/worker_proc_children.h",
    "hia/platform/worker_proc_children_consumer_v1/CONTRACT.md",
    "hia/platform/worker_proc_children_consumer_v1/publish.py",
    "hia/platform/worker_proc_children_consumer_v1/qualify.py",
    "hia/platform/worker_proc_children_source_v1/CONTRACT.md",
    "hia/platform/worker_proc_children_source_v1/arm-source-additions.json",
    "hia/platform/worker_proc_children_source_v1/source-transition.json",
    "hia/platform/worker_proc_children_source_v1/source_history.py",
    "hia/src/worker_agent/authoring/generate_proc_children.py",
    "hia/src/worker_agent/proc_children.hepta",
    "hia/tests/c_worker_proc_children_callable.c",
    "hia/tests/rust_worker_proc_children.rs",
    "hia/tests/rust_worker_proc_children_callable.rs",
    "hia/tests/test_worker_proc_children.py",
    "hia/tests/test_worker_proc_children_callable.py",
    "hia/tests/test_worker_proc_children_consumer.py",
    "hia/tests/test_worker_proc_children_source_history.py",
    "trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.hex",
    "trillionnium/crates/trnm-worker-agent/native/worker_proc_children_selfhost.manifest",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs",
]

def need(condition, message):
    if not condition:
        raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()

def read(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical recovery input required")
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "one regular recovery input required")
    return path.read_bytes()

def run(root, *args):
    return subprocess.run(["git","--no-replace-objects",*args], cwd=root, check=True,
                          capture_output=True, timeout=60,
                          env=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")).stdout

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--materials-prefix", required=True)
    args = parser.parse_args()
    root, output = args.source_root.absolute(), args.output.absolute()
    need(root.resolve(strict=True) == root, "canonical source checkout required")
    need(output.resolve() == output and not output.exists() and not output.is_symlink()
         and not output.is_relative_to(root), "fresh canonical external recovery output required")
    subprocess.run(["bash","scripts/project-preflight.sh"],cwd=root,check=True,timeout=120)
    run(root,"merge-base","--is-ancestor",BASE,"HEAD")
    need(run(root,"rev-parse",BASE+"^{tree}").decode().strip()==TREE,"actual c278 tree differs")
    materials = {}
    for suffix, expected in MATERIALS.items():
        raw = read(Path(args.materials_prefix + suffix))
        need(identity(raw)["sha256"]==expected,"recovery material differs: "+suffix)
        materials[suffix]=raw
    need(identity(read(root/LEGACY))["sha256"]=="61f632e3f372e32f141071b0c48054aa870e7443b5f649b6dc78a3a5964ab911","old contract changed")
    need(identity(read(root/VALIDATOR))["sha256"]=="cedca080b95ebae613b30276c5ad055c376419eaa6d407e008ba03779c891068","old validator changed")
    operations=json.loads(materials["-recovered-code-edits.json"])["operations"]
    docs=json.loads(materials["-recovered-doc-edits.json"])
    operations += docs["operations"]
    prior, files = {}, {}
    for operation in operations:
        name=operation["path"]
        need(name.startswith("hia/") and ".." not in Path(name).parts, "fixed recovery path required")
        if name not in files:
            raw=read(root/name)
            need(raw==run(root,"show",BASE+":"+name),"modified recovery baseline: "+name)
            prior[name]=raw;files[name]=raw.decode()
        need(files[name].count(operation["old_text"])==operation["count"],
             "exact recovery hunk occurrence differs: "+name+" "+repr(operation["old_text"][:80]))
        files[name]=files[name].replace(operation["old_text"],operation["new_text"])
    files={name:raw.encode() for name,raw in files.items()}
    need(len(files)==8,"eight original files required")
    files[HERE+"source_history.py"]=materials["-recovered-history.py"]
    files["hia/tests/test_worker_proc_children_source_history.py"]=materials["-recovered-tests.py"]
    files[HERE+"CONTRACT.md"]=docs["contract"].encode()
    old=json.loads(read(root/LEGACY))
    transition={"schema":"trnm.worker-proc-children-source-transition.v1",
                "predecessor_commit":BASE,"predecessor_tree":TREE,
                "historical_contract":{"path":LEGACY,**identity(read(root/LEGACY))},
                "historical_validator":{"path":VALIDATOR,**identity(read(root/VALIDATOR))},"files":{}}
    for name, expected in CHILDREN.items():
        before=run(root,"show",BASE+":"+name);after=read(root/name)
        need(identity(before)==old["files"][name]["current"] and identity(after)==expected,
             "actual ordinary children owner differs: "+name)
        a,b=before.decode().splitlines(keepends=True),after.decode().splitlines(keepends=True)
        def offsets(lines):
            result=[0]
            for line in lines:result.append(result[-1]+len(line.encode()))
            return result
        ao,bo=offsets(a),offsets(b);hunks=[]
        for tag,i,j,k,l in difflib.SequenceMatcher(a=a,b=b,autojunk=False).get_opcodes():
            if tag!="equal":
                hunks.append({"prior_start":ao[i],"prior_end":ao[j],"current_start":bo[k],"current_end":bo[l],
                              "prior":"".join(a[i:j]),"current":"".join(b[k:l])})
        transition["files"][name]={"prior":identity(before),"current":identity(after),"hunks":hunks}
    raw=encoded(transition)
    need(identity(raw)=={"bytes":3919,"sha256":"08a7b71706a616542b65e138c448489ee2db1bd7ccf25467f16ed5db47392a87"},
         "recovered children contract is not the exact observed bytes")
    files[HERE+"source-transition.json"]=raw
    sys.path.insert(0,str(root))
    arm=importlib.import_module("hia.platform.worker_proc_arm_source_v1.publish")
    additions={}
    for profile,(prefix,manifest_name,*unused) in arm.PROFILES.items():
        names=sorted(json.loads(read(root/(prefix+manifest_name)))["sources"])
        need({**identity(encoded(names)),"count":len(names)}==arm.SOURCE_ROSTERS[profile],
             "independent original ARM roster differs: "+profile)
        additions[profile]=sorted(set(ADDITIONS)-set(names))
        need(len(additions[profile])==(26 if profile=="decisions" else 27),"finite ARM addition count differs")
    raw=encoded({"schema":"trnm.worker-proc-children-arm-source-additions.v1",
                 "historical_rosters":arm.SOURCE_ROSTERS,"additions":additions})
    need(identity(raw)=={"bytes":18106,"sha256":"dbf59d1416a57a60cd271e97042460251da9ed553fddba5feb5a4816aa6ad961"},
         "recovered ARM addition contract is not the exact observed bytes")
    files[HERE+"arm-source-additions.json"]=raw
    need(len(files)==13,"exact thirteen-file recovery required")
    for name,raw in files.items():
        if name.endswith(".py"):ast.parse(raw)
    output.mkdir(parents=True,mode=0o700)
    patch=[]
    for name,raw in sorted(files.items()):
        target=output/"files"/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);target.chmod(0o644)
        patch.append("diff --git a/"+name+" b/"+name+"\n")
        if name not in prior:patch.append("new file mode 100644\n")
        patch.extend(difflib.unified_diff(prior.get(name,b"").decode().splitlines(keepends=True),
                                         raw.decode().splitlines(keepends=True),
                                         fromfile="a/"+name if name in prior else "/dev/null",tofile="b/"+name))
    (output/"source.patch").write_text("".join(patch))
    report={"schema":"trnm.worker-proc-children-source-recovery-result.v1",
            "status":"RECONSTRUCTED_PENDING_FRESH_CONTROLS",
            "base":BASE,"physical_source_head":run(root,"rev-parse","HEAD").decode().strip(),
            "original_checkout_changed":False,"files":{name:identity(raw) for name,raw in sorted(files.items())},
            "total_source_bytes":sum(map(len,files.values())),"observed_original_total_source_bytes":205339,
            "materials":MATERIALS,"source_patch":identity((output/"source.patch").read_bytes()),
            "ordinary_owner_sources":CHILDREN}
    (output/"manifest.json").write_bytes(encoded(report))
    (output/"observed-prior-result.json").write_bytes(materials["-observed-result.json"])
    print(json.dumps(report,sort_keys=True))
if __name__=="__main__":main()
