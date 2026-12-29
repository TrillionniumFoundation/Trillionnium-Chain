"""Finite ordinary install selection relative to the genuine W source epoch."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
from hia.platform.worker_subreaper_consumer_v1 import provenance

ROOT=Path(__file__).resolve().parents[3]
BASE="92bb1ffc7bae2567ec53fc2da89fb618e920a473"
BASE_TREE="e80f77025317dffda2c9063089aa94f8569b5d76"
TRANSITION=json.loads("{\"trillionnium/crates/trnm-worker-agent/Cargo.toml\":{\"prior_sha256\":\"d1466905f40e1dee2d9a8b82314703789791947f2a27e4cc02d1facb3c5ff028\",\"patches\":[[\"worker-proc-children-candidate = []\\n\",\"worker-proc-children-candidate = []\\nworker-subreaper-candidate = []\\n\"]]},\"trillionnium/crates/trnm-worker-agent/build.rs\":{\"prior_sha256\":\"33839853045f59c9629a5e4a1eadea97e23ea6b47942e3cc49bf963555e3fa88\",\"patches\":[[\"#[path = \\\"build_worker_proc_children.rs\\\"]\\n\",\"#[path = \\\"build_worker_subreaper.rs\\\"]\\nmod worker_subreaper;\\n\\n#[path = \\\"build_worker_proc_children.rs\\\"]\\n\"],[\"fn main() {\\n    worker_proc_children::configure();\",\"fn main() {\\n    worker_subreaper::configure();\\n    worker_proc_children::configure();\"]]},\"trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs\":{\"prior_sha256\":\"bd2c795172ac56fc13e924d9cbaac571bff299f903bd88c4c500f079323d1885\",\"patches\":[[\"#[cfg(all(feature = \\\"worker-proc-children-candidate\\\", worker_proc_children_hia))]\\n#[path = \\\"command_runtime_proc_children_hia.rs\\\"]\\nmod native_proc_children;\\n\",\"#[cfg(all(feature = \\\"worker-subreaper-candidate\\\", worker_subreaper_hia))]\\n#[path = \\\"command_runtime_subreaper_hia.rs\\\"]\\nmod native_subreaper;\\n\\n#[cfg(all(feature = \\\"worker-proc-children-candidate\\\", worker_proc_children_hia))]\\n#[path = \\\"command_runtime_proc_children_hia.rs\\\"]\\nmod native_proc_children;\\n\"],[\"        use rustix::process::{\\n            child_subreaper, getpid, set_child_subreaper, waitid, Pid, WaitId, WaitIdOptions,\\n        };\\n\",\"        #[cfg(not(all(feature = \\\"worker-subreaper-candidate\\\", worker_subreaper_hia)))]\\n        use rustix::process::{\\n            child_subreaper, set_child_subreaper, waitid, WaitId, WaitIdOptions,\\n        };\\n        use rustix::process::{getpid, Pid};\\n\"],[\"        use std::{\\n            collections::BTreeSet,\\n\",\"        #[cfg(not(all(feature = \\\"worker-subreaper-candidate\\\", worker_subreaper_hia)))]\\n        use std::sync::OnceLock;\\n        use std::{\\n            collections::BTreeSet,\\n\"],[\"            sync::OnceLock,\\n\",\"\"],[\"        static INSTALLED: OnceLock<std::result::Result<(), String>> = OnceLock::new();\\n\",\"        #[cfg(not(all(feature = \\\"worker-subreaper-candidate\\\", worker_subreaper_hia)))]\\n        static INSTALLED: OnceLock<std::result::Result<(), String>> = OnceLock::new();\\n\"],[\"        pub(super) fn install() -> Result<()> {\\n\",\"        #[cfg(all(feature = \\\"worker-subreaper-candidate\\\", worker_subreaper_hia))]\\n        pub(super) fn install() -> Result<()> {\\n            super::super::native_subreaper::install()\\n        }\\n\\n        #[cfg(not(all(feature = \\\"worker-subreaper-candidate\\\", worker_subreaper_hia)))]\\n        pub(super) fn install() -> Result<()> {\\n\"]]}}")
SOURCES=tuple(["hia/components.json","hia/platform/bench/main_build.py","hia/platform/build.py","hia/platform/worker_pidfd_v1/CONTRACT.md","hia/platform/worker_pidfd_v1/abi_check.c","hia/platform/worker_pidfd_v1/linux_x64.S","hia/platform/worker_pidfd_v1/static_build.py","hia/platform/worker_pidfd_v1/step.hepta","hia/platform/worker_pipe_drain/contract.py","hia/platform/worker_pipe_drain/original.py","hia/platform/worker_proc_children_callable_v1/static_build.py","hia/platform/worker_proc_children_consumer_v1/coexist.py","hia/platform/worker_proc_children_consumer_v1/publish.py","hia/platform/worker_proc_identity/abi.json","hia/platform/worker_proc_identity/adapter_linux_x64.S","hia/platform/worker_proc_identity/authoring/generate_emitter.py","hia/platform/worker_proc_identity/build.py","hia/platform/worker_proc_identity/emitter.hepta","hia/platform/worker_subreaper_consumer_v1/CONTRACT.md","hia/platform/worker_subreaper_consumer_v1/authoring.py","hia/platform/worker_subreaper_consumer_v1/binding.rs","hia/platform/worker_subreaper_consumer_v1/constructor.py","hia/platform/worker_subreaper_consumer_v1/controls.py","hia/platform/worker_subreaper_consumer_v1/emitter.hepta","hia/platform/worker_subreaper_consumer_v1/libc_profile.py","hia/platform/worker_subreaper_consumer_v1/oracle.py","hia/platform/worker_subreaper_consumer_v1/pidfd_callback_linux_x64.S","hia/platform/worker_subreaper_consumer_v1/provenance.py","hia/platform/worker_subreaper_consumer_v1/publish.py","hia/platform/worker_subreaper_consumer_v1/qualify.py","hia/platform/worker_subreaper_consumer_v1/rust_boundary.rs","hia/platform/worker_subreaper_consumer_v1/source_contract.py","hia/platform/worker_subreaper_consumer_v1/unwind_return_linux_x64.S","hia/platform/worker_subreaper_consumer_v1/verification.py","hia/platform/worker_subreaper_install/README.md","hia/platform/worker_subreaper_install/abi.json","hia/platform/worker_subreaper_install/adapter_linux_x64.S","hia/platform/worker_subreaper_install/authoring/generate_emitter.py","hia/platform/worker_subreaper_install/build.py","hia/platform/worker_subreaper_install/emitter.hepta","hia/platform/worker_subreaper_install/libc_profile.py","hia/platform/worker_subreaper_install/original.py","hia/platform/worker_subreaper_shared/README.md","hia/platform/worker_subreaper_shared/adapter_linux_x64.S","hia/platform/worker_subreaper_shared/authoring/generate_emitter.py","hia/platform/worker_subreaper_shared/build.py","hia/platform/worker_subreaper_shared/contract.py","hia/platform/worker_subreaper_shared/controls.py","hia/platform/worker_subreaper_shared/emitter.hepta","hia/platform/worker_subreaper_shared/normal.py","hia/platform/worker_subreaper_shared/original.py","hia/platform/worker_subreaper_shared/qualify.py","hia/platform/worker_subreaper_shared/rust_reference.rs","hia/platform/worker_subreaper_shared/verification.py","hia/platform/worker_subreaper_shared/worker_subreaper_shared.h","hia/qualification/compiler-binding.json","hia/src/codec/json_primitives.hepta","hia/src/worker_agent/audit_metadata_normalize.hepta","hia/src/worker_agent/proc_identity.hepta","hia/tests/__init__.py","hia/tests/native_support.py","hia/tests/test_worker_proc_identity.py","hia/tests/test_worker_subreaper_consumer.py","hia/toolchain.lock.json","hia/tools/ml_dsa_original.py","hia/tools/toolchain.py","rust-toolchain.toml","trillionnium/Cargo.lock","trillionnium/Cargo.toml","trillionnium/crates/trnm-worker-agent/Cargo.toml","trillionnium/crates/trnm-worker-agent/build.rs","trillionnium/crates/trnm-worker-agent/build_worker_pidfd.rs","trillionnium/crates/trnm-worker-agent/build_worker_subreaper.rs","trillionnium/crates/trnm-worker-agent/native/worker_pidfd_archive.hex","trillionnium/crates/trnm-worker-agent/native/worker_pidfd_binding.rs","trillionnium/crates/trnm-worker-agent/native/worker_pidfd_manifest.json","trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia_tests.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs"])

def require(ok,message):
    if not ok:raise ValueError("Ordinary subreaper source: "+message)

def git(root,*args):
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git","--no-replace-objects","-C",str(root),*args],
                          env=env,capture_output=True,check=True,timeout=30).stdout

def verify(root=ROOT):
    root=Path(root)
    require(root.is_absolute() and root.resolve(strict=True)==root,"canonical actual root required")
    require(Path(git(root,"rev-parse","--show-toplevel").decode().strip())==root,
            "actual Git root differs")
    require(git(root,"rev-parse",BASE+"^{commit}").decode().strip()==BASE and
            git(root,"rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE,
            "genuine W commit/tree differs")
    git(root,"merge-base","--is-ancestor",BASE,"HEAD")
    current={}
    for name,rule in TRANSITION.items():
        entry=git(root,"ls-tree","-z",BASE,"--",name)
        words=entry[:-1].split(b" ",2)
        require(entry.endswith(b"\0") and len(words)==3 and words[:2]==[b"100644",b"blob"],
                "genuine ordinary source class differs")
        oid,actual_name=words[2].split(b"\t",1)
        require(actual_name.decode()==name,"genuine source path differs")
        body=git(root,"cat-file","blob",oid.decode())
        require(hashlib.sha256(body).hexdigest()==rule["prior_sha256"],"genuine complete W source differs")
        require(hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()==oid.decode(),
                "genuine source object body differs")
        expected=body
        for before,after in rule["patches"]:
            before=before.encode();after=after.encode()
            require(expected.count(before)==1,"finite selection preimage differs")
            expected=expected.replace(before,after)
        observed=provenance.pin(root/name)
        require(observed["mode"]==0o644 and observed["bytes"]==len(expected) and
                observed["sha256"]==hashlib.sha256(expected).hexdigest(),
                "ordinary current source has an undeclared delta: "+name)
        current[name]=observed
    for name,pin in current.items():require(provenance.pin(root/name)==pin,"source interval changed")
    return {"base_commit":BASE,"base_tree":BASE_TREE,"current":current,
            "default_operation_bodies_unchanged":True,
            "original_deadline_placement_unchanged":True,
            "ordinary_runtime_qualified":False}

def committed(root,head,names):
    require(type(head) is str and len(head)==40 and set(head)<=set("0123456789abcdef"),
            "literal committed head required")
    require(git(root,"rev-parse","HEAD").decode().strip()==head,"actual HEAD differs")
    result={}
    for name in names:
        entry=git(root,"ls-tree","-z",head,"--",name)
        require(entry.endswith(b"\0"),"committed input is absent: "+name)
        mode,kind,rest=entry[:-1].split(b" ",2);oid,path=rest.split(b"\t",1)
        require(mode in (b"100644",b"100755") and kind==b"blob" and path.decode()==name,
                "committed source identity/class differs")
        raw=git(root,"cat-file","blob",oid.decode());observed=provenance.pin(Path(root)/name)
        require(observed["bytes"]==len(raw) and observed["sha256"]==hashlib.sha256(raw).hexdigest() and
                observed["mode"]==(0o644 if mode==b"100644" else 0o755),
                "uncommitted or noncanonical source/output: "+name)
        result[name]=observed
    require(git(root,"rev-parse","HEAD").decode().strip()==head,"HEAD interval changed")
    for name,pin in result.items():require(provenance.pin(Path(root)/name)==pin,"committed interval changed")
    return result
