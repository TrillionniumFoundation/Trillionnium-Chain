from pathlib import Path
import copy,json,tempfile,unittest
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v4 import admission as v,baseline as b,rebind

def raw(x):return json.dumps(x,sort_keys=True).encode()
def pin(x=b'x'):return a.identity(x)
class V4Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
 def write(self,p,data=b'x'):
  q=self.root/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data);return p
 def scope(self):
  paths={role:{k:[] for k in ('modified','added','admitted')} for role in v.ROLES}
  paths['coordination']['modified']=sorted([v.PQ,v.REGISTRY,v.PLAN]);paths['coordination']['added']=[v.SCOPE]
  ev={k:[{'path':p,'identity':pin(),'fields':dict(markers)} for p,markers in m.items()] for k,m in v.REQUIRED_EVIDENCE.items()}
  ev['transport'].append({'path':v.FRESH_M04_REPORT,'identity':pin(),'fields':{'schema':'trnm.hia.tcp-frame-public-write-combined-observation.v1','status':'PASS_M04_COMBINED_PUBLIC_WRITE_SELECTED_SCOPE','base_revision':b.PARENT,'production_activation':False,'whole_node_qualified':False}})
  ev['nonblocking'].append({'path':v.FRESH_NONBLOCK_REPORT,'identity':pin(),'fields':{'schema':'trnm.hia.socket-nonblocking-combined-observation.v1','base_revision':b.PARENT}})
  art={'path':a.ARTIFACTS['transport:tcp'],'encoded':pin(),'archive':pin(),'members':{'foo.o':pin()},'receipt':{'path':a.RECEIPTS['transport:tcp'],'identity':pin()}}
  return {'schema':v.SCOPE_SCHEMA,'parent':b.PARENT,'tree':b.TREE,'paths':paths,'packages':[],'build_scripts':{v.M04:pin()},
    'prior_scope_sha256':b.V3_RECORDS[b.SCOPE][1],'transport':{'artifact':art,'dynamic':{'paths':['trillionnium/crates/trnm-transport/build.rs'],'env':[],'raw':pin(),'generated':{}}},'evidence':ev}
 def review(self,s):
  sr=raw(s);dr={'schema':v.REVIEW_SCHEMA,'base_commit':b.PARENT,'scope_sha256':a.identity(sr)['sha256'],
      'modified':{n:{'before':pin(b'old'),'after':pin(b'new')} for n in (v.PQ,v.REGISTRY,v.PLAN)},'added':{v.SCOPE:a.identity(sr)},'admitted':{}}
  return sr,dr
 def test_exact_scope_and_review_identity(self):
  s=self.scope();sr,dr=self.review(s);rr=raw(dr)
  self.assertEqual(v.validate_review(sr,a.identity(sr)['sha256'],rr,a.identity(rr)['sha256']),(s,dr))
  bad=copy.deepcopy(dr);bad['added']['evil.rs']=pin()
  with self.assertRaises(ValueError):v.validate_review(sr,a.identity(sr)['sha256'],raw(bad),a.identity(raw(bad))['sha256'])
 def test_unknown_or_historical_or_generated_scope_rejected(self):
  for n in ('trillionnium/crates/trnm-transport/src/evil.rs','hia/platform/node_initialization_successor_v3/rebind.py',*a.GENERATED):
   s=self.scope();s['paths']['transport']['added']=[n]
   with self.assertRaises(ValueError):v.scope_paths(s)
 def test_missing_or_overclaiming_actual_evidence_rejected(self):
  for role in ('transport','nonblocking','model','security'):
   s=self.scope();s['evidence'][role].pop()
   with self.assertRaises(ValueError):v.scope_paths(s)
  s=self.scope();s['evidence']['transport'][0]['fields']['production_activation']=True
  with self.assertRaises(ValueError):v.scope_paths(s)
 def test_prior_source_preservation_physical_negative(self):
  n=self.write('worker/source.rs',b'old')
  self.assertEqual(v.verify_prior_equal(self.root,{n},{n:pin(b'old')}),{n})
  self.write(n,b'new')
  with self.assertRaisesRegex(ValueError,'preserved prior source bytes'):
   v.verify_prior_equal(self.root,{n},{n:pin(b'old')})
  with self.assertRaises(ValueError):v.verify_prior_equal(self.root,{n},{})
 def test_prior_archive_change_rejected_before_physical_read(self):
  s=self.scope();prior={'artifacts':{'transport:tcp':copy.deepcopy(s['transport']['artifact'])}}
  s['transport']['artifact']['archive']=pin(b'new')
  with self.assertRaisesRegex(ValueError,'prior machine bytes'):v.verify_transport(self.root,s,prior,{}, {})
 def test_registry_exact_append_only_tcp_and_nonblocking(self):
  original={'id':v.TCP,'scope':'old','sources':['old.hepta'],'tests':['old.txt'],'node_integration_complete':False,'retirement_accepted':False}
  other=copy.deepcopy(original);other['id']='other'
  old={'native_foundations':[original,other],'caller_extensions':[]}
  new=copy.deepcopy(old);n='hia/platform/tcp_frame_io_v1/PUBLIC_CLIENT_WRITE.md';self.write(n)
  new['native_foundations'][0]['scope']+=' actual new';new['native_foundations'][0]['tests'].append(n)
  test='hia/platform/socket_nonblocking_v1/CONTRACT.md';self.write(v.NONBLOCK_SOURCE);self.write(test)
  new['native_foundations'].append({'id':v.NONBLOCK,'scope':'standalone only','sources':[v.NONBLOCK_SOURCE],'tests':[test],'node_integration_complete':False,'retirement_accepted':False})
  v.validate_registry(self.root,raw(old),raw(new),{n,test,v.NONBLOCK_SOURCE})
  for mutation in ('prior_scope','old_row','closure','wrong_source','unknown_test'):
   bad=copy.deepcopy(new)
   if mutation=='prior_scope':bad['native_foundations'][0]['scope']='replace'
   elif mutation=='old_row':bad['native_foundations'][1]['scope']='changed'
   elif mutation=='closure':bad['native_foundations'][-1]['retirement_accepted']=True
   elif mutation=='wrong_source':bad['native_foundations'][-1]['sources']=['other.hepta']
   else:bad['native_foundations'][-1]['tests'].append('hia/evil.py')
   with self.assertRaises(ValueError):v.validate_registry(self.root,raw(old),raw(bad),{n,test,v.NONBLOCK_SOURCE})
 def test_pq_exact_existing_roster_and_prior_authority(self):
  name='scripts/llm_python_runtime_contract.py';before=b'old';after=b'new'
  pins={f'x{i}':a.git_blob(b'x') for i in range(3757)};pins[name]=a.git_blob(before)
  old={'pinned_blobs':pins,'required_paths':list(pins)[:3662],'previous_transition':{'history':True}}
  new=copy.deepcopy(old);new['pinned_blobs'][name]=a.git_blob(after)
  new[v.TRANSITION]={'schema':'trnm-pq-reviewed-current-source-transition-v1','previous_source_commit':b.PARENT,'previous_corpus':a.full_identity(raw(old)),
    'current_pinned_blob_changes':{name:{'previous':a.full_identity(before),'current':a.full_identity(after)}},'unchanged_pinned_blob_count':3757,
    'required_path_count':3662,'scope':'current exact source only','prior_source_records_are_current_acceptance':False,'cryptographic_acceptance':False,'production_activation':False,'whole_chain_native_qualification':False}
  review={'modified':{name:{'before':pin(before),'after':pin(after)}}};capture={name:(after,None)}
  self.assertEqual(v.validate_pq_transition(raw(old),raw(new),review,capture,b.PARENT),1)
  for kind in ('history','roster','extra','wrong_current','activation'):
   bad=copy.deepcopy(new)
   if kind=='history':bad['previous_transition']['history']=False
   elif kind=='roster':bad['required_paths'].reverse()
   elif kind=='extra':bad['pinned_blobs']['extra']=a.git_blob(b'x')
   elif kind=='wrong_current':bad[v.TRANSITION]['current_pinned_blob_changes'][name]['current']['sha256']='0'*64
   else:bad[v.TRANSITION]['cryptographic_acceptance']=True
   with self.assertRaises(ValueError):v.validate_pq_transition(raw(old),raw(bad),review,capture,b.PARENT)

if __name__=='__main__':unittest.main()
