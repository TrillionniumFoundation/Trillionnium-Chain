"""Bounded, isolated normal compatibility run on the authorized ROG path.

Read one JSON source capsule from stdin. Never edits a repository or reuses a
campaign. Supervisor must additionally enforce one CPU, 2 GiB and 600 seconds.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT=Path(os.environ['TRNM_DEPENDENCY_PRIVATE_ROOT'])
START=time.monotonic()
DEADLINE=START+580
STEPS=[]

def store(name,data):
    (ROOT/'evidence'/name).write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')

def run(name,argv,env,timeout):
    before=time.monotonic()
    with (ROOT/'evidence'/(name+'.stdout')).open('wb') as out, (ROOT/'evidence'/(name+'.stderr')).open('wb') as err:
        try:
            r=subprocess.run(argv,cwd=ROOT/'source',env=env,stdout=out,stderr=err,
                             timeout=max(1,min(timeout,DEADLINE-before)),check=False)
            result={'step':name,'argv':argv,'exit_code':r.returncode,'seconds':time.monotonic()-before}
        except subprocess.TimeoutExpired:
            result={'step':name,'argv':argv,'exit_code':None,'timeout':True,'seconds':time.monotonic()-before}
    STEPS.append(result);store('steps.json',STEPS)
    print(json.dumps(result),flush=True)
    if result['exit_code']!=0:raise RuntimeError(name+' did not pass')

def main():
    if sys.version_info[:2]!=(3,12) or platform.machine()!='x86_64':
        raise RuntimeError('exact CPU CPython 3.12 x86_64 target required')
    if ROOT.exists():raise RuntimeError('private target already exists; inspect original durable job instead of rerunning')
    capsule=json.load(sys.stdin)
    ROOT.mkdir(mode=0o700)
    for sub in ['evidence','source','home','tmp','hf']:(ROOT/sub).mkdir()
    for name,entry in capsule['files'].items():
        if name.startswith('/') or '..' in Path(name).parts:raise RuntimeError('unsafe source member')
        data=base64.b64decode(entry['base64'],validate=True)
        if hashlib.sha256(data).hexdigest()!=entry['sha256']:raise RuntimeError('source capsule hash mismatch')
        path=ROOT/'source'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    receipt={k:v for k,v in capsule.items() if k!='files'}
    receipt.update(files={k:{'sha256':v['sha256'],'bytes':len(base64.b64decode(v['base64']))} for k,v in capsule['files'].items()},
                   python=sys.version,executable=sys.executable,platform=platform.platform(),
                   scope='original-seven-tiny-controls-plus-two-normal-dependency-controls-no-pretrained-model',
                   qualifications=False)
    store('source-capsule-receipt.json',receipt)
    env=os.environ.copy()
    for key in ['PYTHONPATH','PYTHONHOME','PIP_INDEX_URL','PIP_EXTRA_INDEX_URL','PIP_TARGET','PIP_PREFIX']:
        env.pop(key,None)
    env.update(PYTHONNOUSERSITE='1',PIP_CONFIG_FILE=os.devnull,PIP_NO_CACHE_DIR='1',
               HF_HOME=str(ROOT/'hf'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_DATASETS_OFFLINE='1',
               OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',
               TOKENIZERS_PARALLELISM='false',TMPDIR=str(ROOT/'tmp'),
               TRNM_ACTUAL_DECODER_TENSOR_TESTS='1')
    try:
        run('venv-create',[sys.executable,'-m','venv','--without-pip',str(ROOT/'venv')],env,60)
        py=str(ROOT/'venv/bin/python')
        # Explicit private installer adaptation. It is not a claim about the
        # inaccessible child failure in Kaggle request 01.
        bootstrap = dict(version='26.3', bytes=1950951,
            sha256='f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13',
            url='https://files.pythonhosted.org/packages/07/25/ee8c38ae72d66b844ce8eb9711ba905dba21ca1a8a0c960057c41cd23337/pip-26.3-py3-none-any.whl')
        before=time.monotonic()
        with urllib.request.urlopen(bootstrap['url'], timeout=30) as response:
            payload=response.read(bootstrap['bytes']+1)
        if len(payload)!=bootstrap['bytes'] or hashlib.sha256(payload).hexdigest()!=bootstrap['sha256']:
            raise RuntimeError('pinned pip bootstrap payload mismatch')
        wheel=ROOT/'pip-26.3-py3-none-any.whl';wheel.write_bytes(payload)
        store('bootstrap-payload.json',dict(bootstrap,payload_hash_verified=True,download_seconds=time.monotonic()-before))
        requirement=ROOT/'pip-bootstrap-requirements.txt'
        requirement.write_text('pip @ '+wheel.as_uri()+' --hash=sha256:'+bootstrap['sha256']+'\n')
        bootstrap_code='import sys,runpy;sys.path.insert(0,sys.argv.pop(1));runpy.run_module("pip",run_name="__main__")'
        run('pip-bootstrap',[py,'-I','-c',bootstrap_code,str(wheel),'--isolated','install',
            '--disable-pip-version-check','--no-index','--no-deps','--only-binary=:all:',
            '--require-hashes','--report',str(ROOT/'evidence/bootstrap-install-report.json'),
            '-r',str(requirement)],env,60)
        run('pip-bootstrap-version',[py,'-I','-c',
            'import importlib.metadata as m;v=m.version("pip");print(v);assert v=="26.3"'],env,15)
        run('pip-install',[py,'-m','pip','--isolated','install','--disable-pip-version-check',
            '--index-url','https://pypi.org/simple','--only-binary=:all:','--require-hashes','--no-cache-dir',
            '--report',str(ROOT/'evidence/install-report.json'),
            '-r',str(ROOT/'source/scripts/ci/model-runtime-cpu-requirements.txt')],env,420)
        run('pip-check',[py,'-m','pip','--isolated','check'],env,30)
        version_code=('import importlib.metadata as m,json,sys,torch;'
            'expected=json.loads(sys.argv[1]);actual={n:m.version(n) for n in expected};'
            'print(json.dumps({"expected":expected,"actual":actual,"torch_cuda":torch.version.cuda,"torch_hip":torch.version.hip},sort_keys=True));'
            'assert actual==expected;assert torch.version.cuda is None and torch.version.hip is None')
        run('exact-versions',[py,'-c',version_code,json.dumps(capsule['expected_versions'])],env,30)
        test_code='''import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/"scripts"))
names=["test_llm_base_material_torch.ActualBaseMaterialTests","test_filelock442_model_compat.ModelDependencyCompatibility"]
suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(n) for n in names)
result=unittest.TextTestRunner(verbosity=2).run(suite)
receipt={"tests_run":result.testsRun,"expected_original":7,"expected_additional":2,"failures":len(result.failures),"errors":len(result.errors),"skipped":len(result.skipped),"was_successful":result.wasSuccessful(),"qualification":False}
Path(sys.argv[1]).write_text(json.dumps(receipt,indent=2)+"\\n")
print(json.dumps(receipt),flush=True)
sys.exit(0 if result.wasSuccessful() and result.testsRun==9 and not result.skipped else 1)
'''
        run('model-compatibility-tests',[py,'-c',test_code,str(ROOT/'evidence/tests-summary.json')],env,120)
        status='PASS'
    except Exception as error:
        status='FAIL';store('failure.json',{'type':type(error).__name__,'message':str(error)})
    usage=shutil.disk_usage(ROOT)
    size=sum(p.stat().st_size for p in ROOT.rglob('*') if p.is_file() and not p.is_symlink())
    summary={'status':status,'elapsed_seconds':time.monotonic()-START,'bytes_in_private_target':size,
             'disk_budget_bytes':2*1024**3,'within_disk_budget':size<=2*1024**3,
             'free_bytes_after':usage.free,'steps':STEPS,'scope':receipt['scope'],
             'qualifications':False,'original_campaign_executed':False,'pretrained_weights_downloaded':False}
    store('run-summary.json',summary);print(json.dumps(summary),flush=True)
    return 0 if status=='PASS' and summary['within_disk_budget'] else 1

if __name__=='__main__':sys.exit(main())
