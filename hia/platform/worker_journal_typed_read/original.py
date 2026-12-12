"""Compile unchanged read<T>/decode<T> and concrete original DTO declarations."""
from pathlib import Path
import os
import re
import shutil
from hia.platform.worker_journal_ack_decode import original as ack_original
from hia.platform.worker_journal_ingress_decode import original as ingress_original
from hia.platform.worker_journal_next_task.original import ORIGINAL_SHA256, LOCK_SHA256
from hia.platform.worker_journal_next_task.dependency_profile import profile as dependency_profile, require_current_locks
from hia.platform.worker_journal_typed_read import contract

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
JOURNAL = ROOT/"trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
DECLARATIONS = ("open_regular", "try_lock", "lock_for_io", "check_named_file",
                "read_locked", "read_raw", "decode", "read")
identity = ingress_original.identity
save = ingress_original.save

def fixture_source():
    raw=JOURNAL.read_bytes()
    contract.require(contract.digest(raw)==ORIGINAL_SHA256,"Complete original journal changed")
    prefix=raw[:raw.index(b"\nfn parent(")]
    found=[];declarations={}
    for name in DECLARATIONS:
        matches=re.findall(rb"(?ms)^(?:pub\(crate\) )?fn "+name.encode()
            +rb"(?:<[^\n]*>)?\(.*?^\}\n",raw)
        contract.require(len(matches)==1,"Ambiguous complete original body: "+name)
        found.append(matches[0]);declarations[name]=contract.digest(matches[0])
    journal=prefix+b"\n\n"+b"\n".join(found)
    _,ack=ack_original.fixture()
    ingress=ingress_original.declarations(ingress_original.MAIN.read_bytes())
    types=ack+b"\n"+ingress
    driver=(HERE/"rust_reference.rs").read_bytes()
    contract.require(driver.count(b"/* ORIGINAL_TYPES */")==1,"Original DTO marker differs")
    return driver.replace(b"/* ORIGINAL_TYPES */",types),journal,types,declarations

def compile_original(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    current_profile=require_current_locks(ROOT)
    driver,journal,types,declarations=fixture_source()
    for name,raw in (("reference.rs",driver),("worker_journal.rs",journal),("OriginalTypes.rs",types),
                     ("original-worker_journal.rs",JOURNAL.read_bytes()),
                     ("original-main.rs",ingress_original.MAIN.read_bytes())):
        (directory/name).write_bytes(raw)
    # Reuse the exact locked graph builder and complete Serde archive/derive
    # checks. Its retained primitive observer is built but never executed here.
    _,graph_proof=ingress_original.compile_original(directory/"locked-graph")
    libraries=directory/"locked-graph/dependency-target/debug/deps"
    externs=[]
    for name in ("anyhow","rustix","serde","serde_json"):
        selected=list(libraries.glob("lib"+name+"-*.rlib"))
        contract.require(len(selected)==1,"Ambiguous locked library: "+name)
        externs += ["--extern",name+"="+str(selected[0])]
    rustc=Path(graph_proof["tools"]["rustc"]["path"])
    executable=directory/"read-reference"
    argv=[rustc,"--edition=2021","-Dwarnings","--check-cfg=cfg(worker_task_state_hia)",
          directory/"reference.rs","-L","dependency="+str(libraries),*externs,"-o",executable]
    stdout,stderr,compiled=ingress_original.run(directory,"compile-read",argv,
        cwd=ROOT,env={**os.environ,"RUSTC":str(rustc)},timeout=60)
    contract.require(not stdout and not stderr,"Original complete typed read compiler output differs")
    contract.require(fixture_source()==(driver,journal,types,declarations),"Original read source changed during build")
    contract.require(identity(rustc)=={key:graph_proof["tools"]["rustc"][key] for key in ("bytes","sha256")},
                     "Exact original Rust compiler changed")
    contract.require(require_current_locks(ROOT)==current_profile
                     and graph_proof["schema"]=="trnm.original-ingress-record-build.v2"
                     and graph_proof["dependency_profile"]==current_profile,
                     "Current typed-read dependency profile changed")
    proof={"schema":"trnm.original-worker-journal-typed-read.v2","status":"PASS",
           "dependency_profile":current_profile,
           "complete_journal_sha256":ORIGINAL_SHA256,"full_lock_sha256":LOCK_SHA256,
           "driver":identity(directory/"reference.rs"),"projected_journal":identity(directory/"worker_journal.rs"),
           "original_types":identity(directory/"OriginalTypes.rs"),"declarations_sha256":declarations,
           "unchanged_operations":["read<AckRecord>","read<MessageIngressRecord>","decode<T>","read_raw"],
           "locked_graph":graph_proof,"compiler_command":compiled,"artifact":identity(executable),
           "primitive_oracle_executed":False,"original_operation_bodies_unchanged":True,
           "original_complete_worker_suite_run":False}
    save(directory/"original-build.json",proof)
    return executable,proof
