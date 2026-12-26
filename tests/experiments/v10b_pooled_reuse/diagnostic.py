"""Untimed diagnostic. Trace optimizer calls and compare each arm to an independent fit."""
from compare import HERE, prepare, sha, read, encode, need, spec, filtered, EXPECTED
import os, sys, runpy, json, subprocess, argparse, tempfile, shutil
from pathlib import Path
from fractions import Fraction

FIT='8f4d6702c2704b0bedf223b837afc661e254c49beb48477566602614daa277ea'
PROGRAMS={'A':spec()['code_sha256'],'B':'e576ef0c8963b09b0d4e6f06a87271402d8107f3e4cba7d1ecdedde6f0a055a1'}

def trace_entry(program, receipt, args):
    import numpy as np
    path=Path(program)
    need(sha(path.read_bytes()) in PROGRAMS.values() and 'w-=0.3*gradient' in path.read_text().splitlines()[62])
    records=[]
    def digest(a):
        t=np.asarray(a,dtype='<f8')
        return sha(encode(t.shape)+t.tobytes(order='C')) if a is not None else None
    def trace(frame,kind,arg):
        if frame.f_code.co_filename!=str(path) or frame.f_code.co_name!='train':
            return None
        if kind=='call':
            d=frame.f_locals
            fingerprint=sha(encode({k:digest(d[k]) for k in ('x','y','initial','weight')}))
            records.append(dict(inputs=fingerprint,n=len(d['y']),requested=d['steps'],actual=0))
        if kind=='line' and frame.f_lineno==63:records[-1]['actual']+=1
        if kind=='return':
            need(records[-1]['requested']==records[-1]['actual'])
            quantized=np.rint(arg*1024).clip(-32767,32767).astype('<i8')
            records[-1]['quantized']=sha(quantized.tobytes(order='C'))
        return trace
    sys.argv=[str(path),*args]
    sys.settrace(trace)
    try:runpy.run_path(str(path),run_name='__main__')
    finally:sys.settrace(None)
    with Path(receipt).open('xb') as stream:stream.write(encode(records))

def run_checked(cmd,folder,env):
    p=subprocess.run(cmd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                     timeout=90,env=env,cwd=folder)
    need(not p.stderr)
    return p.stdout

def diagnostic(repo,tmp):
    import numpy as np
    programs,formal=prepare(repo,tmp)
    ref=read(HERE/'reference.json')
    need(sha(encode(ref['repeated_payloads']))==EXPECTED)
    for f,h in ref['sources']['source_sha256'].items():need(sha((repo/f).read_bytes())==h)
    need({k:sha(p.read_bytes()) for k,p in programs.items()}==PROGRAMS)
    env=dict(os.environ,PYTHONHASHSEED='7341',
        PYTHONPATH=os.pathsep.join([str(formal),os.environ.get('PYTHONPATH','')]))
    fit=HERE/'reference_fit.py'
    need(sha(fit.read_bytes())==FIT)
    out={}
    for arm,script in programs.items():
        folder=tmp/arm
        d=folder/'run'
        def invoke(label,args):
            receipt=folder/(label+'-trace.json')
            run_checked([sys.executable,'-B',str(Path(__file__).resolve()),'--trace',
                   str(script),str(receipt),*map(str,args)],folder,env)
            return read(receipt)
        owner=invoke('owner',['--mode','run','--source',spec()['source'],'--out',d])
        expected=ref['repeated_payloads']
        need(set(f.name for f in d.iterdir())==set(expected))
        for name,h in expected.items():
            f=d/name
            normal=name.startswith('node-') or name.endswith('-result.json') or name=='report.json'
            need(sha(encode(filtered(read(f))) if normal else f.read_bytes())==h)
        # Explicitly replay each otherwise untraced worker with the same arguments and compare its receipt.
        workers=[]
        for i in range(3):
            name='node-'+str(i)
            p=folder/(name+'.json')
            records=invoke(name,['--mode','train','--tasks',d/'train.json','--base',d/'base.json',
                                 '--node',i,'--out',p])
            need(len(records)==1 and records[0]['n']==read(p)['rows'])
            need(filtered(read(p))==filtered(read(d/p.name)))
            workers.extend(records)
        # Independent implementation receives only train and calibration.
        sub=folder/'fit'
        sub.mkdir()
        for name in ['train.json','calibration.json']:shutil.copyfile(d/name,sub/name)
        computed=json.loads(run_checked([sys.executable,'-B',str(fit)],sub,dict(os.environ,PYTHONHASHSEED='7341')))
        model=read(d/'model.json')
        bundle=read(d/'evaluation-bundle.json')
        report=read(d/'report.json')
        results=report['results']
        for k in ['base','router','deltas']:need(model[k]==computed['weights'][k])
        need(computed['weights']['pooled']==bundle['controls']['pooled']['base'])
        need(computed['info']['selected']==bundle['selected']==report['strong_reference']=='mean_merge')
        need(not report['production_activation'] and not report['future_time_window_observed'])
        for name,c in bundle['controls'].items():
            need(not np.any(c['router']))
            need(np.all(np.array(c['base'])+np.array(c['deltas'])==np.array(computed['control_weights'][name])))
            need(Fraction(*map(int,bundle['control_macro_scores'][name]))==Fraction(computed['info']['equal_file_control_scores'][name]))
        counts={}
        for split,r in results.items():
            rows=read(d/(split+'.json'))
            # Python integer reduction with first-maximum ties.
            coeff=computed['weights']['pooled']
            def predict(row):
                return max(range(3),key=lambda i:sum(x*y for x,y in zip(coeff[i],row['x'],strict=True)))
            n=sum(predict(row)==row['label'] for row in rows)
            need(n==r['pooled_120_epoch_control_correct']==r['control_correct']['pooled'])
            need(not r['public_reward_eligible'] and not r['independent_administration'])
            counts[split]=dict(pooled=n,composed=r['composed_correct'],mean_merge=r['strong_reference_correct'],rows=len(rows))
        trace=computed['info']['trace']
        for r,name in zip(owner,['base','router','pooled']+(['pooled'] if arm=='A' else []),strict=True):
            need(r['quantized']==trace[name]['sha256_le_i64'] and r['n']==trace[name]['n'])
        all_calls=workers+owner
        out[arm]=dict(owner=owner,worker_replays=workers,step_count=sum(x['actual'] for x in all_calls),
              sample_steps=sum(x['n']*x['actual'] for x in all_calls),correct=counts,
              selected=bundle['selected'],matched_control_matrices=sorted(bundle['controls']),
              matched_candidate_integers=sum(np.size(computed['weights'][k]) for k in ['base','router','deltas']),
              matched_pooled_integers=np.size(computed['weights']['pooled']),
              independent_output_sha256=sha(encode(computed)))
    validate(out)
    return out

def validate(record):
    a,b=record['A'],record['B']
    need(a['owner'][-1]==a['owner'][-2])
    need(a['owner'][:-1]==b['owner'] and a['worker_replays']==b['worker_replays'])
    need(a['independent_output_sha256']==b['independent_output_sha256'] and a['correct']==b['correct'])
    for k,r in record.items():
        need(r['selected']=='mean_merge' and r['matched_candidate_integers']==3855 and r['matched_pooled_integers']==771)
        need(r['matched_control_matrices']==['best_single','current','mean_merge','pooled'])
        calls=r['owner']+r['worker_replays']
        need([c['n'] for c in calls]==[60,151,1057]+([1057] if k=='A' else [])+[630,494,624])
        need([c['actual'] for c in calls]==[8]+[120]*(len(calls)-1))
        need(all(c['requested']==c['actual'] for c in calls))
        need(sum(c['actual'] for c in calls)==r['step_count']==(728 if k=='A' else 608))
        need(sum(c['n']*c['actual'] for c in calls)==r['sample_steps']==(482040 if k=='A' else 355200))
    need(a['sample_steps']-b['sample_steps']==126840)

if __name__=='__main__':
    if sys.argv[1:2]==['--trace']:
        trace_entry(sys.argv[2],sys.argv[3],sys.argv[4:])
    else:
        p=argparse.ArgumentParser(description=__doc__)
        p.add_argument('--repo',type=Path,required=True)
        args=p.parse_args()
        with tempfile.TemporaryDirectory() as d:
            print(json.dumps(diagnostic(args.repo.resolve(strict=True),Path(d).resolve()),sort_keys=True,indent=2))
