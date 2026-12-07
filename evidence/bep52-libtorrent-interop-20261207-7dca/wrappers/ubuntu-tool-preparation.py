import hashlib, json, os, pathlib, subprocess, time
root=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-multi-peer")
subprocess.run(["bash","scripts/project-preflight.sh"],cwd=root,check=True,timeout=30)
tools=root/"trillionnium/target/bt-interop-tools";downloads=tools/"packages";prefix=tools/"root"
downloads.mkdir(parents=True,exist_ok=True);prefix.mkdir(exist_ok=True)
packages=[
 ("python3-libtorrent","2.0.12-1","python3-libtorrent_2.0.12-1_amd64.deb","e08e4334a02cf0860ac999662d19bc0ee6f8ea664f68a114ba9b422daf1688fa"),
 ("libtorrent-rasterbar2.0t64","2.0.12-1","libtorrent-rasterbar2.0t64_2.0.12-1_amd64.deb","652765efc969fa318189e5b1f95ad3ba9eeb64d0e633e9c0faa7e35650cddf21"),
 ("libboost-python1.90.0","1.90.0-6ubuntu1","libboost-python1.90.0_1.90.0-6ubuntu1_amd64.deb","5473d2730a3eacd2c2c5dbdfe91a06d978583296c7bb7802d1aca7685b2f518f")]
records=[]
def run(label,argv,cwd=root,timeout=90,env=None):
 began=time.time();result=subprocess.run(argv,cwd=cwd,env=env,capture_output=True,timeout=timeout)
 for stream in ("stdout","stderr"):(tools/(label+"."+stream+".log")).write_bytes(getattr(result,stream))
 record={"label":label,"argv":argv,"started":began,"ended":time.time(),"exit_code":result.returncode,"stdout_sha256":hashlib.sha256(result.stdout).hexdigest(),"stderr_sha256":hashlib.sha256(result.stderr).hexdigest()};records.append(record)
 (tools/"preparation-receipt.json").write_text(json.dumps({"records":records,"state":"PREPARING_OR_REFUSED","global_install":False},indent=2)+"\n")
 print(json.dumps(record),flush=True)
 if result.returncode:raise RuntimeError(result.stderr.decode(errors="replace"))
 return result
for name,version,filename,expected in packages:
 run(name+"-uri",["apt-get","--print-uris","download",name+"="+version],cwd=downloads)
 path=downloads/filename
 if not path.exists():run(name+"-download",["apt-get","download",name+"="+version],cwd=downloads)
 actual=hashlib.sha256(path.read_bytes()).hexdigest();assert actual==expected
 run(name+"-contents",["dpkg-deb","--contents",str(path)])
 run(name+"-extract",["dpkg-deb","--extract",str(path),str(prefix)])
env=dict(os.environ,LD_LIBRARY_PATH=str(prefix/"usr/lib/x86_64-linux-gnu"),PYTHONPATH=str(prefix/"usr/lib/python3/dist-packages"),PYTHONNOUSERSITE="1")
code="import json,libtorrent as lt,sys; print(json.dumps({'python':sys.version,'file':lt.__file__,'version':lt.version,'version_info':list(getattr(lt,'version_info',()))}))"
r=run("import-libtorrent",["/usr/bin/python3","-s","-c",code],env=env)
identity=json.loads(r.stdout);module=pathlib.Path(identity["file"]);assert module.is_relative_to(prefix)
identity["module_sha256"]=hashlib.sha256(module.read_bytes()).hexdigest()
receipt={"schema":"trnm-third-party-libtorrent-local-package-v1","status":"READY_NOT_INTEROPERABILITY_TESTED","records":records,"identity":identity,"packages":[{"name":name,"version":ver,"file":filename,"sha256":sha} for name,ver,filename,sha in packages],"global_install":False,"maintainer_scripts_executed":False,"trust_scope":"normal configured Ubuntu apt metadata/checks and explicit observed SHA-256; upstream client behavior still requires actual bidirectional tests","tasks_network_sessions_started":0}
(tools/"preparation-receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n");print(json.dumps(receipt),flush=True)
