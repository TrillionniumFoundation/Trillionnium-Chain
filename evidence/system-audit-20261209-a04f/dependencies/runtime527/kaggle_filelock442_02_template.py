"""One frozen private Kaggle CPU compatibility observation, not a campaign.

No CPython download, no pretrained weights, no account routing in task source.
The official Hepta Compute dispatcher owns the one request and private notebook.
"""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import time

REQUEST='trnm-a04fb8df-kaggle-filelock442-02'
CAPSULE_B64='__CAPSULE_GZIP_BASE64__'
CAPSULE_SHA='__CAPSULE_SHA256__'
HARNESS_B64='__HARNESS_GZIP_BASE64__'
HARNESS_SHA='__HARNESS_SHA256__'
START=time.monotonic()
OUT=Path.cwd()
BUDGET={'wheel_bytes':242104054,'wheel_count':31,'pip_bootstrap_bytes':1950951,'total_wheel_bytes':244055005,'disk_bytes':2*1024**3,
        'child_process_group_rss_bytes':2*1024**3,'maximum_wall_seconds':600,'threads':1,
        'pretrained_weight_bytes':0,'interpreter_install_allowed':False}

def digest(raw):return hashlib.sha256(raw).hexdigest()

def frozen(raw,expected):
    value=gzip.decompress(base64.b64decode(raw,validate=True))
    if digest(value)!=expected:raise ValueError('frozen task payload mismatch')
    return value

def group_rss(pgid):
    total=0;members=[]
    for path in Path('/proc').iterdir():
        if not path.name.isdecimal():continue
        try:
            if os.getpgid(int(path.name))!=pgid:continue
            status=(path/'status').read_text()
            rss=next(int(line.split()[1])*1024 for line in status.splitlines() if line.startswith('VmRSS:'))
            total+=rss;members.append(int(path.name))
        except (FileNotFoundError,ProcessLookupError,PermissionError,StopIteration):continue
    return total,members

def stop_owned(proc):
    if proc.poll() is not None:return
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=3)

def main():
    environment={'request_id':REQUEST,'platform':platform.platform(),'machine':platform.machine(),
        'task_python':sys.version,'task_executable':sys.executable,'cpu_count':os.cpu_count(),
        'disk_free_bytes':shutil.disk_usage('/tmp').free,'budget':BUDGET,'candidates':[],
        'private_notebook_expected_from_dispatcher':True,'internet_requested_for_hash_locked_wheels':True}
    summary={'schema':'trnm-kaggle-filelock442-normal-compatibility-v2','request_id':REQUEST,
        'status':'NOT_RUN','reason':None,'actual_test_count':0,'qualification':False,
        'original_campaign_executed':False,'pretrained_weights_downloaded':False,
        'collector_completion_is_not_test_success':True,'frozen_capsule_sha256':CAPSULE_SHA,'frozen_harness_sha256':HARNESS_SHA,'budget':BUDGET}
    artifacts={}; private=None; proc=None
    try:
        candidates=[sys.executable,shutil.which('python3.12'),'/opt/conda/bin/python3.12',
                    '/usr/bin/python3.12','/usr/local/bin/python3.12']
        seen=set();selected=None
        for path in candidates:
            if not path or not Path(path).is_file():continue
            resolved=str(Path(path).resolve())
            if resolved in seen:continue
            seen.add(resolved)
            probe=subprocess.run([path,'-I','-c',
                'import json,sys,platform;print(json.dumps({"implementation":platform.python_implementation(),"version":list(sys.version_info[:3]),"machine":platform.machine(),"executable":sys.executable}))'],
                capture_output=True,text=True,timeout=10,check=False)
            item={'path':path,'exit_code':probe.returncode,'stdout':probe.stdout,'stderr':probe.stderr}
            environment['candidates'].append(item)
            if probe.returncode==0:
                info=json.loads(probe.stdout)
                if info['implementation']=='CPython' and info['version'][:2]==[3,12] and info['machine']=='x86_64':
                    selected=path;environment['selected']=info;break
        if selected is None:
            summary['reason']='CPYTHON_312_X86_64_NOT_AVAILABLE';return 3
        if environment['disk_free_bytes']<BUDGET['disk_bytes']:
            summary['reason']='INSUFFICIENT_DECLARED_DISK_BUDGET';return 3
        if not hasattr(os,'sched_setaffinity'):
            summary['reason']='CPU_AFFINITY_BOUNDARY_UNAVAILABLE';return 3
        allowed=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{allowed[0]})
        environment['task_cpu_affinity']=sorted(os.sched_getaffinity(0))
        capsule=frozen(CAPSULE_B64,CAPSULE_SHA);harness=frozen(HARNESS_B64,HARNESS_SHA).decode()
        private=Path(tempfile.mkdtemp(prefix='trnm-a04f-filelock442-'))
        (private/'capsule.json').write_bytes(capsule)
        (private/'harness.py').write_text(harness)
        env=os.environ.copy();env['TRNM_DEPENDENCY_PRIVATE_ROOT']=str(private/'run')
        env.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
        for key in ['PYTHONPATH','PYTHONHOME']:env.pop(key,None)
        max_rss=0;limit_reason=None
        with (private/'capsule.json').open('rb') as inp, (private/'task.stdout').open('wb') as out, (private/'task.stderr').open('wb') as err:
            proc=subprocess.Popen([selected,'-I',str(private/'harness.py')],stdin=inp,stdout=out,stderr=err,
                cwd=private,env=env,start_new_session=True)
            while proc.poll() is None:
                rss,members=group_rss(proc.pid);max_rss=max(max_rss,rss)
                if rss>BUDGET['child_process_group_rss_bytes']:
                    limit_reason='SAMPLED_PROCESS_GROUP_RSS_LIMIT';stop_owned(proc);break
                if time.monotonic()-START>580:
                    limit_reason='TASK_WALL_LIMIT';stop_owned(proc);break
                try:proc.wait(timeout=0.25)
                except subprocess.TimeoutExpired:pass
        summary.update(exit_code=proc.returncode,sampled_process_group_rss_peak=max_rss,
            rss_measurement_scope='sum of current child process group VmRSS sampled every 250ms; no cgroup claim',
            resource_limit_reason=limit_reason)
        for path in sorted((private/'run/evidence').glob('*')):
            if path.is_file():artifacts['evidence/'+path.name]=path.read_bytes()
        artifacts['task.stdout']=(private/'task.stdout').read_bytes()
        artifacts['task.stderr']=(private/'task.stderr').read_bytes()
        test=artifacts.get('evidence/tests-summary.json')
        test_result=json.loads(test) if test else {}
        if test:summary['actual_test_count']=test_result['tests_run']
        run=artifacts.get('evidence/run-summary.json')
        result=json.loads(run) if run else {}
        summary['status']='PASS' if (proc.returncode==0 and summary['actual_test_count']==9 and
            test_result.get('skipped')==0 and test_result.get('errors')==0 and test_result.get('failures')==0 and
            test_result.get('was_successful') is True and result.get('status')=='PASS' and
            result.get('within_disk_budget') is True and limit_reason is None) else 'FAIL'
        return 0 if summary['status']=='PASS' else 1
    except Exception as error:
        summary.update(status='FAIL',reason=type(error).__name__+': '+str(error))
        if proc is not None:stop_owned(proc)
        return 1
    finally:
        # Even a failed native step is an observation whose complete evidence
        # must survive the provider's COMPLETE-only artifact publication route.
        if private is not None:
            for path in sorted((private/'run/evidence').glob('*')):
                if path.is_file():artifacts['evidence/'+path.name]=path.read_bytes()
            for name in ['task.stdout','task.stderr']:
                path=private/name
                if path.is_file():artifacts[name]=path.read_bytes()
        summary['compatibility_passed']=(summary['status']=='PASS')
        summary['elapsed_seconds']=time.monotonic()-START
        environment['task_scope']='exact old CPU dependency lock with filelock442; seven actual tiny controls plus two normal PEFT/Hub controls'
        bundle={'schema':'trnm-filelock442-raw-evidence-bundle-v1','summary':summary,'environment':environment,
            'files':{name:{'bytes':len(raw),'sha256':digest(raw),'base64':base64.b64encode(raw).decode()}
                     for name,raw in sorted(artifacts.items())}}
        (OUT/'filelock442-environment.json').write_text(json.dumps(environment,sort_keys=True,indent=2)+'\n')
        (OUT/'filelock442-summary.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
        (OUT/'filelock442-evidence.json').write_text(json.dumps(bundle,sort_keys=True)+'\n')
        print(json.dumps({'environment_observation':environment},sort_keys=True),flush=True)
        for name in ['evidence/steps.json','evidence/failure.json']:
            if name in artifacts:
                print(json.dumps({'diagnostic_file':name,'sha256':digest(artifacts[name]),
                    'data':json.loads(artifacts[name])},sort_keys=True),flush=True)
        for name,raw in sorted(artifacts.items()):
            if name.endswith(('.stdout','.stderr')) and raw:
                print(json.dumps({'diagnostic_stream':name,'total_bytes':len(raw),'sha256':digest(raw),
                    'tail_only':len(raw)>8000,'text':raw[-8000:].decode('utf-8',errors='replace')},sort_keys=True),flush=True)
        print(json.dumps(summary,sort_keys=True),flush=True)

if __name__=='__main__':
    compatibility_exit=main()
    # Exit zero only means the evidence collector finished. The child exit,
    # exact environment and every failed/skipped test remain in the artifacts.
    # Downstream acceptance must require compatibility_passed=true plus 9/0/0/0.
    print(json.dumps({'collector_completed':True,'compatibility_exit':compatibility_exit,
                      'compatibility_passed':compatibility_exit==0,'qualification':False}),flush=True)
