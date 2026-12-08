from pathlib import Path
import os, json, hashlib, subprocess, tarfile, shutil, tomllib, time, urllib.request, traceback
root=Path('/home/qq/chain-supply-chain-06bb')
out=root/'codec-control'
bundle=root/'codec-control-inputs.tar.gz'
assert hashlib.sha256(bundle.read_bytes()).hexdigest()=='974621c5aec22ecdf9635b8b263b59b1addfeb09b15846df7e8e340b40db32e0'
with tarfile.open(bundle) as tf:
    for m in tf.getmembers():
        assert m.name=='codec-control' or (m.name.startswith('codec-control/') and '..' not in Path(m.name).parts)
        assert m.isfile() or m.isdir()
    tf.extractall(root,filter='data')
reg=json.loads((out/'registration.json').read_text())
assert hashlib.sha256((out/'main.rs').read_bytes()).hexdigest()==reg['main_sha256']
assert hashlib.sha256((out/'cases.jsonl').read_bytes()).hexdigest()==reg['cases_sha256']
home=root/'resolver-cargo-home'
cache=home/'registry/cache/index.crates.io-1949cf8c6b5b557f'
cache.mkdir(parents=True,exist_ok=True)
seeds=[]
pkgs={}
for version in ['1.0.149','1.0.157']:
    for p in tomllib.loads((out/version/'Cargo.lock').read_text())['package']:
        if 'checksum' in p: pkgs[(p['name'],p['version'])]=p
for (name,version),p in sorted(pkgs.items()):
    filename=f'{name}-{version}.crate'
    target=cache/filename
    sources=[target,root/filename,Path('/home/qq/.cargo/registry/cache/index.crates.io-1949cf8c6b5b557f')/filename]
    selected=next((s for s in sources if s.exists()),None)
    if selected is None:
        url=f'https://static.crates.io/crates/{name}/{filename}'
        with urllib.request.urlopen(url,timeout=20) as resp: data=resp.read(16*1024*1024+1)
        assert len(data)<=16*1024*1024
        origin=url
    else:
        data=selected.read_bytes(); origin=str(selected)
    assert hashlib.sha256(data).hexdigest()==p['checksum'],(filename,'checksum')
    if target!=selected: target.write_bytes(data)
    seeds.append({'name':name,'version':version,'origin':origin,'sha256':p['checksum'],'bytes':len(data)})
(out/'cache-seeds.json').write_text(json.dumps(seeds,indent=2)+'\n')
tool=Path('/home/qq/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin')
env=dict(os.environ,CARGO_HOME=str(home),RUSTC=str(tool/'rustc'),CARGO_BUILD_JOBS='1',CARGO_NET_OFFLINE='true')
receipt={'registration_sha256':hashlib.sha256((out/'registration.json').read_bytes()).hexdigest(),'cargo':subprocess.check_output([str(tool/'cargo'),'--version'],text=True).strip(),'rustc':subprocess.check_output([str(tool/'rustc'),'--version'],text=True).strip(),'scope':reg['scope'],'runs':[],'automatic_retries':0}
profiles=['default','arbitrary_precision']
all_rows={}
for version in ['1.0.149','1.0.157']:
  for profile in profiles:
    target=root/'codec-target'/f'{version}-{profile}'
    args=[str(tool/'cargo'),'run','--locked','--offline','--manifest-path',str(out/version/'Cargo.toml'),'--target-dir',str(target),'--quiet']
    if profile=='arbitrary_precision':args+=['--features','json-arbitrary']
    stamp=time.monotonic()
    p=subprocess.run(args,env=env,input=(out/'cases.jsonl').read_bytes(),capture_output=True,timeout=120)
    name=f'{version}-{profile}'
    (out/(name+'.stdout')).write_bytes(p.stdout);(out/(name+'.stderr')).write_bytes(p.stderr)
    record={'name':name,'command':args,'returncode':p.returncode,'elapsed_s':time.monotonic()-stamp,'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest(),'lock_after_sha256':hashlib.sha256((out/version/'Cargo.lock').read_bytes()).hexdigest()}
    receipt['runs'].append(record)
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(record),flush=True)
    if p.returncode!=0:raise RuntimeError(f'codec run failed: {name}')
    rows={}
    for line in p.stdout.decode().splitlines():
        label,op,flag,hexdata=line.split('\t')
        assert (label,op) not in rows
        rows[(label,op)]={'flag':flag=='true','hex':hexdata}
    all_rows[(version,profile)]=rows
comparison={'registered_cases':reg['case_count'],'same_raw_input':{},'old_canonical_replay':{}}
for profile in profiles:
    old,new=all_rows[('1.0.149',profile)],all_rows[('1.0.157',profile)]
    assert set(old)==set(new)
    differences=[{'label':k[0],'operation':k[1],'old':old[k],'new':new[k]} for k in old if old[k]!=new[k]]
    comparison['same_raw_input'][profile]={'observations':len(old),'differences':differences}
    canonical=[{'label':label,'raw':bytes.fromhex(row['hex']).decode()} for (label,op),row in old.items() if op=='value']
    replay_bytes=(''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in canonical)).encode()
    (out/(profile+'-old-canonical.jsonl')).write_bytes(replay_bytes)
    binary=root/'codec-target'/f'1.0.157-{profile}'/'debug/trnm-json-codec-audit'
    p=subprocess.run([str(binary)],input=replay_bytes,capture_output=True,timeout=20)
    (out/(profile+'-canonical-replay.stdout')).write_bytes(p.stdout);(out/(profile+'-canonical-replay.stderr')).write_bytes(p.stderr)
    assert p.returncode==0
    replay={}
    for line in p.stdout.decode().splitlines():
        label,op,flag,hexdata=line.split('\t');replay[(label,op)]={'flag':flag=='true','hex':hexdata}
    assert set(old)==set(replay)
    changes=[{'label':k[0],'operation':k[1],'old':old[k],'new':replay[k]} for k in old if old[k]['hex']!=replay[k]['hex'] or (k[1]=='account' and old[k]['flag']!=replay[k]['flag'])]
    canon_fail=[label for (label,op),row in replay.items() if op=='value' and not row['flag']]
    comparison['old_canonical_replay'][profile]={'cases':len(canonical),'observations':len(old),'new_noncanonical':canon_fail,'byte_or_account_acceptance_changes':changes,'returncode':p.returncode,'stdout_sha256':hashlib.sha256(p.stdout).hexdigest()}
(out/'comparison.json').write_text(json.dumps(comparison,indent=2)+'\n')
print(json.dumps({'same_raw_differences':{k:len(v['differences']) for k,v in comparison['same_raw_input'].items()},'old_canonical_byte_changes':{k:len(v['byte_or_account_acceptance_changes']) for k,v in comparison['old_canonical_replay'].items()},'old_canonical_rejected':{k:v['new_noncanonical'] for k,v in comparison['old_canonical_replay'].items()}}),flush=True)

