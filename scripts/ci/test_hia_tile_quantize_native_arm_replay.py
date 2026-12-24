#!/usr/bin/env python3
"""Bound archive, source bytes, native ELF, hosted tuple and workflow controls."""
import json, pathlib, tempfile, unittest
from unittest import mock
import hia_tile_quantize_native_arm_replay as g

class NativeArmReplayControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs=g.regular(g.ROOT,g.EVIDENCE+"/observation.json")
        cls.arc=g.regular(g.ROOT,g.EVIDENCE+"/artifacts.tar.xz")
        cls.metadata,cls.members=g.verify_archive(cls.obs,cls.arc)

    def test_exact_archive_roster_and_source_scope(self):
        self.assertEqual(len(self.members),27)
        self.assertEqual(len(g.SOURCE_PINS),10)
        self.assertEqual(g.ident(self.members["aarch64.o"])["sha256"],g.OBJECT_SHA)
        self.assertEqual(g.ident(self.members["stimulus.bin"])["bytes"],349500)
        self.assertEqual(g.ident(self.members["aarch64/original-output.bin"])["sha256"],g.EXPECTED_OUTPUT_SHA)
        self.assertFalse(self.metadata["physical_arm64_qualified"])
        self.assertFalse(self.metadata["production_activation"])

    def test_archive_and_observation_mutations_refuse(self):
        for o,a in ((self.obs+b"\n",self.arc),(self.obs,self.arc[:-1]),(self.obs,self.arc[:-1]+bytes([self.arc[-1]^1]))):
            with self.assertRaises(ValueError):g.verify_archive(o,a)

    def test_native_elf_kind_machine_refusal(self):
        b=self.members["aarch64.o"];g.elf_machine(b,1,183)
        for raw in (self.members["x86_64.o"],b[:16]+b"\x02\x00"+b[18:],b[:4]+b"\x01"+b[5:]):
            with self.assertRaises(ValueError):g.elf_machine(raw,1,183)

    def test_noncanonical_symlink_and_hardlink_refuse(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);f=root/"valid";f.write_bytes(b"a")
            self.assertEqual(g.regular(root,"valid"),b"a")
            (root/"link").symlink_to(f)
            for path in ("link","../valid","/valid","./valid"):
                with self.assertRaises(ValueError):g.regular(root,path)
            (root/"hard").hardlink_to(f)
            with self.assertRaises(ValueError):g.regular(root,"valid")

    def test_exact_push_and_physical_runner_tuple_refusal(self):
        head="a"*40
        with tempfile.TemporaryDirectory() as t:
            e=pathlib.Path(t)/"event";event={"ref":g.BRANCH,"after":head,"repository":{"full_name":g.REPO},"forced":False};e.write_text(json.dumps(event))
            env={"GITHUB_EVENT_NAME":"push","GITHUB_REPOSITORY":g.REPO,"GITHUB_REF":g.BRANCH,"GITHUB_SHA":head,"RUNNER_OS":"Linux","RUNNER_ARCH":"ARM64","GITHUB_EVENT_PATH":str(e)}
            with mock.patch.object(g.platform,"system",return_value="Linux"),mock.patch.object(g.platform,"machine",return_value="aarch64"),mock.patch.object(g,"git",side_effect=[head,""]):
                g.hosted_binding(g.ROOT,head,env)
            for k,v in (("RUNNER_ARCH","X64"),("GITHUB_EVENT_NAME","pull_request"),("GITHUB_REF","refs/heads/main"),("GITHUB_SHA","b"*40)):
                with self.assertRaises(ValueError):g.hosted_binding(g.ROOT,head,env|{k:v})
            with mock.patch.object(g.platform,"machine",return_value="x86_64"),self.assertRaises(ValueError):g.hosted_binding(g.ROOT,head,env)
            e.write_text(json.dumps(event|{"forced":True}))
            with mock.patch.object(g.platform,"system",return_value="Linux"),mock.patch.object(g.platform,"machine",return_value="aarch64"),self.assertRaises(ValueError):g.hosted_binding(g.ROOT,head,env)

    def test_exact_current_and_historical_source_binding_mutations_refuse(self):
        head=g.git(g.ROOT,"rev-parse","HEAD")
        g.verify_source(g.ROOT,head)
        original=g.regular
        for rel in ("trillionnium/Cargo.lock","hia/components.json",
                    "trillionnium/crates/trnm-mvcc-fee/src/checkpoint_tile_material_v1.rs",
                    g.EVIDENCE+"/artifacts.tar.xz"):
            def mutate(root,path,limit=4<<20):
                raw=original(root,path,limit)
                return raw+b"\n" if path==rel else raw
            with self.subTest(rel=rel),mock.patch.object(g,"regular",side_effect=mutate),self.assertRaises(ValueError):
                g.verify_source(g.ROOT,head)
        with self.assertRaises(ValueError):g.verify_source(g.ROOT,"0"*40)
        git=g.git
        def historical(root,*args,**kwargs):
            if args==("rev-parse",g.SOURCE_PARENT+":trillionnium/Cargo.lock"):
                return "0"*40
            return git(root,*args,**kwargs)
        with mock.patch.object(g,"git",side_effect=historical),self.assertRaises(ValueError):
            g.verify_source(g.ROOT,head)

    def test_workflow_is_branch_scoped_read_only_native_arm_and_sanitized_output(self):
        raw=(g.ROOT/".github/workflows/hia-checkpoint-tile-quantize-native-arm-replay.yml").read_text()
        self.assertIn("push:\n    branches: [feature/chain-hia-native]",raw)
        self.assertNotIn("pull_request:",raw)
        self.assertIn("contents: read",raw)
        self.assertIn("runs-on: ubuntu-24.04-arm",raw)
        self.assertIn('test "$(uname -sm)" = "Linux aarch64"',raw)
        self.assertIn("actions/checkout@11d5960a326750d5838078e36cf38b85af677262",raw)
        self.assertIn("actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",raw)
        self.assertIn("persist-credentials: false",raw)
        self.assertIn("rustup toolchain install 1.95.0 --profile minimal",raw)
        self.assertIn("--mode hosted-arm64",raw)
        self.assertNotIn("qemu",raw.lower())
        self.assertNotIn("sudo",raw)
        self.assertEqual(raw.count("path: ${{ runner.temp }}/hia-tile-quantize-arm64/report.json"),1)
        self.assertIn("cancel-in-progress: false",raw)

if __name__=="__main__":unittest.main()
