"""Run retained directory/FD oracles without weakening the full-capacity expectation."""
from __future__ import annotations
import argparse, json, os, platform, re, sys, traceback, types
from pathlib import Path
if __package__:
    from . import contract as c
    from .static_build import Commands
else:
    here=Path(__file__).absolute().parent
    c=types.ModuleType("task_directory_arm_candidate_contract");c.__file__=str(here/"contract.py")
    sys.modules[c.__name__]=c
    exec(compile((here/"contract.py").read_bytes(),c.__file__,"exec",dont_inherit=True),c.__dict__)
    build=types.ModuleType("task_directory_arm_candidate_build");build.__file__=str(here/"static_build.py")
    build.__package__="task_directory_arm_candidate_package"
    pkg=types.ModuleType(build.__package__);pkg.__path__=[str(here)];pkg.contract=c
    sys.modules[pkg.__name__]=pkg;sys.modules[pkg.__name__+".contract"]=c
    exec(compile((here/"static_build.py").read_bytes(),build.__file__,"exec",dont_inherit=True),build.__dict__)
    Commands=build.Commands

def transform(original,replacements):
    raw=original
    for old,new,count in replacements:
        c.need(raw.count(old)==count,"finite retained fixture replacement count")
        raw=raw.replace(old,new)
    inverse=raw
    for old,new,count in reversed(replacements):
        c.need(inverse.count(new)==count,"finite fixture inverse count")
        inverse=inverse.replace(new,old)
    c.need(inverse==original,"complete original fixture bytes inverse")
    return raw

def fixtures(root,output):
    root,output=Path(root),Path(output);report={}
    original=c.read(root/c.OLD/"directory.rs")[0]
    directory=output/"directory.rs"
    rows=[(b'target_arch = "x86_64"',b'target_arch = "aarch64"',1),
          (b'requires native Linux x86_64',b'requires native Linux AArch64',1),
          (b"trnm_worker_task_directory_hia_v1",c.PUBLIC.encode(),4)]
    # Every retained function body is identical after reversing the export token.
    derived=transform(original,rows)
    report["directory"]=c.put(directory,derived)
    adapter=root/"trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs"
    old=c.read(adapter)[0];p=output/"adapter.rs"
    oldpath=b'#[path = "../../../../hia/platform/worker_task_directory_consumer_v1/directory.rs"]'
    newpath=("#[path = "+json.dumps(str(directory))+"]").encode()
    report["adapter"]=c.put(p,transform(old,[(oldpath,newpath,1)]))
    raw=c.read(root/c.OLD/"fixtures/adapter_native.rs")[0]
    originalpath=b'#[path = "../../../../trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs"]'
    path=("#[path = "+json.dumps(str(p))+"]").encode()
    report["worker-fd"]=c.put(output/"worker-fd.rs",transform(raw,[(originalpath,path,1)]))
    for label,name in (("original-wrapper","node_directory_names_wrapper.rs"),
                       ("original-native","node_directory_names_native.rs")):
        old=c.read(root/"hia/tests"/name)[0]
        originalpath=b'#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs"]'
        newpath=("#[path = "+json.dumps(str(directory))+"]").encode()
        count=old.count(b"trnm_node_directory_names_hia_v1")
        edits=[(originalpath,newpath,1)]
        if count:edits.append((b"trnm_node_directory_names_hia_v1",c.PUBLIC.encode(),count))
        report[label]=c.put(output/(label+".rs"),transform(old,edits))
    old=c.read(root/"hia/tests/node_directory_names_step.c")[0]
    wire=(b"struct trnm_ndn_canonical_stat { uint8_t before_mode[24]; uint32_t st_mode; "
          b"uint8_t before_blksize[28]; int64_t st_blksize; uint8_t remainder[80]; };")
    edits=[(b"struct stat",b"struct trnm_ndn_canonical_stat",3),(b"#include <sys/stat.h>",wire,1)]
    report["canonical-step-oracle"]=c.put(output/"step-oracle.c",transform(old,edits))
    report["assertion_scope"]="original 3/11/6 Rust methods, 993 canonical HIA cases and 7 FD ownership cases"
    report["not_a_historical_checkout"]=True
    return report


def reference_snapshot(root,before,reference_root):
    base=Path(reference_root)
    c.need(base.is_absolute() and base.resolve(strict=True)==base,"real external reference directory")
    files={}
    def take(name):
        raw,row=c.read(base/name);files[str(base/name)]=row;return raw
    raw=take("report.json");report=json.loads(raw)
    c.need(c.identity(raw)==c.REFERENCE["report"] and report["head"]==c.REFERENCE["head"]
           and report["status"]=="PASS_ACTUAL_RETAINED_X64_MAXIMUM_AND_MULTIWINDOW_PATH_ORACLE"
           and report["source_and_output_interval_unchanged"] is True and report["cases"]==159,
           "actual complete retained x64 oracle receipt")
    stdout=take("run-original-oracle.stdout.raw")
    c.need(c.identity(stdout)==c.REFERENCE["stdout"],"all original 159 action observations")
    source=take("source-before.json")
    c.need(c.identity(source)=={k:report["source_before"][k] for k in ("bytes","sha256")},
           "complete original source receipt")
    old_sources=json.loads(source)["sources"]
    for name,row in old_sources.items():
        current=before["sources"][name]
        c.need(all(current[key]==row[key] for key in ("bytes","sha256","mode")),
               "actual original oracle source bytes/modes")
    local=Path(__file__).absolute().parent
    c.need(c.identity(c.read(local/"extent_probe.c")[0])==c.REFERENCE["probe"]
           and report["probe"]["sha256"]==c.REFERENCE["probe"]["sha256"],"same complete probe source")
    elf_raw=take("elf-readback-report.json")
    c.need(c.identity(elf_raw)==c.REFERENCE["elf_readback"],"fixed actual same-ELF readback receipt")
    elf_report=json.loads(elf_raw)
    c.need(elf_report["status"]=="PASS_EXACT_RETAINED_X64_TEXT_AND_SAME_159_CASE_ELF_EXECUTION"
           and elf_report["head"]==c.REFERENCE["head"] and elf_report["elf_interval_unchanged"] is True
           and elf_report["source_interval_unchanged"] is True
           and {k:elf_report["retained_report"][k] for k in ("bytes","sha256")}==c.REFERENCE["report"]
           and len(elf_report["commands"])==1
           and {k:elf_report["commands"][0]["stdout"][k] for k in ("bytes","sha256")}==c.REFERENCE["stdout"]
           and elf_report["commands"][0]["returncode"]==0,
           "whole original x64 text and actual same-ELF execution interval")
    return stdout,files,{"original_receipt":c.identity(raw),"actual_original_head":report["head"],
                        "whole_x64_elf":elf_report["whole_elf"],"cases":159,"cross_host_observation_only":True}

def run(root,head,native,rust_bin,reference_root,output):
    root,native,rust_bin,output=map(Path,(root,native,rust_bin,output))
    c.need(platform.system()=="Linux" and platform.machine()=="aarch64","native AArch64 execution required")
    before,entries,old=c.source_snapshot(root,head)
    native_raw,native_state=c.read(native/"result.json");emission=json.loads(native_raw)
    c.need(emission["status"]=="AARCH64_SEGMENTED_CANDIDATE_EMITTED_NOT_EXECUTED"
           and emission["source_before"]==before and emission["source_after"]==before,
           "actual same-source candidate emission")
    proof=c.load(root,entries,"task_directory_arm_qualification_elf",c.PROOF)
    archive_reader=c.load(root,entries,"task_directory_arm_qualification_archive",c.ARCHIVES)
    reference,reference_files,reference_report=reference_snapshot(root,before,reference_root)
    archive,archive_state=c.read(native/c.ARCHIVE);members=archive_reader.archive_members(archive)
    c.need(tuple(members)==c.MEMBERS and c.identity(archive)==emission["archive"]
           and all(c.identity(members[n])==emission["members"][n] for n in c.MEMBERS),
           "complete fresh native archive")
    for n in c.MEMBERS:c.need(c.read(native/n)[0]==members[n],"original object differs from archive member")
    c.need(output.is_absolute() and output.resolve(strict=False)==output and not output.exists()
           and not output.is_relative_to(root),"fresh external qualification")
    output.mkdir(mode=0o700);owned=output/"owned-filesystem";owned.mkdir(mode=0o700)
    commands=Commands(output)
    env={"RUST_TEST_THREADS":"1","TRNM_DIRECTORY_NAMES_FIXTURE":str(owned),"TMPDIR":str(owned)}
    rustc=rust_bin/"rustc";rust_state=c.read(rustc)[1]
    report={"schema":"trnm.worker-task-directory.aarch64-qualification.v1","status":"FAIL",
            "head":head,"source_before":before,"commands":commands.rows,
            "full_capacity_obligation":c.CAPACITY,"original_scan_entry":c.original_scan_requirements(root),
            "ordinary_worker_executed":False,"whole_worker_qualified":False,
            "compiler_self_hosted":False,"complete_directory_semantics_qualified":False,
            "emission":{"path":str(native/"result.json"),**c.identity(native_raw)},"elf_evidence":{},
            "retained_x64_reference":reference_report}
    def command(label,args,count=None):
        stdout=commands.run(label,args,root,120,env)
        if count is not None:
            matches=re.findall(rb"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",stdout)
            c.need(matches==[tuple(str(n).encode() for n in (count,0,0,0,0))],"complete original Rust methods")
            commands.rows[-1]["tests_run"]=count
        return stdout
    def prove(label,selected):
        exe=output/label
        report["elf_evidence"][label]={"complete_elf":c.read(exe)[1],"policy":proof.executable_policy(exe)}
        for member,export,imports,private in selected:
            report["elf_evidence"][label][member]=c.bind_object(proof,members[member],exe,export,imports,private)
    try:
        version=command("rust-version",[rustc,"--version","--verbose"]).decode()
        c.need("release: 1.95.0\n" in version
               and "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860\n" in version
               and "host: aarch64-unknown-linux-gnu\n" in version,"actual original pinned native Rust")
        local=Path(__file__).absolute().parent
        command("actual-uapi-build",["cc","-std=c11","-Wall","-Wextra","-Werror",local/"abi_probe.c","-o",output/"actual-uapi"])
        abi=json.loads(command("actual-uapi-run",[output/"actual-uapi"]))
        c.need(abi=={"status":"PASS",**c.KERNEL_ABI},"actual kernel ABI differs")
        report["kernel_abi"]=abi;report["derived_fixtures"]=fixtures(root,output)
        direct=(c.MEMBERS[0],c.BORROWED,{"abort"},{c.BORROWED,c.STEP})
        step=(c.MEMBERS[1],c.STEP,{c.BORROWED},{c.BORROWED,c.STEP})
        transport=(c.MEMBERS[2],c.PUBLIC,{c.STEP},{c.BORROWED,c.STEP})
        for label,count in (("original-wrapper",3),("original-native",11),("worker-fd",6)):
            args=[rustc,"--edition=2021","--test","-C","opt-level=1",output/(label+".rs"),"-o",output/label]
            if label!="original-wrapper":args+=["-L","native="+str(native),"-l","static=trnm_worker_task_directory_aarch64"]
            command(label+"-build",args)
            prove(label,() if label=="original-wrapper" else (direct,step,transport))
            command(label+"-run",[output/label,"--test-threads=1"],count)
        aliases=["-Dtrnm_node_directory_names_step_hia_v1="+c.STEP,
                 "-Dtrnm_node_directory_names_hia_v1="+c.PUBLIC]
        command("step-oracle-build",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",*aliases,
                output/"step-oracle.c",native/c.MEMBERS[0],native/c.MEMBERS[1],"-o",output/"step-oracle"])
        prove("step-oracle",((c.MEMBERS[0],c.BORROWED,{"abort"},{c.BORROWED}),
                            (c.MEMBERS[1],c.STEP,{c.BORROWED},{c.BORROWED})))
        observed=json.loads(command("step-oracle-run",[output/"step-oracle"]))
        c.need(observed=={"status":"PASS","step_cases":993,"fstat_bytes":144,
                          "name_offset_base":"payload","all_input_and_output_guards":True},"original 993-case data oracle")
        report["step_oracle"]=observed
        command("transport-oracle-build",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",*aliases,
                root/"hia/tests/node_directory_names_transport.c",native/c.MEMBERS[2],"-o",output/"transport-oracle"])
        prove("transport-oracle",(transport,))
        observed=json.loads(command("transport-oracle-run",[output/"transport-oracle"]))
        c.need(observed=={"status":"PASS","ownership_cases":7,"caller_fd_closed_on_refusal":False},
               "complete original seven ownership cases")
        report["transport_oracle"]=observed
        report["original_oracles_passed"]=True
        command("full-capacity-build",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",
                local/"extent_probe.c",native/c.MEMBERS[0],native/c.MEMBERS[1],"-o",output/"full-capacity"])
        prove("full-capacity",((c.MEMBERS[0],c.BORROWED,{"abort"},{c.BORROWED}),
                              (c.MEMBERS[1],c.STEP,{c.BORROWED},{c.BORROWED})))
        capacity_raw=command("full-capacity-run",[output/"full-capacity"])
        c.need(capacity_raw==reference,"all 159 actual original x64 capacity/path observations")
        report["capacity_and_path_cases"]=159
        command("abi-protocol-build",["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",
                local/"abi_protocol.c",native/c.MEMBERS[1],"-o",output/"abi-protocol"])
        prove("abi-protocol",((c.MEMBERS[1],c.STEP,{c.BORROWED},()),))
        protocol=json.loads(command("abi-protocol-run",[output/"abi-protocol"]))
        c.need(protocol=={"status":"PASS","protocol_cases":28,"real_hia_executed":False},
               "complete private protocol fixture controls")
        report["abi_protocol"]=protocol
        controls=c.own_module("task_directory_arm_exact_elf_controls",local/"elf_controls.py",contract=c)
        report["exact_elf_controls"]=controls.run(proof,members[c.MEMBERS[1]],
                                                 output/"original-native",output/"elf-controls")
        report.update(status="PASS_ORIGINAL_DIRECTORY_FD_AND_SEGMENTED_AARCH64_BOUNDARIES",
                      full_capacity_executed=True,complete_directory_semantics_qualified=True,
                      scope="finite original leaf/FD and 159 capacity/path cases; ordinary Worker remains unexecuted")
        return report
    except BaseException:
        report["error"]=traceback.format_exc();raise
    finally:
        try:
            c.unchanged(root,head,before,old)
            c.need(c.read(rustc)[1]==rust_state and c.read(native/"result.json")== (native_raw,native_state)
                   and c.read(native/c.ARCHIVE)==(archive,archive_state),"native/tool physical interval")
            c.need(all(c.read(Path(name))[1]==row for name,row in reference_files.items()),
                   "complete retained reference physical interval")
            report["source_interval_unchanged"]=True;report["source_after"]=before
        except BaseException:
            report["interval_error"]=traceback.format_exc()
            report["status"]="FAIL"
            raise
        finally:c.put(output/"report.json",c.encoded(report))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("root","head","native","rust-bin","reference-root","output"):p.add_argument("--"+name,required=True)
    a=p.parse_args();r=run(a.root,a.head,a.native,a.rust_bin,a.reference_root,a.output);print(json.dumps({"status":r["status"]}))
if __name__=="__main__":main()
