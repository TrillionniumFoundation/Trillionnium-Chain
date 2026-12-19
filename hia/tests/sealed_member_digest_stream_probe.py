"""Two full physical reads in the exact frozen held descriptor verifier."""
from hashlib import sha512
import os
from pathlib import Path
import struct
import sys

from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run
from hia.tests.sealed_member_digest_stream_worker import DOMAIN

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_content_sha512_stream.hepta"
RAW = ROOT / "hia/src/release_bundle/raw_artifact_sha256.hepta"
RUST = Path(__file__).with_name("rust_da_cell_sealed_digest_stream_probe.rs")
WORKER = Path(__file__).with_name("sealed_member_digest_stream_worker.py")


def verify(test,root,binary):
    record = None
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native, NativeModule(
                RAW,byte_exports=("f0",),backend=stock) as raw:
            test.assertEqual(native.exports, frozenset({"f0"} if stock=="selfhost" else {"f0","sha512_rotr64"}))
            test.assertEqual(raw.exports, frozenset({"f0"} if stock=="selfhost" else {"f0","rah_size_valid","tr_sha_rotr"}))
            state=b"\xc7"*131256
            guard=b"\xa5"*71
            def step(frame,status,expected=guard):
                nonlocal state
                got=native.call("f0",(frame,guard,state)).require_returned()
                test.assertEqual((got.value,got.arguments[:2]),(status,[frame,expected]))
                if status:
                    test.assertEqual(got.arguments[2],state)
                else:
                    state=got.arguments[2]
            n=131073
            step(b"\2",102)
            step(b"\0"+struct.pack("<Q",196609),101)
            step(b"\0"+struct.pack("<Q",n),0)
            step(b"\2",101)
            step(b"\1"+struct.pack("<Q",1)+b"x",101)
            oracle=sha512(DOMAIN+n.to_bytes(8,"big"))
            for i,off,cnt in ((1,0,65536),(2,65536,65536),(3,131072,1)):
                block=bytes([i])*cnt
                oracle.update(block)
                step(b"\1"+struct.pack("<Q",off)+block,0)
                del block
            step(b"\1"+struct.pack("<Q",n)+b"x",101)
            step(b"\2",0,oracle.digest()+guard[64:])
            step(b"\2",102)
            ref_env={k:v for k,v in os.environ.items()
                     if not k.startswith(("TRNM_TEST_SEALED_STREAM_","TRNM_TEST_SEALED_DIGEST_"))}
            env={**ref_env,"TRNM_TEST_SEALED_DIGEST_PYTHON":sys.executable,
                 "TRNM_TEST_SEALED_STREAM_WORKER":str(WORKER),
                 "TRNM_TEST_SEALED_STREAM_RAW":str(raw.library),
                 "TRNM_TEST_SEALED_STREAM_RAW_SHA":raw.artifact_sha256,
                 "TRNM_TEST_SEALED_STREAM_CONTENT":str(native.library),
                 "TRNM_TEST_SEALED_STREAM_CONTENT_SHA":native.artifact_sha256}
            for cancel in (False,True):
                trial=run([binary,"--exact","cell::residency::sealed_loader::hia_sealed_stream_same_descriptor",
                           "--nocapture","--test-threads=1"],cwd=root,
                          env={**env,**({"TRNM_TEST_SEALED_STREAM_CANCEL":"1"} if cancel else {})},timeout=45)
                test.assertIn(b"1 passed; 0 failed",trial.stdout)
                test.assertEqual(trial.stderr,b"")
                logs=trial.stdout.splitlines()
                blocks=[line.split(b"HIA_SEALED_STREAM_BLOCK ",1)[1]
                        for line in logs if b"HIA_SEALED_STREAM_BLOCK " in line]
                test.assertEqual(blocks,[b"0 65536"] if cancel else [b"0 65536",b"65536 65536",b"131072 1"])
                test.assertEqual(b"HIA_SEALED_STREAM_REAP 1" in trial.stdout,cancel)
                test.assertEqual(b"HIA_SEALED_STREAM_FINAL 3" in trial.stdout,not cancel)
                [row]=[line.split(b"HIA_SEALED_STREAM_DESCRIPTOR ",1)[1]
                       for line in logs if b"HIA_SEALED_STREAM_DESCRIPTOR " in line]
                size,offset,digest=row.split()
                test.assertEqual((size,offset),(b"131073",b"0"))
                test.assertRegex(digest,rb"^[0-9a-f]{128}$")
                if record is None:
                    record=digest.decode("ascii")
                test.assertEqual(digest.decode("ascii"),record)
    return {"original_sealed_stream_held_extent":131073,"original_native_stream_blocks_per_stock":[65536,65536,1],
            "original_native_stream_cancel_after_first_block_per_stock":True,
            "original_sealed_stream_sha512":record}
