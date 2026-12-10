import sys,subprocess,pathlib,json,hashlib,time,datetime
root=pathlib.Path("/Users/qianqi/chain-audit-publication-20261209-a04f")
expected="73c7e2b51aecc8358dff733e2a75826e61c5da8b"
def run(argv,timeout=30): return subprocess.run(argv,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
head=run(["git","rev-parse","HEAD"]); status=run(["git","status","--porcelain"])
assert head.returncode==status.returncode==0
assert head.stdout.decode().strip()==expected and not status.stdout,(head.stdout,status.stdout)
sys.path.insert(0,str(root/"scripts/ci"))
import types,shutil
checker=types.ModuleType("check_repository")
checker.__file__=str(root/"scripts/ci/check_repository.py")
checker_source=run(["git","show","HEAD:scripts/ci/check_repository.py"]);assert checker_source.returncode==0
exec(compile(checker_source.stdout,checker.__file__,"exec"),checker.__dict__)
listing=run(["git","ls-tree","-r","-z","HEAD"],60); assert listing.returncode==0
entries=[]
for item in listing.stdout.split(b"\0"):
 if not item: continue
 meta,name=item.split(b"\t",1)
 mode,kind,oid=meta.decode().split()
 if name.endswith(b".json"): entries.append((name.decode(),oid,mode))
t=time.monotonic(); invalid=[]; size=0; materialized=0; missing=0
process=subprocess.Popen(["git","cat-file","--batch"],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
try:
 for name,oid,mode in sorted(entries):
  process.stdin.write((oid+"\n").encode());process.stdin.flush()
  h=process.stdout.readline().decode().split();assert h[0]==oid and h[1]=="blob",h
  n=int(h[2]);raw=process.stdout.read(n);assert len(raw)==n and process.stdout.read(1)==b"\n"
  size+=n
  p=root/name
  if p.is_file(): materialized+=1
  else: missing+=1
  try: json.loads(raw.decode("utf-8"),object_pairs_hook=checker.unique,parse_constant=checker.reject_nonfinite_json_constant,parse_float=checker.parse_bounded_json_float)
  except (ValueError,UnicodeError) as exc: invalid.append({"path":name,"git_blob":oid,"bytes":n,"sha256":hashlib.sha256(raw).hexdigest(),"error":str(exc),"type":type(exc).__name__})
finally:
 process.stdin.close();process.wait(timeout=30)
 assert process.returncode==0,process.stderr.read().decode()
end=run(["git","rev-parse","HEAD"]);clean=run(["git","status","--porcelain"])
assert end.stdout==head.stdout and not clean.stdout
result={"schema":"trnm-full-tree-strict-json-diagnostic-v1","time_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"head":expected,"tree":run(["git","rev-parse","HEAD^{tree}"]).stdout.decode().strip(),"checker_sha256":hashlib.sha256(checker_source.stdout).hexdigest(),"json_files":len(entries),"json_bytes":size,"materialized_json":materialized,"not_materialized_json":missing,"invalid_json_count":len(invalid),"invalid":invalid,"seconds":time.monotonic()-t,"source_unchanged":True,"network_used":False,"free_disk_bytes":shutil.disk_usage(root).free}
print(json.dumps(result,sort_keys=True))
