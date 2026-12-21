"""Independent frozen-byte review; no native execution or performance rerun."""
from pathlib import Path
import hashlib,json,re,tarfile
R=Path(__file__).parent; E=R/'frozen/evidence'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
a=R/'storage-r6-ready-quantum-evidence-20261221.tar.xz'
assert a.stat().st_size==841240 and sha(a.read_bytes())=='24dbf7bdca46759d8c918f81622c1a84692eff4574d673e56fdeab9aba54ae32'
m=read(E/'MANIFEST.json'); expected={x['path']:x for x in m['files']}
assert len(expected)==len(m['files'])==245 and sum(x['bytes'] for x in expected.values())==9689181
with tarfile.open(a,'r:xz') as t:
 all_members=t.getmembers();assert all(x.isfile() or x.isdir() for x in all_members)
 members=[x for x in all_members if x.isfile()];assert len(members)==246
 expected_dirs={str(d) for n in set(expected)|{'evidence/MANIFEST.json'} for d in Path(n).parents if str(d)!='.'}
 assert {x.name for x in all_members if x.isdir()}==expected_dirs
 assert {x.name for x in members}==set(expected)|{'evidence/MANIFEST.json'}
 for x in members:
  assert '..' not in Path(x.name).parts
  b=t.extractfile(x).read();assert b==(R/'frozen'/x.name).read_bytes()
  if x.name in expected:assert len(b)==expected[x.name]['bytes'] and sha(b)==expected[x.name]['sha256']
g=read(E/'native-gates-v1/receipt.json')
assert g['base_commit']=='887803518ebaaad11256c34332beb5f4241e83ee' and g['status']=='PASS_R6_SCOPED_GATES'
b=(E/'native-gates-v1/source-before-gates.json').read_bytes()
assert b==(E/'native-gates-v1/source-after-gates.json').read_bytes()
assert sha(b)==g['source_manifest_sha256']=='65612254bea8bad712cbe2a5f7219f0aa483b1508a096371b4bcf0989f048ab3'
assert g['materialized_entries']==3412 and g['sparse_absent_entries']==42772
count=0;names=set()
for x in g['steps']:
 assert x['exit_code']==0
 for suffix in ['stdout','stderr']:
  b=(E/'native-gates-v1'/(x['name']+'.'+suffix)).read_bytes()
  assert len(b)==x[suffix+'_bytes'] and sha(b)==x[suffix+'_sha256']
  if suffix=='stdout' and 'test' in x['argv']:
   f=re.findall(r'test result: ok\.\s+(\d+) passed; (\d+) failed; (\d+) ignored;',b.decode())
   assert len(f)==1 and f[0][1:]==('0','0');count+=int(f[0][0])
   names.update(re.findall(r'^test (\S+) \.\.\. ok$',b.decode(),re.M))
assert count==32 and len(names)==20
sources=[]
for f in (E/'executed-source').rglob('*'):
 if f.is_file():
  rel=f.relative_to(E/'executed-source');assert f.read_bytes()==(R/'formatted-candidate-v1'/rel).read_bytes();sources.append(str(rel))
assert len(sources)==8
v2=E/'ext4-ready-quantum-abba-v2';p=read(v2/'preregistration.json')
assert sha((v2/'preregistration.json').read_bytes())=='6f00d27660c728d574d2fb5e72d33ed70cd1db1eb1bfedbcd011c8871b7d7a5a'
assert sha((v2/'input-native-driver.py').read_bytes())==p['input_native_driver_sha256']=='1a757f79b0d51dc538a5741f4e438daa6b41f0daefd2e423c05750e8d3bb3d7c'
assert p['order']==['A1','B1','B2','A2'] and [x['quantum'] for x in p['invocations']]==[1,64,64,1]
cohorts={}
for x in [p['legacy_phase_compatibility'],*p['invocations']]:
 d=v2/x['id'];identity=read(d/'identity-before.json');assert identity==read(d/'identity-after.json')
 for k in ['base_commit','source_manifest_sha256','default_binary','feature_binary','lock_sha256']:assert identity[k]==g[k]
 s=read(d/'summary.json');assert s['native_exit_code']==0 and not s['timed_out'] and s['parse_errors']==[]
 assert s['observations']==s['pass_observations']==x['planned_observations'] and s['actual_ext4_path_evidence_complete']
 raw=(d/'native.stdout').read_bytes();assert sha(raw)==s['raw_stdout_sha256'] and (d/'native.stderr').read_bytes()==b''
 probe=read(d/'actual-tempfile-paths.json');trigger=probe['trigger']
 assert probe['complete'] and probe['source_observed'] and probe['destination_observed'] and not probe['errors']
 assert trigger['observed'] and not trigger['errors'] and 1<=trigger['prefix_reads']<=8 and trigger['prefix_bytes_read']<=524288
 assert 1<=probe['polls']<=31 and trigger['first_line_sha256']==sha(raw.splitlines()[0])
 assert all(c['actual_open_path'].startswith(x['TMPDIR']+'/') and c['st_dev']==p['filesystem']['st_dev'] and c['device_matches_preregistered_ext4'] for c in probe['captures'])
 assert s['native_monotonic_wall_ns']<=1100*10**9
 cohorts[x['id']]={'observations':s['observations'],'actual_ext4_roles_complete':True,'native_monotonic_wall_ns':s['native_monotonic_wall_ns'],'raw_sha256':sha(raw)}
v1=E/'ext4-ready-quantum-abba-v1';assert not any((v1/n).exists() for n in ['A1','B1','B2','A2'])
prior=read(v1/'phase-compat/actual-tempfile-paths.json');assert not prior['complete'] and not prior['destination_observed']
assert read(v1/'phase-compat/summary.json')['native_exit_code']==0
freeze=read(E/'final-freeze-receipt.json');assert freeze['prior_v1_ABBA_runs']==0 and freeze['all_current_failures_preserved']
assert not freeze['native_binaries_in_archive'] and not freeze['whole_chain_qualification']
out={'schema':'root-r6-frozen-evidence-review-v1','status':'PASS_COMPONENT_EVIDENCE_REVIEW','archive_bytes':a.stat().st_size,'archive_sha256':sha(a.read_bytes()),'archive_regular_members':246,'archive_directory_members':35,'manifest_bound_files':245,'native_gate_commands':len(g['steps']),'test_executions':count,'distinct_test_names':len(names),'actual_source_files_equal_frozen_candidate':sorted(sources),'materialized_source_entries':3412,'sparse_entries_not_verified':42772,'v2_cohorts':cohorts,'v1_native_functional_success_with_environment_evidence_failure_retained':True,'v1_ABBA_invocations':0,'native_binaries_in_archive':False,'new_native_executions':0,'whole_chain_qualification':False}
(R/'ROOT_EVIDENCE_REVIEW.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
