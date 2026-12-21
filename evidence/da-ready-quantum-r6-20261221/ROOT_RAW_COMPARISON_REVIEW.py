"""Independently read every fixed Q1/Q64 native row; add no native runs.
Usage: python3 ROOT_RAW_COMPARISON_REVIEW.py EXPERIMENT_DIR OUTPUT_JSON
"""
import hashlib,itertools,json,math,statistics,sys
from pathlib import Path
root=Path(sys.argv[1]);output=Path(sys.argv[2])
names=['A1','B1','B2','A2'];expected_q={'A1':1,'A2':1,'B1':64,'B2':64}
conditions=list(itertools.product([8388608,33554432],['window_w64','parallel_1_w64','parallel_2_w64'],[False,True]))
expected={(p,m,b,r) for p,m,b in conditions for r in range(3)}
native={};by={};batch={};services={};last_end=0;failures=[]
sha=lambda b:hashlib.sha256(b).hexdigest()
for name in names:
 d=root/name;raw=(d/'native.stdout').read_bytes();s=json.loads((d/'summary.json').read_text())
 assert sha(raw)==s['raw_stdout_sha256']
 assert s['native_start_unix_ns']>last_end;last_end=s['native_end_unix_ns']
 assert (d/'identity-before.json').read_bytes()==(d/'identity-after.json').read_bytes()
 rows=[json.loads(line) for line in raw.decode().splitlines()]
 obs=[r['observation'] for r in rows if r.get('event')=='observation']
 assert len(rows)==42 and len(obs)==36
 indexed={(o['payload_bytes'],o['mode'],o['source_budget_on'],o['repeat']):o for o in obs}
 assert len(indexed)==36 and set(indexed)==expected
 finals=[r for r in rows if r.get('event')=='source_final'];assert len(finals)==4
 by[name]=indexed;batch[name]={'rows':0,'chunks':0,'batches':0,'multimember_observations':0,'largest':0}
 services[name]={'step_calls':0,'peer_service_rounds':0,'largest':0}
 for key,o in indexed.items():
  if o['status']!='PASS_LOCAL_OBSERVATION':
   failures.append({'invocation':name,'condition':key,'status':o['status'],'client_error':o.get('client_error')});continue
  assert o['complete_payload_verified'] is True
  calculated=o['payload_bytes']*1e9/(2**20*o['complete_transfer_wall_ns'])
  assert math.isclose(calculated,o['verified_goodput_mib_s'],rel_tol=1e-12)
  if o['mode']=='window_w64':
   assert o['service_quantum_applicable'] is False and o['service_quantum'] is None
   assert o['ready_batch_applicable'] is False and o['ready_batch_publication'] is None
   continue
  assert o['service_quantum_applicable'] is True and o['ready_batch_applicable'] is True
  v=o['service_quantum'];q=expected_q[name]
  assert v['complete'] is True and v['maximum_steps_per_peer_round']==q
  c,r,l=v['step_calls'],v['peer_service_rounds'],v['largest_peer_service_calls']
  assert all(type(n) is int and n>0 for n in (c,r,l))
  assert r<=c<=r*q and 1<=l<=q and l+r-1<=c<=l*r
  if q==1:assert c==r and l==1
  b=o['ready_batch_publication'];n,k,h=b['published_chunks'],b['successful_batches'],b['largest_batch']
  peers=int(o['mode'].split('_')[1])
  assert all(type(x) is int and x>0 for x in (n,k,h))
  assert n==o['payload_bytes']//4194304 and (n+peers-1)//peers<=k<=n
  assert 1<=h<=peers and h+k-1<=n<=h*k
  assert r>=n
  batch[name]['rows']+=1;batch[name]['chunks']+=n;batch[name]['batches']+=k
  batch[name]['multimember_observations']+=int(h>1);batch[name]['largest']=max(batch[name]['largest'],h)
  services[name]['step_calls']+=c;services[name]['peer_service_rounds']+=r
  services[name]['largest']=max(services[name]['largest'],l)
 native[name]={'exit_code':s['native_exit_code'],'raw_sha256':sha(raw),'rows':len(rows),'observations':len(obs),'source_final_records':len(finals),'elapsed_seconds':(s['native_end_unix_ns']-s['native_start_unix_ns'])/1e9}

comparison=[]
if not failures and all(x['exit_code']==0 for x in native.values()):
 for condition in conditions:
  medians={n:statistics.median(by[n][(*condition,r)]['verified_goodput_mib_s'] for r in range(3)) for n in names}
  ratios=[by[b][(*condition,r)]['verified_goodput_mib_s']/by[a][(*condition,r)]['verified_goodput_mib_s'] for a,b in [('A1','B1'),('A2','B2')] for r in range(3)]
  comparison.append({'condition':condition,'invocation_medians_mib_s':medians,'paired_geometric_B_over_A':math.exp(math.fsum(map(math.log,ratios))/6),'order_median_ratios':[medians['B1']/medians['A1'],medians['B2']/medians['A2']]})
result={'schema':'r6-root-raw-comparison-review-v1','native_executions_added':0,'complete_observations':sum(x['observations'] for x in native.values()),'native_invocations':native,'failed_observations':failures,'batch_totals_by_invocation':batch,'service_totals_by_invocation':services,'descriptive_comparisons':comparison,'statistical_scope':'Two complete invocations per arm; three within-condition observations share original owners. Ratios are descriptive, not general performance or production qualification.'}
output.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'observations':result['complete_observations'],'failed_observations':len(failures),'batch':batch,'service':services,'comparisons':len(comparison),'output_sha256':sha(output.read_bytes())}))
