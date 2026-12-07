import collections, hashlib, json, pathlib, statistics
out=pathlib.Path.cwd()/"trillionnium/target/bt-parallel-observations"
receipt=json.loads((out/"attempt07-performance-receipt.json").read_text())
assert receipt["status"]=="PASS_LOCAL_OBSERVATION" and receipt["exit_code"]==0
raw=(out/"attempt07-performance.stdout.jsonl").read_bytes()
assert hashlib.sha256(raw).hexdigest()==receipt["stdout_sha256"]
records=[json.loads(line) for line in raw.splitlines()]
prereg={r["payload_bytes"]:r for r in records if r["event"]=="preregistered_limits"}
rows=[r["observation"] for r in records if r["event"]=="observation"]
keys={(r["payload_bytes"],r["mode"],r["source_budget_on"],r["repeat"]) for r in rows}
assert len(rows)==len(keys)==48
assert set((r["payload_bytes"],r["mode"],r["source_budget_on"]) for r in rows)=={(size,mode,on) for size in (8<<20,32<<20) for mode in ("legacy_w1","window_w8","window_w64","parallel_2_w64") for on in (False,True)}
assert all(r["status"]=="PASS_LOCAL_OBSERVATION" and r["complete_payload_verified"] and r["wire_counts_agree_at_client_proxy_source"] for r in rows)
def summary(values):
 assert len(values)==3 and all(v is not None for v in values)
 return {"median":statistics.median(values),"minimum":min(values),"maximum":max(values)}
groups=[]
for size in (8<<20,32<<20):
 for mode in ("legacy_w1","window_w8","window_w64","parallel_2_w64"):
  for on in (False,True):
   chosen=[r for r in rows if (r["payload_bytes"],r["mode"],r["source_budget_on"])==(size,mode,on)]
   assert sorted(r["repeat"] for r in chosen)==[0,1,2]
   row={"payload_mib":size>>20,"mode":mode,"source_budget_on":on,"repeats":3}
   for name,extract in (("goodput_mib_s",lambda r:r["verified_goodput_mib_s"]),("complete_wall_ms",lambda r:r["complete_transfer_wall_ns"]/1e6),("client_thread_cpu_ms",lambda r:r["client_fetch_thread_cpu_ns"]/1e6),("source_thread_cpu_sum_ms",lambda r:sum(s["source_thread_cpu_ns"] for s in r["sources"])/1e6),("process_cpu_ms",lambda r:r["complete_transfer_process_cpu_ns"]/1e6),("client_received_bytes",lambda r:r["client_network"]["received_bytes"]),("client_sent_bytes",lambda r:r["client_network"]["sent_bytes"])):
    row[name]=summary([extract(r) for r in chosen])
   if on:
    for key in ("source_work_cpu_delta_ns","source_chunk_load_delta","source_read_credit_delta","source_chunk_hash_credit_delta"):
     row[key]=summary([sum(s[key] for s in r["sources"]) for r in chosen])
   groups.append(row)
final=[r for r in records if r["event"]=="source_final"]
assert len(final)==4 and all(r["error"] is None for r in final)
result={"schema":"trnm-bt-parallel-performance-summary-v1","raw_stdout_sha256":receipt["stdout_sha256"],"groups":groups,"pre_registered_limits":list(prereg.values()),"final_source_owners":final,"interpretation":"descriptive median/min/max from n=3; same physical host and process; real TCP and configured 20 ms propagation; matched source preparation inside complete-transfer interval; budget owner cumulative across all connections in each payload-size/peer/arm; no independent fault domains, WAN/full-model/service admission qualification"}
(out/"attempt07-performance-summary.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
lines=["# Native bounded TCP performance observations", "", "Exact source and executable are bound by the native receipt. All 48 rows passed the original content and wire-count gates. Values are median [minimum, maximum] of three repeats. The network is same-host loopback with configured 20 ms propagation, bounded timestamp queues and no configured bandwidth/loss. Source preparation is inside both arms. These results do not establish WAN, full-model or service-wide admission performance.", "", "| Payload MiB | Mode | Source budget | Valid MiB/s | Complete ms | Client CPU ms | Source CPU sum ms | Process CPU ms |", "|---|---|---|---|---|---|---|---|"]
def fmt(stats):return f"{stats['median']:.3f} [{stats['minimum']:.3f}, {stats['maximum']:.3f}]"
for row in groups:
 lines.append("| "+" | ".join([str(row["payload_mib"]),row["mode"],"on" if row["source_budget_on"] else "off"]+[fmt(row[key]) for key in ("goodput_mib_s","complete_wall_ms","client_thread_cpu_ms","source_thread_cpu_sum_ms","process_cpu_ms")])+" |")
(out/"attempt07-performance-summary.md").write_text("\n".join(lines)+"\n")
print(json.dumps({"status":"PASS_LOCAL_OBSERVATION","group_count":len(groups),"groups":[{k:(v["median"] if isinstance(v,dict) and "median" in v else v) for k,v in row.items()} for row in groups]},indent=2))
