"""Same-description physical rewind and composed original TCV2 owner test."""
from collections import Counter
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

from hia.platform.build import inspect_executable
from hia.tests import sealed_content_join_probe as join_probe
from hia.tests import sealed_member_digest_stream_probe as stream_probe
from hia.tests import sealed_member_finalize_probe as fin_probe
from hia.tests import sealed_member_write_probe as write_probe
from hia.tests import sealed_verifier_admission_probe as admission_probe
from hia.tests import sealed_verifier_read_probe as read_probe
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run
from hia.tests.test_sqlite_node_lock_acquire import reconstruct

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_rewind_elf.hepta"
PLATFORM = ROOT / "hia/platform/cell_sealed_member_rewind"
RUST = Path(__file__).with_name("rust_da_cell_sealed_member_rewind_probe.rs")
KEY = "TRNM_TEST_SEALED_REWIND_IMAGE"
SITE = b"            file.rewind()?;\n"
REWIND = b"""            #[cfg(test)]
            let native_rewound = hia_rewind_original_copy(&file, written)?;
            #[cfg(not(test))]
            let native_rewound = false;
            if !native_rewound {
                file.rewind()?;
            }
"""
OBSERVE = b"            observe_hia_sealed_copy(&file, declared.payload_bytes, &source.chunks);\n"
OBSERVE_ONLY_IN_CSC1 = (
    b'            if std::env::var_os("TRNM_TEST_SEALED_REWIND_IMAGE").is_none() {\n'
    b'    ' + OBSERVE + b'            }\n'
)
JOIN_ANCHOR = b"                hia_sealed_content_join_member(\n"
JOIN_OBSERVATION = b"""                if std::env::var_os("TRNM_TEST_SEALED_REWIND_IMAGE").is_some() {
                    use std::os::fd::AsFd;
                    let borrowed = sealed.as_fd();
                    let stat = rustix::fs::fstat(borrowed).map_err(std::io::Error::from)?;
                    let position = rustix::fs::seek(borrowed, rustix::fs::SeekFrom::Current(0))
                        .map_err(std::io::Error::from)?;
                    require(position == 0 && stat.st_size == declared.payload_bytes as i64,
                            "test original TCV2 borrowed descriptor after physical rewind")?;
                    println!("HIA_TCV2_HELD {} {} {} {}", stat.st_dev, stat.st_ino, stat.st_size, position);
                }
"""
SIZE = 578
IMAGE = "568345e016b406868d3b8075ba25c3c429a63b78f0321a7b84e62dc5d3187514"
EXTENT = 32769


def instrument(raw):
    if raw.count(SITE) != 1 or raw.count(OBSERVE) != 1:
        raise ValueError("wrong original physical rewind or preexisting observer")
    changed = raw.replace(SITE, REWIND).replace(OBSERVE, OBSERVE_ONLY_IN_CSC1)
    if changed.replace(REWIND, SITE).replace(OBSERVE_ONLY_IN_CSC1, OBSERVE) != raw:
        raise ValueError("unrestorable original rewind overlay")
    return changed + b"\n" + RUST.read_bytes()


def bind_join(raw):
    if raw.count(JOIN_ANCHOR) != 1:
        raise ValueError("wrong original private TCV2 member branch")
    changed = raw.replace(JOIN_ANCHOR, JOIN_OBSERVATION + JOIN_ANCHOR)
    if changed.replace(JOIN_OBSERVATION, b"") != raw:
        raise ValueError("unrestorable readonly TCV2 identity observation")
    return changed


def bounded_controls(test, path):
    fd = os.memfd_create("trnm-private-rewind-fixture", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING | 8)
    with os.fdopen(fd,"r+b",buffering=0):
        data = b"phase separated immutable memfd"
        os.write(fd,data)
        meta = os.fstat(fd)
        exact = struct.pack("<8sQQQ",b"CSR1",meta.st_dev,meta.st_ino,len(data))

        def invoke(frame):
            got = subprocess.run([path],input=frame,stdout=fd,stderr=subprocess.PIPE,env={},timeout=4)
            test.assertEqual(got.stderr,b"")
            return got.returncode

        test.assertEqual(invoke(exact),74)  # still unsealed, not publishable
        test.assertEqual(os.lseek(fd,0,os.SEEK_CUR),len(data))
        os.fchmod(fd,0o400)
        fcntl.fcntl(fd,1033,47)
        for bad in (b"",exact[:-1],exact+b"!",b"X"+exact[1:],
                    exact[:16]+struct.pack("<Q",meta.st_ino^1)+exact[-8:],
                    exact[:-8]+struct.pack("<Q",len(data)+1)):
            test.assertEqual((invoke(bad),os.lseek(fd,0,os.SEEK_CUR)),(74,len(data)))
        test.assertEqual((invoke(exact),os.lseek(fd,0,os.SEEK_CUR)),(0,0))
        test.assertEqual((invoke(exact),os.lseek(fd,0,os.SEEK_CUR)),(74,0))
        after = os.fstat(fd)
        test.assertEqual((after.st_dev,after.st_ino,after.st_mode,after.st_size,
                          fcntl.fcntl(fd,1034),os.pread(fd,len(data)+1,0)),
                         (meta.st_dev,meta.st_ino,0o100400,len(data),47,data))
    return 8


def verify(test, root, binary):
    scratch = root / "rewind-independent-image"
    scratch.mkdir()
    reference = reconstruct(scratch, PLATFORM)
    test.assertEqual(sha256(reference).hexdigest(),IMAGE)
    test.assertEqual(inspect_executable(reference)["load_flags"],"RX")
    test.assertEqual([m.start() for m in re.finditer(b"\x0f\x05",reference[176:])],
                     [43,109,191,243,260,329,361,390])
    prefixes = ("TRNM_TEST_SEALED_STREAM_", "TRNM_TEST_SEALED_DIGEST_", "TRNM_TEST_SEALED_JOIN_", "TRNM_TEST_VERIFIER_")
    env = {k:v for k,v in os.environ.items() if k not in (KEY,fin_probe.KEY,write_probe.KEY)
           and not k.startswith(prefixes)}
    for stock in ("direct","selfhost"):
        out = b"\xa5"*(SIZE+7)
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            test.assertEqual(native.exports,frozenset({"f0"}))
            got = native.call("f0",(b"",out,b"scratch")).require_returned()
            test.assertEqual((got.value,got.arguments),(SIZE,[b"",reference+out[SIZE:],b"scratch"]))
            raw = got.arguments[1][:SIZE]
            for request, guard in ((b"x",out),(b"",out[:SIZE-1])):
                bad = native.call("f0",(request,guard,b"scratch")).require_returned()
                test.assertEqual((bad.value,bad.arguments),(0,[request,guard,b"scratch"]))
        path = root / ("sealed-original-rewind-"+stock+".elf")
        path.write_bytes(raw)
        path.chmod(0o500)
        controls = bounded_controls(test,path)
        writer = root / ("sealed-original-writer-"+stock+".elf")
        finalizer = root / ("sealed-original-finalizer-"+stock+".elf")
        test.assertEqual(sha256(writer.read_bytes()).hexdigest(),write_probe.IMAGE)
        test.assertEqual(sha256(finalizer.read_bytes()).hexdigest(),fin_probe.IMAGE)
        physical = root / ("sealed-verifier-read-"+stock+".elf")
        admission = root / ("sealed-verifier-admission-"+stock+".elf")
        test.assertEqual(sha256(physical.read_bytes()).hexdigest(),read_probe.IMAGE)
        test.assertEqual(sha256(admission.read_bytes()).hexdigest(),admission_probe.IMAGE)
        with NativeModule(stream_probe.SOURCE,byte_exports=("f0",),backend=stock) as stream, NativeModule(
             stream_probe.RAW,byte_exports=("f0",),backend=stock) as raw_hash, NativeModule(
             join_probe.SOURCE,byte_exports=("f0",),backend=stock) as join:
            active = {**env,KEY:str(path),write_probe.KEY:str(writer),fin_probe.KEY:str(finalizer),
                      read_probe.KEY:str(physical),admission_probe.KEY:str(admission),
                      "TRNM_TEST_SEALED_DIGEST_PYTHON":sys.executable,
                      "TRNM_TEST_SEALED_STREAM_WORKER":str(stream_probe.WORKER),
                      "TRNM_TEST_SEALED_STREAM_RAW":str(raw_hash.library),
                      "TRNM_TEST_SEALED_STREAM_RAW_SHA":raw_hash.artifact_sha256,
                      "TRNM_TEST_SEALED_STREAM_CONTENT":str(stream.library),
                      "TRNM_TEST_SEALED_STREAM_CONTENT_SHA":stream.artifact_sha256,
                      "TRNM_TEST_SEALED_JOIN_PYTHON":sys.executable,
                      "TRNM_TEST_SEALED_JOIN_WORKER":str(join_probe.WORKER),
                      "TRNM_TEST_SEALED_JOIN_IMAGE":str(join.library),
                      "TRNM_TEST_SEALED_JOIN_SHA":join.artifact_sha256}
            result = run([binary,"--exact",join_probe.ORIGINAL,"--nocapture","--test-threads=1"],
                         cwd=root,env=active,timeout=45)
            test.assertIn(b"1 passed; 0 failed",result.stdout)
            test.assertEqual(result.stderr,b"")
            test.assertNotIn(b"HIA_CSC1 ",result.stdout)
        tags = (b"HIA_SEALED_WRITE ", b"HIA_SEALED_FINALIZE ", b"HIA_SEALED_STREAM_BLOCK ",
                b"HIA_SEALED_STREAM_FINAL ", b"HIA_SEALED_REWIND ", b"HIA_TCV2_HELD ",
                b"HIA_SEALED_JOIN ", b"HIA_SEALED_ADMISSION ", b"HIA_SEALED_VERIFIER_READ ")
        sequence = [(i,tuple(map(int,line.split(marker,1)[1].split())))
                    for line in result.stdout.splitlines()
                    for i, marker in enumerate(tags) if marker in line]
        devices = [values for tag,values in sequence if tag == 4]
        test.assertEqual(len(devices),8)
        test.assertEqual(len(set(devices)),8)
        test.assertTrue(all(row[2:] == (EXTENT,0) for row in devices))
        def original_member(i):
            return [(0,(0,16384,16384)),(0,(16384,16384,32768)),(0,(32768,1,EXTENT)),
                    (1,(EXTENT,)),(7,devices[i][:3]),(8,devices[i][:3]+(EXTENT,0,EXTENT)),
                    (2,(0,EXTENT)),(3,(1,)),(4,devices[i])]
        def join_to_held(ids, answer=1):
            return [(tag,row) for i in ids for tag,row in ((5,devices[i]),(6,(1,answer)))]
        expected = (original_member(0)+original_member(1)+join_to_held([0,1])+join_to_held([0],0)
                  + original_member(2)+original_member(3)+join_to_held([2,3])+join_to_held([2],0))
        for i in range(4,8):
            expected += original_member(i)
        expected += (join_to_held([4,5,6,7])+[(6,(2,1))]
                    +join_to_held([6,7,4,5])+[(6,(2,0))]
                    +join_to_held([4,5,4,5])+[(6,(2,0))])
        test.assertEqual(sequence,expected)
        test.assertEqual(Counter(tag for tag,_ in sequence),{0:24,1:8,2:8,3:8,4:8,5:18,6:21,7:8,8:8})
        # Keep the true original cuts in the rewind lane as well.
        held = {KEY:str(path),write_probe.KEY:str(writer),fin_probe.KEY:str(finalizer)}
        for (name,_), wanted in zip(write_probe.CASES,((81,32847,33),(81,),(81,)),strict=True):
            cut = run([binary,"--exact",write_probe.LOADER+name,"--nocapture","--test-threads=1"],
                      cwd=root,env={**env,**held},timeout=45)
            test.assertIn(b"1 passed; 0 failed",cut.stdout)
            test.assertEqual(cut.stderr,b"")
            observed = [tuple(map(int,line.split(tags[4],1)[1].split()))[2:]
                        for line in cut.stdout.splitlines() if tags[4] in line]
            test.assertEqual(observed,[(n,0) for n in wanted])
        test.assertEqual(path.read_bytes(),reference)
    return {"native_held_rewind_image_sha256":IMAGE,"native_held_rewind_refusals_per_stock":controls,
            "native_composed_tcv2_original_members_per_stock":8,
            "native_composed_tcv2_original_matched_fds_per_stock":18,
            "native_composed_tcv2_physical_digest_blocks_per_member":1,
            "native_composed_tcv2_original_guard_read_pairs_per_stock":8}
