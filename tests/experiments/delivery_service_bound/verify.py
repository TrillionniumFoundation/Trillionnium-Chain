"""Offline accounting with optional checks against the trusted public source and local replay."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from bridge import cases, encode, example, identity, trace, upstream
from model import (ROOT,SOURCE,SPACING,SKEW,LEAD_US,LAGS,PPM,PATH_US,SIZES,all_windows,
                   assumptions,clock_delay,finite_check,matrix,project,require,stages)


def check_reports(data):
    joint=data['joint']
    require((joint['validation'],joint['check_exit'],joint['require_qualified_exit'])==('PASS',0,3)
            and joint['qualification']=='HOLD_NO_GO' and joint['unknowns']==18 and
            len(set(joint['open_obligations']))==13 and 'complete-delivery' in joint['open_obligations'],
            'joint source gate')
    require(joint['contract_sha256']==SOURCE['files']['config/pon/joint-consensus-qualification-v1.json']['sha256'],
            'gate digest')
    require(data['dynamic_check_exit']==0 and data['require_native_qualification_exit_for_example']==2,
            'participation gate')
    runs=data['finite_traces']
    windows=cases()
    require(len(windows)==len(runs)==30,'case count')
    for w,row in zip(windows,runs):
        doc=trace(w)
        digest=hashlib.sha256(json.dumps(doc,separators=(',',':'),sort_keys=True).encode()).hexdigest()
        require(row['case']==identity(w) and row['input_sha256']==digest,'declared input')
        require(row['declared_contract_holds'] is True and row['qualification']=='HOLD_NO_GO','gate hold')
        length=w['delta_us']+w['gamma_us']
        # Independently count the strict inequality at every release.
        last=0
        startup=paced=unpaced=0
        for i in range(1,17):
            t=i*SPACING
            if t<=length: startup+=1
            elif t-last>length:
                paced+=1
                last=t
            else: unpaced+=1
        require((row['startup'],row['paced'],row['unpaced'])==(startup,paced,unpaced),'partition')


def report():
    data=json.loads((ROOT/'upstream.json').read_text())
    check_reports(data)
    require((ROOT/'example.json').read_bytes()==encode(trace(example())),'example trace')
    require((ROOT/'matrix.csv').read_text()==matrix(),'matrix')
    rows=stages()
    ws=all_windows()
    return {
        'scope':'conditional FIFO service and finite declared events',
        'base_commit':SOURCE['commit'],'native_parameters_remaining_unknown':data['joint']['unknowns'],
        'native_obligations_closed':[], 'qualification':'HOLD_NO_GO','production_activation':False,
        'observed_replay_rows':len(rows),'derived_scenarios_by_batch':{
            str(b):assumptions([r for r in rows if r['batch']==b]) for b in SIZES},
        'assumed_profile':{'spacing_us':SPACING,'propagation_and_lookup_us':PATH_US,
            'relative_rate_shortfall_ppm':PPM,'producer_max_timestamp_lead_us':LEAD_US,
            'receiver_lag_us':list(LAGS),'future_skew_cap_us':SKEW,
            'clock_wait_us':[clock_delay(LEAD_US,lag,SKEW,PPM) for lag in LAGS]},
        'matrix':{'cases':len(ws),'no_uniform_bound':sum(w['delta_us'] is None for w in ws),
            'positive_strict_margin':sum((w['strict_gap_us'] or 0)>0 for w in ws)},
        'declared_unit_score_pacer_counts':{str(k):v for k,v in
            Counter(r['paced'] for r in data['finite_traces']).items()},
        'finite_tests':finite_check(),
    }


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--replay':
        require(project(Path(sys.argv[2]))==(ROOT/'stages.csv').read_text(),'projection')
        print('PASS. Five prior replay files and 320 row projections matched.')
    elif len(sys.argv)==3 and sys.argv[1]=='--source':
        require(encode(upstream(Path(sys.argv[2])))==(ROOT/'upstream.json').read_bytes(),'upstream reports')
        print('PASS. Original source gates, 30 traces and both qualification refusals matched.')
    elif len(sys.argv)==1:
        require(encode(report())==(ROOT/'summary.json').read_bytes(),'frozen report')
        print('PASS. Algebraic paths, schedules, observed inputs and finite model reconciled.')
    else:
        raise SystemExit('verify.py [--replay PRIOR_REPLAY_DIR | --source TRUSTED_PUBLIC_SOURCE_ROOT]')
