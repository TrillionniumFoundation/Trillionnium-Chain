#!/usr/bin/env python3
"""Frozen M15 source/ELF/guard admission negatives, not native execution."""
import os
from pathlib import Path
import unittest
from unittest import mock
import hia_sqlite_reserve_growth_native_replay as r
ROOT=Path(__file__).resolve().parents[2]

class M15NativeReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=ROOT/r.EVIDENCE
        cls.obs=(d/"observation.json").read_bytes()
        cls.arc=(d/"artifacts.tar.xz").read_bytes()
        cls.doc,cls.files=r.admit(cls.obs,cls.arc)

    def test_frozen_archive_source_and_refusal_are_exact(self):
        self.assertEqual(len(self.files),43)
        self.assertEqual(len(self.doc["experimental_addon"]["actual_compiler_refusals"]),7)
        self.assertEqual(self.doc["experimental_addon"]["exported_symbols"],["f0"])
        self.assertEqual(self.doc["stock_direct_object_symbols"]["defined"],["f0","rg_inc_sat"])
        for obs,arc in ((self.obs+b" ",self.arc),(self.obs,self.arc[:-1]+bytes([self.arc[-1]^1]))):
            with self.assertRaises(ValueError):r.admit(obs,arc)

    def test_guard_stream_original_oracle_and_mutation_refusal(self):
        raw,inputs,outputs=[self.files[n] for n in ("common-guards.bin","original-input.bin","original-output.bin")]
        got=r.guarded_records(raw,inputs,outputs)
        self.assertEqual(got,{"records":2612,"original_rows":2480,"malformed_controls":131,
                              "exact_capacity_rows":1,"actions":self.doc["actual_original"]["actual_original_actions"]})
        for offset in (0,32,132,244,2480*292+24,2611*292+132):
            bad=bytearray(raw);bad[offset]^=1
            with self.assertRaises(ValueError):r.guarded_records(bytes(bad),inputs,outputs)
        for x,y in ((inputs[:-1],outputs),(inputs,outputs[:-1])):
            with self.assertRaises(ValueError):r.guarded_records(raw,x,y)

    def test_native_architecture_and_static_readonly_admission(self):
        for arch in ("x86_64","aarch64","stock-direct"):
            host="x86_64" if arch=="stock-direct" else arch
            for suffix,ro in (("cross_replay",()),("external_guards",r.READONLY)):
                raw=self.files[arch+"-"+suffix]
                self.assertEqual(r.native.elf(raw,host,3,ro)["read_only_symbols"],list(ro))
                other="aarch64" if host=="x86_64" else "x86_64"
                with self.assertRaises(ValueError):r.native.elf(raw,other,3,ro)
        with self.assertRaises(ValueError):
            r.native.elf(self.files["x86_64-external_guards"],"x86_64",3,("not-static-readonly",))

    def test_current_source_history_and_hosted_mismatch_refused(self):
        head=r.git(ROOT,"rev-parse","HEAD")
        got=r.binding(ROOT,head,False,self.doc,self.files)
        self.assertEqual(len(got["source"]),9)
        with self.assertRaises(ValueError):
            r.binding(ROOT,"0"*40,False,self.doc,self.files)
        ordinary=r.ordinary
        def changed(path,limit):
            raw=ordinary(path,limit)
            return raw+b"tampered" if path==ROOT/(r.SOURCE+"step.hepta") else raw
        with mock.patch.object(r,"ordinary",side_effect=changed):
            with self.assertRaises(ValueError):
                r.binding(ROOT,head,False,self.doc,self.files)
        with mock.patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}):
            with self.assertRaises(ValueError):r.native.native_host("hosted",head)

if __name__=="__main__":unittest.main()
