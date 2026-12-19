"""Stock native writer spliced only into the archived original write call."""
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import re
import struct
import subprocess

from hia.platform.build import inspect_executable
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run
from hia.tests.test_sqlite_node_lock_acquire import reconstruct

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_write_elf.hepta"
PLATFORM = ROOT / "hia/platform/cell_sealed_member_write"
RUST = Path(__file__).with_name("rust_da_cell_sealed_member_write_probe.rs")
KEY = "TRNM_TEST_SEALED_WRITE_IMAGE"
ORIGINAL = b"                    file.write_all(block)?;\n"
OVERLAY = b"""                    #[cfg(test)]
                    let native_wrote = hia_write_actual_copy_block(&file, block, written)?;
                    #[cfg(not(test))]
                    let native_wrote = false;
                    if !native_wrote {
                        file.write_all(block)?;
                    }
"""
SIZE = 661
IMAGE = "ecb66c92ff2344a80979ca237d0f83fd0afe05d4aeb18e5b6c56bc9fafe8d3ef"
LOADER = "cell::residency::sealed_loader::tests::"
FIRST_TWO = [(0, 81, 81), (0, 16384, 16384), (16384, 16384, 32768), (32768, 79, 32847)]
CASES = (
    ("complete_bundle_binds_declaration_and_real_kernel_seals", FIRST_TWO + [(0, 33, 33)]),
    ("copied_byte_corruption_is_rejected_by_postseal_full_hash_without_partial_bundle", FIRST_TWO),
    ("cancellation_after_one_sealed_file_closes_all_unpublished_descriptors", FIRST_TWO[:1]),
)


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("original held memfd writer boundary changed")
    overlay = raw.replace(ORIGINAL, OVERLAY)
    if overlay.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("original held memfd writer overlay not exactly reversible")
    return overlay + b"\n" + RUST.read_bytes()


def private_process(path, fd, frame):
    return subprocess.run([path], input=frame, stdout=fd, stderr=subprocess.PIPE,
                          env={}, timeout=5)


def bounded_controls(test, path):
    def frame(fd, data, *, cursor=0, length=None, inode=None):
        observe = os.fstat(fd)
        return struct.pack("<8sQQQQ", b"CSW1", cursor, len(data) if length is None else length,
                           observe.st_dev, observe.st_ino if inode is None else inode) + data

    fd = os.memfd_create("trnm-sealed-writer-private-test",
                         os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING | 8)
    with os.fdopen(fd, "r+b", buffering=0):
        original = os.fstat(fd)
        payload = bytes(range(256)) * 256
        exact = frame(fd, payload)
        bad = (b"", exact[:39], exact[:-1], exact + b"!", b"J" + exact[1:],
               frame(fd,b"x",cursor=1), frame(fd,b"x",length=0),
               frame(fd,b"x",length=65537), frame(fd,b"x",inode=original.st_ino ^ 1))
        for out in bad:
            trial = private_process(path, fd, out)
            test.assertEqual((trial.returncode, trial.stderr, os.lseek(fd,0,os.SEEK_CUR),
                              os.fstat(fd).st_size, fcntl.fcntl(fd,1034)), (74,b"",0,0,32))
        good = private_process(path, fd, exact)
        test.assertEqual((good.returncode, good.stderr), (0,b""))
        test.assertEqual((os.lseek(fd,0,os.SEEK_CUR),os.pread(fd,65537,0)),(65536,payload))
        # A stale original cursor must refuse without moving the actual shared offset.
        stale = private_process(path,fd,frame(fd,b"x"))
        test.assertEqual((stale.returncode,stale.stderr,os.lseek(fd,0,os.SEEK_CUR),
                          os.pread(fd,65537,0)),(74,b"",65536,payload))
        valid = private_process(path,fd,frame(fd,b"z",cursor=65536))
        test.assertEqual((valid.returncode,valid.stderr,os.lseek(fd,0,os.SEEK_CUR),
                          os.pread(fd,2,65536)),(0,b"",65537,b"z"))
        test.assertEqual((os.fstat(fd).st_ino,os.fstat(fd).st_mode,fcntl.fcntl(fd,1034)),
                         (original.st_ino,original.st_mode,32))
        fcntl.fcntl(fd,1033,1|2|4|8)
        sealed = private_process(path,fd,frame(fd,b"x",cursor=65537))
        test.assertEqual((sealed.returncode,sealed.stderr,os.lseek(fd,0,os.SEEK_CUR),
                          os.pread(fd,2,65536)),(74,b"",65537,b"z"))
    ordinary = subprocess.run([path], input=exact, capture_output=True, env={}, timeout=5)
    test.assertEqual((ordinary.returncode, ordinary.stdout, ordinary.stderr), (74,b"",b""))
    return len(bad)+3


def verify(test, root, binary):
    reference = reconstruct(root, PLATFORM)
    test.assertEqual(sha256(reference).hexdigest(), IMAGE)
    test.assertEqual(inspect_executable(reference)["load_flags"], "RX")
    test.assertEqual([m.start() for m in re.finditer(b"\x0f\x05",reference[176:])],
                     [168,219,274,288,335,404,444,473])
    env = {k:v for k,v in os.environ.items() if k != KEY}
    for name,_ in CASES:
        original = run([binary,"--exact",LOADER+name,"--nocapture","--test-threads=1"],
                       cwd=root,env=env,timeout=45)
        test.assertIn(b"1 passed; 0 failed", original.stdout)
        test.assertNotIn(b"HIA_SEALED_WRITE ", original.stdout)
        test.assertEqual(original.stderr,b"")
    for stock in ("direct","selfhost"):
        output = bytes([0xa5])*(SIZE+7)
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            test.assertEqual(native.exports,frozenset({"f0"}))
            got = native.call("f0",(b"",output,b"scratch")).require_returned()
            test.assertEqual((got.value, got.arguments),(SIZE,[b"",reference+output[SIZE:],b"scratch"]))
            raw = got.arguments[1][:SIZE]
            for request, out in ((b"x",output),(b"",output[:SIZE-1])):
                invalid = native.call("f0",(request,out,b"scratch")).require_returned()
                test.assertEqual((invalid.value,invalid.arguments),(0,[request,out,b"scratch"]))
        path = root / ("sealed-original-writer-"+stock+".elf")
        path.write_bytes(raw)
        path.chmod(0o500)
        controls = bounded_controls(test,path)
        for name,expected in CASES:
            edited = run([binary,"--exact",LOADER+name,"--nocapture","--test-threads=1"],
                         cwd=root,env={**env,KEY:str(path)},timeout=45)
            test.assertIn(b"1 passed; 0 failed",edited.stdout)
            test.assertEqual(edited.stderr,b"")
            actual = [tuple(map(int,line.split(b"HIA_SEALED_WRITE ",1)[1].split()))
                      for line in edited.stdout.splitlines() if b"HIA_SEALED_WRITE " in line]
            test.assertEqual(actual,expected)
        test.assertEqual(path.read_bytes(),reference)
    return {"original_actual_file_copy_blocks_per_stock":[len(expected) for _,expected in CASES],
            "original_actual_file_copy_refusals_per_stock":controls,
            "original_actual_file_copy_image_sha256":IMAGE}
