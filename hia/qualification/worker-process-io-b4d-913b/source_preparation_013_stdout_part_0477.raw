from pathlib import Path
import copy,json,tempfile,unittest,hashlib
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import admission as v,baseline as b,machine_admission as m,rebind as r
def raw(x):return json.dumps(x,sort_keys=True).encode()
class V6ScopeTests(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
 def write(self,n,b=b'x'):
  p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);return n
 def test_historical_carrier_and_prior_producer_paths_are_not_current(self):
  self.assertFalse(v.role_path('worker',m.NATIVE+'current_profiles_v3/ack_append_selfhost.hex'))
  self.assertFalse(v.role_path('worker',m.NATIVE+'journal_record_capacity_archive.hex'))
  self.assertTrue(v.role_path('worker',m.V3+'ack_append_selfhost.hex'))
  self.assertTrue(v.role_path('worker',m.NATIVE+'journal_byte_extent_archive.hex'))
  for n in ('hia/platform/node_initialization_successor_v5/rebind.py',*a.GENERATED):
   with self.assertRaises(ValueError):v.role_path('coordination',n)
 def test_registry_literal_new_order_append_only_and_false_control(self):
  x={'id':'old','scope':'historical','sources':['hia/src/old.hepta'],'tests':['hia/tests/old.py'],'node_integration_complete':False,'retirement_accepted':False}
  z=copy.deepcopy(x);z['id']='other';z['sources']=['hia/src/other.hepta']
  old={'native_foundations':[x,z],'caller_extensions':[]};new=copy.deepcopy(old)
  witness=self.write('hia/tests/current.py');new['native_foundations'][0]['scope']+=' current independent';new['native_foundations'][0]['tests'].append(witness)
  src=self.write('hia/src/new.hepta');test=self.write('hia/tests/new.py')
  new['native_foundations'].append({'id':'new','scope':'standalone only','sources':[src],'tests':[test],'node_integration_complete':False,'retirement_accepted':False})
  reg={'append_existing_ids':['old'],'new_foundation_ids':['new']};expected={witness,src,test}
  v.validate_registry(self.root,raw(old),raw(new),expected,reg)
  for kind in ('old_scope','other_row','duplicate','closure','removed_witness'):
   bad=copy.deepcopy(new)
   if kind=='old_scope':bad['native_foundations'][0]['scope']='replace'
   elif kind=='other_row':bad['native_foundations'][1]['scope']='change'
   elif kind=='duplicate':bad['native_foundations'][-1]['sources']=[x['sources'][0]]
   elif kind=='closure':bad['native_foundations'][-1]['retirement_accepted']=True
   else:bad['native_foundations'][0]['tests']=[witness]
   with self.assertRaises(ValueError):v.validate_registry(self.root,raw(old),raw(bad),expected,reg)
 def test_pq_exact_old_3773_3677_and_explicit_eleven_new_paths(self):
  n='scripts/ci/pq_chain_claim_guard.py';oldraw=b'old';newraw=b'new'
  pins={f'x{i}':a.git_blob(b'x') for i in range(3772)};pins[n]=a.git_blob(oldraw)
  old={'pinned_blobs':pins,'required_paths':list(pins)[:3677],'v5_history':{'old':True}}
  new=copy.deepcopy(old);new['pinned_blobs'][n]=a.git_blob(newraw)
  added=list(v.LIFETIME_ADDITIONS);review={'modified':{n:{'before':a.identity(oldraw),'after':a.identity(newraw)}},'added':{p:a.identity(p.encode()) for p in added}}
  capture={n:(newraw,None),**{p:(p.encode(),None) for p in added}}
  new['pinned_blobs'].update({p:a.git_blob(p.encode()) for p in added});new['required_paths']+=added
  rec={'schema':'trnm-pq-reviewed-current-source-transition-v1','previous_source_commit':b.PARENT,'previous_corpus':a.full_identity(raw(old)),
       'unchanged_pinned_blob_count':3772,'previous_required_path_count':3677,'required_path_count':3688,'required_path_additions':added,
       'current_pinned_blob_changes':{n:{'previous':a.full_identity(oldraw),'current':a.full_identity(newraw)}},
       'added_pinned_blobs':{p:a.full_identity(p.encode()) for p in added},'prior_source_records_are_current_acceptance':False,
       'cryptographic_acceptance':False,'production_activation':False,'whole_chain_native_qualification':False}
  new[v.TRANSITION]=rec;self.assertEqual(v.validate_pq(raw(old),raw(new),review,capture,added),(1,11))
  for good in ('history','roster','missing_add','changed_old_pin','qualification'):
   bad=copy.deepcopy(new)
   if good=='history':bad['v5_history']['old']=False
   elif good=='roster':bad['required_paths'].reverse()
   elif good=='missing_add':del bad['pinned_blobs'][added[0]]
   elif good=='changed_old_pin':bad['pinned_blobs']['x0']=a.git_blob(b'other')
   else:bad[v.TRANSITION]['cryptographic_acceptance']=True
   with self.assertRaises(ValueError):v.validate_pq(raw(old),raw(bad),review,capture,added)
 def test_only_exact_independent_role_rosters(self):
  with self.assertRaises(ValueError):m.verify_transport(self.root,{}, {}, {})
  with self.assertRaises(ValueError):m.verify_worker(self.root,{}, {}, {})
  with self.assertRaises(ValueError):m.verify_schedule(self.root,{}, {}, b.PARENT)
  with self.assertRaises(ValueError):m.verify_composed_schedule(self.root,{}, {}, b.PARENT)
  with self.assertRaises(ValueError):m.verify_auth_ready(self.root,{}, {}, b.PARENT)
  with self.assertRaises(ValueError):m.verify_persistent(self.root,{}, {}, {}, {}, b.PARENT)
 def test_external_sqlite_witness_never_general_source_permission(self):
  ext=self.root/'external'/'libsqlite3-sys-0.39.1';ext.mkdir(parents=True)
  src=self.root/'actual';src.mkdir()
  loc={'producer_root':str(src),'output':str(self.root/'raw'),'cargo_output':str(self.root/'cargo'),'sqlite_registry_root':str(ext)}
  arbitrary=ext/'unreviewed.rs';arbitrary.write_bytes(b'x')
  with self.assertRaises(ValueError):m.resolve_m15_actual_dynamic(src,('cargo:rerun-if-changed='+str(arbitrary)+'\n').encode(),loc,{})
  wrong=ext/'build.rs';wrong.write_bytes(b'wrong immutable source')
  with self.assertRaises(ValueError):m.resolve_m15_actual_dynamic(src,('cargo:rerun-if-changed='+str(wrong)+'\n').encode(),loc,{})
 def test_ready_old_elf_reconstruction_and_response_marker_invariants(self):
  self.assertEqual(m.ENTRY_MARKER,a.identity(b'R'))
  self.assertEqual(m.AUTH_READY_SPEC['carrier']['bytes'],79)
  self.assertTrue(m.AUTH_READY_SPEC['original_complete_elf_reconstructable'])
  self.assertFalse(m.AUTH_READY_SPEC['production_activation'])
  for name,row in m.AUTH_READY_SPEC['images'].items():
   self.assertEqual(row['ready']['bytes'],row['original']['bytes']+79)
  self.assertEqual(m.PRECHECK_READY['transport_smoke']['entry_readiness'],m.ENTRY_MARKER)
  for k,row in m.COMPOSED_READY_KERNELS.items():self.assertEqual(row['smoke']['entry_readiness'],m.ENTRY_MARKER)
 def test_raw_current_m04_and_da_reports_not_implicitly_accepted(self):
  with self.assertRaises((FileNotFoundError,ValueError)):m.verify_m04_current_report(self.root,{}, {}, {}, b.PARENT,b.TREE)
  with self.assertRaises((FileNotFoundError,ValueError,KeyError)):m.verify_da_current_report(self.root,{}, {}, {}, b.PARENT,b.TREE,{})
 def test_official_boolq_negative_cannot_be_qualified_or_replaced(self):
  prefix='hia/qualification/model-public-boolq-20261224/'
  e=prefix+'actual-execution.json';n=prefix+'action-scores.json'
  scores={'scores':{'balanced':{'correct':43,'total':64},'confounded':{'correct':42,'total':64},'initialized':{'correct':45,'total':64}},
          'majority_baseline_correct':42,'paired':{'balanced_vs_initialized':{'exact_two_sided_mcnemar':[5,8],'losses':3,'ties':60,'wins':1}},
          'authority':{'public_reward_eligible':False}}
  actual={'scores':a.identity(raw(scores)),'actual_total_forward_count':192,'no_retraining':True}
  self.write(n,raw(scores));self.write(e,raw(actual))
  pins={n:a.identity(raw(scores)),e:a.identity(raw(actual))}
  self.assertEqual(m.verify_boolq_negative(self.root,pins),{e,n})
  for kind in ('authority','score','forward','retrain'):
   row=copy.deepcopy(scores);execution=copy.deepcopy(actual)
   if kind=='authority':row['authority']['public_reward_eligible']=True
   elif kind=='score':row['scores']['balanced']['correct']=46
   elif kind=='forward':execution['actual_total_forward_count']=193
   else:execution['no_retraining']=False
   execution['scores']=a.identity(raw(row))
   self.write(n,raw(row));self.write(e,raw(execution))
   with self.assertRaises(ValueError):m.verify_boolq_negative(self.root,{n:a.identity(raw(row)),e:a.identity(raw(execution))})
 def test_native_m15_source_extension_rejects_generated_unknown_and_missing_pairs(self):
  base={m.M15_ARCHIVE:a.identity(b'a'),m.M15_MANIFEST:a.identity(b'b')}
  for name in (*sorted(a.GENERATED),'trillionnium/crates/trnm-sqlite-io-boundary/native/unknown.bin'):
   bad=dict(base);bad[name]=a.identity(b'x')
   with self.assertRaises((ValueError,RuntimeError)):r.current_independent_persistent_source_extension(self.root,None,bad)
  for name in base:
   bad=dict(base);del bad[name]
   with self.assertRaises((ValueError,RuntimeError)):r.current_independent_persistent_source_extension(self.root,None,bad)
if __name__=='__main__':unittest.main()
