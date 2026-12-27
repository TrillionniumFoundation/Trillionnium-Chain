"""Link a separate isolated lease comparison against the pinned V10b artifacts."""
import argparse
from pathlib import Path
import json
import resource
import subprocess
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"v10b_live_leases"))
import generate_lease as c
import setup_lease
import os


def measured(cmd,*,cwd,timeout,capture_output,stdin,env):
    c.check(capture_output and sys.platform=="linux","local Linux")
    with tempfile.TemporaryFile(dir=cwd) as stdout, tempfile.TemporaryFile(dir=cwd) as stderr:
        begin=time.perf_counter_ns()
        child=subprocess.Popen(cmd,cwd=cwd,stdout=stdout,stderr=stderr,env=env,stdin=stdin)
        while True:
            pid,code,usage=os.wait4(child.pid,os.WNOHANG)
            if pid==child.pid:
                child.returncode=os.waitstatus_to_exitcode(code)
                break
            if time.perf_counter_ns()-begin>timeout*1_000_000_000:
                child.kill()
                child.wait()
                raise TimeoutError("native process")
            time.sleep(.005)
        duration=time.perf_counter_ns()-begin
        stdout.seek(0)
        stderr.seek(0)
        result=subprocess.CompletedProcess(cmd,child.returncode,stdout.read(),stderr.read())
        result.usage=dict(source="wait4",scope="exact-observer-child",process_ns=duration,
                          user_us=round(usage.ru_utime*1e6),system_us=round(usage.ru_stime*1e6),
                          maximum_kib=usage.ru_maxrss,exit=result.returncode,
                          stdout=c.digest(result.stdout))
        return result


def run(args):
    c.check(sys.platform=="linux","native Linux replay")
    obs=c.BASE/"observations"
    original=c.previous.packed(obs/"receipt.json")["build"]
    helper=c.previous.CALLER
    root=args.root.resolve()
    stream=args.cargo_json.resolve()
    out=args.out.resolve()
    prior=helper.sources()["candidate"]
    clean=args.reference.resolve()
    c.check(root!=clean,"original is separate")
    helper.preflight(clean,prior)
    c.check(setup_lease.pins(clean,False)==setup_lease.pins(root,True)==c.PATCHED,"exact observer diff")
    prior["inputs"].update(c.PATCHED)
    source=c.generate()
    c.check(c.digest(source)==c.PIN,"generated source")
    helper.preflight(root,prior)
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out) as w:
        work=Path(w)
        (work/"transfers.rs").write_bytes((c.scaling.BASE/"transfers.rs").read_bytes())
        (work/"observer.rs").write_bytes(source)
        helper.HERE=work
        exe,build,libs=helper.build(root,stream,work/"build",prior)
        fields=("revision","rustc","profiles")
        c.check(all(build[k]==original[k] for k in fields),"same target profile")
        c.check(build["linked"]["trnm_pon_node"]!=original["linked"]["trnm_pon_node"],"independent build")
        receipt={"test":c.PIN,"patch":c.PATCHED,"flags":helper.FLAGS,"stage":args.stage,"ticks_per_s":os.sysconf("SC_CLK_TCK"),"build":build,"runs":[]}
        n,last,cadence,gate,upgrade,mode=c.STAGES[args.stage]
        for j,batch in enumerate([256]):
            c.check(helper.sha(exe)==build["binary"],"same executable")
            print("begin",j,batch,n,flush=True)
            with tempfile.TemporaryDirectory(dir=work) as db:
                t=resource.getrusage(resource.RUSAGE_CHILDREN)
                tick=time.perf_counter_ns()
                cmd=[exe,str(batch),"8","legacy","1",str(n),str(last),str(cadence),str(gate),str(upgrade),str(mode)]
                p=measured(cmd,cwd=db,timeout=600,capture_output=True,stdin=subprocess.DEVNULL,
                                 env={"LANG":"C","TMPDIR":db,"RAYON_NUM_THREADS":"2"})
                wall=time.perf_counter_ns()-tick
                u=resource.getrusage(resource.RUSAGE_CHILDREN)
            (out/"usage.json").write_bytes(helper.compact(p.usage))
            cpu=round(1e9*(u.ru_utime+u.ru_stime-t.ru_utime-t.ru_stime))
            if p.stderr:
                sys.stderr.buffer.write(p.stderr)
            c.check(p.returncode==0 and not p.stderr,"native job")
            obj=json.loads(p.stdout)
            c.check(helper.compact(obj)==p.stdout,"original output")
            baseline=c.previous.packed(obs/f"history-{batch}.json") if n==128 else json.loads(
                (c.scaling.BASE/f"observations/history-{batch}.json").read_bytes())
            c.check(obj["history"]==baseline and len(obj["joining"]["responses"])==20*(n//16),"original full responses")
            (out/f"job-{j}.json").write_bytes(p.stdout)
            receipt["runs"].append(dict(batch=batch,n=n,
                stdout=c.digest(p.stdout),wall_ns=wall,cpu_ns=cpu,exit=p.returncode,stderr_bytes=len(p.stderr)))
            print("ok",j,wall,flush=True)
        c.check(all(helper.sha(p)==build["linked"][k] for k,p in libs.items()),"same libraries")
    (out/"receipt.json").write_bytes(helper.compact(receipt))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference",required=True,type=Path)
    p.add_argument("--root",required=True,type=Path)
    p.add_argument("--cargo-json",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--stage",choices=tuple(c.STAGES),required=True)
    run(p.parse_args())
