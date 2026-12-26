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
import tempfile
import time
base=bind
env["TMPDIR"]=str(base)
subprocess.run([sys.executable,"-B",src/"observer.py",dest,stream,base/"source"],env=env,check=True)
exe=Path((base/"source/exe").read_text())
exe_digest="c3e9a752628f27fb294c402cd7dfa3023612e69d07cef3bed1f922a1472f98ed"
def dig(p):
 with Path(p).open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
assert dig(exe)==exe_digest
def prep(b,n):
 out=base/("input-%d-%d"%(b,n));out.mkdir()
 with tempfile.TemporaryDirectory(dir=out)as w:
  start=time.monotonic_ns()
  ret=subprocess.run([exe,str(b),"8","legacy","1",str(n)],cwd=w,env={"LANG":"C","TMPDIR":w,"RAYON_NUM_THREADS":"2"},capture_output=True,timeout=240)
  dt=time.monotonic_ns()-start
  (out/"producer.json").write_bytes(ret.stdout)
  (out/"producer.stderr").write_bytes(ret.stderr)
  print("producer",b,n,ret.returncode,dt,ret.stderr[:230],flush=True)
  assert ret.returncode==0 and not ret.stderr
  f=out/"fixture.bin";(Path(w)/f.name).rename(f)
  assert dig(exe)==exe_digest
  meta=dict(binary=exe_digest,size=f.stat().st_size,sha256=dig(f),elapsed_ns=dt,exit=ret.returncode,stdout=dig(out/"producer.json"))
  (out/"identity.json").write_text(json.dumps(meta))
  print(b,n,meta["size"],meta["sha256"],flush=True)
prep(64,16)
prep(64,128)
prep(256,128)
driver_cap=480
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
body=inside+r'''
import resource,tempfile
exe,base,folder,s,n,current=sys.argv[2:]
folder=Path(folder)
n=int(n)
current=int(current)
stats=[]
with tempfile.TemporaryDirectory(dir=folder) as db:
 env={"LANG":"C","TMPDIR":db,"RAYON_NUM_THREADS":"2"}
 source=Path(base)/("input-%s-%d"%(s,n))/"fixture.bin"
 phases=[("prior",0,current),("continuation",current,n)]if current else [("continuation",0,n)]
 for phase,i,j in phases:
  before=snapshot(g)
  initial=resource.getrusage(resource.RUSAGE_CHILDREN)
  begin=time.perf_counter_ns()
  with (folder/(phase+".json")).open("xb")as f,(folder/(phase+".err")).open("xb")as err:
   p=subprocess.Popen([exe,"join",s,str(n),str(i),str(j),str(source)],stdout=f,stderr=err,
                      stdin=subprocess.DEVNULL,cwd=db,env=env)
   same=Path("/proc/"+str(p.pid)+"/cgroup").read_bytes()==Path("/proc/thread-self/cgroup").read_bytes()
   result=p.wait(timeout=210)
  wall=time.perf_counter_ns()-begin
  u=resource.getrusage(resource.RUSAGE_CHILDREN)
  after=snapshot(g)
  assert same and props(g)==limits
  r=dict(phase=phase,begin=i,end=j,exit=result,stderr_bytes=(folder/(phase+".err")).stat().st_size,
      cpu_ns=round(1e9*(u.ru_utime+u.ru_stime-initial.ru_utime-initial.ru_stime)),wall_ns=wall,
      before=before,after=after,same=same,limits=limits,nice=os.getpriority(os.PRIO_PROCESS,0))
  stats.append(r)
  (folder/"observed.json").write_text(json.dumps(stats,sort_keys=True)+"\n")
  assert result==0 and r["stderr_bytes"]==0
'''
def run(label,b,n,k,pct):
 folder=base/label;folder.mkdir()
 assert dig(exe)==exe_digest
 origin=base/("input-%d-%d"%(b,n))
 sha=json.loads((origin/"identity.json").read_bytes())["sha256"]
 assert dig(origin/"fixture.bin")==sha
 script=body.replace("25000 100000",str(pct*1000)+" 100000")
 SETTINGS["CPUQuota"]=str(pct)+"%"
 z=unit(script,[str(exe),str(base),str(folder),str(b),str(n),str(k)],folder,520)
 if z.returncode:
  print("failed",label,z.returncode,z.stderr[-300:],flush=True)
  for t in folder.glob("*.err"): print(t.name,t.read_bytes()[:320],flush=True)
  raise RuntimeError("paired job")
 assert dig(exe)==exe_digest and dig(origin/"fixture.bin")==sha
 results=json.loads((folder/"observed.json").read_bytes())
 for item in results:item["stdout"]=dig(folder/(item["phase"]+".json"))
 obs=dict(source=sha,settings=SETTINGS,systemd_exit=z.returncode,pct=pct,quota_warning="CPUAccounting is deprecated" in z.stderr,runs=results)
 (folder/"checked.json").write_text(json.dumps(obs,sort_keys=True)+"\n")
 final=json.loads((folder/"continuation.json").read_bytes())
 x=final["result"]
 print("measured",label,b,k,pct,final["input_ns"],x["available"],x["opened"],x["rows"][-2][-1],x["checked"],flush=True)
plan=[[64,0],[256,0],[256,110],[64,104],[64,110],[256,115],[256,120],[64,116],[64,122],[256,123],[256,126],[64,126],[64,126],[256,126],[256,123],[64,122],[64,116],[256,120],[256,115],[64,110],[64,104],[256,110],[256,0],[64,0]]
run("pilot-b",64,16,9,25)
assert shutil.disk_usage(bind).free>10<<30
(base/"schedule.json").write_text(json.dumps(plan)+"\n")
for i,(b,k) in enumerate(plan):
 run("q"+str(i),b,128,k,25)
assert not git("status","--porcelain")
