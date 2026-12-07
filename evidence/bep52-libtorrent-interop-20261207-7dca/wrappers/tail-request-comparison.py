import collections,gzip,hashlib,json,pathlib,re
out=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-interop/trillionnium/target/bt-interop-observations")
result={"schema":"trnm-libtorrent-exact-tail-request-comparison-v1","native_source_changed":False,"complete_wire_capture_claimed":False,"versions":{}}
for attempt,version in [("attempt03","2.0.12"),("attempt04","2.0.13")]:
 path=out/(attempt+"-interop")/"third-party-events.jsonl";raw=path.read_bytes()
 rows=[json.loads(line) for line in raw.splitlines()]
 counts=collections.Counter(row.get("type",row["event"]) for row in rows)
 selection=[row for row in rows if row.get("phase")=="native_to_libtorrent" and (row.get("type")=="peer_error_alert" or re.search(r"==> REQUEST \[ piece: 2 ",row.get("message","")))]
 drop=[row for row in rows if row.get("type")=="alerts_dropped_alert"]
 result["versions"][version]={"artifact":str(path),"raw_bytes":len(raw),"raw_sha256":hashlib.sha256(raw).hexdigest(),"event_count":len(rows),"type_counts":counts,"tail_requests_or_peer_errors":selection,"alerts_dropped_observed":drop}
 compressed=gzip.compress(raw,mtime=0)
 target=out/(attempt+"-third-party-events.jsonl.gz");target.write_bytes(compressed)
 assert gzip.decompress(compressed)==raw
 result["versions"][version]["lossless_gzip"]={"path":str(target),"bytes":len(compressed),"sha256":hashlib.sha256(compressed).hexdigest()}
path=out/"tail-request-version-comparison.json"
path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps(result),flush=True)
