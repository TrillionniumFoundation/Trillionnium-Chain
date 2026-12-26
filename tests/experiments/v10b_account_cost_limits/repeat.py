"""Repeat the measured V10b series or one large opt-in control. Use a fresh private output."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

if not __debug__ or sys.platform!="linux":
    raise RuntimeError("Linux with Python assertions enabled required")
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("checkout",type=Path)
p.add_argument("target",type=Path)
p.add_argument("output",type=Path)
p.add_argument("--single",type=int,choices=(454,459,463,539))
a=p.parse_args()
dest=a.checkout.resolve()
target=a.target.resolve()
bind=a.output.resolve()
bind.mkdir()
vc=dest/"trillionnium"
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
def git(*args):
 return subprocess.check_output(["git",*args],cwd=dest,text=True,env=env).strip()

assert git("rev-parse","HEAD")=="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
assert not git("status","--porcelain")
from inputs import PLAN,service,read,without_clock,RAW,TYPE,parts
work=bind
bench=bind
def call(argv,cwd=None,**kwargs):
 return subprocess.run(argv,cwd=cwd,env=env,text=True,**kwargs)

def one(pos,index,pct):
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
 for k in ("TRNM_NATIVE_ACCOUNT_VERIFY_COST_DIRECTORY","TRNM_NATIVE_ROOT_DIGEST_COST_OUTPUT","TRNM_NATIVE_GROWTH_EXPORT_DIRECTORY"):
  env.pop(k,None)
 driver_cap={454:420,459:420,463:12800,539:17200}[index]
 names={"454":"account_archive_prototype::native_primitive_tests::native_complete_account_verification_cost","459":"account_archive_prototype::native_root_digest::tests::native_root_digest_paired_complete_root_cost_observation","463":"account_archive_prototype::native_store::batch_tests::native_authenticated_full_capacity_refund_entry_and_pending_reorganization_recover","539":"store::growth_reference::tests::native_growth_reference_65537_signed_accounts_and_cold_reopen"}
 name=names[str(index)]
 folder=bench/("row-"+str(pos))
 assert shutil.disk_usage(work).free>12<<30
 folder.mkdir()
 (folder/"scratch").mkdir()
 env["TMPDIR"]=str(folder/"scratch")
 env["RUST_TEST_THREADS"]="1"
 if index==454:env["TRNM_NATIVE_ACCOUNT_VERIFY_COST_DIRECTORY"]=str(folder/"cost")
 if index==459:env["TRNM_NATIVE_ROOT_DIGEST_COST_OUTPUT"]=str(folder/"root.jsonl")
 if index==539:env["TRNM_NATIVE_GROWTH_EXPORT_DIRECTORY"]=str(folder/"snapshot")
 exe=target/"release/deps/trnm_pon_node-14c8be264b67c89b"
 def digest(p):
  with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
 expected="189d5ba70f8dd19a593bb52800e69719ba1a72a9698f322b47875b6d28eabe44"
 assert digest(exe)==expected
 reg=call([str(exe),"--list","--format","terse"],vc/"crates/trnm-pon-node",capture_output=True,check=True)
 assert len(reg.stdout.splitlines())==1704 and reg.stdout.splitlines().count(name+": test")==1
 print("start",index,digest(exe),flush=True)
 import uuid
 SETTINGS={"CPUAccounting":"yes","CPUQuota":str(pct)+"%","CPUQuotaPeriodSec":"100ms","MemoryAccounting":"yes","MemoryMax":"2G","MemorySwapMax":"0","TasksAccounting":"yes","TasksMax":"256","Nice":"10","KillMode":"control-group","RuntimeMaxSec":str(driver_cap)+"s","TimeoutStopSec":"15s","NoNewPrivileges":"yes"}
 bus=dict(env)
 for key in ("XDG_RUNTIME_DIR","DBUS_SESSION_BUS_ADDRESS"):
  if os.environ.get(key):bus[key]=os.environ[key]
 def unit(script,args,cwd,cap=300):
  name="trnm-b284-capacity-"+uuid.uuid4().hex[:12]+".service"
  cmd=["systemd-run","--user","--quiet","--wait","--pipe","--collect","--service-type=exec","--unit="+name,"--working-directory="+str(cwd)]
  cmd.extend("--property="+k+"="+v for k,v in SETTINGS.items())
  for k in ("TMPDIR","TRNM_NATIVE_ACCOUNT_VERIFY_COST_DIRECTORY","TRNM_NATIVE_ROOT_DIGEST_COST_OUTPUT","TRNM_NATIVE_GROWTH_EXPORT_DIRECTORY","RUST_TEST_THREADS","PYTHONDONTWRITEBYTECODE"):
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
 script=inside.replace('25000 100000',str(pct*1000)+' 100000')+r'''
folder=Path(sys.argv[2])
scratch=folder/"scratch"
assert Path(os.environ["TMPDIR"])==scratch
exe,name=sys.argv[3:]
def point():
 s=snapshot(g)
 s["memory_events"]={k:int(v) for k,v in map(str.split,(g/"memory.events").read_text().splitlines())}
 s["io_bytes"]=(g/"io.stat").stat().st_size if (g/"io.stat").is_file()else None
 records=[]
 if s["io_bytes"]is not None:
  for line in (g/"io.stat").read_text().splitlines():
   records.append(dict(kv.split("=")for kv in line.split()[1:]))
 s["io_bytes"]={key:sum(int(d.get(key,0))for d in records)for key in ("rbytes","wbytes","rios","wios")}
 return s
before=point()
start=time.monotonic_ns()
argv=[exe,name,"--exact","--ignored","--nocapture","--test-threads=1"]
with (folder/"raw.log").open("xb",buffering=0)as f,(folder/"events.jsonl").open("x")as out:
 p=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
 same=Path("/proc/"+str(p.pid)+"/cgroup").read_bytes()==Path("/proc/thread-self/cgroup").read_bytes()
 assert same
 n=0
 for raw in p.stdout:
  f.write(raw)
  plain=raw.decode(errors="replace")
  if "pon_capacity_phase_v1 "in plain or "native-growth-progress "in plain or "native-growth-reference "in plain or "test result:"in plain or len(raw)>450:
   tick=time.monotonic_ns()-start
   allocated=None
   if "native-growth-progress "in plain:
    try:allocated=sum(x.stat().st_blocks*512 for x in scratch.rglob("*")if x.is_file())
    except FileNotFoundError:pass
   obs=dict(elapsed_ns=tick,index=n,bytes=len(raw),on_disk=allocated,resources=point())
   out.write(json.dumps(obs,sort_keys=True)+"\n")
   out.flush()
   print("tick",n,tick//1000000000,obs["resources"]["cpu"]["usage_usec"],obs["resources"]["mem"]["memory.peak"],allocated,flush=True)
  n+=1
 status=p.wait(timeout=25)
wall=time.monotonic_ns()-start
after=point()
assert group()==g and props(g)==limits
row=dict(test=name,same_cgroup=same,before=before,after=after,elapsed_ns=wall,exit=status,limits=limits)
(folder/"result.json").write_text(json.dumps(row,sort_keys=True,indent=2)+"\n")
print("test",status,wall,flush=True)
sys.exit(0 if status==0 else 1)
'''
 z=unit(script,[str(folder),str(exe),name],vc/"crates/trnm-pon-node",cap=driver_cap+75)
 print("service",z.returncode,z.stdout[-450:],z.stderr[-250:],flush=True)
 assert digest(exe)==expected and not git("status","--porcelain")
 log=folder/"raw.log"
 resp=call([sys.executable,"-B","scripts/ci/check_required_native_test.py",str(log),"--test",name],dest,capture_output=True)
 data=dict(exe=expected,systemd_exit=z.returncode,version=call(["systemd-run","--version"],capture_output=True).stdout.splitlines()[0],settings=SETTINGS,accounting_warning="CPUAccounting is deprecated"in z.stderr,
  reader_exit=resp.returncode,reader=json.loads(resp.stdout) if not resp.returncode else None,sha256=digest(log))
 (folder/"checked.json").write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
 print("checked",data["reader_exit"],log.stat().st_size,flush=True)
 assert z.returncode==resp.returncode==0 and json.loads((folder/"result.json").read_bytes())["exit"]==0

 from capture import seal
 obs=dict(checked=data,result=read(folder/"result.json"),events=seal(folder/"events.jsonl"),log=seal(log))
 print(service(obs,index,pct),flush=True)
 if index in TYPE:
  events=folder/("cost/observations.jsonl"if index==454 else "root.jsonl")
  assert without_clock(parts(events.read_bytes()))==without_clock(parts(RAW[TYPE[index]]))

for i,(index,pct) in enumerate(PLAN if a.single is None else [(a.single,25)]):
 one(i,index,pct)
