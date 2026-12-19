"""Actual frozen verifier fstat and seal check, not only observation."""
import errno
from hashlib import sha256
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

from hia.platform.build import inspect_executable
from hia.tests import sealed_member_digest_stream_probe as stream
from hia.tests import sealed_verifier_read_probe as read
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run
from hia.tests.test_sqlite_node_lock_acquire import reconstruct

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_verifier_admission_elf.hepta"
PLATFORM = ROOT / "hia/platform/cell_sealed_verifier_admission"
RUST = Path(__file__).with_name("rust_da_cell_sealed_verifier_admission_probe.rs")
KEY = "TRNM_TEST_VERIFIER_ADMISSION_IMAGE"
SITE = b"""    let metadata = file.metadata()?;
    require(
        metadata.is_file()
            && metadata.len() == declared.payload_bytes
            && metadata.permissions().mode() & 0o7777 == 0o400
            && fcntl_get_seals(file)
                .map_err(io::Error::from)?
                .contains(required_seals()),
        "sealed loader kernel seals/length",
    )?;
"""
ADMISSION = (b"    if !hia_admit_original_sealed_description(file, declared.payload_bytes)? {\n"
             + SITE + b"    }\n")
SIZE = 529
IMAGE = "45e3568015076fb234619939225d3c8f7c431d4d0d5293627edb5e788f5bee52"


def instrument(raw):
    if raw.count(read.APPENDED) != 1:
        raise ValueError("wrong archived verifier guard sibling")
    archived, sibling = raw.split(read.APPENDED,1)
    if archived.count(SITE) != 1 or sibling.count(SITE) != 1:
        raise ValueError("original frozen metadata and seals guard changed")
    updated = sibling.replace(SITE,ADMISSION)
    if updated.replace(ADMISSION,SITE) != sibling:
        raise ValueError("original guard substitution not restorable")
    return archived + read.APPENDED + updated + b"\n" + RUST.read_bytes()


def controls(test, image):
    def call(fd, frame):
        r,w = os.pipe()
        with os.fdopen(w,"wb",buffering=0) as pipe:
            pipe.write(frame)
        with os.fdopen(r,"rb",buffering=0) as pipe:
            cmd = [image] if fd != -1 else [
                sys.executable,"-I","-S","-B","-c",
                "import os,sys; os.close(0); os.execve(sys.argv[1],[sys.argv[1]],{})",str(image)]
            out = subprocess.run(cmd,stdin=fd if fd!=-1 else subprocess.DEVNULL,
                                 stderr=pipe,stdout=subprocess.PIPE,env={},timeout=4)
        return out.returncode, out.stdout
    fd = os.memfd_create("trnm-fixed-original-guard",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING|8)
    valid = struct.pack("<8sQ",b"CSA1",1)
    with os.fdopen(fd,"r+b",buffering=0):
        os.write(fd,b"x")
        for frame in (b"", valid[:-1], valid+b"x", b"X"+valid[1:], struct.pack("<8sQ",b"CSA1",0)):
            test.assertEqual(call(fd,frame),(74,b""))
        test.assertEqual(call(fd,valid),(73,b""))
        os.fchmod(fd,0o400)
        test.assertEqual(call(fd,valid),(73,b""))
        import fcntl
        fcntl.fcntl(fd,1033,63)
        meta = os.fstat(fd)
        test.assertEqual(call(fd,valid),(0,struct.pack("<QQ",meta.st_dev,meta.st_ino)))
        test.assertEqual(os.lseek(fd,0,os.SEEK_CUR),1)
        test.assertEqual(call(fd,struct.pack("<8sQ",b"CSA1",2)),(73,b""))
    with open(os.devnull,"rb") as device:
        test.assertEqual(call(device.fileno(),valid),(73,b""))
    test.assertEqual(call(-1,valid),(128+errno.EBADF,b""))


def verify(test, root, binary):
    folder = root / "seal-admission-independent-image"
    folder.mkdir()
    reference = reconstruct(folder, PLATFORM)
    test.assertEqual(sha256(reference).hexdigest(),IMAGE)
    test.assertEqual(inspect_executable(reference)["load_flags"],"RX")
    test.assertEqual([m.start() for m in re.finditer(b"\x0f\x05",reference[176:])],
                     [46,115,204,246,279,349])
    prefixes = ("TRNM_TEST_SEALED_STREAM_", "TRNM_TEST_SEALED_DIGEST_", "TRNM_TEST_VERIFIER_")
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
        image = root / ("sealed-verifier-admission-"+stock+".elf")
        image.write_bytes(got.arguments[1][:SIZE])
        image.chmod(0o500)
        controls(test,image)
        with NativeModule(stream.SOURCE,byte_exports=("f0",),backend=stock) as digest, NativeModule(
             stream.RAW,byte_exports=("f0",),backend=stock) as raw:
            active = {**env,KEY:str(image),
                      "TRNM_TEST_SEALED_DIGEST_PYTHON":sys.executable,
                      "TRNM_TEST_SEALED_STREAM_WORKER":str(stream.WORKER),
                      "TRNM_TEST_SEALED_STREAM_RAW":str(raw.library),
                      "TRNM_TEST_SEALED_STREAM_RAW_SHA":raw.artifact_sha256,
                      "TRNM_TEST_SEALED_STREAM_CONTENT":str(digest.library),
                      "TRNM_TEST_SEALED_STREAM_CONTENT_SHA":digest.artifact_sha256}
            got = run([binary,"--exact","cell::residency::sealed_loader::hia_held_admission_original_precedence",
                       "--nocapture","--test-threads=1"],cwd=root,env=active,timeout=45)
            test.assertIn(b"1 passed; 0 failed",got.stdout)
            test.assertEqual(got.stderr,b"")
            rows = [line.split(b"HIA_ADMISSION_CASE ",1)[1] for line in got.stdout.splitlines()
                    if b"HIA_ADMISSION_CASE " in line]
            test.assertEqual(rows[:6],[b"regular same-digest",b"additional-seal same-digest",
                                       b"wrong-length 0",b"wrong-mode 0",b"absent-seals 0",b"device 0"])
            test.assertEqual(len(rows),7)
            test.assertRegex(rows[6],rb"^regular-nonsealable [0-9]+$")
            test.assertEqual(got.stdout.count(b"HIA_SEALED_ADMISSION "),2)
            test.assertEqual(got.stdout.count(b"HIA_SEALED_STREAM_BLOCK "),2)
        test.assertEqual(image.read_bytes(),reference)
    return {"original_native_verifier_admission_image_sha256":IMAGE,
            "original_native_verifier_admission_cases_per_stock":7,
            "original_native_verifier_admission_extra_seal_parity":True}
