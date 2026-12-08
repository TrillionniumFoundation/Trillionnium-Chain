import concurrent.futures,datetime,gzip,hashlib,json,re,time,tomllib,urllib.request
from pathlib import Path
root=Path('/home/qq/chain-supply-chain-06bb');out=root/'official-index';out.mkdir(exist_ok=False)
requests={}
for label,path in [('main-native',root/'inputs/main/trillionnium/Cargo.lock'),('main-fuzz',root/'inputs/main/tests/fuzz/Cargo.lock'),('latest-native',root/'inputs/latest/trillionnium/Cargo.lock'),('latest-fuzz',root/'inputs/latest/tests/fuzz/Cargo.lock'),('fixed-native',root/'resolver-a1ec/trillionnium/Cargo.lock'),('fixed-fuzz',root/'resolver-a1ec/tests/fuzz/Cargo.lock')]:
 for p in tomllib.loads(path.read_text())['package']:
  if p.get('source')=='registry+https://github.com/rust-lang/crates.io-index':
   key=(p['name'],p['version']);entry=requests.setdefault(key,{'name':p['name'],'version':p['version'],'checksum':p['checksum'],'graphs':[]});assert entry['checksum']==p['checksum'];entry['graphs'].append(label)
byname={}
for entry in requests.values():byname.setdefault(entry['name'],[]).append(entry)
registration={'workers':4,'per_request_timeout_seconds':12,'maximum_response_bytes':8388608,'retries':0,'scope':'Official sparse crates.io index; every locked registry package/version/checksum from six before/after graphs; independent of cargo-audit failed cache/network requests','package_names':len(byname),'package_versions':len(requests),'registered':sorted(requests.values(),key=lambda x:(x['name'],x['version']))}
(out/'registration.json').write_text(json.dumps(registration,indent=2)+'\n')
def shard(n):
 if len(n)==1:return '1/'+n
 if len(n)==2:return '2/'+n
 if len(n)==3:return '3/'+n[0]+'/'+n
 return n[:2]+'/'+n[2:4]+'/'+n
def fetch(name):
 assert re.fullmatch('[A-Za-z0-9_-]+',name)
 url='https://index.crates.io/'+shard(name);t=time.monotonic_ns()
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Trillionnium-dependency-audit/1 (read-only security review)'})
  with urllib.request.urlopen(req,timeout=12) as response:
   data=response.read(8388609);headers={k:response.headers.get(k) for k in ['etag','last-modified']}
  assert len(data)<=8388608
  (out/(name+'.jsonl.gz')).write_bytes(gzip.compress(data,mtime=0))
  versions={x['vers']:x for line in data.splitlines() if line and (x:=json.loads(line))}
  selected=[]
  for e in byname[name]:
   row=versions.get(e['version'])
   selected.append({**e,'found':row is not None,'checksum_matches':row is not None and row['cksum']==e['checksum'],'yanked':row.get('yanked') if row else None,'index_record':row})
  return {'name':name,'url':url,'retrieved_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'elapsed_ns':time.monotonic_ns()-t,'response_bytes':len(data),'response_sha256':hashlib.sha256(data).hexdigest(),'headers':headers,'selected':selected}
 except Exception as e:
  return {'name':name,'url':url,'elapsed_ns':time.monotonic_ns()-t,'error':str(e),'expected':byname[name]}
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for future in concurrent.futures.as_completed([pool.submit(fetch,name) for name in sorted(byname)]):
  r=future.result();results.append(r)
  with (out/'progress.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
  if len(results)%20==0 or 'error' in r:print(json.dumps({'completed':len(results),'total':len(byname),'name':r['name'],'error':r.get('error')}),flush=True)
bad=[r['name'] for r in results if 'error' in r or any(not x['found'] or not x['checksum_matches'] for x in r.get('selected',[]))]
yanked=[x for r in results for x in r.get('selected',[]) if x['yanked']]
report={'registration':registration,'results':sorted(results,key=lambda x:x['name']),'missing_or_mismatched':bad,'yanked':yanked,'complete':len(results)==len(byname) and not bad}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'complete':report['complete'],'names':len(results),'package_versions':len(requests),'missing_or_mismatched':bad,'yanked':[(x['name'],x['version']) for x in yanked]}),flush=True)

