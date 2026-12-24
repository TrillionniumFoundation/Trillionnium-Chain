#!/usr/bin/env python3
import io
import json
import os
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import hia_nds1_m04_native_replay as r

ROOT=Path(__file__).resolve().parents[2]

class NativeReplayAdmission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw={}
        cls.files={}
        for name in r.EVIDENCE:
            base=ROOT/(r.PREFIX+name)
            obs=(base/"observation.json").read_bytes()
            arc=(base/"artifacts.tar.xz").read_bytes()
            cls.raw[name]=(obs,arc)
            cls.files[name]=r.admitted_archive(name,obs,arc)[1]

    def test_frozen_reports_archives_and_original_near_boundary(self):
        for name,(obs,arc) in self.raw.items():
            with self.subTest(name=name):
                self.assertEqual(set(r.admitted_archive(name,obs,arc)[1]),set(self.files[name]))
                with self.assertRaisesRegex(ValueError,"observation identity"):
                    r.admitted_archive(name,obs+b" ",arc)
                changed=bytearray(arc);changed[-1]^=1
                with self.assertRaisesRegex(ValueError,"archive identity"):
                    r.admitted_archive(name,obs,bytes(changed))
        exp,paths=r.nds_expected(ROOT,self.files[r.NDS])
        self.assertEqual(len(exp),r.NDS_COUNT*264)
        self.assertEqual(len(r.PATHS),16)
        self.assertEqual(paths,self.files[r.NDS]["paths.bin"])

    def test_structural_tar_rejection_even_with_tampered_outer_identity(self):
        name=r.NDS;obs,_=self.raw[name]
        doc=r.decode(obs)
        # Test the inner verifier as well as immutable outer pins. A distinct
        # test-only authority intentionally binds each malformed archive.
        for mode in ["traversal","symlink","duplicate","missing"]:
            with self.subTest(mode=mode):
                buf=io.BytesIO()
                with tarfile.open(fileobj=buf,mode="w:xz") as tf:
                    for k,b in self.files[name].items():
                        if mode=="missing" and k=="driver.c":continue
                        t=tarfile.TarInfo(k);t.size=len(b)
                        if mode=="traversal" and k=="driver.c":t.name="../driver.c"
                        if mode=="symlink" and k=="driver.c":t.type=tarfile.SYMTYPE;t.linkname="entry.S";t.size=0
                        tf.addfile(t,io.BytesIO(b) if t.isfile() else None)
                        if mode=="duplicate" and k=="driver.c":tf.addfile(t,io.BytesIO(b))
                arc=buf.getvalue();doc["archive"]=r.ident(arc)
                altered=json.dumps(doc).encode()
                with patch.dict(r.EVIDENCE,{name:(r.digest(altered),r.digest(arc),len(arc),30)}):
                    with self.assertRaisesRegex(ValueError,"archive|member"):
                        r.admitted_archive(name,altered,arc)

    def test_elf_target_permissions_and_read_only_inputs(self):
        for arch in r.ARCH:
            raw=self.files[r.NDS][arch+".elf"]
            self.assertEqual(r.elf(raw,arch,2,("rows","paths"))["read_only_symbols"],["rows","paths"])
            wrong="aarch64" if arch=="x86_64" else "x86_64"
            with self.assertRaisesRegex(ValueError,"target"):
                r.elf(raw,wrong,2,("rows","paths"))
            changed=bytearray(raw);phoff=struct.unpack_from("<Q",raw,32)[0]
            phnum=struct.unpack_from("<H",raw,56)[0]
            for i in range(phnum):
                t,f=struct.unpack_from("<II",raw,phoff+i*56)
                if t==1 and f==4:
                    struct.pack_into("<I",changed,phoff+i*56+4,6);break
            else:self.fail("no true read-only segment")
            with self.assertRaisesRegex(ValueError,"mapping"):
                r.elf(bytes(changed),arch,2,("rows","paths"))
            self.assertEqual(r.elf(self.files[r.M04][arch+"-public-tests"],arch,3)["machine"],r.ARCH[arch][0])
            r.elf(self.files[r.M04][arch+"-guards"],arch,3,(r"_ZN6guards4main2RO17h[0-9a-f]+E",))

    def test_original_roster_not_a_substring_or_duplicate(self):
        log=self.files[r.M04]["x86_64-public-test.stdout"]
        self.assertEqual(set(r.parse_tests(log,b"")),r.TESTS)
        for changed in (log.replace(b"test native_slow::unchanged_fixture ... ok\n",b""),
                       log+b"test native_slow::unchanged_fixture ... ok\n",
                       log.replace(b"0 failed",b"1 failed")):
            with self.assertRaisesRegex(ValueError,"roster|result"):
                r.parse_tests(changed,b"")
        with self.assertRaises(ValueError):r.parse_tests(log,b"unexpected stderr")

    def test_nonhosted_cannot_claim_github_hosted(self):
        with patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}):
            with self.assertRaisesRegex(ValueError,"GitHub-hosted"):
                r.native_host("hosted","0"*40)

    def test_native_loader_missing_dependency_refuses(self):
        with patch.object(r.subprocess,"check_output",return_value=b"libc.so.6 => not found\n"):
            with self.assertRaisesRegex(ValueError,"unresolved"):
                r.native_runtime(Path("frozen-elf"),{"libc.so.6":{}})
        with patch.object(r.subprocess,"check_output",return_value=b"linux-vdso.so.1 (0x10)\n"):
            with self.assertRaisesRegex(ValueError,"roster"):
                r.native_runtime(Path("frozen-elf"),{"libc.so.6":{}})

    def test_fixture_has_no_external_path_and_detects_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"fixture"
            r.fixture(p);before=r.fixture_identity(p)
            self.assertEqual(len(before),7)
            self.assertEqual(os.readlink(p/"directory-link"),"directory")
            self.assertEqual(os.readlink(p/"cycle"),"cycle")
            (p/"regular").write_bytes(b"changed")
            self.assertNotEqual(r.fixture_identity(p),before)

if __name__=="__main__":unittest.main()
