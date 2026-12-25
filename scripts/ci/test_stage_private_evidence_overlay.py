"""Synthetic overlay controls; never read actual historical originals."""
import os,pathlib,subprocess,tempfile,unittest
import stage_private_evidence_overlay as s
from recover_private_original_payloads import sha,Refuse
class Controls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='fixture-private-overlay-');self.addCleanup(self.temp.cleanup);r=pathlib.Path(self.temp.name);self.public=r/'public';self.overlay=r/'overlay';self.recovered=r/'recovered';self.public.mkdir();self.recovered.mkdir(mode=0o700)
        self.path='evidence/fictional';self.old=b'fictional original';self.new=b'fictional projection';self.write(self.public,self.new);self.git(self.public,'init','-q');self.git(self.public,'config','user.name','Fixture');self.git(self.public,'config','user.email','fixture@example.invalid');self.git(self.public,'config','commit.gpgsign','false');self.git(self.public,'add','-A');self.git(self.public,'commit','-qm','fictional');self.head=self.git(self.public,'rev-parse','HEAD');self.tree=self.git(self.public,'rev-parse','HEAD^{tree}');subprocess.run(['git','clone','-q','--no-hardlinks',str(self.public),str(self.overlay)],capture_output=True,check=True);self.overlay.chmod(0o700);self.write(self.recovered,self.old);self.plan={self.path:(sha(self.old),sha(self.new))}
    def git(self,r,*args):return subprocess.run(['git','-C',str(r),*args],capture_output=True,check=True).stdout.decode().strip()
    def write(self,r,b):p=r/self.path;p.parent.mkdir(exist_ok=True);p.write_bytes(b)
    def stage(self):return s.stage(self.public,self.overlay,self.recovered,self.head,self.tree,self.plan)
    def test_exact_only_private_change_no_public_or_index_change(self):
        result=self.stage();self.assertEqual(result['private_changed_paths_count'],1);self.assertEqual((self.public/self.path).read_bytes(),self.new);self.assertEqual((self.overlay/self.path).read_bytes(),self.old);self.assertEqual(self.git(self.public,'status','--short'),'');self.assertEqual(self.git(self.overlay,'diff','--cached','--name-only'),'');self.assertFalse(result['public_required_ci_gate_passed'])
    def test_wrong_source_or_recovery_digest_fails_before_overlay_change(self):
        self.write(self.recovered,b'wrong');
        with self.assertRaisesRegex(Refuse,'ARTIFACT_PRECHECK'):self.stage()
        self.assertEqual((self.overlay/self.path).read_bytes(),self.new)
    def test_overlap_refuses(self):
        with self.assertRaisesRegex(Refuse,'ROOT_OVERLAP'):s.stage(self.public,self.public,self.recovered,self.head,self.tree,self.plan)
    def test_public_dirty_refuses(self):
        self.write(self.public,b'wrong');
        with self.assertRaisesRegex(Refuse,'CHECKOUT_NOT_CLEAN'):self.stage()
        self.assertEqual((self.overlay/self.path).read_bytes(),self.new)
    def test_wrong_private_mode_refuses(self):
        self.overlay.chmod(0o755)
        with self.assertRaisesRegex(Refuse,'PRIVATE_ROOT_NOT_OWNED_MODE_0700'):self.stage()
    def test_missing_private_original_refuses(self):
        (self.recovered/self.path).unlink()
        with self.assertRaises(Exception):self.stage()
        self.assertEqual((self.overlay/self.path).read_bytes(),self.new)
if __name__=='__main__':os.umask(0o077);unittest.main(verbosity=2)
