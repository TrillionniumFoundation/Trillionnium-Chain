"""Independent exact integer, split, calibration, and step-count checks."""
from prepare import HERE,require,load,Path,json,sys,digest
from collections import Counter
from fractions import Fraction
from itertools import combinations
import numpy as np

PARTS=['train','calibration','evaluation_a','evaluation_b','consumer']
def deterministic(value):
    if isinstance(value,list): return [deterministic(x) for x in value]
    if type(value) is dict: return {k:deterministic(v) for k,v in value.items() if k not in ('duration_seconds','end_to_end_seconds')}
    return value
def frozen_view(folder):
    doc={}
    for p in folder.iterdir():
        b=p.read_bytes()
        if p.name.endswith('-result.json') or p.name.startswith('node-') or p.name=='report.json':
            b=json.dumps(deterministic(load(p)),sort_keys=True,separators=(',',':')).encode()
        doc[p.name]=digest(b)
    return doc
def measure(rows,m,control):
    routed=Counter(); changes=Counter(); by_file=Counter();support=Counter()
    output=[]; reference=[]; ties=0
    for row in rows:
        y=row['label']; x=row['x']; f=row['file']
        def dot(w): return sum(a*b for a,b in zip(x,w,strict=True))
        rank=[dot(w) for w in m['router']]
        idx=rank.index(max(rank)); ties+=rank.count(max(rank))>1
        routed[idx]+=1
        logits=[dot(w)+dot(t) for w,t in zip(m['base'],m['deltas'][idx],strict=True)]
        ctrl=[dot(w) for w in control]
        a=logits.index(max(logits)); b=ctrl.index(max(ctrl))
        output.append(a); reference.append(b)
        d=int(a==y)-int(b==y)
        by_file[f]+=d;support[f]+=1
        changes[d]+=1
    macro=sum((Fraction(by_file[f],n) for f,n in support.items()),Fraction(0))/len(support)
    return output,reference,dict(n=len(rows),routers=[routed[i] for i in range(3)],router_ties=ties,
        gains=changes[1],losses=changes[-1],file_wins=sum(v>0 for v in by_file.values()),
        file_losses=sum(v<0 for v in by_file.values()),equal_file_delta=str(macro),raw_delta=changes[1]-changes[-1])
def inspect(owner,stage):
    from model_contract import load_model_bytes,infer
    from evaluation_bundle import predict_rows,verify_bundle,freeze_bundle,artifact_id,partition_manifest
    from evaluation import assess
    runs=[stage/key for key in ('run-17','run-71','owner')]
    view=frozen_view(runs[0])
    require(all(frozen_view(q)==view for q in runs),'deterministic payloads')
    require(all(len(set((q/name).read_bytes() for q in runs))==1 for name in
          ['base.json','model.json','evaluation-bundle.json','model-work.bin']+[s+'.json' for s in PARTS]),'exact byte identity')
    run=runs[0]; report=load(run/'report.json')
    candidate=load_model_bytes((run/'model.json').read_bytes())
    raw=(run/'evaluation-bundle.json').read_bytes()
    bundle=verify_bundle(raw,report['evaluation_bundle'])
    require(bundle['candidate']==candidate and report['source']==load(HERE/'PROTOCOL.json')['source'])
    require(not any(report[k] for k in ['future_time_window_observed','private_data_used','production_activation','ordinary_hepta_product_entry','independent_operators']))
    require(report['evaluation_partitions_previously_observed_in_exploration'])
    parts={k:load(run/(k+'.json')) for k in PARTS}
    for k,rows in parts.items():
        require(bundle['partitions'][k]==partition_manifest(rows))
        require(all(row['split']==k for row in rows))
    for role in PARTS[:2]:
        require((stage/'independent'/(role+'.json')).read_bytes()==(run/(role+'.json')).read_bytes())
    intersections={}
    for s,t in combinations(PARTS,2):
        def same(key):
            def values(k): return {tuple(row[key]) if key=='x' else row[key] for row in parts[k]}
            return len(values(s)&values(t))
        require([same(key) for key in ['id','file','source_content_sha256']]==[0,0,0],'partition isolation')
        intersections[s+'__'+t]=same('x')
    ref=load(stage/'independent.json')
    for k in ['base','router','deltas']:require(candidate[k]==ref['weights'][k],k)
    require(candidate['base']==load(run/'base.json'))
    require(bundle['controls']['pooled']['base']==ref['weights']['pooled'])
    for name,model in bundle['controls'].items():
        require(bundle['control_artifacts'][name]==artifact_id(model))
        require(all(all(n==0 for n in row) for row in model['router']))
        eq=np.array(model['base'])+np.array(model['deltas'])
        require((eq==np.array(ref['control_weights'][name])).all(),'control '+name)
        num,den=map(int,bundle['control_macro_scores'][name])
        require(Fraction(num,den)==Fraction(ref['info']['equal_file_control_scores'][name]))
    chosen=bundle['selected']
    require(chosen==ref['info']['selected']==report['strong_reference'])
    negative=False
    try:
        freeze_bundle(source_commit=report['source'],round_number=1,parent_release=bundle['parent_release'],
                 current=bundle['controls']['current'],candidate=candidate,controls=bundle['controls'],
                 partitions={**parts,'calibration':parts['train']})
    except ValueError as e:
        require(str(e)=='PARTITION_OVERLAP',str(e)); negative=True
    require(negative,'original repeated-partition rejection')
    steps=load(stage/'owner.trace')
    require(len(steps)==4)
    for i in range(3):
        name='node-'+str(i)
        require(deterministic(load(stage/(name+'.json')))==deterministic(load(run/(name+'.json'))))
        require(load(run/(name+'.json'))['delta']==candidate['deltas'][i])
        steps+=load(stage/(name+'.trace'))
    order=['base','router','pooled','pooled','node_0','node_1','node_2']
    for log,k in zip(steps,order,strict=True):
        ref_t=ref['info']['trace'][k]
        require(log['executed']==log['requested']==ref_t['step'] and log['classes']==ref_t['classes'] and log['examples']==ref_t['n'],k)
    totals={k:sum(a['executed']*(a['examples'] if k=='sample_steps' else 1) for a in steps) for k in ['updates','sample_steps']}
    cross={}
    for s in PARTS[2:]:
        results=report['results'][s]; rows=parts[s]; target=results['whole_gain']
        pred,base,stat=measure(rows,candidate,ref['control_weights'][chosen])
        require(pred==results['predictions']==predict_rows(candidate,rows))
        require(base==predict_rows(bundle['controls'][chosen],rows))
        nfiles=len(set(row['file'] for row in rows))
        require(target['clusters']==nfiles and target['wins']==stat['file_wins'] and target['losses']==stat['file_losses'])
        require(Fraction(target['mean_gain_numerator'],target['mean_gain_denominator'])==Fraction(stat['equal_file_delta']))
        require(not target['public_reward_eligible'] and not results['independent_administration'])
        # Logical upper control only, using perfect/all-wrong predictions. Never committed as real observations.
        ideal=assess(rows,[r['label'] for r in rows],[(r['label']+1)%3 for r in rows])
        require(nfiles<bundle['policy']['minimum_clusters'] and not ideal['cluster_gate'] and ideal['wins']==nfiles)
        require(not target['cluster_gate'] and target['exploratory_score']==0)
        cross[s]=dict(**stat,composed_correct=results['composed_correct'],controls=results['control_correct'],files=nfiles,
          perfect_comparator_bound_passes=ideal['cluster_gate'],score=target['exploratory_score'],group_gate=target['cluster_gate'])
    # Independent inference process receipts also contain predictions. These already matched exact arithmetic.
    return dict(sources=load(stage/'sources.json'),inputs=report['task_counts'],files=report['file_counts'],
       selected=chosen,candidate_sha256=view['model.json'],model_bytes=(run/'model.json').stat().st_size,
       candidate_artifact=bundle['candidate_artifact'],evaluation_bundle_sha256=view['evaluation-bundle.json'],
       lifetime_exploratory=True,public_reward=False,training_repeated=True,
       integer_coordinates_recomputed=5*3*257,pooled_coordinates_recomputed=3*257,trace=order,
       training_totals=totals,trace_worker_scope='Three traced direct training replays plus traced parent run; child calls compared by exact artifact.',
       repeated_payloads=view,independent=ref['info'],partitions_disjoint=['id','file','source_content_sha256'],
       overlaps_of_encoded_features=intersections,repeated_partition_error='PARTITION_OVERLAP',observations=cross)
if __name__=='__main__':
    repo,stage=map(lambda p:Path(p).resolve(),sys.argv[1:])
    sys.path.insert(0,str(repo/'formal/pon-nakamoto-v1/experiments'))
    import model_loop
    print(json.dumps(inspect(model_loop,stage),indent=2,sort_keys=True))
