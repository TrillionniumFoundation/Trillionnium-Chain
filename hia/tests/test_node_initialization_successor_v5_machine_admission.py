from pathlib import Path
import tempfile,unittest
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v5 import machine_admission as m
class V5MachineAdmissionTests(unittest.TestCase):
 def setUp(self):
  self.area=tempfile.TemporaryDirectory();self.addCleanup(self.area.cleanup)
  base=Path(self.area.name);self.root=base/'source';self.root.mkdir();self.target=base/'target';self.target.mkdir()
 def write(self,n,data=b'x',root=None):
  p=(root or self.root)/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return p
 def test_exact_independent_source_bytes_and_generated_cycles(self):
  n='hia/platform/worker/current.py';self.write(n,b'actual');bundle={n:a.identity(b'actual')}
  self.assertEqual(m.verify_current_sources(self.root,bundle,bundle),{n})
  for alias in (*a.GENERATED,*m.FORBIDDEN_IN_INDEPENDENT_SOURCE_MAP):
   with self.assertRaisesRegex(ValueError,'central/Node output'):m.verify_current_sources(self.root,{alias:a.identity(b'x')},{alias:a.identity(b'x')})
  self.write(n,b'changed')
  with self.assertRaisesRegex(ValueError,'source drift'):m.verify_current_sources(self.root,bundle,bundle)
 def dynamic_fixture(self):
  pkg=m.WORKER_AGENT.rsplit('/',1)[0];self.write(m.WORKER_AGENT,b'fn main() {}')
  generated={};lines=[f'cargo:rerun-if-changed={self.root/m.WORKER_AGENT}','cargo:rerun-if-env-changed=TRNM_WORKER_PROFILE']
  for label,n in m.LINKERS.items():
   raw=label.encode();self.write(n,raw);row={'source':n,'identity':a.identity(raw)}
   rel='debug/build/trnm-worker-task-state-boundary-0123456789abcdef/out/'+label+'_'+row['identity']['sha256'][:16]+'.ld'
   self.write(rel,raw,self.target);generated[rel]=row;lines.append(f'cargo:rerun-if-changed={self.target/rel}')
  return pkg,generated,('\n'.join(lines)+'\n').encode()
 def test_exact_current_v3_generated_linker_files_and_real_raw_dependencies(self):
  pkg,generated,raw=self.dynamic_fixture()
  self.assertEqual(m.current_worker_dynamic(self.root,raw,str(self.root),pkg,generated,str(self.target)),
                   ((m.WORKER_AGENT,),('TRNM_WORKER_PROFILE',),tuple(sorted(generated))))
  first=next(iter(generated));self.write(first,b'changed',self.target)
  with self.assertRaisesRegex(ValueError,'linker bytes differ'):m.current_worker_dynamic(self.root,raw,str(self.root),pkg,generated,str(self.target))
 def test_old_v2_or_arbitrary_external_generated_linker_refused(self):
  pkg,generated,raw=self.dynamic_fixture();first=next(iter(generated));generated[first]['source']=a.WORKER_LINKER_SOURCE['task_lock']
  with self.assertRaisesRegex(ValueError,'exact Worker-agent v3'):m.current_worker_dynamic(self.root,raw,str(self.root),pkg,generated,str(self.target))
  pkg,generated,raw=self.dynamic_fixture()
  raw+=f'cargo:rerun-if-changed={self.target}/outside.ld\n'.encode()
  with self.assertRaises(ValueError):m.current_worker_dynamic(self.root,raw,str(self.root),pkg,generated,str(self.target))
 def test_current_worker_roster_missing_any_profile_fails(self):
  for label in m.WORKER_ARCHIVES:
   with self.assertRaisesRegex(ValueError,'exact current Worker'):
    m.verify_worker(self.root,{k:{} for k in m.WORKER_ARCHIVES if k!=label},{},{})
 def test_schedule_own_output_and_node_generated_sources_refused(self):
  for n in (*m.SCHEDULE_PATHS.values(),*a.GENERATED):
   with self.assertRaises(ValueError):m.verify_current_sources(self.root,{n:a.identity(b'x')},{n:a.identity(b'x')},set(m.SCHEDULE_PATHS.values()))
 def test_cli_wrong_old_namespace_rejected_before_file_read(self):
  with self.assertRaisesRegex(ValueError,'exact lock/binding'):m.verify_cli(self.root,{'lock':{'path':m.OLD_CLI_LOCK},'binding':{'path':a.CLI_BINDING}},'p',{}, {'modified':{}})
if __name__=='__main__':unittest.main()
