"""Pinned public offline experiment. The checkout is only read."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
        GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='',GIT_OPTIONAL_LOCKS='0',GIT_NO_REPLACE_OBJECTS='1',PYTHONDONTWRITEBYTECODE='1')
from pathlib import Path
import argparse,subprocess,sys,json,resource,time,hashlib,statistics,platform

HERE=Path(__file__).resolve().parent
EXPECTED='a4f39700fd0123f708b2924346957ed0770edb4c64322a247b2927de4ca180be'
OLD="    train_rows=groups['train'];pooled=quantize(train([r['x']for r in train_rows],[r['label']for r in train_rows],120,base/SCALE))"
NEW="""    frozen_pooled=np.asarray(reference['controls']['pooled']['base'],dtype=np.int64)
    require(np.array_equal(frozen_pooled,pooled),'POOLED_RECEIPT_REPLAY')
    frozen_pooled.setflags(write=False)
    pooled=frozen_pooled"""
def need(ok,why='check failed'):
    if not ok:raise ValueError(why)
def sha(data):return hashlib.sha256(data).hexdigest()
def read(path):return json.loads(path.read_bytes())
def encode(obj):return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
def filtered(x):
    if type(x) is dict:return {k:filtered(v) for k,v in x.items() if k not in ('duration_seconds','end_to_end_seconds')}
    if type(x) is list:return [filtered(v) for v in x]
    return x
def spec():
    p=HERE/'PROTOCOL.json'
    need(sha(p.read_bytes())=='906caeca18858310df248aadb505ef6e03a14b455e01542858a2cb30e8a13527')
    return read(p)
def prepare(repo,where):
    plan=spec()
    need(subprocess.check_output(['git','-C',repo,'rev-parse','HEAD'],text=True).strip()==plan['source'])
    src=repo/plan['code']
    original=src.read_bytes()
    need(sha(original)==plan['code_sha256'] and original==subprocess.check_output(['git','-C',repo,'show',plan['source']+':'+plan['code']]))
    exact=original.decode()
    lines=exact.splitlines()
    need([i for i,x in enumerate(lines,1) if x==OLD]==[147,160])
    lines[159]=NEW
    variant=('\n'.join(lines)+'\n').encode()
    need(variant.replace(NEW.encode(),OLD.encode())==original)
    programs={}
    for arm,b in [('A',original),('B',variant)]:
        p=where/arm/'experiments/model_loop.py'
        p.parent.mkdir(parents=True)
        p.write_bytes(b)
        p.chmod(0o400)
        programs[arm]=p
    return programs,src.resolve().parents[1]
def resources():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime,r.ru_stime
def one(arm,seed,program,formal,folder,expected):
    folder.mkdir()
    out=folder/'record'
    cmd=[sys.executable,'-B',str(program),'--mode','run','--source',spec()['source'],'--out',str(out)]
    env=dict(os.environ,PYTHONHASHSEED=str(seed),PYTHONPATH=os.pathsep.join([str(formal),os.environ.get('PYTHONPATH','')]))
    with (folder/'stdout').open('xb') as o,(folder/'stderr').open('xb') as e:
        before=resources()
        start=time.perf_counter_ns()
        subprocess.run(cmd,stdout=o,stderr=e,timeout=90,check=True,env=env,cwd=folder)
        wall=time.perf_counter_ns()-start
        after=resources()
    need(not (folder/'stderr').read_bytes(),'worker diagnostics')
    user=round((after[0]-before[0])*1e6); system=round((after[1]-before[1])*1e6)
    report=read(out/'report.json')
    need(not report['production_activation'] and not report['future_time_window_observed'])
    need(report['strong_reference']=='mean_merge')
    durations={}; hashes={}; raw={}
    for path in sorted(out.iterdir()):
        b=path.read_bytes()
        raw[path.name]=sha(b)
        if path.name.startswith('node-') or path.name.endswith('-result.json') or path.name=='report.json':
            row=read(path)
            durations[path.name]=row['end_to_end_seconds' if path.name=='report.json' else 'duration_seconds']
            b=encode(filtered(row))
        hashes[path.name]=sha(b)
    need(hashes==expected,'deterministic outputs')
    std=read(folder/'stdout')
    del std['elapsed']
    return dict(arm=arm,seed=seed,user_us=user,system_us=system,cpu_us=user+system,wall_ns=wall,
                durations=durations,canonical_stdout_hash=sha(encode(filtered(std))),raw_file_root=sha(encode(raw)),
                normalized_file_root=sha(encode(hashes)),unchanged_files=sorted(p for p in hashes if hashes[p]==raw[p]))
def run(repo,where):
    plan=spec()
    where.mkdir(mode=0o700)
    programs,formal=prepare(repo,where)
    import numpy as np
    audit=HERE/'reference.json'
    ref=read(audit)
    expected=ref['repeated_payloads']
    need(sha(encode(expected))==EXPECTED)
    for path,h in ref['sources']['source_sha256'].items():
        need(sha((repo/path).read_bytes())==h,'source drift')
    test=[]
    for i,order in enumerate(['BA']+plan['order']):
        pair=[]
        for arm in order:
            row=one(arm,39103+i,programs[arm],formal,where/(str(i)+'-'+arm),expected)
            pair.append(row)
            with (where/'elapsed.jsonl').open('ab') as f:f.write(encode(row)+b'\n')
        test.append(pair)
    need(len({r['canonical_stdout_hash'] for pair in test for r in pair})==1)
    return dict(protocol_sha256=sha((HERE/'PROTOCOL.json').read_bytes()),source=plan['source'],
      python=platform.python_version(),numpy=np.__version__,openblas_threads=1,
      program_sha256={k:sha(p.read_bytes()) for k,p in programs.items()},
      artifact_sha256=expected['model.json'],bundle_sha256=expected['evaluation-bundle.json'],
      isolated_warmup=test[0],pairs=test[1:],scope='same public input and hardware; fresh processes, no independent efficacy or settlement')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    options=p.parse_args()
    results=run(options.repo.resolve(strict=True),options.output.resolve())
    print(json.dumps(results,sort_keys=True,indent=2))
