from pathlib import Path
import hashlib,json,os,stat,subprocess,sys,zipfile
request=json.loads(sys.stdin.read())
H=request['head'];base=Path(request['base']);root=Path('/tmp/chain-hia-5708534238ec-validation')
assert H=='577cb34d07a5c4a74e44796ec018f27ef3d93d3d'
git=lambda *a:subprocess.check_output(['git','-C',str(root),*a]).decode().strip()
assert git('rev-parse','HEAD')==H
out=base/'package-v1';out.mkdir()
prefix='docs/audit/worker-subreaper-h577-20261231-5708'
payload=out/'payload';destination=payload/prefix;destination.mkdir(parents=True)
rows=[];omitted=[];retained=[]
def digest(raw):return hashlib.sha256(raw).hexdigest()
def encode(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def stable(path):
 before=path.lstat()
 assert stat.S_ISREG(before.st_mode) and before.st_nlink==1, str(path)
 raw=path.read_bytes();after=path.lstat()
 assert (before.st_dev,before.st_ino,before.st_mode,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_mode,after.st_size,after.st_mtime_ns,after.st_ctime_ns),str(path)
 return raw,{'path':str(path),'bytes':len(raw),'sha256':digest(raw),'mode':format(stat.S_IMODE(after.st_mode),'04o'),'device':after.st_dev,'inode':after.st_ino,'mtime_ns':after.st_mtime_ns,'ctime_ns':after.st_ctime_ns}
def add(name,raw,source=None):
 assert not Path(name).is_absolute() and '..' not in Path(name).parts
 target=destination/name;target.parent.mkdir(parents=True,exist_ok=True)
 with target.open('xb') as handle:handle.write(raw)
 target.chmod(0o644)
 assert target.read_bytes()==raw
 row={'path':prefix+'/'+name,'bytes':len(raw),'sha256':digest(raw),'install_mode':'0644','git_mode':'100644'}
 if source is not None:row['retained_source']=source;retained.append(source)
 rows.append(row)
roots={'committed-readback':Path('/tmp/chain-subreaper-committed-readback-5708534238ec-01'),'global-controls':base/'global-controls','isolated-worker-eight':base/'isolated-worker-eight'}
reports={}
for label,source_root in roots.items():
 assert source_root.is_dir()
 for path in sorted(source_root.rglob('*')):
  info=path.lstat()
  if stat.S_ISDIR(info.st_mode):continue
  rel=path.relative_to(source_root);parts=rel.parts
  dependency='runtime-profile' in parts and 'package' in parts and parts.index('package')==parts.index('runtime-profile')+1
  if dependency:
   if stat.S_ISREG(info.st_mode):
    raw,pin=stable(path);pin['kind']='regular'
   else:
    assert stat.S_ISLNK(info.st_mode),str(path)
    target=os.readlink(path);pin={'path':str(path),'bytes':info.st_size,'mode':format(stat.S_IMODE(info.st_mode),'04o'),'kind':'symlink','target':target}
   pin['archive_relative_path']=label+'/'+str(rel);pin['reason']='Reproducible extracted official runtime dependency; original retained in place'
   omitted.append(pin);continue
  raw,pin=stable(path);add(label+'/'+str(rel),raw,pin)
  if str(rel)=='report.json':reports[label]=json.loads(raw)
 assert reports[label]['status']=='PASS' and reports[label]['head']==H,label
global_report=reports['global-controls'];worker_report=reports['isolated-worker-eight'];readback=reports['committed-readback']
assert global_report['tests_run']==48 and global_report['control_module_counts']=={
'hia.tests.test_worker_subreaper_current_v2':15,'hia.tests.test_worker_subreaper_consumer_current_v2':8,
'hia.tests.test_worker_subreaper_current_route_v2':13,'hia.tests.test_worker_runtime_profile':8,
'hia.tests.test_node_history_current_route_lifecycle_v1':4}
assert global_report['actual_catalogue_count']==4032 and global_report['partition_plan_count']==21
assert global_report['complete_source_count']==8385 and worker_report['complete_source_count']==8385
assert worker_report['tests_run']==8 and worker_report['actual_worker_pid']==1395368
assert all(v['source_interval_unchanged'] is True for v in reports.values())
for name in ['global-controls.py','isolated-worker-eight.py','evidence-commit-readback.py']:
 raw,pin=stable(base/'runners'/name);add('observers/executed-or-original/'+name,raw,pin)
add('observers/evidence-commit-readback-portable.py',request['portable_readback'].encode())
add('observers/package-evidence.py',request['package_builder'].encode())
jobs=[]
def parse(value):return value.get('structuredContent') or json.loads(next(x['text'] for x in value['content'] if x['type']=='text'))
for job in request['jobs']:
 status=parse(job['status']);read=parse(job['read']);start=parse(job['start']);jid=status['job_id']
 assert status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable']
 assert not status['timed_out'] and not status['cancelled'] and not any(status['log_truncated'].values())
 assert start['job']['id']==read['job_id']==jid
 for name in ['start','read','status']:add('runtime-jobs/'+jid+'/'+name+'.tool.json',encode(job[name]))
 for stream in ['stdout','stderr']:
  raw=read[stream]['text'].encode()
  assert len(raw)==status['log_bytes'][stream]['stored']==status['log_bytes'][stream]['seen']
  add('runtime-jobs/'+jid+'/'+stream+'.raw',raw)
 if job['role']=='committed-readback':
  args=start['job']['args'];assert args[:2]==['-B','-c']
  add('observers/executed-or-original/committed-readback.py',args[2].encode())
 jobs.append({'role':job['role'],'job_id':jid,'state':status['state'],'exit_code':status['exit_code'],'output_complete':True,'output_durable':True})
package=Path('/tmp/chain-hia-runtime-ci-5708-final/hia-observations/worker-runtime-package/libc6_2.43-2ubuntu2.9_amd64.deb')
raw,pin=stable(package)
assert pin['bytes']==2105392 and pin['sha256']=='7da449937f888e93ff88cdd94a0025b6093a635fe0ff3627a16cf76c1e907754'
dependencies={'schema':'trnm.worker-runtime-retained-dependency-inventory.v1','official_package':pin,'omitted_files':omitted,'original_files_removed':False,'logs_requests_receipts_omitted':False}
add('retained-runtime-dependencies.json',encode(dependencies))
raw,pin=stable(base/'preparation.json');add('preparation.json',raw,pin)
identity={'schema':'trnm.worker-subreaper-final-h-execution-identity.v1','execution_head':H,'source_execution_reports_relabelled':False,'evidence_commit_is_separate':True,'whole_worker_native':False,'whole_chain_native':False,'producer_source_count':102,'native_output_count':2,'qualification_source_count':8385,'executed_control_count':48,'control_module_counts':global_report['control_module_counts'],'actual_routed_catalogue_count':4032,'catalogue_is_discovery_not_executed_tests':True,'partition_plan_count':21,'actual_partition_plans':global_report['actual_partition_plans'],'separately_executed_worker_method_count':8,'worker_methods_overlap_eight_consumer_controls':True,'actual_worker_pid':worker_report['actual_worker_pid'],'actual_worker_parent_pid':worker_report['actual_worker_parent_pid'],'parent_mount_namespace':worker_report['parent_mount_namespace'],'actual_worker_mount_namespace':worker_report['actual_worker_mount_namespace'],'jobs':jobs,'historical_native_and_ordinary_execution_head':'357ab8ad36cc02eefd38143b27a4af49d367ce35','historical_ordinary_counts':{'default':{'unit':437,'flush_bounded_runtime':5,'private_submit_stdio':5,'total':447},'selected':{'unit':439,'flush_bounded_runtime':5,'private_submit_stdio':5,'total':449}},'historical_runs_reexecuted_at_h':False,'later_evidence_head_must_be_read_back_separately':True}
add('execution-identity.json',encode(identity))
readme='''# Worker Subreaper final source-commit qualification

This is retained execution evidence for source commit 577cb34d07a5c4a74e44796ec018f27ef3d93d3d (H). Reports and raw logs keep their original execution identity. A later evidence-only commit E is a separate event; this directory does not claim the H tests ran at E.

## Observed results

| Gate | Actual result | Durable job |
| --- | --- | --- |
| Committed producer and native-output readback | 102 source inputs and 2 native outputs; actual H before and after | 1a2cc6093bc-13a23-4bbc |
| Final current-route controls | 48 passed, zero skipped, 8.409 seconds | 1a2cc9f84f0-13a23-4eea |
| Real isolated Worker consumer execution | 8 methods passed in the actual Worker subprocess | 1a2cc9f9102-13a23-4eec |

The 48 controls comprise 15 current publication/source controls, all 8 current consumer controls, 13 route/collector controls, 8 runtime-profile controls, and 4 shared guarded-suite lifecycle controls. Their exact identifiers are retained in global-controls/report.json and the unmodified unittest log. The separate Worker subprocess executes the same 8 consumer methods through the real worker_suite.run_parallel_suite entry point; it is a separate process-observation gate, not 8 additional unique methods.

The actual routed catalogue contains **4,032 discovered tests**. This is a discovery and partition denominator, not a claim that 4,032 tests executed. The complete-partition-closure.json file retains descriptor(ids, "all", plan) for each of all 21 plans. Each descriptor checks all its partitions. Repeated per-group descriptor runs are not presented as additional coverage.

Both H execution intervals bind the complete 8,385-entry qualification source map. The global gate also retains its full before/after physical size, mode and SHA-256 map. The exact producer roster remains 102 inputs plus 2 native outputs. The catalogue, complete partition closure, source maps, requests, receipts, raw stdout/stderr and runtime control observations are included without rewriting their contents.

## Actual isolated process and runtime identity

The actual Worker PID was **1395368**, its launcher parent and process-group leader **1395367**. The parent mount namespace was **4026531832** and the Worker mount namespace **4026533120**. The package was the pinned official libc6_2.43-2ubuntu2.9_amd64.deb:

- Package: 2,105,392 bytes, SHA-256 7da449937f888e93ff88cdd94a0025b6093a635fe0ff3627a16cf76c1e907754.
- Loaded libc: 2,190,608 bytes, SHA-256 74e5624e4c170ab0583b76f7dd2ccbb84a97abdfbb3aeccd8b20780d2fcbfbfa.
- Loaded loader: 254,864 bytes, SHA-256 762c680e5d2f5c391602b431e5b6c5ee79ee360bf98b86fdc72863da6e98e0dc.

The original Worker receipt validator remains in use. Its source bytes were retained unchanged by the runtime integration. The isolated launcher checks the actual child PID, parent, process group, namespace and pidfd before releasing its launch barrier. The final real Worker receipt carries the actual child PID rather than the wrapper PID. Runtime controls retain nonzero exit 23, reject eight forms of forged identity, reject changed loaded inputs, observe host libraries unchanged, and keep unrelated Worker modules on their existing direct execution path.

Two cleanup regressions were added while preserving all six original runtime controls: failure to create the second pipe must close the first real descriptor pair, and a poll/kill exit race must still perform bounded wait, close the real pidfd, and preserve the original launch exception. Prior failing controls, earlier producer attempts and cross-glibc desktop executions remain separate historical evidence; this H package does not relabel them.

## Producer evidence and older ordinary test counts

The complete native producer and ordinary Rust executions occurred at 357ab8ad36cc02eefd38143b27a4af49d367ce35. Their qualified source and product bytes were read back at H; they were not rerun or relabelled as H executions.

Ordinary default **447** is 437 unit + 5 flush_bounded_runtime + 5 private_submit_stdio. Selected native **449** is 439 unit + 5 + 5. The original raw reports preserve these executable totals, zero failed/ignored/measured/filtered results, and locked offline Clippy checks. The retained original archive is chain-subreaper-final-evidence-before-committed-5708534238ec.tar.gz, 11,530,801 bytes, SHA-256 a97d71d27f281fa6a3fee9af82bbf6ba69535915ddec8603538a7045f6b10742.

Native products read back at H:

| Product | Bytes | SHA-256 |
| --- | ---: | --- |
| worker_subreaper_selfhost.manifest | 10,718 | 3a5a03451febcd203bcaf90ae676b42f0fb051cdcbdc51b547f9627f667da939 |
| worker_subreaper_selfhost.hex | 81,921 | c9e8b6bbc78437b1fee24c8848c147c557205507897948420cd7eb6954adb47e |

The manifest serializes the retained 80 loader-source inputs. The full 102-input current producer interval and committed readback are bound separately by their complete reports. These results do not imply that all Worker lifecycle or whole-chain native migration gates are closed.

## Finite producer and global observer boundary

The finite producer binds the sources that produce or directly validate this native publication. Global routing, catalogue collection and partition observation use the full qualify.sources() interval. Recursively adding the current Node owner provider/epoch into the Worker producer would form a hash cycle because that Node epoch already binds the Worker native manifest. The explicit 102-input producer and complete 8,385-input qualification observation avoid that cycle while retaining the actual executed routing inputs.

Evidence is installed only below docs/audit/worker-subreaper-h577-20261231-5708/, outside the source map, as checked by the real H global gate. No evidence is installed under a source-discovered .hepta path or over an existing compiler-binding/qualification authority.

## Raw retention and installation

Original evidence files are unchanged. Install copies preserve exact bytes and use Git regular-file mode 100644. The manifest records each payload's original path, physical mode and digest where applicable. Original private 0600 evidence files are not chmodded or passed off as production-mode inputs.

All logs, requests, receipts, control observations, complete catalogues, partition results, source maps and reports are retained. The only omitted runtime tree entries are reproducible files and symlinks below runtime-profile/package/, created by extracting the fixed official package. Their exact paths, modes, sizes, digests or symlink targets appear in retained-runtime-dependencies.json; originals remain in place. An intentionally modified runtime-input fixture keeps its actual observed digest instead of being replaced with pristine package bytes. The original package identity is recorded independently.

The external install manifest lists every archive member, including manifest.json, with byte length, SHA-256 and intended Git mode. The ZIP digest lives outside the ZIP, avoiding self-reference. The package builder reads only the fixed central source tree and writes only its home evidence directory.

## Evidence-only commit E

The original source contract checks that the requested committed head is the actual checkout HEAD before and after readback. After committing evidence, call publish.verify_existing(Path(actual_checkout), E), not verify_existing(..., H) on an E checkout.

The observers/evidence-commit-readback-portable.py file is a prepared, unexecuted external readback observer. Its JSON standard input contains head (E), source_head (H), root (the actual E checkout), evidence_root (this installed evidence directory), output (a fresh external directory), and evidence_paths (the exact approved evidence-only paths). It checks H ancestry, the finite Git delta, complete source-map membership, producer/native/global bytes and modes, and the original committed readback at E. Its report explicitly records **zero tests executed at E**. E's hash belongs in that external readback receipt and is not inserted into files belonging to E itself.
'''
add('README.md',readme.encode())
for pin in retained:
 raw,current=stable(Path(pin['path']))
 assert all(current[k]==pin[k] for k in ('bytes','sha256','mode','device','inode','mtime_ns','ctime_ns')),pin['path']
assert git('rev-parse','HEAD')==H
manifest={'schema':'trnm.worker-subreaper-final-h-evidence-manifest.v1','source_execution_head':H,'install_prefix':prefix,'payload_file_count':len(rows),'original_evidence_mutated':False,'source_tree_mutated':False,'runtime_dependency_count':len(omitted),'payload_files':list(rows),'identity':identity}
add('manifest.json',encode(manifest))
archive=out/'chain-worker-subreaper-H577-final-evidence-5708534238ec-v1.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for row in rows:
  path=payload/row['path'];raw=path.read_bytes()
  assert len(raw)==row['bytes'] and digest(raw)==row['sha256']
  member=zipfile.ZipInfo(row['path'],(2026,12,31,0,0,0));member.compress_type=zipfile.ZIP_DEFLATED;member.create_system=3;member.external_attr=(stat.S_IFREG|0o644)<<16
  z.writestr(member,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and z.namelist()==[row['path'] for row in rows]
 for row in rows:assert digest(z.read(row['path']))==row['sha256']
archive_raw=archive.read_bytes()
install={'schema':'trnm.worker-subreaper-final-h-evidence-install.v1','status':'PASS','source_execution_head':H,'archive':{'path':str(archive),'bytes':len(archive_raw),'sha256':digest(archive_raw)},'install_prefix':prefix,'file_count':len(rows),'files':rows,'executed_controls':48,'executed_worker_methods':8,'discovered_catalogue_count':4032,'partition_plan_count':21,'all_payload_bytes_verified_after_packaging':True,'central_source_head_unchanged':True}
install_path=out/'install-manifest.json';install_path.write_bytes(encode(install));install_path.chmod(0o644);archive.chmod(0o644)
result={'status':'PASS','head':H,'archive':install['archive'],'install_manifest':{'path':str(install_path),'bytes':install_path.stat().st_size,'sha256':digest(install_path.read_bytes())},'payload_file_count':len(rows),'omitted_runtime_dependency_count':len(omitted),'payload_bytes':sum(row['bytes'] for row in rows),'execution_jobs':jobs}
(out/'package-result.json').write_bytes(encode(result))
print(json.dumps(result,sort_keys=True))
