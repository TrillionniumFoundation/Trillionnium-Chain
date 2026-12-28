"""Synthetic Git history tests only. No actual historical repository payloads."""
import json,os,pathlib,stat,subprocess,tempfile,unittest
from unittest.mock import patch
import recover_private_original_payloads as r

class Controls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='synthetic-ancestor-recovery-');self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name);self.repo=self.root/'repo';self.repo.mkdir();self.out=self.root/'out';self.out.mkdir()
        self.git('init','-q');self.git('config','user.name','Finite fixture');self.git('config','user.email','fixture@example.invalid');self.git('config','commit.gpgsign','false')
        self.path='evidence/a.json';self.old=b'fictional original data';self.projected=b'fictional projection';self.write(self.old);self.commit('original');self.original=self.git('rev-parse','HEAD');self.write(self.projected);self.commit('projection');self.base=self.git('rev-parse','HEAD');self.tree=self.git('rev-parse','HEAD^{tree}');self.plan={self.path:(r.sha(self.old),r.sha(self.projected))}
    def git(self,*args):return subprocess.run(['git','-C',str(self.repo),*args],capture_output=True,check=True).stdout.decode().strip()
    def write(self,b):p=self.repo/self.path;p.parent.mkdir(exist_ok=True);p.write_bytes(b)
    def commit(self,msg):self.git('add','-A');self.git('commit','-qm',msg)
    def reader(self):return r.Reader(self.repo,self.base,self.tree)
    def recover(self,plan=None):return r.recover(self.reader(),plan or self.plan,self.out)
    def test_unique_ancestor_recovers_only_private_exact_bytes(self):
        root,result,_=self.recover();self.assertEqual(result['recovered_count'],1);self.assertEqual((root/self.path).read_bytes(),self.old);self.assertEqual((self.repo/self.path).read_bytes(),self.projected);self.assertEqual(stat.S_IMODE(root.stat().st_mode),0o700);self.assertEqual(stat.S_IMODE((root/self.path).stat().st_mode),0o600);self.assertFalse(result['public_required_ci_gate_passed']);self.assertFalse(result['production_activation'])
    def test_later_mutable_head_not_searched(self):
        self.write(b'outside pinned base');self.commit('later');root,result,_=self.recover({self.path:(r.sha(b'outside pinned base'),r.sha(self.projected))});self.assertEqual(result['recovered_count'],0);self.assertFalse((root/self.path).exists())
    def test_missing_candidate_fails_closed_even_with_matching_other(self):
        reader=self.reader();original=reader.digest; oid=self.git('hash-object',self.path)
        with patch.object(reader,'digest',side_effect=lambda x,target=None:None if x==oid else original(x,target)):
            root,result,_=r.recover(reader,self.plan,self.out)
        self.assertEqual(result['recovered_count'],0);self.assertEqual(result['records'][0]['status'],'REFUSE_INCOMPLETE_LOCAL_HISTORY');self.assertFalse((root/self.path).exists())
    def test_refuse_output_parent_inside_repo_before_creating_anything(self):
        before=set(self.repo.iterdir())
        with self.assertRaisesRegex(r.Refuse,'PRIVATE_ROOT_OVERLAP'):
            r.recover(self.reader(),self.plan,self.repo)
        self.assertEqual(set(self.repo.iterdir()),before)
        self.assertEqual(self.git('status','--porcelain'),'')
    def test_wrong_expected_tree_refuses(self):
        with self.assertRaisesRegex(r.Refuse,'BASE_TREE_MISMATCH'):r.Reader(self.repo,self.base,'0'*40)
    def test_symlink_in_ancestor_refuses_even_if_earlier_original_matches(self):
        p=self.repo/self.path;p.unlink();p.symlink_to('another');self.commit('symlink');reader=r.Reader(self.repo,self.git('rev-parse','HEAD'),self.git('rev-parse','HEAD^{tree}'));root,result,_=r.recover(reader,self.plan,self.out);self.assertEqual(result['recovered_count'],0);self.assertFalse((root/self.path).exists())
    def test_bad_path_plan_refuses(self):
        p=self.root/'plan';x={'schema':'trnm-private-original-input-metadata-plan-v1','packages':[{'minimum_missing_original_payload_delta':[{'path':'evidence/../outside','original_expected_sha256':r.sha(self.old),'public_projected_sha256':r.sha(self.projected)}]}]}; b=json.dumps(x).encode();p.write_bytes(b)
        with self.assertRaisesRegex(r.Refuse,'PLAN_ROW'):r.load_plan(p,r.sha(b),1)
    def test_conflicting_duplicate_plan_refuses(self):
        p=self.root/'plan';x={'schema':'trnm-private-original-input-metadata-plan-v1','packages':[{'minimum_missing_original_payload_delta':[{'path':self.path,'original_expected_sha256':r.sha(self.old),'public_projected_sha256':r.sha(self.projected)},{'path':self.path,'original_expected_sha256':'a'*64,'public_projected_sha256':r.sha(self.projected)}]}]}; b=json.dumps(x).encode();p.write_bytes(b)
        with self.assertRaisesRegex(r.Refuse,'CONFLICTING_PLAN_ROW'):r.load_plan(p,r.sha(b),1)

if __name__=='__main__':os.umask(0o077);unittest.main(verbosity=2)
