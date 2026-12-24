#!/usr/bin/env python3
"""Negative admission controls, separate from actual native execution."""
import struct
import os
from unittest import mock
import unittest
from pathlib import Path
import hia_socket_timeout_native_replay as r

ROOT=Path(__file__).resolve().parents[2]


class TimeoutReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs=(ROOT/(r.EVIDENCE+"observation.json")).read_bytes()
        cls.archive=(ROOT/(r.EVIDENCE+"artifacts.tar.xz")).read_bytes()
        cls.doc,cls.files=r.admitted(cls.obs,cls.archive)

    def test_archive_exact_and_tamper_refused(self):
        self.assertEqual(len(self.files),77)
        self.assertEqual(r.ident(self.files["common-guards.bin"]),r.GUARDS)
        for ob,ar in ((self.obs+b" ",self.archive),(self.obs,self.archive[:-1]+bytes([self.archive[-1]^1]))):
            with self.assertRaises(ValueError): r.admitted(ob,ar)

    def test_source_binding_and_hosted_mismatch_refused(self):
        head=r.git(ROOT,"rev-parse","HEAD")
        result=r.binding(ROOT,head,False,self.doc,self.files)
        self.assertEqual(len(result["source"]),21)
        with self.assertRaises(ValueError):
            r.binding(ROOT,"0"*40,False,self.doc,self.files)
        actual=r.ordinary
        def changed(path,limit):
            raw=actual(path,limit)
            return raw+b"altered" if path == ROOT/(r.SOURCE+"step.hepta") else raw
        with mock.patch.object(r,"ordinary",side_effect=changed):
            with self.assertRaises(ValueError):
                r.binding(ROOT,head,False,self.doc,self.files)
        with mock.patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}):
            with self.assertRaises(ValueError):r.native.native_host("hosted",head)

    def test_architecture_and_static_refusal_elf(self):
        for i in range(1,7):
            raw=self.files[f"arm-refusal-{i}.elf"]
            self.assertEqual(r.refusal_elf(raw)["machine"],183)
            for offset,change in ((18,62),(68,7),(64+56+4,7)):
                bad=bytearray(raw);bad[offset]=change
                with self.assertRaises(ValueError): r.refusal_elf(bytes(bad))
        for arch in r.native.ARCH:
            raw=self.files[arch+"-external-guards"]
            self.assertEqual(r.native.elf(raw,arch,3,r.READONLY)["read_only_symbols"],list(r.READONLY))
            other="aarch64" if arch=="x86_64" else "x86_64"
            with self.assertRaises(ValueError):r.native.elf(raw,other,3,r.READONLY)

    def test_original_rosters_and_refusal_status(self):
        for arch in r.native.ARCH:
            self.assertEqual(set(r.parse_tests(self.files[arch+"-tests.stdout"],b"")),r.TESTS)
            self.assertEqual(r.parse_tests(self.files[arch+"-trace-test.stdout"],b"",True),[r.TARGET])
        with self.assertRaises(ValueError):r.parse_tests(self.files["x86_64-tests.stdout"].replace(b"6 passed",b"5 passed"),b"")
        good=b"123 --- SIGTRAP {si_signo=SIGTRAP} ---\n123 +++ killed by SIGTRAP +++\n"
        self.assertEqual(r.refusal_trace(good,-5)["actual_setsockopt_calls"],0)
        for text,rc in ((good,0),(good+b"setsockopt(3,...)",-5),(b"SIGSEGV",-11)):
            with self.assertRaises(ValueError):r.refusal_trace(text,rc)

    def test_timeval_count_extent_value_order_and_zero_no_call(self):
        rows=[]
        for opt,sec,usec in [("SO_RCVTIMEO_OLD",0,1),("SO_RCVTIMEO_OLD",0,0),
                             ("SO_SNDTIMEO_OLD",5,0),("SO_SNDTIMEO_OLD",0,0)]*2:
            raw="".join("\\x%02x"%x for x in struct.pack("<qq",sec,usec))
            rows.append(f'123 setsockopt(4, SOL_SOCKET, {opt}, "{raw}", 16) = 0\n'.encode())
        setup=b"123 setsockopt(3, SOL_SOCKET, SO_REUSEADDR, [1], 4) = 0\n"
        full=setup+b"".join(rows)
        self.assertEqual(r.trace_summary(full)["calls"],8)
        decoded=setup+b"".join(f"123 setsockopt(4, SOL_SOCKET, {opt}, {{tv_sec={sec}, tv_usec={us}}}, 16) = 0\n".encode()
            for opt,sec,us in [("SO_RCVTIMEO",0,1),("SO_RCVTIMEO",0,0),("SO_SNDTIMEO",5,0),("SO_SNDTIMEO",0,0)]*2)
        self.assertEqual(r.trace_summary(full)["timevals"],r.trace_summary(decoded)["timevals"])
        for bad in (full+rows[0],setup+b"".join(rows[1:]),setup+rows[1]+rows[0]+b"".join(rows[2:]),
                    b"".join(rows),full.replace(b"SO_REUSEADDR",b"SO_KEEPALIVE",1),
                    full.replace(b", 16)",b", 15)",1),full.replace(b"= 0",b"= -1",1),
                    full.replace(b"setsockopt(4",b"setsockopt(5",1),full.replace(b"SO_RCVTIMEO",b"SO_SNDTIMEO",1),
                    decoded.replace(b"tv_usec=1",b"tv_usec=2",1)):
            with self.assertRaises(ValueError):r.trace_summary(bad)


if __name__=="__main__":unittest.main()
