#!/usr/bin/env python3
import io
import json
import os
from pathlib import Path
import struct
import tarfile
import unittest
from unittest.mock import patch
import hia_socket_native_replay as r

ROOT=Path(__file__).resolve().parents[2]


class NativeSocketReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw={}
        cls.pair={}
        for name in r.NAMES:
            p=ROOT/(r.PREFIX+name+r.SUFFIX)
            obs=(p/"observation.json").read_bytes()
            arc=(p/"artifacts.tar.xz").read_bytes()
            cls.raw[name]=(obs,arc)
            cls.pair[name]=r.admitted_archive(name,obs,arc)

    def test_exact_archives_sources_and_outer_tamper(self):
        for name,(obs,arc) in self.raw.items():
            doc,files=self.pair[name]
            with self.subTest(name=name):
                pins=r.source_map(name,doc)
                for key,pin in pins.items():
                    b=(ROOT/r.SOURCE_PREFIX[name]/key).read_bytes()
                    r.bind_source(b,files[key],pin)
                    with self.assertRaisesRegex(ValueError,"source bytes"):
                        r.bind_source(b+b" ",files[key],pin)
                with self.assertRaisesRegex(ValueError,"observation identity"):
                    r.admitted_archive(name,obs+b" ",arc)
                changed=bytearray(arc);changed[-1]^=1
                with self.assertRaisesRegex(ValueError,"archive identity"):
                    r.admitted_archive(name,obs,bytes(changed))

    def test_inner_tar_rejects_forged_authority_even_with_correct_outer_hash(self):
        name="nonblocking"
        original=self.pair[name][0]
        data={"a":b"original","b":b"other"}
        for mode in ("traversal","symlink","duplicate","missing"):
            with self.subTest(mode=mode):
                buf=io.BytesIO()
                with tarfile.open(fileobj=buf,mode="w:xz") as tar:
                    for n,b in data.items():
                        if mode=="missing" and n=="a":continue
                        t=tarfile.TarInfo(n);t.size=len(b)
                        if mode=="traversal" and n=="a":t.name="../a"
                        if mode=="symlink" and n=="a":t.type=tarfile.SYMTYPE;t.linkname="b";t.size=0
                        tar.addfile(t,io.BytesIO(b) if t.isfile() else None)
                        if mode=="duplicate" and n=="a":tar.addfile(t,io.BytesIO(b))
                archive=buf.getvalue();doc=dict(original)
                doc["members"]={n:r.ident(b) for n,b in data.items()};doc["archive"]=r.ident(archive)
                obs=json.dumps(doc).encode()
                existing=r.EVIDENCE[name]
                with patch.dict(r.EVIDENCE,{name:(r.digest(obs),r.digest(archive),len(archive),2,*existing[4:])}):
                    with self.assertRaisesRegex(ValueError,"archive|member"):
                        r.admitted_archive(name,obs,archive)

    def test_actual_elf_architecture_and_guard_readonly_mapping(self):
        for name,(_,files) in self.pair.items():
            for arch in r.native.ARCH:
                with self.subTest(name=name,arch=arch):
                    raw=files[arch+"-tests"]
                    wrong="aarch64" if arch=="x86_64" else "x86_64"
                    r.native.elf(raw,arch,3)
                    with self.assertRaisesRegex(ValueError,"target"):
                        r.native.elf(raw,wrong,3)
                    guard=files[arch+"-guards"]
                    expr=(r"_ZN6guards4main2RO17h[0-9a-f]+E",)
                    if name=="peer-addr":
                        r.native.elf(guard,arch,3)
                        guard=files[arch+"-external-guards"];expr=r.PEER_RO
                    r.native.elf(guard,arch,3,expr)
                    changed=bytearray(guard)
                    phoff=struct.unpack_from("<Q",guard,32)[0]
                    phnum=struct.unpack_from("<H",guard,56)[0]
                    for i in range(phnum):
                        typ,flags=struct.unpack_from("<II",guard,phoff+i*56)
                        if typ==1 and flags&4 and not flags&2:
                            struct.pack_into("<I",changed,phoff+i*56+4,flags|2)
                    with self.assertRaisesRegex(ValueError,"mapping|unsafe"):
                        r.native.elf(bytes(changed),arch,3,expr)

    def test_exact_test_rosters_and_native_trace_controls(self):
        for name,(_,files) in self.pair.items():
            log=files["x86_64-tests.stdout"]
            self.assertEqual(set(r.parse_tests(name,log,b"")),r.TESTS[name])
            line=next(x for x in log.splitlines(keepends=True) if x.startswith(b"test "))
            for changed in (log.replace(line,b"",1),log+line,log.replace(b"0 failed",b"1 failed")):
                with self.assertRaisesRegex(ValueError,"roster|result"):
                    r.parse_tests(name,changed,b"")
            with self.assertRaises(ValueError):r.parse_tests(name,log,b"unexpected stderr")
            if name=="nonblocking":
                row=lambda v:f"42 ioctl(3, FIONBIO, [{v}]) = 0\n".encode()
            elif name=="peer-addr":
                row=lambda fd,port:f'42 getpeername({fd}, {{sa_family=AF_INET, sin_port=htons({port}), sin_addr=inet_addr("127.0.0.1")}}, [128 => 16]) = 0\n'.encode()
                trace=row(3,1234)*2+row(4,2345)*2
                self.assertEqual(r.trace_summary(name,trace)["descriptor_pairs"],2)
                for changed in (trace+row(3,1234),trace.replace(b"[128 => 16]",b"[128 => 15]",1),
                                trace.replace(b"= 0",b"= -1",1),row(5,1234)+trace[len(row(3,1234)):],
                                trace.replace(b"127.0.0.1",b"127.0.0.2",1)):
                    with self.assertRaisesRegex(ValueError,"trace"):
                        r.trace_summary(name,changed)
                continue
            else:
                row=lambda v:f"42 setsockopt(3, SOL_TCP, TCP_NODELAY, [{v}], 4) = 0\n".encode()
            trace=b"".join(row(v) for v in (1,0,1,0))
            self.assertEqual(r.trace_summary(name,trace)["values"],[1,0,1,0])
            for changed in (trace+row(1),row(0)+trace[len(row(1)):],trace.replace(b"= 0",b"= -1",1)):
                with self.assertRaisesRegex(ValueError,"trace"):
                    r.trace_summary(name,changed)

    def test_historical_binding_and_false_hosted_identity(self):
        doc,files=self.pair["nonblocking"]
        root=ROOT
        raw=r.git(root,"show",r.HISTORICAL["nonblocking"][0]+":"+r.INGRESS,raw=True)
        self.assertEqual(r.digest(raw),r.HISTORICAL["nonblocking"][1])
        with self.assertRaisesRegex(ValueError,"source differs"):
            r.nonblocking_original(raw+b" ",b"bad",files)
        with patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}):
            with self.assertRaisesRegex(ValueError,"GitHub-hosted"):
                r.native.native_host("hosted","0"*40)
        self.assertIn("peer-addr",r.NAMES)
        self.assertEqual(len(r.TESTS["peer-addr"]),6)
        doc,files=self.pair["peer-addr"]
        head=r.git(root,"rev-parse","HEAD")
        fact=r.peer_stock_admission(root,head,doc,files)
        self.assertEqual(fact["prior_direct_raw"],r.ident(files["common-guards.bin"]))
        with self.assertRaisesRegex(ValueError,"prior stock peer raw"):
            r.peer_stock_admission(root,head,doc,files|{"common-guards.bin":b"changed"})
        with self.assertRaisesRegex(ValueError,"prior exact stock"):
            r.peer_stock_admission(root,head,doc|{"prior_stock_observation":{}},files)

    def test_peer_exact_shared_guard_and_targeted_roster(self):
        name="peer-addr";doc,files=self.pair[name]
        self.assertEqual(len(doc["members"]),56)
        self.assertEqual(len(files["common-guards.bin"]),5369656)
        for arch in r.native.ARCH:
            self.assertEqual(doc["experimental_targets"][arch]["raw_stream"],r.ident(files["common-guards.bin"]))
            raw=files[arch+"-trace-test.stdout"]
            self.assertEqual(r.parse_tests(name,raw,b"",targeted=True),[r.TARGETED[name]])
            with self.assertRaisesRegex(ValueError,"result"):
                r.parse_tests(name,raw.replace(b"5 filtered out",b"4 filtered out"),b"",targeted=True)

if __name__=="__main__":unittest.main()
