"""V8 strict explicit source/relocation/authority negative controls."""
import copy,json,unittest
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v8 import admission as v,baseline as b
def encoded(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
class ExactReview(unittest.TestCase):
    def fixture(self):
        old={'bytes':10,'sha256':'a'*64};new={'bytes':11,'sha256':'b'*64}
        relocation={v.OLD:{'destination':v.ARCHIVE,'identity':old,'git_mode':'100644','git_blob':'c'*40}}
        scope={'schema':v.SCOPE_SCHEMA,'parent':b.PARENT,'tree':b.TREE,'paths':{'modified':sorted(v.ALLOWED_MODIFIED),'added':sorted(v.ALLOWED_ADDED),'admitted':[]},'relocation':relocation,'retained_prior_roles':list(v.RETAINED_ROLES),'registry_transition':{'append_existing_ids':list(v.REGISTRY_APPEND_IDS),'new_foundation_ids':list(v.REGISTRY_NEW_IDS),'caller_extension_ids':list(v.REGISTRY_CALLER_EXTENSION_IDS)}}
        review={'schema':v.REVIEW_SCHEMA,'base_commit':b.PARENT,'scope_sha256':'','modified':{n:{'before':old,'after':new} for n in sorted(v.ALLOWED_MODIFIED)},'added':{n:new for n in sorted(v.ALLOWED_ADDED)},'admitted':{},'relocated':relocation}
        review['added'][v.ARCHIVE]=old
        return scope,review
    def validate(self,s,r):
        x=encoded(s);r=copy.deepcopy(r);r['scope_sha256']=a.identity(x)['sha256'];y=encoded(r)
        return v.validate_review(x,a.identity(x)['sha256'],y,a.identity(y)['sha256'])
    def test_exact_review_and_old_path_relocation(self):
        s,r=self.fixture();self.validate(s,r)
        old={v.OLD:r['relocated'][v.OLD]['identity']};next=v.expected_map(old,r)
        self.assertNotIn(v.OLD,next);self.assertEqual(next[v.ARCHIVE],old[v.OLD])
    def test_removed_old_path_not_arbitrary(self):
        s,r=self.fixture();r['relocated']['other.yml']=r['relocated'].pop(v.OLD)
        with self.assertRaises(ValueError):self.validate(s,r)
    def test_wrong_archive_identity_refused(self):
        s,r=self.fixture();r['added'][v.ARCHIVE]={'bytes':9,'sha256':'c'*64}
        with self.assertRaises(ValueError):self.validate(s,r)
    def test_wrong_git_mode_refused(self):
        s,r=self.fixture();r['relocated'][v.OLD]['git_mode']='100755'
        with self.assertRaises(ValueError):self.validate(s,r)
    def test_unknown_modified_path_refused(self):
        s,r=self.fixture();n='scripts/unknown-source.py';s['paths']['modified'].append(n);r['modified'][n]={'before':{'bytes':1,'sha256':'a'*64},'after':{'bytes':2,'sha256':'b'*64}}
        with self.assertRaises(ValueError):self.validate(s,r)
    def test_prior_generated_output_refused(self):
        s,r=self.fixture();n=next(iter(a.GENERATED));s['paths']['admitted']=[n];r['admitted'][n]={'bytes':1,'sha256':'a'*64}
        with self.assertRaises(ValueError):self.validate(s,r)
    def test_historical_producer_source_refused(self):
        s,r=self.fixture();n='hia/platform/node_initialization_successor_v7/rebind.py';s['paths']['admitted']=[n];r['admitted'][n]={'bytes':1,'sha256':'a'*64}
        with self.assertRaises(ValueError):self.validate(s,r)
    def test_scope_overlap_refused(self):
        s,r=self.fixture();n=next(iter(r['modified']));s['paths']['admitted']=[n];r['admitted'][n]={'bytes':1,'sha256':'a'*64}
        with self.assertRaises(ValueError):self.validate(s,r)
    def test_prior_source_identity_not_relabelled(self):
        s,r=self.fixture()
        with self.assertRaises(ValueError):v.expected_map({v.OLD:{'bytes':0,'sha256':'0'*64}},r)
    def test_unknown_retained_role_refused(self):
        s,r=self.fixture();s['retained_prior_roles']+=['unknown']
        with self.assertRaises(ValueError):self.validate(s,r)
if __name__=='__main__':unittest.main()
