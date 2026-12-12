"""Original held NOEXEC memfd finalization, alone and with native copying."""
import errno
import fcntl
from hashlib import sha256
import mmap
import os
from pathlib import Path
import re
import struct
import subprocess

from hia.platform.build import inspect_executable
from hia.tests.native_support import NativeModule
from hia.tests import sealed_member_write_probe as write_probe
from hia.tests.test_da_cell_adoption_transition import ROOT, run
from hia.tests.test_sqlite_node_lock_acquire import reconstruct

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_finalize_elf.hepta"
PLATFORM = ROOT / "hia/platform/cell_sealed_member_finalize"
RUST = Path(__file__).with_name("rust_da_cell_sealed_member_finalize_probe.rs")
KEY = "TRNM_TEST_SEALED_FINALIZE_IMAGE"
ORIGINAL = b"""            fchmod(&file, Mode::RUSR).map_err(io::Error::from)?;
            fcntl_add_seals(&file, required_seals()).map_err(io::Error::from)?;
"""
OVERLAY = b"""            #[cfg(test)]
            let native_finalized = hia_finalize_original_copy(&file, written)?;
            #[cfg(not(test))]
            let native_finalized = false;
            if !native_finalized {
                fchmod(&file, Mode::RUSR).map_err(io::Error::from)?;
                fcntl_add_seals(&file, required_seals()).map_err(io::Error::from)?;
            }
"""
SIZE = 636
IMAGE = "39891bb70815d5f3bebc52289bd8225fd7ee1be6eaab3c8e3a7212be608f0f26"
EXPECTED = ([81,32847,33], [81,32847], [81])


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("actual original fchmod and add-seals boundary changed")
    result = raw.replace(ORIGINAL, OVERLAY)
    if result.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("original held finalization overlay not exactly reversible")
    return result + b"\n" + RUST.read_bytes()


def bounded_controls(test, image):
    def memfd():
        fd = os.memfd_create("trnm-private-original-finalize-test",
                             os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING | 8)
        os.write(fd, b"sealed fixture")
        return os.fdopen(fd, "r+b", buffering=0)

    def view(fd):
        physical = os.fstat(fd)
        return (physical.st_dev,physical.st_ino,physical.st_mode,physical.st_size,
                fcntl.fcntl(fd,1034),os.lseek(fd,0,os.SEEK_CUR),
                os.pread(fd,physical.st_size+1,0))

    def frame(observ, *, length=None, inode=None):
        return struct.pack("<8sQQQ",b"CSF1",observ[0],observ[1] if inode is None else inode,
                           observ[3] if length is None else length)

    def launch(fd, request):
        result = subprocess.run([image], input=request, stdout=fd, stderr=subprocess.PIPE,
                                timeout=4, env={})
        test.assertEqual(result.stderr,b"")
        return result.returncode

    with memfd() as actual, memfd() as different:
        old = view(actual.fileno())
        wrong = view(different.fileno())
        exact = frame(old)
        invalid = (b"",exact[:-1],exact+b"!",b"X"+exact[1:],frame(old,length=0),
                   frame(old,length=old[3]+1),frame(old,length=1048577),
                   frame(old,inode=old[1]^1))
        for request in invalid:
            test.assertEqual((launch(actual,request),view(actual.fileno())),(74,old))
        test.assertEqual((launch(different,exact),view(different.fileno())),(74,wrong))
        os.lseek(actual.fileno(),0,os.SEEK_SET)
        bad_cursor = view(actual.fileno())
        test.assertEqual((launch(actual,exact),view(actual.fileno())),(74,bad_cursor))
        os.lseek(actual.fileno(),old[3],os.SEEK_SET)
        test.assertEqual(launch(actual,exact),0)
        sealed = old[:2]+(0o100400,old[3],47)+old[5:]
        test.assertEqual(view(actual.fileno()),sealed)
        test.assertEqual((launch(actual,exact),view(actual.fileno())),(74,sealed))
    with memfd() as rust_equivalent:
        old = view(rust_equivalent.fileno())
        with mmap.mmap(rust_equivalent.fileno(),old[3],access=mmap.ACCESS_WRITE):
            os.fchmod(rust_equivalent.fileno(),0o400)
            with test.assertRaises(OSError) as error:
                fcntl.fcntl(rust_equivalent.fileno(),1033,47)
            test.assertEqual(error.exception.errno,errno.EBUSY)
            test.assertEqual(view(rust_equivalent.fileno()),old[:2]+(0o100400,)+old[3:])
    with memfd() as busy:
        old = view(busy.fileno())
        # A normal pre-existing writable shared view causes real F_ADD_SEALS EBUSY.
        # Original fchmod succeeds first; the errno and intermediate state are exact.
        with mmap.mmap(busy.fileno(),old[3],access=mmap.ACCESS_WRITE):
            test.assertEqual(launch(busy,frame(old)),128+errno.EBUSY)
            test.assertEqual(view(busy.fileno()),old[:2]+(0o100400,)+old[3:])
    return len(invalid)+3


def verify(test, root, binary):
    scratch = root / "finalize-independent-image"
    scratch.mkdir()
    reference = reconstruct(scratch, PLATFORM)
    test.assertEqual(sha256(reference).hexdigest(),IMAGE)
    test.assertEqual(inspect_executable(reference)["load_flags"],"RX")
    test.assertEqual([m.start() for m in re.finditer(b"\x0f\x05",reference[176:])],
                     [43,109,212,250,305,322,388,420,448])
    env = {k:v for k,v in os.environ.items() if k not in (KEY, write_probe.KEY)}
    counts = []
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
        path = root / ("sealed-original-finalizer-"+stock+".elf")
        path.write_bytes(raw)
        path.chmod(0o500)
        controls = bounded_controls(test,path)
        writer = root / ("sealed-original-writer-"+stock+".elf")
        test.assertEqual(sha256(writer.read_bytes()).hexdigest(),write_probe.IMAGE)
        for (name,write_rows), extents in zip(write_probe.CASES, EXPECTED, strict=True):
            for combined in (False,True):
                active = {**env,KEY:str(path)}
                if combined:
                    active[write_probe.KEY] = str(writer)
                result = run([binary,"--exact",write_probe.LOADER+name,"--nocapture","--test-threads=1"],
                             cwd=root,env=active,timeout=45)
                test.assertIn(b"1 passed; 0 failed",result.stdout)
                test.assertEqual(result.stderr,b"")
                markers = [(tag, tuple(map(int,line.split(tag,1)[1].split())))
                           for line in result.stdout.splitlines()
                           for tag in (b"HIA_SEALED_FINALIZE ", b"HIA_SEALED_WRITE ") if tag in line]
                expected = []
                remaining = list(write_rows)
                for extent in extents:
                    if combined:
                        while remaining:
                            first = remaining.pop(0)
                            expected.append((b"HIA_SEALED_WRITE ",first))
                            if first[-1] == extent:
                                break
                    expected.append((b"HIA_SEALED_FINALIZE ",(extent,)))
                if combined:
                    test.assertFalse(remaining)
                test.assertEqual(markers,expected)
        test.assertEqual(path.read_bytes(),reference)
        counts.append(controls)
    return {"original_actual_file_finalize_members_per_stock":[len(v) for v in EXPECTED],
            "original_actual_file_finalize_refusals_per_stock":counts,
            "original_actual_file_finalize_errno_per_stock":"EBUSY",
            "original_actual_file_finalize_image_sha256":IMAGE}
