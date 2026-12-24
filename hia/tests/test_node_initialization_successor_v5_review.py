from pathlib import Path
import tempfile,copy,json,unittest
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v5 import admission as v,baseline as b,machine_admission as m
def raw(x):return json.dumps(x,sort_keys=True).encode()
class V5ReviewTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
 def write(self,n,b=b'x'):
  p=self.root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);return n
 def test_old_worker_native_outputs_and_historical_node_scope_protected(self):
  self.assertFalse(v.role_path('worker',m.NATIVE+'current_profiles_v2/ack_append_selfhost.hex'))
  self.assertTrue(v.role_path('worker',m.V3+'ack_append_selfhost.hex'))
  self.assertTrue(v.role_path('worker',m.NATIVE+'journal_record_capacity_archive.hex'))
  for n in ('hia/platform/node_initialization_successor_v4/rebind.py',*a.GENERATED):
   with self.assertRaises(ValueError):v.role_path('coordination',n)
 def test_registry_exact_append_existing_and_new_rows_no_retirement(self):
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
 def test_exact_predecessor_registry_witness_roster_not_general_admission(self):
  # A registry row alone cannot manufacture a new admitted source identity.
  old={'native_foundations':[{'id':'platform/socket-nonblocking-v1','tests':[]}]}
  new={'native_foundations':[{'id':'platform/socket-nonblocking-v1','tests':list(v.REGISTRY_ADMITTED_A148)}]}
  tree={n:('100644','blob',row[2]) for n,row in v.REGISTRY_ADMITTED_A148.items()}
  expected={n:{'bytes':row[0],'sha256':row[1]} for n,row in v.REGISTRY_ADMITTED_A148.items()}
  # Wrong actual bytes cannot be accepted even with a copied literal Git tree.
  for n in v.REGISTRY_ADMITTED_A148:self.write(n,b'wrong historical bytes')
  with self.assertRaises(ValueError):v.registry_admitted_names(self.root,raw(old),raw(new),tree,expected)
  missing=copy.deepcopy(new);missing['native_foundations'][0]['tests'].pop()
  with self.assertRaises(ValueError):v.registry_admitted_names(self.root,raw(old),raw(missing),tree,expected)
 def test_PQ_exact_old_roster_fifteen_new_required_explicit(self):
  n='scripts/ci/pq_chain_claim_guard.py';oldraw=b'old';newraw=b'new'
  pins={f'x{i}':a.git_blob(b'x') for i in range(3757)};pins[n]=a.git_blob(oldraw)
  old={'pinned_blobs':pins,'required_paths':list(pins)[:3662],'v4_history':{'old':True}}
  new=copy.deepcopy(old);new['pinned_blobs'][n]=a.git_blob(newraw)
  added=list(v.LIFETIME_ADDITIONS);review={'modified':{n:{'before':a.identity(oldraw),'after':a.identity(newraw)}},'added':{p:a.identity(p.encode()) for p in added}}
  capture={n:(newraw,None),**{p:(p.encode(),None) for p in added}}
  new['pinned_blobs'].update({p:a.git_blob(p.encode()) for p in added});new['required_paths']+=added
  rec={'schema':'trnm-pq-reviewed-current-source-transition-v1','previous_source_commit':b.PARENT,'previous_corpus':a.full_identity(raw(old)),
       'unchanged_pinned_blob_count':3757,'previous_required_path_count':3662,'required_path_count':3677,'required_path_additions':added,
       'current_pinned_blob_changes':{n:{'previous':a.full_identity(oldraw),'current':a.full_identity(newraw)}},
       'added_pinned_blobs':{p:a.full_identity(p.encode()) for p in added},'prior_source_records_are_current_acceptance':False,
       'cryptographic_acceptance':False,'production_activation':False,'whole_chain_native_qualification':False}
  new[v.TRANSITION]=rec;self.assertEqual(v.validate_pq(raw(old),raw(new),review,capture,added),(1,15))
  for good in ('history','roster','missing_add','changed_old_pin','qualification'):
   bad=copy.deepcopy(new)
   if good=='history':bad['v4_history']['old']=False
   elif good=='roster':bad['required_paths'].reverse()
   elif good=='missing_add':del bad['pinned_blobs'][added[0]]
   elif good=='changed_old_pin':bad['pinned_blobs']['x0']=a.git_blob(b'other')
   else:bad[v.TRANSITION]['cryptographic_acceptance']=True
   with self.assertRaises(ValueError):v.validate_pq(raw(old),raw(bad),review,capture,added)
 def test_standalone_actual_literal_false_claim_requirements(self):
  paths={r:{k:[] for k in ('modified','added','admitted')} for r in v.ROLES}
  paths['coordination']['modified']=sorted((v.PQ,v.REGISTRY,v.PLAN));paths['coordination']['added']=[v.SCOPE]
  paths['lifetime']['added']=list(v.LIFETIME_ADDITIONS)
  scope={'schema':v.SCOPE_SCHEMA,'parent':b.PARENT,'tree':b.TREE,'paths':paths,'packages':[],'build_scripts':{},
   'registry_transition':{'append_existing_ids':list(v.REGISTRY_APPEND_IDS),'new_foundation_ids':list(v.REGISTRY_NEW_IDS)},'pq_required_additions':list(v.LIFETIME_ADDITIONS),'added_executable_paths':[],
   'worker':{k:{} for k in m.WORKER_ARCHIVES},'worker_cli':{},'transport':{'tcp':{},'nonblock':{}},'schedule':{'precheck':{},'composed':{}},'da':{'mode':'fresh','artifact':{},'report':{}},
   'dynamic_inputs':{},'evidence':[{'path':n,'identity':a.identity(b'x'),'fields':copy.deepcopy(f)} for n,f in {**v.STANDALONE_EVIDENCE,v.MODEL_CURRENT_REPORT:v.MODEL_CURRENT_MARKERS}.items()]}
  self.assertTrue(v.scope_paths(scope))
  bad=copy.deepcopy(scope);bad['evidence'][0]['fields']['production_activation']=True
  with self.assertRaises(ValueError):v.scope_paths(bad)
  bad=copy.deepcopy(scope);bad['evidence'].pop()
  with self.assertRaises(ValueError):v.scope_paths(bad)
if __name__=='__main__':unittest.main()
