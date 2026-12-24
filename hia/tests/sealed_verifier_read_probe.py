"""Exact original verifier read on the original held sealed descriptor."""
from hashlib import sha256
import fcntl
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

from hia.platform.build import inspect_executable
from hia.tests import sealed_member_digest_stream_probe as stream
from hia.tests import sealed_member_write_probe as write
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run
from hia.tests.test_sqlite_node_lock_acquire import reconstruct

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_verifier_read_elf.hepta"
PLATFORM = ROOT / "hia/platform/cell_sealed_verifier_read"
RUST = Path(__file__).with_name("rust_da_cell_sealed_verifier_read_probe.rs")
KEY = "TRNM_TEST_VERIFIER_READ_IMAGE"
APPENDED = b"fn verify_sealed_member_native_test("
SITE = b"        file.read_exact_at(&mut buffer[..length], offset)?;\n"
READ = b"        hia_read_one_original_verifier_block(file, &mut buffer[..length], offset, declared.payload_bytes)?;\n"
SIZE = 737
IMAGE = "a2ff0f2f387df581db2bb25d42d44ac1a067b5588928cb2d33068305f71c70d5"


def instrument(raw):
    if raw.count(APPENDED) != 1:
        raise ValueError("wrong archived verifier test sibling")
    archived, sibling = raw.split(APPENDED,1)
    if archived.count(SITE) != 1 or sibling.count(SITE) != 1:
        raise ValueError("original physical verifier block read changed")
    updated = sibling.replace(SITE,READ)
    if updated.replace(READ,SITE) != sibling:
        raise ValueError("original verifier read is not restorable")
    return archived + APPENDED + updated + b"\n" + RUST.read_bytes()


def controls(test, image):
    fd = os.memfd_create("trnm-private-original-read-test",
                         os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING | 8)
    n = 131073
    with os.fdopen(fd,"r+b",buffering=0):
        for i,cnt in ((1,65536),(2,65536),(3,1)):
            test.assertEqual(os.write(fd,bytes([i])*cnt),cnt)
        stat = os.fstat(fd)
        def frame(offset,length,extent=n,cursor=n,inode=stat.st_ino):
            return struct.pack("<8sQQQQQQ",b"CSV1",stat.st_dev,inode,extent,cursor,offset,length)
        def launch(request):
            read_fd,write_fd = os.pipe()
            with os.fdopen(write_fd,"wb",buffering=0) as pipe:
                pipe.write(request)
            with os.fdopen(read_fd,"rb",buffering=0) as pipe:
                p = subprocess.run([image],stdin=fd,stderr=pipe,stdout=subprocess.PIPE,
                                   env={},timeout=5)
            return p.returncode,p.stdout

        valid = frame(0,65536)
        test.assertEqual(launch(valid),(74,b""))
        os.fchmod(fd,0o400)
        fcntl.fcntl(fd,1033,47)
        rejects = (b"",valid[:-1],valid+b"x",b"X"+valid[1:],frame(1,65536),
                   frame(0,65535),frame(0,65537),frame(131072,2),frame(n,1),
                   frame(0,65536,cursor=0),frame(0,65536,inode=stat.st_ino^1),
                   frame(0,65536,extent=196609))
        for request in rejects:
            test.assertEqual((launch(request),os.lseek(fd,0,os.SEEK_CUR)),((74,b""),n))
        for index,offset,length in ((1,0,65536),(2,65536,65536),(3,131072,1)):
            test.assertEqual(launch(frame(offset,length)),(0,bytes([index])*length))
            test.assertEqual(os.lseek(fd,0,os.SEEK_CUR),n)
        after = os.fstat(fd)
        test.assertEqual((after.st_dev,after.st_ino,after.st_mode,after.st_size,fcntl.fcntl(fd,1034)),
                         (stat.st_dev,stat.st_ino,0o100400,n,47))
    return len(rejects)+1


def verify(test, root, binary):
    scratch = root / "verifier-read-independent-image"
    scratch.mkdir()
    reference = reconstruct(scratch, PLATFORM)
    test.assertEqual(sha256(reference).hexdigest(),IMAGE)
    test.assertEqual(inspect_executable(reference)["load_flags"],"RX")
    test.assertEqual([m.start() for m in re.finditer(b"\x0f\x05",reference[176:])],
                     [46,115,292,348,418,432,498,527,549])
    prefixes = ("TRNM_TEST_SEALED_STREAM_", "TRNM_TEST_SEALED_DIGEST_", "TRNM_TEST_VERIFIER_READ_")
    env = {k:v for k,v in os.environ.items() if not k.startswith(prefixes)}
    for stock in ("direct","selfhost"):
        out = b"\xa5"*(SIZE+7)
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            test.assertEqual(native.exports,frozenset({"f0"}))
            got = native.call("f0",(b"",out,b"scratch")).require_returned()
            test.assertEqual((got.value,got.arguments),(SIZE,[b"",reference+out[SIZE:],b"scratch"]))
            for request,guard in ((b"x",out),(b"",out[:SIZE-1])):
                bad = native.call("f0",(request,guard,b"scratch")).require_returned()
                test.assertEqual((bad.value,bad.arguments),(0,[request,guard,b"scratch"]))
        image = root / ("sealed-verifier-read-"+stock+".elf")
        image.write_bytes(got.arguments[1][:SIZE])
        image.chmod(0o500)
        refused = controls(test,image)
        with NativeModule(stream.SOURCE,byte_exports=("f0",),backend=stock) as digest, NativeModule(
             stream.RAW,byte_exports=("f0",),backend=stock) as raw_digest:
            active = {**env,KEY:str(image),
                      "TRNM_TEST_SEALED_DIGEST_PYTHON":sys.executable,
                      "TRNM_TEST_SEALED_STREAM_WORKER":str(stream.WORKER),
                      "TRNM_TEST_SEALED_STREAM_RAW":str(raw_digest.library),
                      "TRNM_TEST_SEALED_STREAM_RAW_SHA":raw_digest.artifact_sha256,
                      "TRNM_TEST_SEALED_STREAM_CONTENT":str(digest.library),
                      "TRNM_TEST_SEALED_STREAM_CONTENT_SHA":digest.artifact_sha256}
            orig = "cell::residency::sealed_loader::hia_sealed_stream_same_descriptor"
            block_tag,sha_tag = b"HIA_SEALED_VERIFIER_READ ", b"HIA_SEALED_STREAM_BLOCK "
            for name, want, cancel in (
                (orig, [(131073,0,0,65536),(131073,0,65536,65536),(131073,0,131072,1)], False),
                (orig, [(131073,0,0,65536)], True),
                *((write.LOADER+name,[(n,n,0,n) for n in sizes],False)
                  for (name,_),sizes in zip(write.CASES,((81,32847,33),(81,32847),(81,)),strict=True)),
            ):
                bound = {**active,**({"TRNM_TEST_SEALED_STREAM_CANCEL":"1"} if cancel else {})}
                got = run([binary,"--exact",name,"--nocapture","--test-threads=1"],
                          cwd=root,env=bound,timeout=45)
                test.assertIn(b"1 passed; 0 failed",got.stdout)
                test.assertEqual(got.stderr,b"")
                rows = [tuple(map(int,line.split(marker,1)[1].split()))
                        for line in got.stdout.splitlines() for marker in (block_tag,sha_tag) if marker in line]
                test.assertEqual(len(rows),2*len(want))
                io_rows,hash_rows = rows[::2],rows[1::2]
                test.assertEqual([r[2:] for r in io_rows],want)
                test.assertEqual([r[4:] for r in io_rows],hash_rows)
                if name == orig:
                    test.assertEqual(len({r[:2] for r in io_rows}),1)
                    test.assertEqual(b"HIA_SEALED_STREAM_REAP 1" in got.stdout,cancel)
                    test.assertEqual(b"HIA_SEALED_STREAM_FINAL 3" in got.stdout,not cancel)
                else:
                    test.assertEqual(len({r[:2] for r in io_rows}),len(want))
        test.assertEqual(image.read_bytes(),reference)
    return {"original_native_verifier_read_image_sha256":IMAGE,
            "original_native_verifier_read_refusals_per_stock":refused,
            "original_native_verifier_read_physical_counts_per_stock":[65536,65536,1],
            "original_native_verifier_read_cancel_after_first_block":True,
            "original_native_verifier_read_complete_corrupt_cancel_members":[3,2,1]}
