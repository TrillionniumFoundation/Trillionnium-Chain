#!/usr/bin/env python3
"""M05 exact archive/source/target/path negative admission controls."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import hia_m05_qos_native_replay as r
ROOT=Path(__file__).resolve().parents[2]

class M05NativeReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=ROOT/r.EVIDENCE
        cls.obs=(d/"observation.json").read_bytes();cls.arc=(d/"artifacts.tar.xz").read_bytes()
        cls.doc,cls.files=r.admit(cls.obs,cls.arc)

    def test_exact_archive_and_authority(self):
        self.assertEqual(len(self.files),67)
        self.assertEqual(self.doc["authority"]["decision"],"HOLD")
        self.assertIsNone(self.doc["authority"]["production"])
        for obs,arc in ((self.obs+b" ",self.arc),(self.obs,self.arc[:-1]+bytes([self.arc[-1]^1]))):
            with self.assertRaises(ValueError):r.admit(obs,arc)

    def test_original_and_complete_guards(self):
        raw=self.files["x86_64-guarded.bin"];cases=self.files["cases.bin"]
        inputs=self.files["reference-input.txt"];outputs=self.files["x86_64-original.stdout"]
        identity=self.doc["executed"]["hia_external"]["raw_input"]
        got=r.guard_records(raw,cases,inputs,outputs,identity)
        self.assertEqual(got,{"records":5690,"original_public_rows":792,"original_public_fields":8,
                              "original_value_projections":5544,"op25":792,"op24":792,"op13_to17":3960,
                              "full_u64_contract":9,"output_spans":73,"malformed":64})
        for offset in (0,32,132,244,5544*292+24,5553*292+132,5689*292+244):
            bad=bytearray(raw);bad[offset]^=1
            with self.assertRaises(ValueError):r.guard_records(bytes(bad),cases,inputs,outputs,identity)
        for a,b,c in ((cases[:-1],inputs,outputs),(cases,inputs[:-1],outputs),(cases,inputs,outputs[:-1])):
            with self.assertRaises(ValueError):r.guard_records(raw,a,b,c,identity)

    def test_native_target_and_readonly_admission(self):
        for lane in ("x86_64","aarch64","stock-direct"):
            arch="x86_64" if lane=="stock-direct" else lane
            other="aarch64" if arch=="x86_64" else "x86_64"
            if lane!="stock-direct":
                raw=self.files[lane+"-original"]
                self.assertTrue(r.original_elf(raw,arch)["original_public_rust_oracle"])
                with self.assertRaises(ValueError):r.original_elf(raw,other)
            for role,ro in (("replay",()),("external",r.READONLY)):
                raw=self.files[lane+"-"+role]
                self.assertEqual(r.native.elf(raw,arch,3,ro)["read_only_symbols"],list(ro))
                with self.assertRaises(ValueError):r.native.elf(raw,other,3,ro)
        with self.assertRaises(ValueError):r.native.elf(self.files["x86_64-external"],"x86_64",3,("not-static-readonly",))

    def test_current_historical_source_and_hosted_mismatch(self):
        head=r.git(ROOT,"rev-parse","HEAD")
        got=r.binding(ROOT,head,False,self.doc,self.files)
        self.assertEqual(len(got["historical"]),38);self.assertEqual(len(got["source"]),7)
        with self.assertRaises(ValueError):r.binding(ROOT,"0"*40,False,self.doc,self.files)
        ordinary=r.ordinary
        def changed(path,limit):
            b=ordinary(path,limit)
            return b+b"tampered" if path==ROOT/"hia/src/mempool/lane_quota.hepta" else b
        with mock.patch.object(r,"ordinary",side_effect=changed):
            with self.assertRaises(ValueError):r.binding(ROOT,head,False,self.doc,self.files)
        with mock.patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}):
            with self.assertRaises(ValueError):r.native.native_host("hosted",head)

    def test_unsafe_output_and_linked_input_refusal(self):
        head=r.git(ROOT,"rev-parse","HEAD")
        with self.assertRaisesRegex(ValueError,"fresh external output"):
            r.replay(ROOT,head,"local",ROOT/"forbidden")
        with tempfile.TemporaryDirectory() as td:
            path=Path(td);existing=path/"existing";existing.mkdir()
            alias=path/"alias";alias.symlink_to(existing,target_is_directory=True)
            for target in (existing,alias/"output"):
                with self.assertRaisesRegex(ValueError,"fresh external output"):
                    r.replay(ROOT,head,"local",target)
            real=path/"real";real.write_bytes(b"original");link=path/"linked";link.symlink_to(real)
            with self.assertRaises(ValueError):r.ordinary(link,100)

if __name__=="__main__":unittest.main()
