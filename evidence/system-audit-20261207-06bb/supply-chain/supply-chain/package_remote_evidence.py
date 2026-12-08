from pathlib import Path
import json,tarfile,hashlib,subprocess
r=Path('/home/qq/chain-supply-chain-06bb')
o=r/'supply-evidence-bundle-v1.tar.gz'
selected=[]
for p in r.iterdir():
 if p.is_file() and not p.name.startswith('.') and p.suffix in ('.json','.stdout','.stderr','.diff','.txt','.toml'):
  selected.append(p)
selected += [r/'serde-json-index.jsonl',r/'serde_json-1.0.149.crate',r/'serde_json-1.0.157.crate']
for name in ['official-index','codec-control','feature-graph']:
 for p in (r/name).rglob('*'):
  if p.is_file() and not p.is_symlink():selected.append(p)
# Full official advisory DB content without git internals, pinned externally by receipt.
for p in (r/'advisory-db/crates').rglob('*.md'):selected.append(p)
for name in ['README.md','LICENSE','LICENSE-APACHE','LICENSE-MIT']:
 p=r/'advisory-db'/name
 if p.is_file():selected.append(p)
records=[]
for p in sorted(set(selected)):
 b=p.read_bytes();records.append({'path':str(p.relative_to(r)),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
manifest={'root':str(r),'files':records,'scope':'Original scans including failures, fixed scans, official index full responses, source-pinned codec controls and Cargo feature graph; no cache/target binaries; full pinned advisory markdown included.'}
(r/'supply-evidence-bundle-v1-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
with tarfile.open(o,'w:gz') as tf:
 for rec in records:tf.add(r/rec['path'],arcname=rec['path'],recursive=False)
 tf.add(r/'supply-evidence-bundle-v1-manifest.json',arcname='supply-evidence-bundle-v1-manifest.json',recursive=False)
b=o.read_bytes()
summary={'archive':str(o),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'files':len(records),'uncompressed_bytes':sum(x['bytes'] for x in records),'manifest_sha256':hashlib.sha256((r/'supply-evidence-bundle-v1-manifest.json').read_bytes()).hexdigest()}
(r/'supply-evidence-bundle-v1-receipt.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))

