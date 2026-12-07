import hashlib,json,os,pathlib,subprocess,tarfile,time,urllib.request
root=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-interop")
out=root/"trillionnium/target/bt-interop-observations"
prefix=root/"trillionnium/target/bt-interop-modern-tools"
downloads=prefix/"downloads"
subprocess.run(["bash","scripts/project-preflight.sh"],cwd=root,check=True,timeout=30)
assert not prefix.exists(),"retain and review any earlier preparation; no silent reuse"
downloads.mkdir(parents=True)
release=json.loads((out/"python-standalone-modern-choice.json").read_text())
assert release["tag"]=="20261201" and release["release_id"]==465129970
asset=release["asset"]
assert asset["id"]==818492920 and asset["size"]==35668434
assert asset["digest"]=="sha256:6b9a3ca15bd1a14613d89ad374d7bd2e020e7a5ac7df2ad0159fd10d8605a182"
options=json.loads((out/"modern-libtorrent-tool-options.json").read_text())
wheel=next(r for r in options["pypi"]["2.0.13"]["wheel_candidates"] if "-cp313-cp313-" in r["filename"])
assert wheel["size"]==6251752 and wheel["sha256"]=="9f94b00d2b8da2c32f719d2c4ac191403c6b8bb7af150e2d9506f68534c40477"
records=[]
def publish(status):
 (prefix/"preparation-receipt.json").write_text(json.dumps({"schema":"trnm-libtorrent-modern-tools-v1","status":status,"records":records,"global_install":False,"task_prefix":str(prefix),"native_code_changed":False,"peer_sessions_started":0},indent=2,sort_keys=True)+"\n")
def download(name,url,size,expected):
 target=downloads/name
 partial=target.with_name(target.name+".partial")
 started=time.time(); digest=hashlib.sha256(); actual=0
 request=urllib.request.Request(url,headers={"User-Agent":"trnm-bt-interop-audit"})
 with urllib.request.urlopen(request,timeout=60) as response, partial.open("xb") as output:
  while True:
   chunk=response.read(1<<20)
   if not chunk:break
   actual+=len(chunk)
   if actual>size:raise ValueError("publisher artifact exceeded frozen size")
   digest.update(chunk);output.write(chunk)
  output.flush();os.fsync(output.fileno())
 sha=digest.hexdigest()
 row={"kind":"download","name":name,"publisher_url":url,"expected_bytes":size,"actual_bytes":actual,"expected_sha256":expected,"actual_sha256":sha,"start_unix_seconds":started,"end_unix_seconds":time.time()}
 records.append(row);publish("PREPARING_OR_REFUSED")
 assert actual==size and sha==expected
 partial.rename(target)
 print(json.dumps(row),flush=True)
 return target
def run(label,argv,env=None,timeout=45):
 started=time.time(); result=subprocess.run(argv,cwd=root,env=env,capture_output=True,timeout=timeout)
 (prefix/(label+".stdout.log")).write_bytes(result.stdout);(prefix/(label+".stderr.log")).write_bytes(result.stderr)
 row={"kind":"command","label":label,"argv":argv,"start_unix_seconds":started,"end_unix_seconds":time.time(),"exit_code":result.returncode,"stdout_sha256":hashlib.sha256(result.stdout).hexdigest(),"stderr_sha256":hashlib.sha256(result.stderr).hexdigest()}
 records.append(row);publish("PREPARING_OR_REFUSED");print(json.dumps(row),flush=True)
 if result.returncode:print(result.stderr.decode(errors="replace")[-3000:],flush=True);raise SystemExit(result.returncode)
 return result
archive=download(asset["name"],asset["browser_download_url"],asset["size"],asset["digest"].split(":",1)[1])
with tarfile.open(archive,"r:gz") as stream:stream.extractall(prefix,filter="data")
wheel_path=download(wheel["filename"],wheel["url"],wheel["size"],wheel["sha256"])
python=prefix/"python/bin/python3.13"
assert python.is_file()
env=dict(os.environ)
env.pop("PYTHONPATH",None);env.pop("LD_LIBRARY_PATH",None)
env.update(PYTHONNOUSERSITE="1",PIP_CONFIG_FILE="/dev/null")
identity=run("standalone-python-identity",[str(python),"-I","-c","import json,platform,sys;print(json.dumps({'version':sys.version,'executable':sys.executable,'platform':platform.platform()}))"],env)
assert json.loads(identity.stdout)["version"].startswith("3.13.18")
packages=prefix/"libtorrent-2.0.13"
run("pip-install-frozen-wheel",[str(python),"-I","-m","pip","--isolated","--disable-pip-version-check","install","--no-input","--no-deps","--no-index","--no-cache-dir","--no-compile","--target",str(packages),str(wheel_path)],env)
env["PYTHONPATH"]=str(packages)
imported=run("modern-libtorrent-import",[str(python),"-s","-c","import json,libtorrent as lt,sys;print(json.dumps({'version':lt.version,'module':lt.__file__,'python':sys.version,'flag_pad_file':getattr(lt.file_storage,'flag_pad_file',None)}))"],env)
module=json.loads(imported.stdout)
assert module["version"]=="2.0.13.0"
module_path=pathlib.Path(module["module"]).resolve()
assert module_path.is_relative_to(packages)
receipt={"schema":"trnm-libtorrent-modern-tools-ready-v1","status":"READY_NOT_INTEROPERABILITY_TESTED","records":records,"python_identity":json.loads(identity.stdout),"python_elf_sha256":hashlib.sha256(python.read_bytes()).hexdigest(),"module_identity":module,"module_elf_sha256":hashlib.sha256(module_path.read_bytes()).hexdigest(),"source_release":release,"wheel":wheel,"python":str(python),"packages":str(packages),"global_install":False,"peer_sessions_started":0,"native_code_changed":False,"qualification":"HOLD_NO_GO","trust_scope":"Publisher HTTPS metadata SHA-256 matched exact archive and wheel bytes; no claim of independent reproducible builds or attestation verification"}
(prefix/"ready.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
publish("READY_NOT_INTEROPERABILITY_TESTED")
print(json.dumps({k:v for k,v in receipt.items() if k!="records"}),flush=True)
