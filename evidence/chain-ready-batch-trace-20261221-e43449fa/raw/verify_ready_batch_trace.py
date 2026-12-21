#!/usr/bin/env python3
"""One fixed local functional observation; no throughput improvement claim."""
import datetime, hashlib, json, os, socket, stat, subprocess
from pathlib import Path
ROOT=Path('/home/qian-qi/chain-p2p-batch-audit-e43449fa-20261221')
OUT=Path('/home/qian-qi/chain-p2p-batch-evidence-e43449fa-20261221')
TARGET=Path('/home/qian-qi/chain-p2p-batch-target-e43449fa')
BASE='1063f4d8a3a7fb0f45c2d086225c8dbdeafbecdc'
def run(args,**kw):return subprocess.run(args,cwd=ROOT,check=True,capture_output=True,**kw)
def sha(data):return hashlib.sha256(data).hexdigest()
def write(name,data):(OUT/name).write_text(json.dumps(data,indent=2)+'\n')
def source():
    files=[];absent=[]
    paths=run(['git','ls-files','-z']).stdout.split(b'\0')
    paths+=run(['git','ls-files','--others','--exclude-standard','-z']).stdout.split(b'\0')
    for raw in sorted(set(paths)-{b''}):
        name=os.fsdecode(raw);p=ROOT/name
        try:mode=p.lstat().st_mode
        except FileNotFoundError:absent.append(name);continue
        if stat.S_ISLNK(mode):data=os.fsencode(os.readlink(p))
        else:assert stat.S_ISREG(mode),name;data=p.read_bytes()
        files.append(dict(path=name,mode=mode,bytes=len(data),sha256=sha(data)))
    return dict(materialized_files=files,sparse_omitted_count=len(absent),
                sparse_omitted_paths_sha256=sha('\n'.join(absent).encode()),whole_repository_materialized=not absent)
assert run(['git','rev-parse','HEAD'],text=True).stdout.strip()==BASE
run(['bash','scripts/project-preflight.sh','--staged'])
run(['git','diff','--cached','--check'])
patch=run(['git','diff','HEAD','--binary','--no-ext-diff']).stdout
(OUT/'ready_batch_observer.patch').write_bytes(patch)
before=source();write('source-before-diagnostic.json',before)
command=['cargo','run','--manifest-path','trillionnium/Cargo.toml','--locked','-p','trnm-data-availability',
         '--features','normal-phase-observer','--example','parallel_throughput_observer','--','--matched-io-v2',
         '--ready-quantum-v1','64','--ready-batch-trace-v1','--single-condition-v1','8388608','parallel_2_w64','off']
start=datetime.datetime.now(datetime.timezone.utc).isoformat()
with (OUT/'diagnostic-native.stdout').open('wb') as out,(OUT/'diagnostic-native.stderr').open('wb') as err:
    proc=subprocess.run(command,cwd=ROOT,env=dict(os.environ,CARGO_TARGET_DIR=str(TARGET)),stdout=out,stderr=err)
after=source();write('source-after-diagnostic.json',after)
binary=TARGET/'debug/examples/parallel_throughput_observer'
receipt=dict(schema='independent-ready-batch-functional-diagnostic-v1',source_base=BASE,source_overlay=True,
    source_before_after_identical=before==after,patch_sha256=sha(patch),command=command,exit_code=proc.returncode,
    build_profile='dev unoptimized; functional diagnostics only, no throughput qualification',
    host=socket.gethostname(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
    started_utc=start,ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    binary_sha256=sha(binary.read_bytes()) if binary.exists() else None,
    rustc=run(['rustc','--version'],text=True).stdout.strip(),performance_improvement_claimed=False,issues=[])
write('diagnostic-receipt.json',receipt)
checks=0
def check(ok,message):
    global checks
    checks+=1
    if not ok:receipt['issues'].append(message)
check(proc.returncode==0,'original observer failed');check(before==after,'source drift')
lines=[json.loads(s) for s in (OUT/'diagnostic-native.stdout').read_text().splitlines()]
observations=[v['observation'] for v in lines if v.get('event')=='observation']
register=[v for v in lines if v.get('event')=='preregistered_limits']
check(len(observations)==3,'three repetitions absent');check(len(register)==1,'preregistration absent')
total_calls=total_members=total_ns=0;generations=[]
for i,row in enumerate(observations):
    trace=row['ready_batch_trace'];records=trace['records'];generations.append(trace['collector_generation'])
    check(row['status']=='PASS_LOCAL_OBSERVATION',f'row {i} original result')
    check(trace['schema']=='trnm-ready-batch-cas-publication-trace-v1',f'row {i} schema')
    check(trace['complete'] is True and trace['incomplete'] is False,f'row {i} incomplete')
    check(trace['process_id']>0 and trace['thread_id']>0,f'row {i} process identity')
    check(f'/repeat:{row["repeat"]}' in trace['operation_id'],f'row {i} operation identity')
    check(len(records)==trace['attempted_batches']==trace['retained_batches']==row['ready_batch_publication']['successful_batches'],f'row {i} batch counts')
    check(sum(r['member_count'] for r in records)==row['ready_batch_publication']['published_chunks'],f'row {i} member report')
    check(sum(r['payload_bytes'] for r in records)==row['payload_bytes'],f'row {i} byte report')
    previous=None;members=[]
    for j,r in enumerate(records):
        check(r['batch_id']==j+1 and r['outcome']=='returned_ok',f'row {i} batch {j} identity/result')
        check(r['manifest_id']==register[0]['manifest_id'],f'row {i} batch {j} manifest')
        check(r['session_operation_id']=='d6'*32,f'row {i} batch {j} session')
        check(1<=r['member_count']<=8 and len(r['member_digests'])==r['member_count'],f'row {i} batch {j} member identities')
        a,b,n=(int(r[k]) for k in ['start_monotonic_ns','end_monotonic_ns','wall_ns'])
        check(b>=a and b-a==n,f'row {i} batch {j} actual duration')
        check(previous is None or a>=previous,f'row {i} batch {j} ordering');previous=b
        members.extend(r['member_digests']);total_ns+=n
    check(len(members)==len(set(members)),f'row {i} duplicate fixture members')
    total_calls+=len(records);total_members+=len(members)
check(len(generations)==len(set(generations)),'collector identity reused')
finals=[v for v in lines if v.get('event')=='source_final']
check(len(finals)==2 and all(v['error'] is None for v in finals),'original final owners failed')
doc=ROOT/'docs/development/specs/pon/CELL_READY_BATCH_OBSERVATION_V1.md'
check((doc.parent/'../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md').resolve().is_file(),'new documentation link')
receipt.update(checks=checks,observations=len(observations),actual_batch_calls=total_calls,actual_batch_members=total_members,
               actual_batch_wall_ns=total_ns,result='PASS' if not receipt['issues'] else 'FAIL')
write('diagnostic-receipt.json',receipt);print(json.dumps(receipt,indent=2))
raise SystemExit(bool(receipt['issues']))
