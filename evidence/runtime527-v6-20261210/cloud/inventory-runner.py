"""Read-only interpreter/tool inventory. No installs, downloads or model tests."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import time

START = time.monotonic()
OUT = Path('runtime527-cpu312-inventory.json')
result = dict(schema='trnm-runtime527-cloud-cpu312-inventory-v1',
    observed_utc=datetime.now(timezone.utc).isoformat(),
    default_python=sys.version,default_executable=sys.executable,
    machine=platform.machine(),libc=platform.libc_ver(),
    candidate_interpreters=[],tool_versions=[],
    maximum_wall_seconds=25,package_installed=False,
    model_tests_executed=False,qualification=False)

def deadline(signum, frame):
    raise TimeoutError('fixed read-only inventory deadline')

CHILD = r'''
import importlib.util,json,os,platform,sys
print(json.dumps(dict(implementation=platform.python_implementation(),
version=list(sys.version_info[:3]),version_text=sys.version,
executable=sys.executable,real_executable=os.path.realpath(sys.executable),
machine=platform.machine(),libc=platform.libc_ver(),
stdlib={name:importlib.util.find_spec(name) is not None for name in
('venv','ssl','zlib','ctypes','hashlib','resource','subprocess')}),sort_keys=True))
'''

try:
    signal.signal(signal.SIGALRM,deadline)
    signal.setitimer(signal.ITIMER_REAL,25)
    candidates=['/usr/bin/python3.12','/usr/local/bin/python3.12',
        '/opt/conda/bin/python3.12','/usr/bin/python3',sys.executable]
    located=shutil.which('python3.12')
    if located:
        candidates.append(located)
    for path in dict.fromkeys(candidates):
        row=dict(path=path,exists=Path(path).is_file())
        if row['exists']:
            completed=subprocess.run([path,'-I','-S','-c',CHILD],
                capture_output=True,text=True,timeout=4)
            row.update(returncode=completed.returncode,
                stdout=completed.stdout[:4000],stderr=completed.stderr[:1000])
            if completed.returncode==0:
                row['interpreter']=json.loads(completed.stdout)
                actual=Path(row['interpreter']['real_executable'])
                row['executable_bytes']=actual.stat().st_size
                if row['executable_bytes']<=100*1024**2:
                    with actual.open('rb') as stream:
                        row['executable_sha256']=hashlib.file_digest(stream,'sha256').hexdigest()
        result['candidate_interpreters'].append(row)
    for name in ('rustc','cargo'):
        path=shutil.which(name)
        row=dict(tool=name,path=path)
        if path:
            env=os.environ.copy()
            env.update(RUSTUP_AUTO_INSTALL='0',CARGO_NET_OFFLINE='true')
            completed=subprocess.run([path,'--version'],capture_output=True,
                text=True,timeout=3,env=env,cwd='/tmp')
            row.update(returncode=completed.returncode,
                stdout=completed.stdout[:1000],stderr=completed.stderr[:1000])
        result['tool_versions'].append(row)
    result['cpu_affinity']=sorted(os.sched_getaffinity(0))
    result['disk_free_bytes']=shutil.disk_usage('/content' if Path('/content').is_dir() else '.').free
    result['status']='READ_ONLY_INVENTORY_COMPLETE'
except Exception as error:
    result.update(status='READ_ONLY_INVENTORY_INCOMPLETE',
        error_type=type(error).__name__,error=str(error))
finally:
    signal.setitimer(signal.ITIMER_REAL,0)
    result['elapsed_seconds']=time.monotonic()-START
    eligible=[]
    for row in result['candidate_interpreters']:
        item=row.get('interpreter',{})
        if item.get('implementation')=='CPython' and item.get('version',[])[:2]==[3,12] and item.get('machine')=='x86_64' and all(item.get('stdlib',{}).values()):
            eligible.append(row['path'])
    result['observed_cpython312_x86_64_paths']=eligible
    result['full_runtime_compatibility_verified']=False
    raw=json.dumps(result,sort_keys=True,indent=2)+'\n'
    OUT.write_text(raw)
    print(raw,flush=True)
