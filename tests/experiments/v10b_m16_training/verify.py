"""Offline receipt arithmetic. Optional controlled replay against an exact checkout."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='',GIT_OPTIONAL_LOCKS='0',GIT_NO_REPLACE_OBJECTS='1')
from prepare import HERE,load,digest,require,Path,subprocess,json
from fractions import Fraction
from collections import Counter
import tempfile,sys,argparse

def slots(ns):
    return [sum((n+9-j)//10 for n in ns) for j in (0,1,2)]

def capacity():
    n=(35,21,46)
    require(slots(n)==[12,11,11])
    for delta in range(78):
        for a in range(delta+1):
            for b in range(delta-a+1):
                if min(slots([n[0]+a,n[1]+b,n[2]+delta-a-b]))>=20:
                    require(delta==77)
                    require(slots([63,43,73])==[20]*3)
                    return delta
    raise ValueError('no capacity witness')

def verify():
    path=HERE/'checked.json'
    require(digest(path.read_bytes())=='4cf53bee9f7f3dc8ccaf4fcda27c4f6cdde4fe74c1bac3bd7a819adf30eed521')
    j=load(path)
    require(j['sources']['revision']==load(HERE/'PROTOCOL.json')['source'])
    require(j['candidate_sha256']==j['repeated_payloads']['model.json'])
    require(j['evaluation_bundle_sha256']==j['repeated_payloads']['evaluation-bundle.json'])
    require(j['model_bytes']==14002 and j['integer_coordinates_recomputed']==3855)
    require(sum(j['inputs'].values())==2020 and not any(j['overlaps_of_encoded_features'].values()))
    require(j['repeated_partition_error']=='PARTITION_OVERLAP' and not j['public_reward'])
    info=j['independent']; steps=info['trace']
    require(info['target_counts']==[77,51,23] and info['target_ties']==0)
    scores={k:Fraction(v) for k,v in info['equal_file_control_scores'].items()}
    require(max(scores,key=scores.get)==j['selected']=='mean_merge')
    require(sum(k['step'] for k in steps.values())==608)
    require(sum(k['step']*k['n'] for k in steps.values())==355200)
    require(sum(steps[k]['step']*steps[k]['n'] for k in j['trace'])==j['training_totals']['sample_steps']==482040)
    require(sum(steps[k]['step'] for k in j['trace'])==j['training_totals']['updates']==728)
    for name,t in steps.items():
        require(sum(t['classes'])==t['n'] and t['step']==(8 if name=='base' else 120))
        require(t['coefficients']==771 and 0<t['before']<=771 and 0<t['after']<=771)
        require(0<t['abs_max']<=32767 and t['at_limit']==0)
    for name,x in j['observations'].items():
        require(x['composed_correct']-x['controls']['mean_merge']==x['gains']-x['losses']==x['raw_delta']<0)
        require(Fraction(x['equal_file_delta'])<0 and sum(x['routers'])==x['n']==j['inputs'][name])
        require(x['files']==j['files'][name]<20 and not x['group_gate'] and x['score']==0)
        require(not x['perfect_comparator_bound_passes'])
    print('PASS arithmetic, 3,855 candidate and 771 pooled coordinates recorded, zero eligible panels; minimum additional slot-bearing files:',capacity())
    return j

def replay(repo,expected):
    from campaigns import execute
    from audit import inspect
    source=expected['sources']['revision']
    items=subprocess.check_output(['git','-C',repo,'ls-tree','-r','--name-only',source],text=True).splitlines()
    inventory=load(repo/'config/portability-inventory-v1.json')
    groups=Counter()
    for package in inventory['packages']:
        if package['module'] in ('M00','M04','M10'):
            groups[package['module']]+=sum(p.startswith(package['path']+'/src/') and p.endswith('.rs') and '/tests/' not in p and not p.endswith('/tests.rs') for p in items)
    require(groups==dict(M00=35,M04=21,M10=46))
    with tempfile.TemporaryDirectory(prefix='public-training-') as tmp:
        stage=Path(tmp)/'replay'
        owner=execute(repo,stage)
        result=inspect(owner,stage)
        require(result==expected,'replayed aggregate did not match the pinned report')
    print('PASS original replay, independent training and partition controls')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path)
    args=p.parse_args()
    j=verify()
    if args.repo:replay(args.repo.resolve(strict=True),j)
