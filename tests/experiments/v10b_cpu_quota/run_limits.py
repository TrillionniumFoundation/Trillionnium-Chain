"""Reproduce one original quota arm on Linux using a new transient user service."""
import argparse
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
from verify_limits import NAMES, c, col
if not __debug__:
    raise RuntimeError("unoptimized Python required")

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("checkout",type=Path)
p.add_argument("original_receipts",type=Path)
p.add_argument("profile",choices=sorted(col.ORDER))
p.add_argument("index",type=int)
a=p.parse_args()
dest=a.checkout.resolve()
vc=dest/"trillionnium"
t=a.original_receipts.resolve()
assert 0<=a.index<len(col.ORDER[a.profile])
pct=col.ORDER[a.profile][a.index]
tag=(["a","b0","b1","b2","b3"] if a.profile=="workspace" else ["c0","c1","c2","c3"])[a.index]
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",RUST_TEST_THREADS="1")
def git(*argv):
 return subprocess.check_output(["git",*argv],cwd=dest,env=env,text=True).strip()
def call(cmd,cwd=None,**kw):
 return subprocess.run(cmd,cwd=cwd,env=env,text=True,**kw)
assert git("rev-parse","HEAD")==c.REV and not git("status","--porcelain")
call(["bash","scripts/project-preflight.sh","--audit"],dest,check=True)
import uuid
SETTINGS={"CPUAccounting":"yes","CPUQuota":"25%","CPUQuotaPeriodSec":"100ms","MemoryAccounting":"yes","MemoryMax":"2G","MemorySwapMax":"0","TasksAccounting":"yes","TasksMax":"256","Nice":"10","KillMode":"control-group","RuntimeMaxSec":"280s","TimeoutStopSec":"15s","NoNewPrivileges":"yes"}
bus=dict(env)
for key in ("XDG_RUNTIME_DIR","DBUS_SESSION_BUS_ADDRESS"):
 if os.environ.get(key):bus[key]=os.environ[key]
def unit(script,args,cwd,cap=300):
 name="trnm-b284-capacity-"+uuid.uuid4().hex[:12]+".service"
 cmd=["systemd-run","--user","--quiet","--wait","--pipe","--collect","--service-type=exec","--unit="+name,"--working-directory="+str(cwd)]
 cmd.extend("--property="+k+"="+v for k,v in SETTINGS.items())
 for k in ("OPENSSL_DIR","OPENSSL_STATIC","TRNM_PQ_OPENSSL","TRNM_PQ_OPENSSL_SHA256","TRNM_PQ_OPENSSL_VERSION","OPENSSL_CONF","OPENSSL_MODULES","RUST_TEST_THREADS","PYTHONDONTWRITEBYTECODE"):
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
SETTINGS["CPUQuota"]=str(pct)+"%"
folder=t/("local-quarter-elf-"+tag)
folder.mkdir()
exe=Path((t/"binary.txt").read_text().strip())
names=[line.split("\t")[0]for line in(t/"test-exits.tsv").read_text().splitlines()[1:]]
assert names==NAMES
def digest(p):
 with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
expected=json.loads((t/"binary.json").read_bytes())["sha256"]
assert digest(exe)==expected
script=inside.replace('25000 100000',str(pct*1000)+' 100000')+'''
folder=Path(sys.argv[2])
exe=sys.argv[3]
out=[]
for i,name in enumerate(sys.argv[4:]):
 assert group()==g and props(g)==limits
 path=folder/(str(i)+".log")
 x=snapshot(g);start=time.monotonic_ns()
 with path.open("xb")as f:
  p=subprocess.Popen([exe,name,"--exact","--nocapture","--test-threads=1"],stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
  try:
   member=Path("/proc/"+str(p.pid)+"/cgroup").read_text().strip()
   same=member==Path("/proc/thread-self/cgroup").read_text().strip()
  except FileNotFoundError:same=None
  status=p.wait(timeout=125)
 wall_ns=time.monotonic_ns()-start
 y=snapshot(g)
 assert group()==g and props(g)==limits
 row=dict(test=name,same_cgroup=same,before=x,after=y,elapsed_ns=wall_ns,exit=status,limits=limits)
 print(i,same,status,wall_ns,(y["cpu"]["usage_usec"]-x["cpu"]["usage_usec"]),(y["cpu"]["nr_throttled"]-x["cpu"]["nr_throttled"]),flush=True)
 out.append(row)
 (folder/"cases.json").write_text(json.dumps(out,sort_keys=True,indent=2)+"\\n")
'''
z=unit(script,[str(folder),str(exe),*names],vc/"crates/trnm-pon-node")
print("service",z.returncode,z.stdout[-760:],z.stderr[-440:],flush=True)
assert digest(exe)==expected and not git("status","--porcelain")
rows=json.loads((folder/"cases.json").read_bytes())
for i,r in enumerate(rows):
 log=folder/(str(i)+".log")
 resp=call([sys.executable,"-B","scripts/ci/check_required_native_test.py",str(log),"--test",r["test"]],dest,capture_output=True)
 r["reader_exit"]=resp.returncode
 r["reader"]=json.loads(resp.stdout) if not resp.returncode else None
 r["sha256"]=digest(log)
 print("checked",i,r["exit"],resp.returncode,log.stat().st_size,flush=True)
data=dict(exe=expected,systemd_exit=z.returncode,version=call(["systemd-run","--version"],capture_output=True).stdout.splitlines()[0],settings=SETTINGS,accounting_warning="CPUAccounting is deprecated"in z.stderr,rows=rows)
(folder/"checked.json").write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")

if z.returncode or len(rows)!=4 or any(r["exit"] or r["reader_exit"] or
                                      r["same_cgroup"] is not True for r in rows):
 raise SystemExit(1)
