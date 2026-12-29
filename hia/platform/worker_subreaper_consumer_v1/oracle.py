"""The unchanged default install operation from the genuine W source epoch.

This is a new consumer oracle, not acceptance by the old c221 source guard.
Its driver is the retained shared observer with nine literal W declarations.
The two existing default forwarding helpers remain part of the actual caller.
"""
import hashlib
import os
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = "92bb1ffc7bae2567ec53fc2da89fb618e920a473"
BASE_TREE = "e80f77025317dffda2c9063089aa94f8569b5d76"
RELATIVE = "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs"
SOURCE_SHA256 = "bd2c795172ac56fc13e924d9cbaac571bff299f903bd88c4c500f079323d1885"
TEMPLATE_SHA256 = "f7852eeaf24955183ed25a14b3c372ee76e5b67eadbaf4efbb081a92fcd47fb5"
NAMES = ("maximum","installed","identity_type","read_bounded","parse_identity",
         "identity","install","open_pidfd","selected_identity")
CHECK_CFG = (
    "--check-cfg=cfg(test)",
    "--check-cfg=cfg(worker_subreaper_probe)",
    "--check-cfg=cfg(worker_proc_identity_hia)",
    "--check-cfg=cfg(worker_pidfd_hia)",
    '--check-cfg=cfg(feature,values("worker-proc-identity-candidate","worker-pidfd-candidate"))',
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError("Ordinary subreaper W oracle: "+message)


def fixture_source():
    env={key:value for key,value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1",GIT_NO_REPLACE_OBJECTS="1",
               GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
    def git(*args):
        return subprocess.run(["git","--no-replace-objects","-C",str(ROOT),*args],
                              check=True,capture_output=True,timeout=30,env=env).stdout
    require(Path(git("rev-parse","--show-toplevel").decode().strip()).resolve(strict=True)==ROOT,
            "actual repository root differs")
    require(git("rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE,
            "genuine W tree differs")
    require(git("rev-parse",BASE+"^{commit}").decode().strip()==BASE,"genuine base commit unavailable")
    git("merge-base","--is-ancestor",BASE,"HEAD")
    oid=git("rev-parse",BASE+":"+RELATIVE).decode().strip()
    raw=git("cat-file","blob",oid)
    require(digest(raw)==SOURCE_SHA256,"genuine complete W owner differs")
    require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid,
            "genuine source object body differs")
    patterns={
        "maximum":rb"(?m)^        const MAX_PROC_BYTES: u64 = [^\n]+;\n",
        "installed":rb"(?m)^        static INSTALLED: OnceLock<[^\n]+;\n",
        "identity_type":rb"(?ms)^        #\[derive\([^\n]+\)\]\n        struct Identity \{\n.*?^        \}\n",
    }
    for name in ("read_bounded","parse_identity","identity","open_pidfd","selected_identity"):
        patterns[name]=rb"(?ms)^        fn "+name.encode()+rb"\([^\n]*\n.*?^        \}\n"
    patterns["install"]=rb"(?ms)^        pub\(super\) fn install\([^\n]*\n.*?^        \}\n"
    selected={}
    for name in NAMES:
        found=re.findall(patterns[name],raw)
        require(len(found)==1,"ambiguous complete W declaration: "+name)
        body=found[0]
        if name=="open_pidfd":
            prefix=b'        #[cfg(not(all(feature = "worker-pidfd-candidate", worker_pidfd_hia)))]\n'
            require(raw.count(prefix+body)==1,"default pidfd selection changed")
            body=prefix+body
        if name=="parse_identity":
            prefix=(b"        #[cfg(any(\n            test,\n"
                    b'            not(all(feature = "worker-proc-identity-candidate", worker_proc_identity_hia))\n'
                    b"        ))]\n")
            require(raw.count(prefix+body)==1,"default proc selection changed")
            body=prefix+body
        selected[name]=body
    template=(HERE.parent/"worker_subreaper_shared/rust_reference.rs").read_bytes()
    require(digest(template)==TEMPLATE_SHA256,"retained observer template differs")
    driver=template
    for name in NAMES[:7]:
        marker=("include_original_"+name+"!();").encode()
        require(driver.count(marker)==1,"ambiguous retained observer marker")
        body=selected[name]
        if name=="install":
            body=selected["open_pidfd"]+b"\n"+selected["selected_identity"]+b"\n"+body
        driver=driver.replace(marker,body)
    # Every source span is retained literally; the forwarding observers in the
    # original template still execute the real Rustix/syscall/std operations.
    return driver,{"schema":"trnm.worker-subreaper-W-default-oracle.v1",
                   "base_commit":BASE,"base_tree":git("rev-parse",BASE+"^{tree}").decode().strip(),
                   "source_path":RELATIVE,"source_git_blob":oid,"source_bytes":len(raw),
                   "source_sha256":SOURCE_SHA256,"template_sha256":TEMPLATE_SHA256,
                   "declarations":{name:{"bytes":len(body),"sha256":digest(body)}
                                   for name,body in selected.items()},
                   "source_body":raw,"driver_sha256":digest(driver),
                   "original_shared_c221_guard_qualified":False,
                   "default_forwarding_helpers_preserved":True}
