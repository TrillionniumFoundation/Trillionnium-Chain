import hashlib,json,math,statistics,sys
from pathlib import Path
raw=Path(sys.argv[1]);out=Path(sys.argv[2])
rows=[json.loads(line) for line in raw.read_text().splitlines() if line.strip()]
checks=0
def check(value,label):
 global checks
 checks+=1
 if not value:raise AssertionError(label)
limits={};network={};work={};operations={};observations=[];owners=[]
for row in rows:
 event=row['event']
 if event=='preregistered_limits':
  p=row['payload_bytes'];check(p not in limits,'unique payload registration');limits[p]=row
  check(row['qualification']=='HOLD_NO_GO' and row['production_activation'] is False,'qualification boundary')
  check(row['original_deadline_after_experiment_start_ns']==500000000000,'absolute deadline')
  check(row['request_timeout_ns']==5000000000,'request deadline')
  check(row['repetitions_per_arm_mode']==3,'fixed repetitions')
  for peer,policy in enumerate(row['per_peer_limits']):
   check(policy['source_budget_on']['max_thread_cpu_ns']==10000000000,'unchanged CPU cap')
   check(policy['never_replenished_between_connections'] is True,'persistent owners')
 elif event=='observation':
  v=row['observation'];p=v['payload_bytes'];check(p in limits,'registered before observe')
  check(v['status']=='PASS_LOCAL_OBSERVATION','original observation PASS')
  check(v['complete_payload_verified'] is True,'complete payload')
  check(v['wire_counts_agree_at_client_proxy_source'] is True,'wire agreement marker')
  check(v.get('client_error') is None,'no client error')
  check(v.get('proxy_errors')==[],'no proxy error')
  check(v.get('source_receipt_errors')==[],'source receipts complete')
  expected_peers=2 if v['mode']=='parallel_2_w64' else 1
  check(len(v['sources'])==expected_peers,'source count')
  check({s['logical_source_peer'] for s in v['sources']}==set(range(expected_peers)),'unique expected peer')
  check(v['client_network']['connections']==expected_peers,'client connections')
  sent=received=0
  for s in v['sources']:
   peer=s['logical_source_peer'];key=(p,peer,v['source_budget_on']);policy=limits[p]['per_peer_limits'][peer]
   check(s['budget_on']==v['source_budget_on'],'source arm binding')
   check(s['original_deadline_preserved'] is True,'source owner deadline')
   check(s['error'] is None,'source error absent')
   before=s['network_before'];after=s['network_after']
   if key in network:check(before==network[key],'no network replenishment')
   else:check(all(x==0 for x in before.values()),'new owner zero counters')
   if key in operations:check(s['operation_id']==operations[key],'stable operation identity')
   operations[key]=s['operation_id'];network[key]=after
   for k in before:check(after[k]>=before[k],'network monotonic '+k)
   check(after['connections']==before['connections']+1,'one additional connection')
   check(after['connections']<=policy['max_connections_per_arm'],'connection ceiling')
   check(after['received_bytes']<=policy['max_received_bytes_per_arm'],'received byte ceiling')
   check(after['sent_bytes']<=policy['max_sent_bytes_per_arm'],'sent byte ceiling')
   check(after['received_messages']+after['sent_messages']<=policy['max_messages_per_arm'],'message ceiling')
   sent+=after['sent_bytes']-before['sent_bytes'];received+=after['received_bytes']-before['received_bytes']
   if v['source_budget_on']:
    b=s['source_work_before'];a=s['source_work_after'];wk=(p,peer)
    if wk in work:check(b==work[wk],'no work budget replenishment')
    else:check(all(b[k]==0 for k in ['chunk_loads','cpu_scopes','cpu_time_ns','reserved_chunk_hash_bytes','reserved_logical_read_bytes']),'initial zero work')
    work[wk]=a
    check(a['refusal_latched'] is False and a['cpu_clock_fault'] is False,'work meter active/no refusal')
    for k in ['chunk_loads','cpu_scopes','cpu_time_ns','reserved_chunk_hash_bytes','reserved_logical_read_bytes']:check(a[k]>=b[k],'work monotonic '+k)
    check(a['cpu_scopes']==b['cpu_scopes']+1,'one additional CPU scope')
    for delta,k in [('source_work_cpu_delta_ns','cpu_time_ns'),('source_chunk_load_delta','chunk_loads'),('source_read_credit_delta','reserved_logical_read_bytes'),('source_chunk_hash_credit_delta','reserved_chunk_hash_bytes')]:check(s[delta]==a[k]-b[k],'exact '+delta)
    for k,c in [('chunk_loads','max_chunk_loads'),('reserved_logical_read_bytes','max_reserved_logical_read_bytes'),('reserved_chunk_hash_bytes','max_reserved_chunk_hash_bytes'),('cpu_time_ns','max_thread_cpu_ns')]:check(a[k]<=policy['source_budget_on'][c],'work ceiling '+k)
   else:check(s['source_work_before'] is None and s['source_work_after'] is None,'unmetered arm remains explicit')
  check(sent==v['client_network']['received_bytes'],'independent client-source received count')
  check(received==v['client_network']['sent_bytes'],'independent client-source sent count')
  computed=(p/1048576)/(v['complete_transfer_wall_ns']/1e9)
  check(math.isclose(computed,v['verified_goodput_mib_s'],rel_tol=1e-14),'goodput arithmetic')
  observations.append(v)
 elif event=='source_final':
  p=row['payload_bytes'];peer=row['logical_source_peer'];s=row['state'];check(row['error'] is None,'final owner no error')
  for arm,name in [(False,'budget_off_network'),(True,'budget_on_network')]:
   key=(p,peer,arm);selected=limits[p].get('selected_condition')
   expected=selected['expected_connections_per_peer'][peer]['on' if arm else 'off'] if selected else (9 if peer==0 else 3)
   check(s[name]['connections']==expected,'exact final planned connections')
   if key in network:check(s[name]==network[key],'final network equals last receipt')
   else:check(all(x==0 for x in s[name].values()),'unused arm zero counters')
  check(s['budget_on_source_work']==work[(p,peer)],'final work equals last receipt')
  owners.append(row)
 else:raise AssertionError('unknown event '+event)
expected=set()
for p,registration in limits.items():
 selected=registration.get('selected_condition')
 modes=registration['modes'];arms=[selected['source_budget_on']] if selected else [False,True]
 for mode in modes:
  for arm in arms:
   for repeat in range(3):expected.add((p,mode,arm,repeat))
actual=[(v['payload_bytes'],v['mode'],v['source_budget_on'],v['repeat']) for v in observations]
check(len(actual)==len(set(actual)),'no duplicated observation keys')
check(set(actual)==expected,'exact planned case set')
check(len(owners)==len(limits)*2,'all final source records')
groups=[]
for p,mode,arm in sorted({k[:3] for k in expected}):
 group=[v for v in observations if (v['payload_bytes'],v['mode'],v['source_budget_on'])==(p,mode,arm)]
 groups.append({'payload_bytes':p,'mode':mode,'budget_on':arm,'median_verified_goodput_mib_s':statistics.median(v['verified_goodput_mib_s'] for v in group),'median_source_cpu_ms':statistics.median(sum(s['source_thread_cpu_ns'] for s in v['sources'])/1e6 for v in group)})
summary={'status':'PASS_INDEPENDENT_RAW_RECOMPUTATION','raw_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'rows':len(rows),'observations':len(observations),'source_final_records':len(owners),'arithmetic_and_continuity_checks':checks,'groups':groups,'native_executions_added':0,'scope':'raw arithmetic, per-owner continuity, exact cases, declared ceilings and final-state reconciliation only','whole_chain_qualification':False}
out.write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))

