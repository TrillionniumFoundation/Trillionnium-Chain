import hashlib, json, math, pathlib
out=pathlib.Path.cwd()/"trillionnium/target/bt-parallel-observations"
raw=(out/"attempt07-performance.stdout.jsonl").read_bytes()
receipt=json.loads((out/"attempt07-performance-receipt.json").read_text())
assert hashlib.sha256(raw).hexdigest()==receipt["stdout_sha256"] and receipt["exit_code"]==0
records=[json.loads(line) for line in raw.splitlines()]
limits={};network={};work={};operation={};seen=set();final_seen=set();rows=0
for record in records:
 event=record["event"]
 if event=="preregistered_limits":
  size=record["payload_bytes"];assert size not in limits;limits[size]=record
  continue
 if event=="observation":
  row=record["observation"];size=row["payload_bytes"];prereg=limits[size];on=row["source_budget_on"]
  assert record["payload_sha256"]==prereg["payload_sha256"] and record["manifest_id"]==prereg["manifest_id"]
  key=(size,row["mode"],on,row["repeat"]);assert key not in seen;seen.add(key)
  assert row["status"]=="PASS_LOCAL_OBSERVATION" and row["complete_payload_verified"] and row["wire_counts_agree_at_client_proxy_source"]
  assert math.isclose(row["verified_goodput_mib_s"],size/1048576/(row["complete_transfer_wall_ns"]/1e9),rel_tol=1e-14)
  assert len(row["sources"])==(2 if row["mode"]=="parallel_2_w64" else 1)
  if row["mode"]=="parallel_2_w64":assert row["active_peers"]==row["supplying_peers"]==2
  for source in row["sources"]:
   peer=source["logical_source_peer"];key=(size,peer,on);policy=prereg["per_peer_limits"][peer]
   assert source["budget_on"]==on and source["original_deadline_preserved"] and source["error"] is None
   before=source["network_before"];after=source["network_after"]
   if key in network:assert before==network[key]
   else:assert all(value==0 for value in before.values())
   assert after["connections"]==before["connections"]+1
   assert all(after[k]>=v for k,v in before.items())
   assert after["connections"]<=policy["max_connections_per_arm"]
   assert after["received_bytes"]<=policy["max_received_bytes_per_arm"] and after["sent_bytes"]<=policy["max_sent_bytes_per_arm"]
   assert after["received_messages"]+after["sent_messages"]<=policy["max_messages_per_arm"]
   assert after["refused_connections"]==0
   if key in operation:assert source["operation_id"]==operation[key]
   operation[key]=source["operation_id"];network[key]=after
   if on:
    wb=source["source_work_before"];wa=source["source_work_after"];cap=policy["source_budget_on"]
    if key in work:assert wb==work[key]
    else:assert all(value in (0,False) for value in wb.values())
    for field,limit in (("chunk_loads","max_chunk_loads"),("reserved_logical_read_bytes","max_reserved_logical_read_bytes"),("reserved_chunk_hash_bytes","max_reserved_chunk_hash_bytes"),("cpu_time_ns","max_thread_cpu_ns")):
     assert wb[field]<=wa[field]<=cap[limit]
    assert wa["cpu_scopes"]==wb["cpu_scopes"]+1 and not wa["refusal_latched"] and not wa["cpu_clock_fault"]
    assert source["source_work_cpu_delta_ns"]==wa["cpu_time_ns"]-wb["cpu_time_ns"]
    assert source["source_chunk_load_delta"]==wa["chunk_loads"]-wb["chunk_loads"]
    assert source["source_read_credit_delta"]==wa["reserved_logical_read_bytes"]-wb["reserved_logical_read_bytes"]
    assert source["source_chunk_hash_credit_delta"]==wa["reserved_chunk_hash_bytes"]-wb["reserved_chunk_hash_bytes"]
    work[key]=wa
   else:assert source["source_work_before"] is None and source["source_work_after"] is None
  rows+=1
 if event=="source_final":
  assert record["error"] is None;size=record["payload_bytes"];peer=record["logical_source_peer"];state=record["state"]
  assert (size,peer) not in final_seen;final_seen.add((size,peer))
  assert state["policy"]==limits[size]["per_peer_limits"][peer]
  for on,arm in ((False,"off"),(True,"on")):
   key=(size,peer,on)
   assert state["budget_"+arm+"_network"]==network[key]
   assert state["budget_"+arm+"_operation"]==operation[key]
  assert state["budget_on_source_work"]==work[(size,peer,True)]
assert rows==48 and len(seen)==48 and len(final_seen)==4 and set(limits)=={8<<20,32<<20}
assert seen=={(size,mode,on,repeat) for size in limits for mode in limits[size]["modes"] for on in (False,True) for repeat in range(3)}
report={"schema":"trnm-bt-performance-immutable-ledger-audit-v1","status":"PASS","raw_stdout_sha256":receipt["stdout_sha256"],"distinct_rows":rows,"final_sources":len(final_seen),"independent_ledger_checks":["all pre-registered mode/arm/repeat tuples distinct","constant payload and manifest identity per size","goodput recalculated from complete wall time","two suppliers in every two-peer row","same operation id per persistent owner","every next network/work before equals prior after","connections/counters monotonic and within original per-owner caps","CPU/read/hash/load deltas equal retained cumulative changes","no source owner refusal or CPU-clock fault","final owners exactly match last per-call states"],"inference_limit":"checks self-recorded counters and observed original content/wire gates; not an independent OS attestation or proof of globally enforced quota"}
(out/"attempt07-ledger-audit.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps(report))
