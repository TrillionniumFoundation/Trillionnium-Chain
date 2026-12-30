"""Emit the complete segmented ARM directory candidate with the unchanged compiler guard."""
from __future__ import annotations
import argparse, importlib.util, json, os, platform, subprocess, sys, traceback, types
from pathlib import Path
if __package__:
    from . import contract as c
else:
    p=Path(__file__).absolute().with_name("contract.py")
    c=types.ModuleType("task_directory_arm_candidate_contract");c.__file__=str(p)
    sys.modules[c.__name__]=c
    exec(compile(p.read_bytes(),str(p),"exec",dont_inherit=True),c.__dict__)

class Commands:
    def __init__(self,output):
        self.output=Path(output);self.rows=[]
    def run(self,label,args,cwd,timeout=120,env_extra=None):
        env=c.clean_env()
        if env_extra:env.update(env_extra)
        argv=list(map(str,args));exception=None
        try:
            p=subprocess.run(argv,cwd=cwd,env=env,capture_output=True,timeout=timeout)
            rc,out,err=p.returncode,p.stdout,p.stderr
        except subprocess.TimeoutExpired as e:
            rc,out,err=None,e.stdout or b"",e.stderr or b"";exception="TimeoutExpired"
        except OSError as e:
            rc,out,err=None,b"",str(e).encode();exception=type(e).__name__
        row={"name":label,"argv":argv,"cwd":str(cwd),"timeout_seconds":timeout,"returncode":rc,
             "exception":exception,"stdout":c.put(self.output/(label+".stdout.raw"),out),
             "stderr":c.put(self.output/(label+".stderr.raw"),err)}
        self.rows.append(row);c.put(self.output/(label+".command.json"),c.encoded(row))
        c.need(rc==0 and exception is None,"actual command failed: "+label)
        return out

def build(root,head,compiler,output):
    root,compiler,output=map(Path,(root,compiler,output))
    c.need(platform.system()=="Linux" and platform.machine()=="aarch64","actual Linux AArch64 required")
    before,entries,old=c.source_snapshot(root,head)
    c.need(output.is_absolute() and output.resolve(strict=False)==output and not output.exists()
           and not output.is_relative_to(root) and not output.is_relative_to(compiler),
           "fresh external emission directory")
    output.mkdir(mode=0o700)
    commands=Commands(output)
    report={"schema":"trnm.worker-task-directory.aarch64-candidate.v1","status":"FAIL",
            "source_before":before,"candidate_source_committed":before["candidate_source_committed"],
            "commands":commands.rows,"full_capacity_obligation":c.CAPACITY,
            "native_execution_qualified":False,"ordinary_worker_executed":False,
            "complete_directory_semantics_qualified":False,"installed":False}
    try:
        commands.run("preflight",["bash",root/"scripts/project-preflight.sh","--dev"],root)
        c.need(not any(n=="hepta" or n.startswith("hepta.") for n in sys.modules),
               "fresh pinned compiler namespace required")
        sys.dont_write_bytecode=True
        c.load(root,entries,"toolchain",c.COMPOSITION)
        direct=c.load(root,entries,"task_directory_arm_direct_target",c.DIRECT)
        proof=c.load(root,entries,"task_directory_arm_elf_proof",c.PROOF)
        archives=c.load(root,entries,"task_directory_arm_archive_reader",c.ARCHIVES)
        tools={n:Path("/usr/bin",n).resolve(strict=True) for n in ("gcc","objcopy","ar","objdump")}
        held_tools={n:c.read(p)[1] for n,p in tools.items()}
        c.need(commands.run("compiler-target",[tools["gcc"],"-dumpmachine"],root).strip()==b"aarch64-linux-gnu",
               "real native assembler target")
        compiler_before={"head":c.git(compiler,"rev-parse","HEAD").decode().strip(),
                         "tree":c.git(compiler,"rev-parse","HEAD^{tree}").decode().strip(),
                         "status":c.git(compiler,"status","--porcelain=v1","--untracked-files=all").decode()}
        own=Path(__file__).absolute().parent
        generator=c.own_module("task_directory_arm_segment_generator",own/"generate_segmented.py")
        generated,transition=generator.generate(c.read(root/c.LEAF)[0])
        c.need(c.read(own/"segmented_step.hepta")[0]==generated
               and json.loads(c.read(own/"source-transition.json")[0])==transition,
               "complete generated split-source and exact original inverse")
        c.put(output/"segmented_step.hepta",generated)
        c.put(output/"source-transition.json",c.encoded(transition))
        emitter=c.own_module("task_directory_arm_segmented_compiler",own/"compiler_entry.py",contract=c)
        original=output/"direct-original.o"
        receipt,core=emitter.build_segmented_object(output/"segmented_step.hepta",original,
                                                   compiler=compiler,direct=direct)
        report["original_compiler_receipt"]=c.put(output/"compiler-receipt.json",c.encoded(receipt))
        report["original_core"]=c.put(output/"core.json",c.encoded(core))
        report["segmented_hia_source"]=c.identity(generated)
        report["original_hia_inverse"]=transition
        commands.run("rename-borrowed",["/usr/bin/objcopy","--redefine-sym","f0="+c.BORROWED,
                     original,output/c.MEMBERS[0]],output)
        original_raw=c.read(original)[0];step_raw=c.read(output/c.MEMBERS[0])[0]
        report["symbol_adaptation"]=proof.public_symbol_adaptation(original_raw,step_raw,c.BORROWED)
        report["objects"]={c.MEMBERS[0]:c.object_contract(proof,step_raw,c.BORROWED,{"abort"})}
        for source,member,export,imports in (
             ("step_abi_aarch64.S",c.MEMBERS[1],c.STEP,{c.BORROWED}),
             ("linux_aarch64.S",c.MEMBERS[2],c.PUBLIC,{c.STEP})):
            commands.run("assemble-"+member,["/usr/bin/gcc","-c","-x","assembler-with-cpp",
                         Path(__file__).absolute().parent/source,"-o",output/member],output)
            raw=c.read(output/member)[0]
            report["objects"][member]=c.object_contract(proof,raw,export,imports,1)
        commands.run("complete-archive",["/usr/bin/ar","crsD",output/c.ARCHIVE,*c.MEMBERS],output)
        raw=c.read(output/c.ARCHIVE)[0];members=archives.archive_members(raw)
        c.need(tuple(members)==c.MEMBERS and all(members[n]==c.read(output/n)[0] for n in c.MEMBERS),
               "complete three-object archive")
        c.unchanged(root,head,before,old)
        c.need(held_tools=={n:c.read(p)[1] for n,p in tools.items()},"native compiler/tool physical interval")
        compiler_after={"head":c.git(compiler,"rev-parse","HEAD").decode().strip(),
                        "tree":c.git(compiler,"rev-parse","HEAD^{tree}").decode().strip(),
                        "status":c.git(compiler,"status","--porcelain=v1","--untracked-files=all").decode()}
        c.need(compiler_before==compiler_after,"pinned Hepta Git interval")
        report.update(status="AARCH64_SEGMENTED_CANDIDATE_EMITTED_NOT_EXECUTED",
                      archive=c.identity(raw),members={n:c.identity(b) for n,b in members.items()},
                      source_after=before,tools={n:{"path":str(tools[n]),**s} for n,s in held_tools.items()},
                      compiler=compiler_before,direct_machine_code=True,self_hosted_compiler=False,
                      source_interval_unchanged=True)
        return report
    except BaseException:
        report["error"]=traceback.format_exc()
        try:c.unchanged(root,head,before,old);report["source_interval_unchanged"]=True
        except BaseException:report["source_interval_error"]=traceback.format_exc()
        raise
    finally:
        c.put(output/"result.json",c.encoded(report))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("root","head","compiler","output"):p.add_argument("--"+name,required=True)
    a=p.parse_args();r=build(a.root,a.head,a.compiler,a.output)
    print(json.dumps({"status":r["status"],"output":a.output,"archive":r["archive"]}))
if __name__=="__main__":main()
