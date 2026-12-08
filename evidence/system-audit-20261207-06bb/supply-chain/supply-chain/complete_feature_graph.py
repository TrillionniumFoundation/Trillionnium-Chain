from pathlib import Path
import json,hashlib,urllib.request,tomllib,subprocess,os,time
root=Path('/home/qq/chain-supply-chain-06bb')
out=root/'feature-graph'
seeds=json.loads((out/'cache-seeds.json').read_text())
packages={}
for rel in ['trillionnium/Cargo.lock','tests/fuzz/Cargo.lock']:
 for p in tomllib.loads((root/'resolver-a1ec'/rel).read_text())['package']:
  if 'checksum' in p:packages[f"{p['name']}-{p['version']}.crate"]=p
fetched=[]
for filename in seeds['missing']:
 p=packages[filename];url=f"https://static.crates.io/crates/{p['name']}/{filename}"
 with urllib.request.urlopen(url,timeout=15) as response: data=response.read(16*1024*1024+1)
 assert len(data)<=16*1024*1024 and hashlib.sha256(data).hexdigest()==p['checksum']
 (root/'feature-cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f'/filename).write_bytes(data)
 fetched.append({'name':p['name'],'version':p['version'],'url':url,'sha256':p['checksum'],'bytes':len(data)})
(out/'targeted-cache-fetch.json').write_text(json.dumps(fetched,indent=2)+'\n')
tool=Path('/home/qq/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin')
env=dict(os.environ,CARGO_HOME=str(root/'feature-cargo-home'),RUSTC=str(tool/'rustc'),CARGO_NET_OFFLINE='true')
cmd=[str(tool/'cargo'),'tree','--locked','--offline','--manifest-path',str(root/'resolver-a1ec/tests/fuzz/Cargo.toml'),'--workspace','--all-features','-e','normal,build,dev,features','-i','serde_json','--format','{p} features=[{f}]']
t=time.monotonic();p=subprocess.run(cmd,env=env,capture_output=True,timeout=60)
(out/'fuzz-with-dev-attempt2.stdout').write_bytes(p.stdout);(out/'fuzz-with-dev-attempt2.stderr').write_bytes(p.stderr)
receipt={'prior_failure_preserved':'fuzz-with-dev.stderr','command':cmd,'returncode':p.returncode,'elapsed_s':time.monotonic()-t,'fetched':len(fetched),'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest(),'first_line':p.stdout.decode().splitlines()[:1]}
(out/'attempt2-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)

