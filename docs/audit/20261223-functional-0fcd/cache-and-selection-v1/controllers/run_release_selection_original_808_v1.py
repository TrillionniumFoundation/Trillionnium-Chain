"""Execute only the eight existing release-selection methods from the retained 808 ELF."""
from pathlib import Path
import hashlib,importlib.util,json,re,subprocess,sys,traceback
ROOT=Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
PARENT=Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
OUT=PARENT/'release-selection-original-808-v1'
SOURCE='8089632b9307882fdade69e20d951bcdcf6d3d15'
HOST_HEAD='a5c88c2d22a23b5a613ad8369684fb3bd09b8362'
ELF=Path('/home/qian-qi/chain-audit-0fcd639f67e3-target-20261223/debug/deps/trnm_data_availability-021b7cee2923eda4')
PRIOR=PARENT/'storage-bep52-serial-unchanged-01.json'
PRIOR_SHA='1938fe968c0d5031b9829fce28867f1e52856259e406332ac5156b2f603f6a4e'
ELF_SHA='7aee7e1778fe2b525b77d121a16d8afff214ac166dfbf1f435a4285bad34cfc0'
INITIAL_OBSERVED_BYTES=162619568
SELECTOR='cell::residency::release_selection::tests::'
NAMES=tuple(SELECTOR+n for n in (
 'complete_release_switch_pins_both_closures_and_reuses_shared_chunks',
 'complete_release_switch_rejects_stale_aba_and_foreign_tickets',
 'incomplete_successor_and_actual_tensor_mismatch_preserve_complete_selection',
 'cancelled_expired_and_underbudget_switches_preserve_selected_release',
 'complete_release_upgrade_is_explicit_and_legacy_selected_paths_refuse',
 'selected_release_admission_rejects_wrong_complete_pins_and_current_contexts',
 'selected_release_task_cancellation_is_latched_and_old_task_id_refuses',
 'restart_rehydrates_bytes_without_restoring_selection_or_old_ticket'))
def require(ok,message):
 if not ok:raise ValueError(message)
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(name,value):
 with (OUT/name).open('x') as f:json.dump(value,f,indent=2,sort_keys=True);f.write('\n')
def elf_identity():
 require(ELF.is_file() and ELF.resolve()==ELF,'Original ELF missing or linked')
 return identity(ELF.read_bytes())
cache=json.loads((PARENT/'dependency-cache-restore-v1/summary.json').read_bytes())
require(cache['ready_for_controller_v2'] is True,'Dependency restoration has not completed successfully')
OUT.mkdir(mode=0o700,exist_ok=False);sys.dont_write_bytecode=True
report={'schema':'original-808-release-selection-functional-v1','status':'FAIL',
 'binary_source_commit':SOURCE,'host_checkout_commit':HOST_HEAD,'candidate_a5_qualification':False,
 'historical_elf_size_recorded':False,'historical_identity_basis':'Exact full-file SHA-256 from unchanged original receipt',
 'newly_observed_elf_size_bytes':INITIAL_OBSERVED_BYTES,'cargo_invoked':False,'recompiled':False,
 'tests_executed':False,'production_activation':False,'whole_chain_qualified':False}
before=None;commands=None
try:
 prior_raw=PRIOR.read_bytes();prior=json.loads(prior_raw)
 require(identity(prior_raw)['sha256']==PRIOR_SHA and prior['source']==SOURCE and prior['exit_code']==0,'Original receipt changed')
 require(prior['test_binaries']==[{'path':str(ELF),'sha256':ELF_SHA}],'Original binary pin differs')
 before=elf_identity();report['elf_before']=before
 require(before=={'bytes':INITIAL_OBSERVED_BYTES,'sha256':ELF_SHA},'Original ELF changed; execution refused')
 (OUT/'prior-bep52-receipt.json').write_bytes(prior_raw)
 settings=json.loads((PARENT/'final-native-settings.json').read_bytes())
 frozen=ROOT/'hia/platform/node_init_cleanup_v1'
 require(hashlib.sha256((frozen/'qualification_common.py').read_bytes()).hexdigest()=='b32327fbcdad324453fdbaea73dd2b3a27c1582b7402ba2f0386dbbf0e0c060f','Frozen command recorder changed')
 sys.path.insert(0,str(frozen))
 spec=importlib.util.spec_from_file_location('_release_selection_common',frozen/'qualification_common.py')
 common=importlib.util.module_from_spec(spec);spec.loader.exec_module(common)
 env={'HOME':settings['home'],'PATH':settings['rust_bin']+':/usr/bin:/bin',
      'LD_LIBRARY_PATH':str(Path(settings['rust_bin']).parent/'lib'),'TMPDIR':str(OUT/'tmp'),
      'LC_ALL':'C.UTF-8','LANG':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1'}
 Path(env['TMPDIR']).mkdir()
 head=subprocess.check_output(['/usr/bin/git','--no-replace-objects','rev-parse','HEAD'],cwd=ROOT,env=env,text=True).strip()
 require(head==HOST_HEAD,'Host checkout changed before original-ELF check')
 source_path='trillionnium/crates/trnm-data-availability/src/cell/residency/release_selection/tests.rs'
 original_source=subprocess.check_output(['/usr/bin/git','--no-replace-objects','show',SOURCE+':'+source_path],cwd=ROOT,env=env)
 require((ROOT/source_path).read_bytes()==original_source,'Selection test source differs from original 808')
 source_names=re.findall(r'(?m)^#\[test\]\nfn ([a-z0-9_]+)\(',original_source.decode())
 require(set(SELECTOR+n for n in source_names)==set(NAMES) and len(source_names)==8,'Original source roster differs')
 report['test_source']={'path':source_path,**identity(original_source)}
 commands=common.Commands(ROOT/'trillionnium',OUT);report['commands']=commands.records
 raw=commands.run('original-elf-roster',[ELF,SELECTOR,'--list'],env,timeout=120)
 listed=[line[:-6] for line in raw.decode().splitlines() if line.endswith(': test')]
 require(len(listed)==len(set(listed))==8 and set(listed)==set(NAMES),'Exact nonzero eight-method ELF roster differs')
 report['roster']=listed
 require(elf_identity()==before,'ELF changed after listing')
 report['tests_executed']=True
 raw=commands.run('original-elf-execute',[ELF,SELECTOR,'--nocapture','--test-threads=1'],env,timeout=300)
 text=raw.decode();summaries=re.findall(r'(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$',text)
 actual=re.findall(r'(?m)^test ([^\s]+) \.\.\.',text)
 require(summaries==[('8','0','0','0','995')],'Exact successful original-ELF result differs')
 require(len(actual)==8 and len(set(actual))==8 and set(actual)==set(NAMES),'Executed method roster differs')
 report['result']={'passed':8,'failed':0,'ignored':0,'measured':0,'filtered_out':995,'methods':actual}
 require(subprocess.check_output(['/usr/bin/git','--no-replace-objects','rev-parse','HEAD'],cwd=ROOT,env=env,text=True).strip()==HOST_HEAD,'Host checkout changed during original-ELF check')
 commands.reread();report['status']='PASS'
except BaseException as error:
 report['error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
finally:
 try:
  report['elf_after']=elf_identity()
  report['elf_unchanged']=before is not None and report['elf_after']==before
  require(report['elf_unchanged'],'ELF identity interval did not remain exact')
  require(hashlib.sha256(PRIOR.read_bytes()).hexdigest()==PRIOR_SHA,'Original receipt changed during observation')
 except BaseException as error:
  report['status']='FAIL';report['identity_error']={'type':type(error).__name__,'message':str(error)}
 save('receipt.json',report)
 print(json.dumps({k:report.get(k) for k in ('status','binary_source_commit','host_checkout_commit','historical_elf_size_recorded','newly_observed_elf_size_bytes','tests_executed','result','elf_unchanged','error','identity_error')}),flush=True)
sys.exit(0 if report['status']=='PASS' else 1)
