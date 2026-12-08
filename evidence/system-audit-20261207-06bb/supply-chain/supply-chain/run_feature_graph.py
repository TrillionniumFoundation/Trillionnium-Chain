from pathlib import Path
import os,json,hashlib,subprocess,shutil,tomllib,time
root=Path('/home/qq/chain-supply-chain-06bb')
source=root/'resolver-a1ec'
out=root/'feature-graph';out.mkdir(exist_ok=True)
home=root/'feature-cargo-home'
home.mkdir(exist_ok=True)
index=root/'resolver-cargo-home/registry/index'
if not (home/'registry/index').exists():shutil.copytree(index,home/'registry/index')
cache=home/'registry/cache/index.crates.io-1949cf8c6b5b557f';cache.mkdir(parents=True,exist_ok=True)
packages={}
for rel in ['trillionnium/Cargo.lock','tests/fuzz/Cargo.lock']:
    for p in tomllib.loads((source/rel).read_text())['package']:
        if 'checksum' in p:packages[(p['name'],p['version'])]=p
seeded=[];missing=[]
for key,p in sorted(packages.items()):
    filename='-'.join(key)+'.crate'
    choices=[root/filename,root/'resolver-cargo-home/registry/cache/index.crates.io-1949cf8c6b5b557f'/filename,Path('/home/qq/.cargo/registry/cache/index.crates.io-1949cf8c6b5b557f')/filename]
    candidate=next((c for c in choices if c.exists()),None)
    if candidate is None:missing.append(filename);continue
    data=candidate.read_bytes()
    assert hashlib.sha256(data).hexdigest()==p['checksum'],filename
    (cache/filename).write_bytes(data)
    seeded.append({'file':filename,'source':str(candidate),'sha256':p['checksum']})
(out/'cache-seeds.json').write_text(json.dumps({'seeded':seeded,'missing':missing},indent=2)+'\n')
tool=Path('/home/qq/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin')
env=dict(os.environ,CARGO_HOME=str(home),RUSTC=str(tool/'rustc'),CARGO_NET_OFFLINE='true')
receipt={'scope':'Exact fixed native/fuzz lock graphs, exact a1ec manifests and original target entrypoints; no project compile. cargo tree edge modes are recorded and do not replace actual all-targets artifact identity.','commands':[]}
for label,manifest,edges in [('native-with-dev','trillionnium/Cargo.toml','normal,build,dev,features'),('native-without-dev','trillionnium/Cargo.toml','normal,build,features'),('fuzz-with-dev','tests/fuzz/Cargo.toml','normal,build,dev,features')]:
    cmd=[str(tool/'cargo'),'tree','--locked','--offline','--manifest-path',str(source/manifest),'--workspace','--all-features','-e',edges,'-i','serde_json','--format','{p} features=[{f}]']
    t=time.monotonic();p=subprocess.run(cmd,env=env,capture_output=True,timeout=60)
    (out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr)
    r={'label':label,'command':cmd,'returncode':p.returncode,'elapsed_s':time.monotonic()-t,'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest(),'stdout_bytes':len(p.stdout),'stderr_bytes':len(p.stderr)}
    receipt['commands'].append(r)
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(r),flush=True)
print(json.dumps({'cache_seeded':len(seeded),'cache_missing':len(missing),'missing':missing}),flush=True)

