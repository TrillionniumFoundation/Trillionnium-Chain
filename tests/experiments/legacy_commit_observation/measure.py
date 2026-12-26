"""Link and run the identical local caller against both isolated libraries."""
import json
import os
import subprocess
from pathlib import Path

ORDER = [(0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1),
         (1, 2, 0, 3), (3, 0, 2, 1), (0, 1, 3, 2), (2, 3, 1, 0)]
ARMS = [("base", "off"), ("base", "on"), ("instrumented", "off"), ("instrumented", "on")]
CALLER_FLAGS = ["--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
                "-C", "debug-assertions=yes", "-C", "overflow-checks=yes", "-C", "debuginfo=0"]


def link(tmp, libraries, src, variant):
    from build import sha, check
    meta = json.loads((tmp/"build.json").read_bytes())
    folder = tmp/variant
    target = folder/"libtrnm_pon_node.rlib"
    check(sha(target) == meta[variant]["binary"], "compiled library")
    for name, data in src.items():
        check(name in {"cpu.rs","transfers.rs","observer.rs","common.rs"}, "caller filename")
        (folder/name).write_text(data)
    args = [os.environ.get("RUSTC","rustc"), *CALLER_FLAGS,
            "-L", "dependency="+str(libraries["trnm_protocol"].parent),
            "--extern", f"trnm_pon_node={target}"]
    for name in ("hex","rustix","serde_json","tempfile","trnm_crypto_primitives","trnm_protocol"):
        check(sha(libraries[name]) == meta["dependencies"][name], "caller dependency")
        args += ["--extern", f"{name}={libraries[name]}"]
    exe = folder/"probe"
    subprocess.run([*args, "observer.rs", "-o",exe], cwd=folder, check=True,
                   env={**os.environ, "TMPDIR":str(tmp)})
    return exe


def observe(tmp, libraries, src, provide=None):
    from build import check, sha, digest
    exes = {name:link(tmp,libraries,src,name) for name in ("base","instrumented")}
    meta = {"flags":CALLER_FLAGS, "callers":{k:sha(v) for k,v in exes.items()},
            "source":{k:digest(v.encode()) for k,v in src.items()}}
    files = {"reference":[],"checkpoints":[], "64":[], "256":[]}

    def run(kind, batch, arm, mode):
        result = subprocess.run([exes[arm], mode, str(batch)], check=True, timeout=120,
                                capture_output=True, cwd=tmp,
                                env={**os.environ, "TMPDIR":str(tmp)})
        check(result.stderr == b"" and result.stdout.count(b"\n")==1, "single clean record")
        row = json.loads(result.stdout)
        files[kind].append(result.stdout.decode())
        return row

    for batch in (64, 256):
        ref = run("reference",batch,"base","prepare")
        check(len(ref)==16, "input history")
        for arm, setting in ARMS:
            stops = run("checkpoints", batch, arm, "resume-"+setting)
            check([x[0] for x in stops]==[1,7,11,16], "reopen boundary")
    for round_number, order in enumerate(ORDER):
        for batch in ((64,256) if round_number%2==0 else (256,64)):
            for position in order:
                arm, setting = ARMS[position]
                row = run(str(batch),batch,arm,setting)
                check(row["confirmed"] == 10*batch and row["enabled"] == (setting=="on"),
                      "timed cohort")
        if provide:
            provide(round_number+1)
    data = {name:"".join(lines) for name,lines in files.items()}
    meta["stdout_sha256"] = {name:digest(value.encode()) for name,value in data.items()}
    return meta, data
