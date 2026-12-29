from pathlib import Path
import hashlib, json, os, re, shutil, stat, subprocess, zipfile

ROOT = Path('/home/qian-qi/trnm-root-849732-integration-r1')
TRANSFER = Path('/home/qian-qi/trnm-root-849732-transfer-r1')
BASE = '7579bf2a9191106b502e1d18b4ecc6c103243f6e'
EVIDENCE = ROOT / 'hia/qualification/worker-proc-children-consumer-20261228-8497'
ARCHIVES = {
 'ordinary-inputs-offline-8497.zip': (410956, '4cdbd1c9db96063dab9cc40c26543a7b357cd0b15abdffbe88615ccb7f0a419c'),
 'extended-evidence-offline-8497.zip': (212410, '0f6966ac692477ba1f5953f4637e20d83dfb1da4b03c4c1a451442484a7c5490'),
 'original-producer-receipts-offline-8497.zip': (106497, '87be05b8a69b0601038d4788e6727e66e85c72cfe2bb919690b7ffc201dc5c55'),
 'format-evidence-offline-8497.zip': (22027, '93fef65c09564160758b155d2b3d57a3dc6dbed28b6871ee5021d444321604fc'),
 'ordinary-qualification-offline-8497.json': (87483, '5366647449aff04546acb3e9840e803d09da6970c55d60f8b92e34f57d0ec706'),
}

def identity(raw):
 return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def encoded(value):
 return (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()

def run(argv, timeout=90):
 p = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=timeout)
 print(json.dumps({'argv': argv, 'returncode': p.returncode, 'stdout': p.stdout.decode(errors='replace')[-6000:], 'stderr': p.stderr.decode(errors='replace')[-8000:]}), flush=True)
 if p.returncode: raise RuntimeError('command failed: '+repr(argv))
 return p

def relative(name):
 p=Path(name)
 assert name and not p.is_absolute() and '..' not in p.parts and p.as_posix()==name
 return p

def write(path, raw, mode=0o644):
 assert ROOT == path or ROOT in path.parents
 path.parent.mkdir(parents=True, exist_ok=True)
 assert not path.is_symlink()
 tmp=path.with_name(path.name+'.trnm-8497-new')
 assert not tmp.exists()
 tmp.write_bytes(raw);tmp.chmod(mode);os.replace(tmp,path)

def expand(archive, destination):
 with zipfile.ZipFile(archive) as z:
  names=z.namelist(); assert len(names)==len(set(names))
  for name in names:
   p=relative(name); info=z.getinfo(name)
   assert not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16)
   write(destination/p,z.read(name))

def json_style(raw, value):
 for sort_keys in (False,True):
  for ensure_ascii in (True,False):
   if (json.dumps(value,indent=2,sort_keys=sort_keys,ensure_ascii=ensure_ascii)+'\n').encode()==raw:
    return {'indent':2,'sort_keys':sort_keys,'ensure_ascii':ensure_ascii}
 raise ValueError('unreviewed JSON serialization')

assert run(['git','rev-parse','HEAD']).stdout.decode().strip()==BASE
assert not run(['git','status','--porcelain']).stdout
run(['bash','scripts/project-preflight.sh'])
assert not EVIDENCE.exists(), 'fresh recovery evidence path required'
for name,(size,digest) in ARCHIVES.items():
 raw=(TRANSFER/name).read_bytes(); assert identity(raw)=={'bytes':size,'sha256':digest},name

with zipfile.ZipFile(TRANSFER/'ordinary-inputs-offline-8497.zip') as z:
 manifest=json.loads(z.read('transfer-manifest.json'))
 assert manifest['source_input_count']==87 and manifest['publication_count']==19
 assert set(z.namelist())==set(manifest['sources'])|{'transfer-manifest.json'}
 wanted={}
 for name,row in manifest['sources'].items():
  relative(name);raw=z.read(name)
  assert identity(raw)=={k:row[k] for k in ('bytes','sha256')},name
  assert row['mode'] in (0o644,0o755)
  if name.startswith('source/'):
   wanted[name[len('source/'):]]=(raw,row['mode'])
 assert len(wanted)==106
 before={};installed=[]
 try:
  for name,(raw,mode) in wanted.items():
   path=ROOT/relative(name);assert not path.is_symlink()
   before[name]=(path.read_bytes(),stat.S_IMODE(path.stat().st_mode)) if path.exists() else None
   if before[name]!=(raw,mode):write(path,raw,mode);installed.append(name)
  for name,(raw,mode) in wanted.items():
   path=ROOT/name;assert path.read_bytes()==raw and stat.S_IMODE(path.stat().st_mode)==mode,name
 except BaseException:
  for name in reversed(installed):
   previous=before[name];path=ROOT/name
   if previous is None:path.unlink()
   else:write(path,previous[0],previous[1])
  raise
 EVIDENCE.mkdir(parents=True)
 for name in z.namelist():
  if name.startswith('evidence/'):
   write(EVIDENCE/'profile-refresh'/relative(name[len('evidence/'):]),z.read(name))
 write(EVIDENCE/'profile-refresh-transfer-manifest.json',z.read('transfer-manifest.json'))

expand(TRANSFER/'extended-evidence-offline-8497.zip', EVIDENCE/'extended')
expand(TRANSFER/'original-producer-receipts-offline-8497.zip', EVIDENCE/'profile-refresh-original-producers')
expand(TRANSFER/'format-evidence-offline-8497.zip', EVIDENCE/'format')
write(EVIDENCE/'ordinary-qualification.json',(TRANSFER/'ordinary-qualification-offline-8497.json').read_bytes())
for name in ('extended-evidence-offline-8497.zip','format-evidence-offline-8497.zip'):
 write(EVIDENCE/name,(TRANSFER/name).read_bytes())

session=json.loads((EVIDENCE/'extended/session-report.json').read_bytes())
assert session['source_before']==session['source_after'] and len(session['source_after'])==109
for name,row in session['source_after'].items():
 path=ROOT/relative(name);raw=path.read_bytes()
 assert identity(raw)=={k:row[k] for k in ('bytes','sha256')},name
 assert stat.S_IMODE(path.stat().st_mode)==row['mode'],name
combined=session['complete_combined_all_targets']
assert combined['returncode']==0 and combined['tests']['passed']==472
assert all(combined['tests'][key]==0 for key in ('failed','ignored','filtered'))
assert combined['source_before']==combined['source_after'] and combined['tools_before']==combined['tools_after'] and combined['anyhow_before']==combined['anyhow_after']
fmt_path=EVIDENCE/'format/chain-proc-children-consumer-format-849732b02e3e-r3/report.json'
assert identity(fmt_path.read_bytes())=={'bytes':53911,'sha256':'db16df45b3b268f91e3a6ac75c05e26da5e95d0fa37dfabc4c67bb94030c60f2'}
fmt=json.loads(fmt_path.read_bytes());assert fmt['returncode']==0 and fmt['status']=='PASS' and fmt['automatic_formatting_performed'] is False
assert fmt['source_before']==fmt['source_after'] and fmt['tools_before']==fmt['tools_after']
assert fmt['additional_format_inputs_before']==fmt['additional_format_inputs_after']
assert len(fmt['additional_format_inputs_before'])==19
for name,row in fmt['additional_format_inputs_before'].items():
 raw=(ROOT/relative(name)).read_bytes()
 assert identity(raw)=={k:row[k] for k in ('bytes','sha256')},name

checker=ROOT/'hia/tools/check_migration.py';old=checker.read_text()
start=old.index('_WORKER_PROC_IDENTITY_TEST_WITNESSES = {')
end=old.index('\n\n\n_MEMPOOL_DURABLE_CALLERS',start)
original=old[start:end]
addition=original.replace('_WORKER_PROC_IDENTITY_TEST_WITNESSES','_WORKER_PROC_CHILDREN_TEST_WITNESSES').replace('proc-identity','proc-children').replace('proc_identity','proc_children')
assert '_WORKER_PROC_CHILDREN_TEST_WITNESSES' not in old
new=old[:end]+'\n\n\n# Independent exact child-list callers; these remain Rust test witnesses.\n'+addition+old[end:]
needle='**_MEMPOOL_DURABLE_TEST_WITNESSES, **_WORKER_PROC_IDENTITY_TEST_WITNESSES}'
assert new.count(needle)==1
new=new.replace(needle,'**_MEMPOOL_DURABLE_TEST_WITNESSES, **_WORKER_PROC_IDENTITY_TEST_WITNESSES,\n                   **_WORKER_PROC_CHILDREN_TEST_WITNESSES}')
write(checker,new.encode(),stat.S_IMODE(checker.stat().st_mode))
template=(ROOT/'hia/tests/test_migration_external_worker_proc_witness_paths.py').read_text()
test=template.replace('_WORKER_PROC_IDENTITY_TEST_WITNESSES','_WORKER_PROC_CHILDREN_TEST_WITNESSES').replace('proc-identity','proc-children').replace('proc_identity','proc_children').replace('ExternalWorkerProcWitnessPaths','ExternalWorkerChildrenWitnessPaths')
write(ROOT/'hia/tests/test_migration_external_worker_children_witness_paths.py',test.encode())

inventory=ROOT/'config/hia-migration-additions-v2.json';raw=inventory.read_bytes();data=json.loads(raw);style=json_style(raw,data)
caller_paths=['trillionnium/crates/trnm-worker-agent/'+p for p in ('Cargo.toml','build.rs','build_worker_proc_children.rs','src/main.rs','src/command_runtime_exec.rs','src/command_runtime_proc_children_hia.rs','src/command_runtime_proc_children_tests.rs')]
roster=data['caller_extensions']['worker-agent/proc-children'];assert len(roster)==7
roster.extend(['hia/platform/worker_proc_children_consumer_v1/CONTRACT.md','hia/platform/worker_proc_children_consumer_v1/publish.py','hia/platform/worker_proc_children_consumer_v1/qualify.py','hia/tests/test_worker_proc_children_consumer.py','hia/tests/test_migration_external_worker_children_witness_paths.py',*caller_paths])
assert len(roster)==len(set(roster))==19
write(inventory,(json.dumps(data,**style)+'\n').encode())

receipt={'schema':'trnm.worker-proc-children-recovered-integration.v1','source_commit':BASE,'integration_root':str(ROOT),'original_executor':'offline: exec-server HTTP 502; no unconfirmed staging retried','transport_archives':{name:{'bytes':size,'sha256':digest} for name,(size,digest) in ARCHIVES.items()},'actual_installed_source_or_publication_paths':installed,'source_objects_compared':109,'all_actual_runtime_source_bytes_and_modes_unchanged':True,'complete_combined_passed':472,'format_all_check_passed':True,'format_additional_exact_git_inputs':19,'new_migration_controls_reconstructed_and_rerun':False,'prior_failure_records_retained':True,'physical_arm64_qualified':False,'whole_worker_qualified':False,'whole_chain_native':False,'production_activation':False}
write(EVIDENCE/'recovery-installation.json',encoded(receipt))

readme='''# Ordinary Worker native child-list selection

The ordinary Linux x86-64 Worker now selects the retained HIA child-list parser
with `worker-proc-children-candidate` and
`TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost`. Native parsing performs UTF-8
validation, integer parsing, ordering and deduplication. The ordinary bounded
reader, task union, NotFound handling, whole-scan numeric retry, deadlines and
pidfd ownership remain at their original call sites. Concrete `Utf8Error` and
`ParseIntError` values remain available through the existing anyhow chain.

## Actual ordinary execution

The unchanged [baseline report](ordinary-qualification.json) is 87,483 bytes,
SHA-256 `5366647449aff04546acb3e9840e803d09da6970c55d60f8b92e34f57d0ec706`.
Its 32 source inputs and two generated outputs retain their original bytes.

| Check | Observed result |
| --- | --- |
| Default Worker complete all-target tests | 447 passed; zero failed, ignored or filtered |
| HIA-selected Worker complete all-target tests | 448 passed; zero failed, ignored or filtered |
| Strict Clippy, default and selected | Both pass with -D warnings |
| Actual live, zombie, reaped and cross-task children | Pass through the ordinary scan |
| Original callable suite | All nine methods re-executed on pocket4 |
| Compiled loader | One acceptance and thirteen expected refusals |
| Cargo feature/profile controls | Four expected refusals |

The archive has 55,030 bytes and SHA-256
`6ac2935e5cd07495d191b5299415db355dc1ca2c754c15a731da3ec067be04a5`.
The selected ordinary executable contains its complete 54,168-byte native text;
the default executable does not. Original Cargo optimization, debug information,
overflow checks and debug assertions are recorded in the actual report.

## Extended compositions and complete combined run

The [rog continuation](extended/session-report.json) retains the original
extended qualifier and an additional complete combined run. Its 87 source
inputs, nineteen publication files and three original Git/Cargo inputs remain
unchanged across execution. All 109 byte/mode identities were independently
compared with the recovered integration checkout.

The [original extended report](extended/official-extended/report.json) records
37 passed command expectations. Default and selected complete suites pass
447 and 448 tests again, with both strict Clippy runs. Child-list selection
composes with identity (34 tests), collector (33), pipe (37), pidfd (40), waitid
(39), group signal (39), and all six existing features (57). Each of those
focused process-module runs retains its 405 filtered tests. Combined strict
Clippy also passes.

The additional [complete combined all-target run](extended/complete-combined-all-targets.stdout.raw)
uses all seven features and no test-name filter: **472 passed, zero failed,
ignored or filtered**, across three Rust summaries in 13.802 seconds. Its
473 named lines include the retained nested fault-child output. Full arguments,
environment, exact anyhow artifacts and tool/source intervals remain in the
session report. The extended session lasts 127.606 seconds.

The rog run explicitly uses `--skip-standalone` and references the unchanged
nine-method original callable execution on pocket4. It does not report another
standalone native execution on rog.

## Original producers, formatting and recovery

The [six-profile refresh](profile-refresh/report.json) preserves all original
producer entrypoints and native archive bytes. Eleven binding/manifest files
change; all six retained archive hex files remain unchanged. Original producer
streams are retained under `profile-refresh-original-producers/`. Initial mode
and Cargo discovery/include refusals remain in the evidence.

The [complete workspace formatting receipt](format/chain-proc-children-consumer-format-849732b02e3e-r3/report.json)
records `cargo fmt --all -- --check`, exit zero, empty stdout/stderr, no automatic
formatting and unchanged sources/tools. Nineteen exact original Git Rust files
complete the workspace's path-module formatting closure; both earlier failed
preparation attempts remain alongside the successful report.

The executor disconnected before staging. [Recovery](recovery-installation.json)
uses the original remote archives with matching complete SHA-256 identities.
All 109 qualified objects and nineteen additional formatting inputs match.
Migration caller registration and its six controls were reconstructed from the
retained finite identity-witness implementation and re-executed independently.
The [27 migration controls](migration-controls.stderr.txt) include both original
identity authority and the exact seven-path child-list caller authority.
The inventory remains 558 kernels, 328 foundations and 1,193 HIA sources.

## Remaining scope

The eighteen-carrier x64 and nine-carrier ARM publishers still require an
explicit provenance successor for the three changed ordinary Worker files.
Their historical contracts remain intact. Physical ARM64, complete Worker
retirement, original package retirement, whole-chain native execution and
production activation remain open. These retained executions bind their actual
source snapshots; public-CI and exact committed-source gates remain separate.
'''
write(EVIDENCE/'README.md',readme.encode())

plan=ROOT/'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
raw=plan.read_bytes();title,remaining=raw.split(b'\n',1)
section='''

## 2026-12-28 ordinary Worker child-list native integration (8497)

The child-list HIA callable is now selected in the ordinary Linux x86-64 Worker
through an explicit feature/profile pair. The existing bounded proc reader,
whole-scan retry, error downcasts, cleanup deadlines and pidfd ownership remain
in the real caller. Its native archive remains byte-identical to the previously
qualified 55,030-byte callable.

| Verified work | Evidence |
| --- | --- |
| Six incrementally published batches | `1e7349fc`, `d48402bf`, `4229fe6c`, `21fec679`, `c27883a1`, `7579bf2a` |
| Corrected Bench, all four original methods | 49 actual native calls; 240 retained members; exact published c278 source; local-focused scope |
| Ordinary Worker default / selected | 447 / 448 passed; complete all-target suites; strict Clippy in both profiles |
| All seven Worker features together | 472 passed; zero failed, ignored or filtered; complete all-target run |
| Original extended qualifier | 37 passed command expectations; seven focused compositions retain their original 405 filtered tests |
| Formatting | Original cargo fmt --all -- --check passes; 109 qualified objects and 19 exact formatting inputs stable |
| Source ownership | 558 kernels, 328 foundations, 1,193 HIA sources; 30 Cargo packages; all 26 original packages retained |

Complete actual streams, fixed compiler/archive identities, initial failures,
source intervals and recovered integration receipts are in
[ordinary Worker evidence](../../hia/qualification/worker-proc-children-consumer-20261228-8497/README.md).
The exact source snapshots are recorded; retained local execution is not labelled
as a completed public-CI or whole-chain run.

Next integration obligations are the exact two-stage Worker source provenance
for all eighteen x64 and nine ARM carriers, the current Node publication and
complete default/selected Node execution, and the original V48 current-consumer
groups. Node execution currently retains a physical disk-quota failure for
investigation. All nine global release gates remain open; original package
retirement, physical ARM64 and production activation remain unaccepted.

'''
write(plan,title+section.encode()+remaining)

p=run(['python3','-B','-m','unittest','-v','hia.tests.test_migration_external_worker_children_witness_paths','hia.tests.test_migration_external_worker_proc_witness_paths','hia.tests.test_migration_inventory'],180)
write(EVIDENCE/'migration-controls.stdout.txt',p.stdout)
write(EVIDENCE/'migration-controls.stderr.txt',p.stderr)
assert b'Ran 27 tests' in p.stderr
receipt['new_migration_controls_reconstructed_and_rerun']=True
receipt['status']='PASS'
write(EVIDENCE/'recovery-installation.json',encoded(receipt))
run(['python3','-B','-c','from hia.tools.check_migration import migration_inventory,source_inventory; print(source_inventory(migration_inventory()))'])
for name,row in session['source_after'].items():
 path=ROOT/name;assert identity(path.read_bytes())=={k:row[k] for k in ('bytes','sha256')} and stat.S_IMODE(path.stat().st_mode)==row['mode'],name
assert not run(['git','diff','--check']).stdout
print(json.dumps({'status':'RECOVERED_AND_VERIFIED','actual_installed_paths':installed,'source_objects':109,'migration_tests':27,'format_exact_git_inputs':19}),flush=True)
