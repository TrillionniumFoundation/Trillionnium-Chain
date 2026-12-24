import hashlib,json,os,pathlib,re,signal,subprocess,sys,time,traceback
root=pathlib.Path('/home/qq/trnm-chain-c70609a5/source')
out=pathlib.Path(os.environ['TRNM_WORKER_CAMPAIGN_OUTPUT'])
started=float(os.environ['TRNM_WORKER_CAMPAIGN_STARTED_MONOTONIC'])
limit=1200
env=dict(os.environ)
sys.path.insert(0,str(root))
from hia.tools import qualify
def capture_declared_sources():
    import importlib
    import stat
    from pathlib import Path as SourcePath
    global_inputs = qualify.sources()
    names = set(global_inputs)
    declarations = {}
    for module_file in sorted((root / 'hia/platform').glob('worker_*/contract.py')):
        module_name = 'hia.platform.' + module_file.parent.name + '.contract'
        module = importlib.import_module(module_name)
        for attribute in ('BUILD_INPUTS', 'ROOT_INPUTS', 'NATIVE_FILES', 'OWN_FILES'):
            values = getattr(module, attribute, ())
            if not isinstance(values, (tuple, list, set, frozenset)):
                raise ValueError('Unsupported declared input roster: ' + module_name + '.' + attribute)
            selected = []
            for value in values:
                if not isinstance(value, str):
                    raise ValueError('Non-string declared source: ' + module_name + '.' + attribute)
                if attribute == 'BUILD_INPUTS':
                    relative = value if value.startswith('hia/') else 'hia/' + value
                elif attribute == 'ROOT_INPUTS':
                    relative = value
                else:
                    relative = 'hia/platform/' + module_file.parent.name + '/' + value
                path = SourcePath(os.path.normpath(str(root / relative)))
                if not path.is_relative_to(root) or path.resolve(strict=True) != path:
                    raise ValueError('Aliased or escaping declared source: ' + relative)
                canonical = path.relative_to(root).as_posix()
                names.add(canonical)
                selected.append(canonical)
            if selected:
                declarations[module_name + '.' + attribute] = sorted(selected)
    from hia.platform.worker_journal_next_task import qualify as next_task
    from hia.platform.worker_journal_next_task.ordinary_consumers import EXTRA_SOURCES
    for label, values in (('worker_journal_next_task.source_paths', next_task.source_paths()),
                          ('worker_journal_next_task.public_consumers', EXTRA_SOURCES)):
        names.update(values)
        declarations[label] = sorted(values)
    result = {}
    for name in sorted(names):
        path = root / name
        if path.resolve(strict=True) != path:
            raise ValueError('Aliased source capture: ' + name)
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Nonregular source capture: ' + name)
        raw = path.read_bytes()
        after = path.lstat()
        signature = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if signature(info) != signature(after):
            raise ValueError('Source changed during capture: ' + name)
        result[name] = hashlib.sha256(raw).hexdigest()
    if any(result[name] != digest for name, digest in global_inputs.items()):
        raise ValueError('Global source identity changed during declared capture')
    return result, declarations

before=qualify.sources()
assert hashlib.sha256((out.parent/'general-worker-ubuntu2404-v5-admission-v2/source-inputs.json').read_bytes()).hexdigest()=='b1feda2503dbe0d4ebcdc639f471e2b88e857c41f07c5d5a840a34b6792a8150'
declared_before,declarations=capture_declared_sources()
assert declared_before==json.loads((out.parent/'general-worker-ubuntu2404-v5-admission-v2/declared-source-inputs.json').read_bytes())
assert hashlib.sha256((out.parent/'general-worker-ubuntu2404-v5-admission-v2/declared-source-inputs.json').read_bytes()).hexdigest()=='a1af18ab9352f77080f722d74febcacf95673a70aeea3420bf0332806789d59b'
assert before==json.loads((out.parent/'general-worker-ubuntu2404-v5-admission-v2/source-inputs.json').read_text()) and len(before)==4618
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
assert head=='f8c17a45ded6d562ef137066a989809ef8337c6a'
(out/'source-before.json').write_text(json.dumps(before,indent=2,sort_keys=True)+'\n')
(out/'declared-source-before.json').write_text(json.dumps(declared_before,indent=2,sort_keys=True)+'\n')
(out/'declared-source-rosters.json').write_text(json.dumps(declarations,indent=2,sort_keys=True)+'\n')
runtime={'libc':subprocess.check_output(['getconf','GNU_LIBC_VERSION'],text=True).strip(),'rustc':subprocess.check_output(['rustc','--version'],text=True).strip(),'python':sys.version,'image':os.environ['TRNM_WORKER_RUNTIME_IMAGE'],'uid':os.getuid()}
(out/'runtime.json').write_text(json.dumps(runtime,indent=2,sort_keys=True)+'\n')
workflow=(root/'.github/workflows/hia-native-migration.yml').read_text()
body=re.search(r'(?ms)^  native-components-general-worker:\n.*?(?=^  [a-z0-9_-]+:|\Z)',workflow)[0]
assert '    timeout-minutes: 20\n' in body
step=re.search(r'(?ms)^      - name: Execute every assigned native HIA and independent reference case\n.*?(?=^      - name:|\Z)',body)[0]
for key,suffix in re.findall(r'^          ([A-Z0-9_]+): \$\{\{ runner.temp \}\}/([^\n]+)$',step,re.M):
    env[key]=str(out/suffix)
env.update(RUNNER_TEMP=str(out),GITHUB_ENV=str(out/'github.env'),TMPDIR='/tmp')
new_evidence={'HIA_WORKER_JOURNAL_WRITE_EVIDENCE':'worker-journal-write','HIA_WORKER_JOURNAL_LOCK_EVIDENCE':'worker-journal-lock','HIA_WORKER_JOURNAL_NEXT_TASK_EVIDENCE':'worker-journal-next-task','HIA_WORKER_JOURNAL_NEXT_TASK_CONSUMERS_EVIDENCE':'worker-journal-next-task-consumers','TRNM_JOURNAL_VALUE_EVIDENCE':'worker-journal-value'}
for key,leaf in new_evidence.items():env[key]=str(out/'observations'/leaf)
assert len({env[key] for key in new_evidence})==5
(out/'evidence-env.json').write_text(json.dumps({key:env[key] for key in new_evidence},indent=2,sort_keys=True)+'\n')
(out/'github.env').write_text('')
(out/'hia-observations').mkdir(exist_ok=False)
(out/'observations').mkdir(exist_ok=False)
stages=[]
failure=None
def run(name,argv):
    remaining=limit-(time.monotonic()-started)
    if remaining<=0: raise TimeoutError('Unchanged 20-minute total budget exhausted before '+name)
    row={'name':name,'argv':argv,'remaining_seconds':remaining};stages.append(row)
    (out/'progress.json').write_text(json.dumps({'stage':name,'campaign_elapsed_seconds':time.monotonic()-started})+'\n')
    begin=time.monotonic();expired=False
    with (out/(name+'.stdout.raw')).open('wb') as so,(out/(name+'.stderr.raw')).open('wb') as se:
        p=subprocess.Popen(argv,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=so,stderr=se,start_new_session=True)
        try:p.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            expired=True
            try:os.killpg(p.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                p.wait()
    row.update(exit_code=p.returncode,timed_out=expired,elapsed_seconds=time.monotonic()-begin)
    for stream in ('stdout','stderr'):
        data=(out/(name+'.'+stream+'.raw')).read_bytes()
        row[stream]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    (out/'stages.json').write_text(json.dumps(stages,indent=2,sort_keys=True)+'\n')
    print(json.dumps(row),flush=True)
    if expired or p.returncode:raise RuntimeError(name+' failed; exact streams retained')
try:
    assert runtime['libc']=='glibc 2.39' and runtime['uid']==1000
    assert runtime['rustc']=='rustc 1.95.0 (59807616e 2026-04-14)'
    run('preflight',['bash','scripts/project-preflight.sh'])
    run('environment-admission',['python3','-B','-c',"import json,os; from pathlib import Path; from hia.tools.ml_dsa_original import check_environment; print(json.dumps(check_environment(Path.cwd(),dict(os.environ)),sort_keys=True))"])
    run('original-policies',['bash','scripts/ci/build_original_rust_component_policies.sh'])
    for line in (out/'github.env').read_text().splitlines():
        key,value=line.split('=',1);env[key]=value
    required=['TRNM_HIA_RUST_REFERENCE','TRNM_HIA_RUST_PROTOCOL_REFERENCE','TRNM_HIA_RUST_CHECKPOINT_REFERENCE','TRNM_HIA_RUST_CRYPTO_REFERENCE','TRNM_HIA_RUST_STATE_REFERENCE']
    assert all(key in env and pathlib.Path(env[key]).is_file() for key in required)
    run('general-worker',['python3','-B','hia/tools/qualify.py','--require-rust-oracle','--shard','general-worker','--output',str(out/'qualification.json')])
except BaseException as e:
    failure=repr(e);(out/'producer-failure.txt').write_text(traceback.format_exc())
after=qualify.sources()
declared_after,_=capture_declared_sources()
(out/'declared-source-after.json').write_text(json.dumps(declared_after,indent=2,sort_keys=True)+'\n')
end_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
(out/'source-after.json').write_text(json.dumps(after,indent=2,sort_keys=True)+'\n')
actual=json.loads((out/'qualification.json').read_text()) if (out/'qualification.json').is_file() else None
elapsed=time.monotonic()-started
report={'schema':'trnm.current-general-worker.runtime-profile.v1','status':'PASS' if failure is None and before==after and declared_before==declared_after and head==end_head and actual and actual.get('status')=='PASS' and elapsed<=limit else 'FAIL','head_before':head,'head_after':end_head,'source_count':len(before),'source_unchanged':before==after,'declared_source_count':len(declared_before),'declared_sources_unchanged':declared_before==declared_after,'failure':failure,'elapsed_seconds':elapsed,'campaign_budget_seconds':limit,'runtime':runtime,'stages':stages,'tests':None if actual is None else actual.get('tests'),'qualification_status':None if actual is None else actual.get('status'),'hosted_ci_executed':False,'compiler_bootstrap_reexecuted':False,'existing_pinned_compiler_used':True,'whole_chain_native':False,'current_host_glibc243_parity_claimed':False}
(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['stages','tests']},sort_keys=True),flush=True)
raise SystemExit(0 if report['status']=='PASS' else 1)
