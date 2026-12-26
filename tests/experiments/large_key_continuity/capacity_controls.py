#!/usr/bin/env python3
"""Run two original fee-layer boundary cases and one separate ignored ABBA measurement."""
from pathlib import Path
import argparse,json,subprocess,time,statistics
from observe import digest,PIN
NAMES=['continuity_v1::capacity_range_tests::'+s for s in ['ordinary_capacity_keeps_full_key_limit_and_profile_error_precedence','ordinary_capacity_range_work_does_not_visit_unrelated_state_rows','capacity_range_full_return_abba_observation']]
def analyze(text):
    results=[]
    for line in text.splitlines():
        if '"schema":"trnm-capacity-range-abba-v1"' not in line:continue
        data=json.loads(line[line.index('{'):])
        assert not data['public_service_qualified'] and not data['ordinary_legacy_task_profile_affected']
        assert data['liability_rows']==9
        samples=data['samples']
        assert len(samples)==48
        for i,s in enumerate(samples):
            assert (s['round'],s['slot'])==divmod(i,4)
            assert s['range']==(i%4 in (1,2)) and s['calls']==16 and s['all_results_equal']
        medians=[statistics.median(s['wall_ns']/16 for s in samples if s['range']==opt) for opt in (False,True)]
        results.append({'unrelated_accounts':data['unrelated_accounts'],'keys':data['state_keys'],'wall_ns_per_call_median_full':medians[0],'wall_ns_per_call_median_range':medians[1],'calls':len(samples)*16})
    assert [r['unrelated_accounts'] for r in results]==[0,64,1024,16384]
    return results
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('binary','package','reader','output'):p.add_argument(key,type=Path)
    a=p.parse_args()
    binary,package,reader,output=(v.resolve() for v in (a.binary,a.package,a.reader,a.output))
    output.mkdir(exist_ok=False)
    sha=digest(binary)
    events=[]
    for index,name in enumerate(NAMES,1):
        flags=[name,'--exact','--nocapture','--test-threads=1']+(['--ignored'] if index==3 else [])
        start=time.monotonic()
        result=subprocess.run([binary,*flags],cwd=package,text=True,capture_output=True)
        seconds=round(time.monotonic()-start,6)
        log=output/f'test-{index}.log'
        log.write_text(result.stdout+result.stderr)
        validated=subprocess.run(['python3',reader,log,'--test',name],text=True,capture_output=True)
        event={'source':PIN,'selector':name,'argv':['<binary>',*flags],'binary_sha256':sha,'native_exit':result.returncode,'reader_exit':validated.returncode,'log_sha256':digest(log),'wall_seconds':seconds,'default_ignored':index==3}
        assert result.returncode==validated.returncode==0 and json.loads(validated.stdout)['test']==name
        if index==3:event['abba']=analyze(log.read_text())
        events.append(event)
    assert digest(binary)==sha
    (output/'summary.json').write_text(json.dumps(events,indent=2)+'\n')
    print(json.dumps([e['native_exit'] for e in events]),events[-1]['abba'])
