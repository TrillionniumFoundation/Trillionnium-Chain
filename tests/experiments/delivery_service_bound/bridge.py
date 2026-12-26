"""Render declared-service events and reproduce the original offline qualification boundaries."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from model import ROOT, SOURCE, SPACING, PATH_US, all_windows, require, simulate

DYNAMIC='formal/pon-nakamoto-v1/dynamic_participation_v1.py'
QUAL='formal/pon-nakamoto-v1/joint_consensus_qualification.py'


def encode(obj):
    return (json.dumps(obj,indent=2,sort_keys=True)+'\n').encode()


def trace(w):
    require(w['burst']==1 and w['delta_us'] is not None,'regular finite-bound cases only')
    g,d=w['gamma_us'],w['delta_us']
    require(0<g<SPACING,'producer must bind after prior release')
    train=[(i*SPACING,w['x_us'],w['y_us'],PATH_US,w['clock_wait_us']) for i in range(1,17)]
    finished=simulate(train)
    events=[]
    for i,((t,*_),done) in enumerate(zip(train,finished),1):
        require(done-t<=d,'declared service deadline')
        name=f'h{i}'
        events.extend([
            dict(time=t-g,kind='bind',task=name,node='producer',generation=1,parent_score=i,resource_units=1),
            dict(time=t,kind='ready',task=name,weight=1,provider_available=True,resource_units=0),
            dict(time=t,kind='view',node='producer',generation=1,view_score=i+1),
            dict(time=done,kind='view',node='follower',generation=1,view_score=i+1),
        ])
    events.sort(key=lambda r:r['time'])
    for seq,row in enumerate(events,1): row['seq']=seq
    return {
        'schema':'pon-dynamic-participation-v1','source_commit':SOURCE['commit'],
        'clock_domain':'declared_model_ticks',
        'window':{'start':0,'end':16*SPACING+d,'complete_events_as_declared':True},
        'bounds':{'delta_pub':d,'gamma':g,'maximum_weight':1},
        'initial':{'reference_score':1,'active':[
            {'node':n,'generation':1,'view_score':1} for n in ('producer','follower')],
            'carry_in_tasks':[],'resource_units':0},
        'events':events,
    }


def cases():
    return [w for w in all_windows() if w['burst']==1 and w['delta_us'] is not None]


def identity(w):
    return f"{w['batch']}-{w['rate_bps']}-{w['lag_us']}"


def example():
    return next(w for w in cases() if identity(w)=='256-128000-250000')


def source_checks(base):
    for name,pin in SOURCE['files'].items():
        data=(base/name).read_bytes()
        require(hashlib.sha256(data).hexdigest()==pin['sha256'] and
                hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==pin['git_blob'],name)
    cfg=json.loads((base/'config/pon/devnet-v1.json').read_bytes())
    require(all(cfg[k]==v for k,v in SOURCE['observed_limits'].items()),'devnet limits')
    require(cfg['not_mainnet'] is True,'devnet scope')


def run(base,program,flags,rc):
    proc=subprocess.run([sys.executable,'-B',base/program,*flags],cwd=base,check=False,
                        capture_output=True,timeout=60)
    require(proc.returncode==rc and not proc.stderr,'upstream exit '+str(proc.returncode))
    return json.loads(proc.stdout)


def check_declared(w,r):
    doc=trace(w)
    canonical=json.dumps(doc,separators=(',',':'),sort_keys=True).encode()
    require(r['input_sha256']==hashlib.sha256(canonical).hexdigest(),'trace binding')
    require(r['finite_trace_well_formed'] and r['declared_contract_holds'] and
            r['credit_partition_exact'] and r['events_checked']==64 and not r['unknowns'] and
            not r['violations'] and not r['uncompleted_tasks'],'declared contract')
    require(r['qualification']=='HOLD_NO_GO' and r['production_activation'] is False and
            r['native_common_prefix_qualified'] is False and r['native_chain_growth_qualified'] is False and
            r['native_chain_quality_qualified'] is False and r['native_six_successor_risk_bound'] is None
            and r['physical_resource_cost_authenticated'] is False,'upstream hold')
    length=w['gamma_us']+w['delta_us']
    # The first eligible event must be strictly beyond the startup length.
    stride=length//SPACING+1
    paced=16//stride
    require(r['paced_progress_credit']==len(r['floor_updates'])==paced and
            r['total_ready_credit']==16 and r['final_score_floor']==1+paced and
            r['startup_honest_credit_debt']==min(16,stride-1),'pacer accounting')
    return {'case':identity(w),'input_sha256':r['input_sha256'],'declared_contract_holds':True,
            'paced':paced,'startup':r['startup_honest_credit_debt'],
            'unpaced':r['eligible_unpaced_credit'],'qualification':r['qualification']}


def validate_joint(r):
    require(r['contract_validation']=='PASS' and r['qualification']=='HOLD_NO_GO' and
            r['production_activation'] is False and r['execution_authority'] is False and
            r['finalized'] is False and r['security_probability_calibrated'] is False,'qualification')
    unknown=r['unknown_parameters']
    require(r['unknown_parameter_count']==18 and sum(map(len,unknown.values()))==18 and
            all(v is None for items in unknown.values() for v in items.values()),'unknowns')
    require(len(r['open_obligations'])==13 and 'complete-delivery' in r['open_obligations'],'obligations')
    require(all(sorted(unknown[g])==expected for g,expected in SOURCE['unknowns'].items()),'field names')
    for field in ('actual_lifetime_failure_bound','chain_growth_failure_bound','common_prefix_failure_bound',
                  'chain_quality_failure_bound','six_confirmations_failure_bound'):
        require(r[field] is None,'unsupported bound')
    return {'unknowns':18,'open_obligations':r['open_obligations'],'qualification':r['qualification'],
            'validation':r['contract_validation'],'contract_sha256':r['contract_sha256'],
            'check_exit':0,'require_qualified_exit':3}


def upstream(base):
    base=base.resolve(strict=True)
    source_checks(base)
    info=run(base,QUAL,['--check'],0)
    refused=run(base,QUAL,['--require-qualified'],3)
    require(refused.pop('qualification_request')=='REFUSED_UNPROVED_JOINT_CONSENSUS' and
            refused==info,'qualification refusal')
    joint=validate_joint(info)
    results=[]
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'declared-trace.json'
        for w in cases():
            path.write_bytes(encode(trace(w)))
            report=run(base,DYNAMIC,['--check',path],0)
            results.append(check_declared(w,report))
            if identity(w)=='256-128000-250000':
                negative=run(base,DYNAMIC,['--check',path,'--require-native-qualification'],2)
                require(negative==report,'native refusal')
    return {'joint':joint,'finite_traces':results,'dynamic_check_exit':0,
            'require_native_qualification_exit_for_example':2}


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('bridge.py TRUSTED_PUBLIC_SOURCE_ROOT')
    sys.stdout.buffer.write(encode(upstream(Path(sys.argv[1]))))
