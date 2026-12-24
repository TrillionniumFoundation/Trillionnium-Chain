from pathlib import Path
import copy,json,tempfile,unittest
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v7 import admission as v,baseline as b,worker_admission as w,crypto_admission as cm,package_admission as pk,source_census as c,schedule_admission as sm,publication_receipts as pr
from hia.platform.node_initialization_successor_v6 import machine_admission as m,rebind as r6

def raw(x):return json.dumps(x,sort_keys=True).encode()
class V7ScopeTests(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
 def write(self,n,b=b'x'):
  p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);return n
 def test_prior_native_output_and_archives_immutable(self):
  self.assertFalse(v.role_path('worker',m.NATIVE+'current_profiles_v4/ack_append_selfhost.hex'))
  self.assertFalse(v.role_path('worker',m.NATIVE+'journal_byte_extent_archive.hex'))
  self.assertTrue(v.role_path('worker',w.V5+'ack_append_selfhost.hex'))
  self.assertTrue(v.role_path('worker',w.NATIVE+'journal_append_line_break_archive.hex'))
  for n in ('hia/platform/node_initialization_successor_v6/rebind.py',*a.GENERATED):
   with self.assertRaises(ValueError):v.role_path('coordination',n)
 def test_registry_caller_and_foundation_append_only(self):
  old={'native_foundations':[{'id':'old','scope':'historical','sources':['hia/src/old.hepta'],'tests':['hia/tests/old.py'],'node_integration_complete':False,'retirement_accepted':False}],'caller_extensions':{'old':['hia/old.py']}}
  new=copy.deepcopy(old);witness=self.write('hia/tests/current.py');src=self.write('hia/src/new.hepta');test=self.write('hia/tests/new.py');caller=self.write('hia/current.py')
  new['native_foundations'][0]['scope']+=' current';new['native_foundations'][0]['tests'].append(witness)
  new['native_foundations'].append({'id':'new','scope':'standalone only','sources':[src],'tests':[test],'node_integration_complete':False,'retirement_accepted':False})
  new['caller_extensions']['old'].append(caller)
  reg={'append_existing_ids':['old'],'new_foundation_ids':['new'],'caller_extension_ids':['old']};expected={witness,src,test,caller}
  v.validate_registry(self.root,raw(old),raw(new),expected,reg)
  for kind in ('scope','source','closure','removed','replacement','unknown'):
   bad=copy.deepcopy(new)
   if kind=='scope':bad['native_foundations'][0]['scope']='replace'
   elif kind=='source':bad['native_foundations'][-1]['sources']=['hia/src/old.hepta']
   elif kind=='closure':bad['native_foundations'][-1]['retirement_accepted']=True
   elif kind=='removed':bad['caller_extensions']['old']=[caller]
   elif kind=='replacement':bad['caller_extensions']['old'][0]=caller
   else:bad['caller_extensions']['old'].append('outside.py')
   with self.assertRaises(ValueError):v.validate_registry(self.root,raw(old),raw(bad),expected,reg)
 def test_exact_witness_only_registry_role_preserves_old_scope(self):
  owner='platform/tcp-frame-io-v1';witness=self.write('hia/tests/new.py');x={'id':owner,'scope':'prior description','sources':['hia/src/old.hepta'],'tests':['hia/tests/old.py'],'node_integration_complete':False,'retirement_accepted':False}
  old={'native_foundations':[x],'caller_extensions':{}};new=copy.deepcopy(old);new['native_foundations'][0]['tests'].append(witness)
  reg={'append_existing_ids':[owner],'new_foundation_ids':[],'caller_extension_ids':[]}
  v.validate_registry(self.root,raw(old),raw(new),{witness},reg)
  for description in ('changed','prior description appended'):
   bad=copy.deepcopy(new);bad['native_foundations'][0]['scope']=description
   with self.assertRaises(ValueError):v.validate_registry(self.root,raw(old),raw(bad),{witness},reg)
 def test_current_exact_PQ_immutability(self):
  n='scripts/ci/pq_chain_claim_guard.py';before=b'old';after=b'current';pins={f'x{i}':a.git_blob(b'x') for i in range(3783)};pins[n]=a.git_blob(before)
  old={'pinned_blobs':pins,'required_paths':list(pins)[:3688],'v6_history':{'old':True}}
  new=copy.deepcopy(old);new['pinned_blobs'][n]=a.git_blob(after);extra=list(v.LIFETIME_ADDITIONS)
  review={'modified':{n:{'before':a.identity(before),'after':a.identity(after)}},'added':{p:a.identity(p.encode()) for p in extra}}
  capture={n:(after,None),**{p:(p.encode(),None) for p in extra}};new['pinned_blobs'].update({p:a.git_blob(p.encode()) for p in extra});new['required_paths']+=extra
  new[v.TRANSITION]={'schema':'trnm-pq-reviewed-current-source-transition-v1','previous_source_commit':b.PARENT,'previous_corpus':a.full_identity(raw(old)), 'unchanged_pinned_blob_count':3783,'previous_required_path_count':3688,'required_path_count':3688+len(extra),'required_path_additions':extra,'current_pinned_blob_changes':{n:{'previous':a.full_identity(before),'current':a.full_identity(after)}},'added_pinned_blobs':{p:a.full_identity(p.encode()) for p in extra},'prior_source_records_are_current_acceptance':False,'cryptographic_acceptance':False,'production_activation':False,'whole_chain_native_qualification':False}
  self.assertEqual(v.validate_pq(raw(old),raw(new),review,capture,extra),(1,len(extra)))
  for kind in ('history','unknown','old','required','closure'):
   bad=copy.deepcopy(new)
   if kind=='history':bad['v6_history']['old']=False
   elif kind=='unknown':bad['pinned_blobs']['unknown']=a.git_blob(b'x')
   elif kind=='old':bad['pinned_blobs']['x0']=a.git_blob(b'bad')
   elif kind=='required':bad['required_paths'].reverse()
   else:bad[v.TRANSITION]['cryptographic_acceptance']=True
   with self.assertRaises(ValueError):v.validate_pq(raw(old),raw(bad),review,capture,extra)
 def test_exact_new_bridge_build_entry_only(self):
  self.assertEqual(c.BUILD_ENTRIES-set(a.BUILD_ENTRIES),{c.BRIDGE_BUILD,"trillionnium/crates/trnm-types/build.rs","trillionnium/crates/trnm-mempool/build.rs"})
  self.write('trillionnium/crates/evil/build.rs')
  with self.assertRaises(ValueError):c.active_builds(self.root,{'trillionnium/crates/evil/Cargo.toml':{'package':{}}})
 def test_split_worker_requires_four_real_roles_and_no_fallback(self):
  self.assertEqual(set(w.DYNAMIC_ROLES),{'worker-agent','worker-boundary','generic-worker-agent','generic-worker-boundary'})
  with self.assertRaises(ValueError):w.verify_dynamic_current(self.root,{}, {}, {}, {})
  with self.assertRaises(ValueError):w.verify_worker(self.root,{}, {}, {})
 def test_crypto_bridge_and_m00_m05_artifacts_are_exact(self):
  self.assertEqual(set(cm.SPECS),{'manifest','spki','bridge'});self.assertEqual(set(pk.SPECS),{'m00','m05'})
  with self.assertRaises(ValueError):cm.verify_artifacts(self.root,{}, {})
  with self.assertRaises((ValueError,KeyError,FileNotFoundError)):pk.verify_package_artifact(self.root,'m05',{}, {})
 def test_ready_entry_original_and_exact_source_roles(self):
  for fn in (sm.verify_schedule,sm.verify_composed_schedule,sm.verify_auth_ready):
   with self.assertRaises(ValueError):fn(self.root,{}, {}, b.PARENT)
  self.assertEqual(m.ENTRY_MARKER,a.identity(b'R'));self.assertEqual(m.AUTH_READY_SPEC['carrier']['bytes'],79)
 def test_exact_reserve_two_artifact_extension_no_unknown(self):
  base={m.M15_ARCHIVE:a.identity(b'a'),m.M15_MANIFEST:a.identity(b'b')}
  for n in (*sorted(a.GENERATED),'trillionnium/crates/trnm-sqlite-io-boundary/native/unknown.bin'):
   with self.assertRaises((ValueError,RuntimeError)):r6.current_independent_persistent_source_extension(self.root,None,{**base,n:a.identity(b'x')})
 def test_exact_public_relative_receipt_no_nonlocator_change(self):
  self.assertEqual(len(pr.INIT_FIELDS),27);self.assertEqual(len(pr.DIRECTORY_FIELDS),1)
  n='node_directory_sync_step.original.o';self.write(n,b'actual test object')
  i=a.identity(b'actual test object');receipt={'output':str(self.root/n),'artifact_bytes':i['bytes'],'artifact_sha256':i['sha256'],'object_sha256':i['sha256'],'schema':'trnm.hia.selfhost-build.v1','status':'native_emitted_not_executed','ok':True,'authority':False}
  obj={'step_receipt':receipt,'production_activation':False}
  public,proof=pr.project_manifest(raw(obj),self.root,pr.DIRECTORY_FIELDS)
  want=copy.deepcopy(obj);want['step_receipt']['output']=n
  self.assertEqual(json.loads(public),want);self.assertEqual(proof['absolute_locator_fields_after'],0)
  self.assertTrue(proof['other_fields_preserved_exactly']);self.assertEqual(proof['raw_private_manifest'],a.identity(raw(obj)))
  for kind in ('unknown','missing','outside','wrong_basename','wrong_object','wrong_claim','new_file_uri'):
   bad=copy.deepcopy(obj)
   if kind=='unknown':bad['unreviewed']='/private/unreviewed'
   elif kind=='missing':bad['step_receipt']['output']=n
   elif kind=='outside':bad['step_receipt']['output']=str(self.root.parent/n)
   elif kind=='wrong_basename':bad['step_receipt']['output']=str(self.root/'other.o')
   elif kind=='wrong_object':bad['step_receipt']['object_sha256']='0'*64
   elif kind=='wrong_claim':bad['step_receipt']['ok']=False
   else:bad['unreviewed']='file:///outside'
   with self.assertRaises(ValueError):pr.project_manifest(raw(bad),self.root,pr.DIRECTORY_FIELDS)
 def test_exact_relative_receipt_rejects_symlink_output(self):
  n='node_directory_sync_step.original.o';target=self.root/'other.o';target.write_bytes(b'x');(self.root/n).symlink_to(target)
  i=a.identity(b'x');obj={'step_receipt':{'output':str(self.root/n),'artifact_bytes':i['bytes'],'artifact_sha256':i['sha256'],'object_sha256':i['sha256'],'schema':'trnm.hia.selfhost-build.v1','status':'native_emitted_not_executed','ok':True}}
  with self.assertRaises((ValueError,OSError)):pr.project_manifest(raw(obj),self.root,pr.DIRECTORY_FIELDS)
if __name__=='__main__':unittest.main()
