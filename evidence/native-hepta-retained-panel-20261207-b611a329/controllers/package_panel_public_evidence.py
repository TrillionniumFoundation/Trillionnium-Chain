"""Copy an explicit public allowlist; never include private label databases."""
from pathlib import Path
import collections
import hashlib
import json
import shutil
import subprocess
import zipfile

ROOT=Path('/home/qq/work/chain-retained-panel-b611')
OUT=ROOT/'public-evidence-v1'
OUT.mkdir(mode=0o700)
source=ROOT/'source'
final=json.loads((ROOT/'validation-v2/FINAL_SOURCE_AND_VALIDATION.json').read_bytes())
assert (ROOT/'validation-v2/final-wire/RESULTS.json').is_file()
manifest={}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def copy(path, name):
    assert path.is_file() and not path.is_symlink()
    assert name not in manifest and '..' not in Path(name).parts
    assert not path.name.endswith(('.sqlite','.sqlite-wal','.sqlite-shm'))
    raw=path.read_bytes()
    assert len(raw)<4*1024*1024, (str(path),len(raw))
    dest=OUT/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(raw)
    manifest[name]=dict(bytes=len(raw),sha256=sha(raw),original_path=str(path))

groups={}
for campaign in ['campaign-v1','campaign-v2','campaign-v3','validation-v2/final-wire']:
    root=ROOT/campaign
    for name in ['INTENT.json','RESULTS.json']:
        if (root/name).exists():copy(root/name,campaign+'/'+name)
    stats=collections.defaultdict(lambda:dict(commands=0,command_wall_seconds_sum=0.,nonzero_or_unknown=0))
    for p in sorted((root/'commands').glob('*.json')):
        copy(p,campaign+'/commands/'+p.name)
        row=json.loads(p.read_bytes())
        s=stats[row['argv'][1]]
        s['commands']+=1
        s['command_wall_seconds_sum']+=row['observed_wall_seconds']
        s['nonzero_or_unknown']+=row['returncode']!=0
    unique={}
    for p in sorted(root.glob('**/process-owner/attempts/*/owned/RESULT.json')):
        relative=str(p.relative_to(root))
        copy(p,campaign+'/worker-cost/'+relative)
        value=json.loads(p.read_bytes())
        unique.setdefault(sha(p.read_bytes()),value)
        collector=p.parent/'owned/collector'
        for filename in ['result.json','stderr.log']:
            if (collector/filename).is_file():
                copy(collector/filename,campaign+'/worker-cost/'+str((collector/filename).relative_to(root)))
    groups[campaign]=dict(command_groups=dict(stats),distinct_retained_process_cost_receipts=len(unique),
        observed_owned_cpu_ns_sum=sum(v['owned_observation']['cpu_ns'] for v in unique.values()
                                      if v['owned_observation']['cpu_ns'] is not None),
        unknown_cpu_receipts=sum(v['owned_observation']['cpu_ns'] is None for v in unique.values()),
        scope='collector wait4 plus reaped descendants; excludes caller preparation, training and GPU',
        command_walls_can_overlap=True, full_physical_cost_coverage=False)

for directory in ['validation-v1','validation-v2']:
    root=ROOT/directory
    for p in sorted(root.iterdir()):
        if p.is_file() and (p.suffix in {'.stdout','.stderr','.json'}):
            copy(p,directory+'/'+p.name)
for p in sorted((ROOT/'validation-v2/campaign-v3-source').rglob('*')):
    if p.is_file():copy(p,'tested-campaign-v3-source/'+str(p.relative_to(ROOT/'validation-v2/campaign-v3-source')))
for name,expected in final['source_sha256'].items():
    assert sha((source/name).read_bytes())==expected
    copy(source/name,'final-source/'+name)
copy(source/'trillionnium/Cargo.lock','final-source/trillionnium/Cargo.lock')

jobs=['1a24fae2587-e37d-16de8','1a24fafb091-e37d-16dfe','1a24fb3ee9c-e37d-16e2f',
      '1a24fb5bbd5-e37d-16e3c','1a24fb9015e-e37d-16e70','1a24fbabd24-e37d-16e88',
      '1a24fbd1725-e37d-16ea0','1a24fc90b0b-e37d-16f16','1a24fcd7851-e37d-16f4c',
      '1a24fcf15c3-e37d-16f63','1a24fdf5c04-e37d-170a6','1a24fe0344a-e37d-170b9',
      '1a24fe12046-e37d-170cb','1a24fe1d193-e37d-170d1']
for job in jobs:
    root=Path('/home/qq/.local/state/hepta-runtime-mac-worker/jobs')/job
    for name in ['stdout.log','stderr.log','request.json','started.json','launch.json','exit.json','exit.witness.json']:
        p=root/name
        if p.is_file():copy(p,'runtime-jobs/'+job+'/'+name)

summary=dict(schema='native-retained-panel-public-evidence-v1',source_base=final['source_base'],
    groups=groups,private_label_databases_included=False,blinding_secrets_included=False,
    actual_campaign_v3_checks=28,actual_campaign_v3_commands=115,
    final_actual_wire_checks=2,final_actual_wire_variant='process_refusal',
    full_repository_source_gate='failed: inherited sparse checkout omits tracked historical evidence',
    independent_evaluation=False,useful_work_authorized=False,settlement=False)
(OUT/'OBSERVED_COSTS_AND_SCOPE.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
raw=(OUT/'OBSERVED_COSTS_AND_SCOPE.json').read_bytes()
manifest['OBSERVED_COSTS_AND_SCOPE.json']=dict(bytes=len(raw),sha256=sha(raw),derived=True)
assert sum(v['bytes'] for v in manifest.values())<16*1024*1024
(OUT/'MANIFEST.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
archive=ROOT/'public-evidence-v1.zip'
assert not archive.exists()
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in sorted(OUT.rglob('*')):
        if p.is_file():z.write(p,str(p.relative_to(OUT)))
print(json.dumps(dict(archive=str(archive),bytes=archive.stat().st_size,sha256=sha(archive.read_bytes()),
    files=len(manifest)+1,uncompressed_bytes=sum(v['bytes'] for v in manifest.values()),summary=summary),sort_keys=True))
