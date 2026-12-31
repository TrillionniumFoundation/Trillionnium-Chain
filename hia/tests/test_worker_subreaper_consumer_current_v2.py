"""Complete current-source controls for the ordinary Subreaper consumer."""
from copy import deepcopy
import os
from pathlib import Path
import re
import unittest
from unittest import mock
from hia.platform.worker_subreaper_consumer_v1 import libc_profile
from hia.platform.worker_subreaper_current_v2 import oracle,publish,source_contract

class CurrentOrdinarySubreaperConsumerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=publish.ROOT
        cls.sources=publish.loader_sources(source_contract.capture(cls.root))
        encoded=(cls.root/publish.OUTPUTS[1]).read_bytes()
        cls.image=bytes.fromhex(encoded.decode().strip())

    def test_actual_candidate_and_full_image(self):
        report=publish.verify_candidate(self.root)
        self.assertIs(report["committed_source_verified"],False)
        self.assertEqual(len(publish.loader_sources(report["source_physical"])),80)
        self.assertEqual(report["native"]["sha256"],publish.IMAGE_SHA256)
        self.assertEqual(report["native"]["writable_bytes"],4096)

    def test_corrupt_complete_image_and_once_refused(self):
        for at in (0,24,64,744,1768,2024,2496,2560,36864,40959):
            with self.subTest(at=at):
                changed=bytearray(self.image);changed[at]^=1
                with self.assertRaises(ValueError):publish.inspect_image(bytes(changed))

    def test_malformed_source_identity_refused(self):
        name=next(iter(self.sources))
        for key,value in (("bytes",True),("bytes",-1),("bytes",(16<<20)+1),
                          ("mode",True),("mode",0o600),("sha256","A"*64)):
            with self.subTest(key=key,value=value):
                changed=deepcopy(self.sources);changed[name][key]=value
                with self.assertRaises(ValueError):publish.manifest_bytes(changed,self.image)
        changed=deepcopy(self.sources);changed[name]["extra"]=0
        with self.assertRaises(ValueError):publish.manifest_bytes(changed,self.image)

    def test_incomplete_extra_and_reordered_source_roster_refused(self):
        changed=deepcopy(self.sources);changed.pop(next(iter(changed)))
        with self.assertRaises(ValueError):publish.manifest_bytes(changed,self.image)
        changed=deepcopy(self.sources);changed["undeclared.rs"]=next(iter(changed.values()))
        with self.assertRaises(ValueError):publish.manifest_bytes(changed,self.image)
        changed=dict(reversed(list(self.sources.items())))
        with self.assertRaises(ValueError):publish.manifest_bytes(changed,self.image)

    def test_original_install_and_deadline_bodies_retained(self):
        _,source=oracle.fixture_source()
        prior=source["source_body"]
        current=(self.root/oracle.RELATIVE).read_bytes()
        for pattern in (rb"(?ms)^        pub\(super\) fn install\([^\n]*\n.*?^        \}\n",
                        rb"(?ms)^    pub\(super\) fn run\(\n.*?^    \}\n"):
            found=re.findall(pattern,prior)
            self.assertEqual(len(found),1)
            self.assertEqual(current.count(found[0]),1)
        self.assertEqual(current.count(b"            super::super::native_subreaper::install()\n"),1)
        self.assertTrue(source_contract.verify(self.root)["original_runtime_bodies_unchanged"])

    def test_real_git_oracle_ignores_inherited_redirects(self):
        wanted=source_contract.git(self.root,"rev-parse","HEAD")
        with mock.patch.dict(os.environ,{"GIT_DIR":"/unowned/absent",
                                         "GIT_WORK_TREE":"/unowned/absent",
                                         "GIT_INDEX_FILE":"/unowned/absent",
                                         "GIT_CONFIG_COUNT":"1",
                                         "GIT_CONFIG_KEY_0":"core.bare",
                                         "GIT_CONFIG_VALUE_0":"true"}):
            self.assertEqual(source_contract.git(self.root,"rev-parse","HEAD"),wanted)
            _,report=oracle.fixture_source()
            self.assertEqual(report["sha256"],source_contract.load_contract(self.root)["transitions"][oracle.RELATIVE]["prior_sha256"])

    def test_public_reader_requires_actual_committed_sources(self):
        for head in (None,True,"HEAD","0"*40,"../HEAD"):
            with self.subTest(head=head):
                with self.assertRaises((ValueError,TypeError)):
                    publish.verify_existing(self.root,head)

    def test_current_libc_and_loader_physical_identity_required(self):
        actual=libc_profile.current()
        self.assertEqual(actual["libc_sha256"],libc_profile.EXPECTED["libc_sha256"])
        self.assertEqual(actual["loader_identity"]["sha256"],libc_profile.LOADER["sha256"])
        libc_profile.require_current(actual)
        changed=deepcopy(actual);changed["libc_identity"]["state"]["st_ino"]+=1
        with self.assertRaises(ValueError):libc_profile.require_current(changed)
        changed=deepcopy(actual);changed["loader_identity"]["state"]["st_ino"]+=1
        with self.assertRaises(ValueError):libc_profile.require_current(changed)

if __name__=="__main__":
    unittest.main()
