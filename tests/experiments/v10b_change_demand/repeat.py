"""Recreate the quota series from the exact V10b library build. Use a fresh private output."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

if not __debug__ or sys.platform!="linux":
    raise RuntimeError("Linux with Python assertions enabled required")
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("checkout",type=Path)
p.add_argument("stream",type=Path)
p.add_argument("output",type=Path)
a=p.parse_args()
dest=a.checkout.resolve()
stream=a.stream.resolve()
bind=a.output.resolve()
bind.mkdir()
src=Path(__file__).resolve().parent
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
def git(*args):
 return subprocess.check_output(["git",*args],cwd=dest,text=True,env=env).strip()

assert git("rev-parse","HEAD")=="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
assert not git("status","--porcelain")
compiler=bind/"compile.py"
compiler.write_text(r'''from pathlib import Path
import sys,json
src,root,stream,work=map(Path,sys.argv[1:])
sys.path.insert(0,str(src))
import change_demand as c
obs=c.BASE/"observations"
original=c.previous.packed(obs/"receipt.json")["build"]
helper=c.previous.CALLER
prior=helper.sources()["candidate"]
source=c.generate()
c.check(c.digest(source)==c.PIN,"generated source")
helper.preflight(root,prior)
(work/"transfers.rs").write_bytes((c.scaling.BASE/"transfers.rs").read_bytes())
(work/"observer.rs").write_bytes(source)
helper.HERE=work
exe,build,libs=helper.build(root,stream,work/"build",prior)
c.check(all(build[k]==original[k] for k in ("revision","rustc","profiles","linked")),"matching original library bytes")
c.check(build["cargo_json"]=="c1433fe11c7ae3ea5f9d9e94e0223995e845f4f63ecded6fbe045548cbbe92b2","original stream")
(work/"receipt.json").write_bytes(helper.compact({"test":c.PIN,"flags":helper.FLAGS,"build":build}))
(work/"libraries.json").write_text(json.dumps({k:str(t)for k,t in libs.items()}))
(work/"exe.txt").write_text(str(exe))
print("built",build["binary"],len(libs))
''')
subprocess.run([sys.executable,"-B",compiler,src,dest,stream,bind],cwd=bind,
               env=dict(env,TMPDIR=str(bind)),check=True)
exe=Path((bind/"exe.txt").read_text())
libs=json.loads((bind/"libraries.json").read_bytes())
meta=json.loads((bind/"receipt.json").read_bytes())
def digest(p):
 with Path(p).open("rb")as stream:return hashlib.file_digest(stream,"sha256").hexdigest()
def inputs():
 assert digest(exe)==meta["build"]["binary"] and len(libs)==6 and all(digest(val)==meta["build"]["linked"][k]for k,val in libs.items())
 assert not git("status","--porcelain") and digest(bind/"observer.rs")==meta["test"]
driver_cap=500
inputs()
SETTINGS={"CPUAccounting":"yes","CPUQuota":"25%","CPUQuotaPeriodSec":"100ms","MemoryAccounting":"yes","MemoryMax":"2G","MemorySwapMax":"0","TasksAccounting":"yes","TasksMax":"256","Nice":"10","KillMode":"control-group","RuntimeMaxSec":str(driver_cap)+"s","TimeoutStopSec":"15s","NoNewPrivileges":"yes"}
bus=dict(env)
for key in ("XDG_RUNTIME_DIR","DBUS_SESSION_BUS_ADDRESS"):
 if os.environ.get(key):bus[key]=os.environ[key]
def unit(script,args,cwd,cap=300):
 name="trnm-b284-capacity-"+uuid.uuid4().hex[:12]+".service"
 cmd=["systemd-run","--user","--quiet","--wait","--pipe","--collect","--service-type=exec","--unit="+name,"--working-directory="+str(cwd)]
 cmd.extend("--property="+k+"="+v for k,v in SETTINGS.items())
 for k in ("TMPDIR","PYTHONDONTWRITEBYTECODE"):
  if k in bus:cmd.append("--setenv="+k+"="+bus[k])
 cmd.extend([sys.executable,"-B","-c",script,name,*args])
 return subprocess.run(cmd,timeout=cap,env=bus,cwd=cwd,text=True,capture_output=True)
inside=r'''
from pathlib import Path
import os,sys,json,subprocess,time
unit=sys.argv[1]
def group():
 path=Path("/proc/thread-self/cgroup").read_text().strip()
 assert path.startswith("0::/")and path.endswith("/"+unit) and ".."not in path
 return Path("/sys/fs/cgroup")/path[4:]
def props(g):
 return {k:(g/k).read_text().strip()if(g/k).exists()else None for k in ("cpu.max","memory.max","memory.swap.max","pids.max")}
def snapshot(g):
 cpu={k:int(v)for k,v in map(str.split,(g/"cpu.stat").read_text().splitlines())}
 mem={k:int((g/k).read_text())for k in ("memory.current","memory.peak","pids.current")if(g/k).exists()}
 return dict(cpu=cpu,mem=mem)
g=group()
expected={"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}
limits=props(g)
assert limits==expected,limits
assert os.getpriority(os.PRIO_PROCESS,0)==10
'''
def run(label,b,n,pct,last,period,cut,mode):
 assert shutil.disk_usage("/dev/shm").free>10<<30
 assert shutil.disk_usage(bind).free>2<<30
 folder=bind/label
 folder.mkdir()
 env["TMPDIR"]=str(folder)
 SETTINGS["CPUQuota"]=str(pct)+"%"
 script=inside.replace("25000 100000",str(1000*pct)+" 100000")+r'''
import resource,tempfile
exe,folder,b,n,last,period,cut,mode=sys.argv[2:]
folder=Path(folder)
volume=subprocess.check_output(["stat","-f","-c","%T","/dev/shm"],text=True).strip()
assert volume=="tmpfs"
with tempfile.TemporaryDirectory(dir="/dev/shm")as db:
 env={"LANG":"C","TMPDIR":db,"RAYON_NUM_THREADS":"2"}
 before=snapshot(g)
 initial=resource.getrusage(resource.RUSAGE_CHILDREN)
 begin=time.perf_counter_ns()
 with (folder/"native.json").open("xb")as f,(folder/"native.err").open("xb")as err:
  p=subprocess.Popen([exe,b,"8","legacy","1",n,last,period,cut,mode],stdout=f,stderr=err,stdin=subprocess.DEVNULL,cwd=db,env=env)
  same=Path("/proc/"+str(p.pid)+"/cgroup").read_bytes()==Path("/proc/thread-self/cgroup").read_bytes()
  result=p.wait(timeout=455)
 wall=time.perf_counter_ns()-begin
 u=resource.getrusage(resource.RUSAGE_CHILDREN)
 after=snapshot(g)
 assert same and props(g)==limits
 r=dict(batch=int(b),n=int(n),exit=result,stderr_bytes=(folder/"native.err").stat().st_size,
        cpu_ns=round(1e9*(u.ru_utime+u.ru_stime-initial.ru_utime-initial.ru_stime)),wall_ns=wall)
 y=dict(volume=volume,mode=mode,before=before,after=after,same=same,limits=limits,peak_kib=u.ru_maxrss,run=r,nice=os.getpriority(os.PRIO_PROCESS,0))
 (folder/"observation.json").write_text(json.dumps(y,sort_keys=True)+"\n")
 assert result==0 and r["stderr_bytes"]==0
'''
 inputs()
 z=unit(script,[str(exe),str(folder),str(b),str(n),str(last),str(period),str(cut),mode],folder,555)
 print("service",label,z.returncode,z.stderr[-190:],flush=True)
 if z.returncode:raise RuntimeError("service")
 inputs()
 obj=json.loads((folder/"native.json").read_bytes())
 data=json.loads((folder/"observation.json").read_bytes())
 data.update(cpu_percent=pct,systemd_exit=z.returncode,
             accounting_warning="CPUAccounting is deprecated"in z.stderr,settings=SETTINGS)
 data["run"]["stdout"]=digest(folder/"native.json")
 (folder/"checked.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
 print("done",b,n,pct,data["run"]["wall_ns"],obj['joining']['rows'][-1][-1],obj['joining']['tail']['trace'][0][8],obj['joining']['tail']['trace'][-1][14],flush=True)
def verify(label,n,last,cut,ms,mode):
 rec=json.loads((bind/label/"native.json").read_bytes())["joining"]
 tail=rec["tail"]
 switches=tail["switches"]
 assert rec["prior"][0]==cut and rec["cadence"]==ms*10**6
 assert len(rec["rows"])==n and len(tail["trace"])==last-n
 assert tail["mode"]==mode and tail["progress"]==switches[0]
 assert [p["height"]for p in switches]==list(range(n+7,last,16))
 assert len(tail["requests"])==21*((last-n)//16)
 assert all(r[0]<=r[4]<r[5]<tail["served"]<tail["closed"] and r[6][3] for r in tail["requests"])
 assert all(not r[3]or mode=="serve"for r in tail["requests"])
 print("change",[(z[3],z[5]-z[0])for z in tail["requests"]if z[1]==0],flush=True)
 print("reads",len(tail["requests"]),sum(r[3]for r in tail["requests"]),max(r[5]-r[0]for r in tail["requests"]),flush=True)
 for i,p in enumerate(switches):
  assert p["times"][-1]<p["retired"]<p["released"]<tail["trace"][i*16+6][14]
  assert bool(p["copy_bytes"])==bool(p["sqlite"])==(mode!="serial")
  assert p["old_probe"]==(p["before"][:1]if mode!="serial"else [])
  want=10*i
  assert p['walked']==16*i+7 and p['read_total']==sum(z[2]for z in tail['trace'][:16*i+7])
  assert p["omitted"]==want and p["before"]==p["after"] and len(p["before"])==10*i+7-want
 print("verified",label,mode,len(switches),sum(p["bytes"] for p in switches),flush=True)
plan=[["copy",1150],["serve",1150],["serve",1300],["copy",1300],["copy",1300],["serve",1300],["serve",1150],["copy",1150]]
(bind/"schedule.json").write_text(json.dumps(plan)+"\n")
for label,mode in [("pilot0","copy"),("pilot1","serve")]:
 run(label,256,16,25,32,0,9,mode)
 verify(label,16,32,9,0,mode)
for i,(mode,ms) in enumerate(plan):
 label="turn-"+str(i)
 run(label,256,128,25,208,ms*10**6,120,mode)
 verify(label,128,208,120,ms,mode)
