from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys,time,unittest
root=Path('/workspace/scratch/4b8f869f271b/Trillionnium-Chain')
out=Path('/workspace/scratch/4b8f869f271b/validation-baseline')
temporary=Path('/tmp/trnm-validation-recovered-4b8f869f271b')
temporary.mkdir(exist_ok=True)
os.environ.update({'TRNM_HIA_RUSTC':'/workspace/scratch/1e67c7876368/rust-1.95.0/bin/rustc','TRNM_HIA_CARGO':'/workspace/scratch/1e67c7876368/rust-1.95.0/bin/cargo','CARGO_HOME':'/workspace/scratch/1e67c7876368/cargo-cache','HIA_TOOLCHAIN_ROOT':'/workspace/scratch/1e67c7876368/Hepta-toolchain','HIA_NATIVE_COMPILER':'/workspace/scratch/1e67c7876368/hia-bootstrap-chain/native-compiler','HIA_NATIVE_COMPILER_SHA256':'87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54','TMPDIR':str(temporary),'PYTHONDONTWRITEBYTECODE':'1'})
sys.path.insert(0,str(root))
from hia.tests import test_task_operation_binding_v2 as binding
from hia.tests import locked_cargo_target
tracked=['hia/tests/test_task_operation_binding_v2.py','hia/tests/locked_cargo_target.py','hia/src/service_settlement/task_operation_binding_v2.hepta','trillionnium/Cargo.lock','rust-toolchain.toml','trillionnium/crates/trnm-service-settlement/src/native_budget/task_operation_v2.rs']
def identity(path):
 return {'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
before={k:identity(root/k) for k in tracked}
(out/'recovered-source-before.json').write_text(json.dumps(before,indent=2)+'\n')
(out/'recovered-compilers.json').write_text(json.dumps({key:{'path':os.environ[key],**identity(Path(os.environ[key])),'version':subprocess.check_output([os.environ[key],'--version'],text=True).strip()} for key in ('TRNM_HIA_RUSTC','TRNM_HIA_CARGO')},indent=2)+'\n')
(out/'recovered-invocation.json').write_text(json.dumps({'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),'command':['python3','-m','unittest','-v','hia.tests.test_task_operation_binding_v2'],'cargo_timeout_seconds':160,'cargo_jobs':2,'adapter_timeout_seconds':60,'environment':{k:os.environ[k] for k in ('TRNM_HIA_RUSTC','TRNM_HIA_CARGO','CARGO_HOME','HIA_TOOLCHAIN_ROOT','HIA_NATIVE_COMPILER','HIA_NATIVE_COMPILER_SHA256','TMPDIR','PYTHONDONTWRITEBYTECODE')}},indent=2)+'\n')
# Passive observation of the actual successful Cargo process. No arguments,
# return values, assertions or test selection are replaced.
def observe(frame,event,value):
 if event=='return' and frame.f_code is binding.execute.__code__ and value is not None:
  argv=frame.f_locals.get('argv',[])
  if len(argv)>1 and argv[0]==os.environ['TRNM_HIA_CARGO'] and argv[1]=='build':
   (out/'recovered-cargo.stdout').write_bytes(value.stdout)
   (out/'recovered-cargo.stderr').write_bytes(value.stderr)
   (out/'recovered-cargo-invocation.json').write_text(json.dumps({'argv':argv,'returncode':value.returncode,'timeout':frame.f_locals.get('timeout'),'jobs':frame.f_locals.get('kwargs',{}).get('env',{}).get('CARGO_BUILD_JOBS')},indent=2)+'\n')
started=time.monotonic()
with (out/'recovered-formal.stdout').open('w') as stdout,(out/'recovered-formal.stderr').open('w') as stderr:
 oldout,olderr=sys.stdout,sys.stderr
 sys.stdout,sys.stderr=stdout,stderr
 sys.setprofile(observe)
 try:
  program=unittest.main(module=None,argv=['python3 -m unittest','-v','hia.tests.test_task_operation_binding_v2'],exit=False)
 finally:
  sys.setprofile(None)
  sys.stdout,sys.stderr=oldout,olderr
result=program.result
elapsed=time.monotonic()-started
after={k:identity(root/k) for k in tracked}
(out/'recovered-source-after.json').write_text(json.dumps(after,indent=2)+'\n')
record={'status':'PASS' if result.wasSuccessful() else 'FAIL','tests':result.testsRun,'errors':len(result.errors),'failures':len(result.failures),'skips':len(result.skipped),'seconds':elapsed,'six_source_inputs_unchanged':before==after}
(out/'recovered-formal-result.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record),flush=True)
print((out/'recovered-formal.stderr').read_text()[-8000:],flush=True)
if result.wasSuccessful():
 target=locked_cargo_target._LOCAL.targets['trnm-service-settlement']
 destination=temporary/'retained-dependencies'
 destination.mkdir(exist_ok=False)
 files=[]
 for path,expected in sorted(target.output.items()):
  assert (path.stat().st_size,hashlib.sha256(path.read_bytes()).hexdigest())==expected
  copied=destination/path.relative_to(target.path)
  copied.parent.mkdir(parents=True,exist_ok=True)
  shutil.move(path,copied)
  assert (copied.stat().st_size,hashlib.sha256(copied.read_bytes()).hexdigest())==expected
  files.append({'original':str(path),'retained':str(copied),'bytes':expected[0],'sha256':expected[1]})
 (out/'recovered-dependencies.json').write_text(json.dumps({'original_target':str(target.path),'retained_root':str(destination),'events_file':str(out/'recovered-cargo.stdout'),'files':files},indent=2)+'\n')
 print(json.dumps({'retained_dependency_files':len(files),'retained_root':str(destination)}),flush=True)
sys.exit(0 if result.wasSuccessful() else 1)
