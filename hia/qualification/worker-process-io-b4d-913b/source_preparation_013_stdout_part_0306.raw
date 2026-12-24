#!/usr/bin/env python3
"""Frozen M00 original source, target, archive and path admission controls."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import hia_m00_market_reputation_native_replay as r
ROOT=Path(__file__).resolve().parents[2]

class M00NativeReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=ROOT/r.EVIDENCE;cls.obs=(d/"observation.json").read_bytes();cls.arc=(d/"artifacts.tar.xz").read_bytes()
        cls.doc,cls.files=r.admit(cls.obs,cls.arc)

    def test_exact_archive_and_original_compiler_refusals(self):
        self.assertEqual(len(self.files),57)
        self.assertEqual(self.doc["authority"]["decision"],"HOLD")
        self.assertIsNone(self.doc["authority"]["production"])
        self.assertEqual(len(self.doc["compiler"]["actual_compiler_refusals"]),3)
        for obs,arc in ((self.obs+b" ",self.arc),(self.obs,self.arc[:-1]+bytes([self.arc[-1]^1]))):
            with self.assertRaises(ValueError):r.admit(obs,arc)

    def test_original_complete_corpus_and_test_roster(self):
        a=self.files["reference-input.txt"];b=self.files["reference-output.txt"]
        got=r.exact_corpus(a,b)
        self.assertEqual(got,{"rows":71178,"tier_rows":65536,"score_rows":5642,
                              "explicit_score_rows":10,"cartesian_score_rows":3584,"seeded_score_rows":2048,
                              "tier_counts":[2001,3000,60535]})
        for x,y in ((a[:-1],b),(a,b[:-1]),(a,bytes([b[0]^1])+b[1:])):
            with self.assertRaises(ValueError):r.exact_corpus(x,y)
        for arch in ("x86_64","aarch64"):
            out=self.files[arch+"-original-tests.stdout"];err=self.files[arch+"-original-tests.stderr"]
            self.assertEqual(len(r.parse_original_tests(out,err)),5)
            for x,y in ((out.replace(b"5 passed",b"4 passed"),err),(out,err+b"error")):
                with self.assertRaises(ValueError):r.parse_original_tests(x,y)

    def test_exact_scalar_targets_and_exports(self):
        for lane in ("x86_64","aarch64","stock-direct"):
            arch="x86_64" if lane=="stock-direct" else lane;other="aarch64" if arch=="x86_64" else "x86_64"
            for role in (("replay",) if lane=="stock-direct" else ("original","original-tests","replay")):
                names=r.EXPORTS if role=="replay" else ("main",);raw=self.files[lane+"-"+role]
                self.assertEqual(r.scalar_elf(raw,arch,names)["executable_symbols"],list(names))
                with self.assertRaises(ValueError):r.scalar_elf(raw,other,names)
                with self.assertRaises(ValueError):r.scalar_elf(raw,arch,("nonexistent_export",))

    def test_current_source_history_and_hosted_mismatch(self):
        head=r.git(ROOT,"rev-parse","HEAD");got=r.binding(ROOT,head,False,self.doc,self.files)
        self.assertEqual(len(got["historical"]),7);self.assertEqual(len(got["current"]),6)
        with self.assertRaises(ValueError):r.binding(ROOT,"0"*40,False,self.doc,self.files)
        ordinary=r.ordinary
        def changed(path,limit):
            b=ordinary(path,limit)
            return b+b"tampered" if path==ROOT/"hia/src/types/market_reputation.hepta" else b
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
                with self.assertRaisesRegex(ValueError,"fresh external output"):r.replay(ROOT,head,"local",target)
            real=path/"real";real.write_bytes(b"original");link=path/"linked";link.symlink_to(real)
            with self.assertRaises(ValueError):r.ordinary(link,100)

if __name__=="__main__":unittest.main()
