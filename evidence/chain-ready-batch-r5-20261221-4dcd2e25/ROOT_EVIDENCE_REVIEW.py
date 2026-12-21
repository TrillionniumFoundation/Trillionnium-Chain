from pathlib import Path
import hashlib,json,math,re,statistics
r=Path(__file__).resolve().parent;f=r/'frozen';e=f/'evidence'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((e/'MANIFEST.json').read_text());assert len(m['files'])==m['file_count']==204
expected=set()
for x in m['files']:
 p=f/x['path'];assert p.is_file() and not p.is_symlink()
 assert p.stat().st_size==x['bytes'] and sha(p)==x['sha256'];expected.add(x['path'])
assert {str(p.relative_to(f)) for p in f.rglob('*') if p.is_file()}==expected|{'evidence/MANIFEST.json'}
assert sum(x['bytes'] for x in m['files'])==8039821
archive=r/'storage-r5-ready-batch-evidence-20261221.tar.xz'
assert archive.stat().st_size==807420 and sha(archive)=='c8d5dd0719fde6fd174ef8c1f86aa4d024e4bd43b3dd6e1b2c66cbcc90772b30'
g=e/'complete-gates-v2';receipt=json.loads((g/'receipt.json').read_text());tests={}
for step in receipt['steps']:
 assert step['exit_code']==0
 for stream in ['stdout','stderr']:
  p=g/(step['name']+'.'+stream);assert p.stat().st_size==step[stream+'_bytes'] and sha(p)==step[stream+'_sha256']
 if step['argv'][1]=='test':
  matches=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;', (g/(step['name']+'.stdout')).read_text())
  assert len(matches)==1 and matches[0][1:]==('0','0');tests[step['name']]=int(matches[0][0])
assert list(tests.values())==[2,1,1,5,2,7,1,5]
assert (g/'source-before-gates.json').read_bytes()==(g/'source-after-gates.json').read_bytes()
v1=e/'apply-and-gate-v1';failure=json.loads((v1/'failure.json').read_text())
assert failure['status']=='FAILED_PRESERVED' and failure['steps'][-1]['exit_code']==101
assert 'Disk quota exceeded' in (v1/'09-ready-batch-default.stderr').read_text()
assert (v1/'09-ready-batch-default.stdout').stat().st_size==0
assert (v1/'source-before-gates.json').read_bytes()==(g/'source-before-gates.json').read_bytes()
exp=e/'ext4-ready-batch-abba-v1';by={};end=0;totals={'chunks':0,'batches':0,'rows':0};primary={}
for name in ['A1','B1','B2','A2']:
 d=exp/name;s=json.loads((d/'summary.json').read_text());assert s['native_exit_code']==0
 assert s['native_start_unix_ns']>end;end=s['native_end_unix_ns']
 assert (d/'identity-before.json').read_bytes()==(d/'identity-after.json').read_bytes()
 raw=(d/'native.stdout').read_bytes();assert hashlib.sha256(raw).hexdigest()==s['raw_stdout_sha256']
 items=[json.loads(x) for x in raw.decode().splitlines()];assert len(items)==42
 obs=[x['observation'] for x in items if x.get('event')=='observation'];assert len(obs)==36
 for o in obs:
  calc=o['payload_bytes']*1e9/(2**20*o['complete_transfer_wall_ns'])
  assert math.isclose(calc,o['verified_goodput_mib_s'],rel_tol=1e-12)
  if name.startswith('B') and o['mode'].startswith('parallel_'):
   b=o['ready_batch_publication'];assert b['largest_batch']==1
   assert b['published_chunks']==b['successful_batches'];totals['chunks']+=b['published_chunks'];totals['batches']+=b['successful_batches'];totals['rows']+=1
 selected=sorted((o for o in obs if (o['payload_bytes'],o['mode'],o['source_budget_on'])==(33554432,'parallel_2_w64',True)),key=lambda o:o['repeat'])
 assert len(selected)==3;by[name]=selected;primary[name]=statistics.median(o['verified_goodput_mib_s'] for o in selected)
assert totals=={'chunks':240,'batches':240,'rows':48}
ratios=[by[b][i]['verified_goodput_mib_s']/by[a][i]['verified_goodput_mib_s'] for a,b in [('A1','B1'),('A2','B2')] for i in range(3)]
ratio=math.exp(math.fsum(math.log(x) for x in ratios)/6)
saved=json.loads((exp/'independent-v1/summary.json').read_text())['primary_condition']
assert math.isclose(ratio,saved['B_over_A_paired_geometric_goodput_ratio'],rel_tol=1e-14)
out={'schema':'r5-root-independent-evidence-review-v1','manifest_files_verified':204,'archive_sha256':sha(archive),'gate_commands_verified':len(receipt['steps']),'scoped_test_counts':tests,'original_tmp_failure_preserved':True,'same_source_across_build_recovery':True,'ordered_nonoverlapping_native_invocations':4,'complete_observations':144,'batch_totals':totals,'primary_invocation_medians':primary,'primary_paired_geometric_ratio':ratio,'primary_order_median_ratios':[primary['B1']/primary['A1'],primary['B2']/primary['A2']],'native_executions_added':0,'performance_benefit_established':False}
(r/'ROOT_EVIDENCE_REVIEW.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
