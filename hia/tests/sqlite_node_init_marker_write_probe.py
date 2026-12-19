"""Same original exclusive marker description through native write and fsync."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess

from hia.tests import test_sqlite_node_lock_acquire as fixed

PLATFORM = fixed.ROOT / "hia/platform/sqlite_node_init_marker_write"
SOURCE = PLATFORM / "emit.hepta"
SOURCE_SHA = "76f69772bf9b41bd2ec3f62542dfbe4490568d6e788fab6c025c4fe5a0336a97"
IMAGE_SHA = "f4782aa26a589abafd83d30ea1aac6ed1a5fbf949038162be73a28ec3bfede8b"
DRIVER = Path(__file__).with_name("rust_sqlite_node_init_marker_write.rs")
SELECT = "store::native_ancestry_tests::private_native_writer_advances_same_original_init_marker_description"
KEY = "TRNM_TEST_INIT_WRITE_IMAGE"
ORIGINAL = b"""            intent.write_all(&expected)?;
            intent.sync_all()?;
"""
OVERLAY = b"""            #[cfg(test)]
            let native_wrote = native_ancestry_tests::private_write_original_init_marker(&intent, &expected)?;
            #[cfg(not(test))]
            let native_wrote = false;
            if !native_wrote {
                intent.write_all(&expected)?;
                intent.sync_all()?;
            }
"""


def instrument(body):
    if body.count(ORIGINAL) != 1:
        raise ValueError("Original SQLite intent writer boundary changed")
    result = body.replace(ORIGINAL, OVERLAY)
    if result.replace(OVERLAY, ORIGINAL) != body:
        raise ValueError("Original SQLite intent writer is not restorable")
    return result


def prepare(test, directory):
    reference = fixed.reconstruct(directory, PLATFORM)
    test.assertEqual(sha256(reference).hexdigest(), IMAGE_SHA)
    images = fixed.metadata.SqliteNodeMetadata().emit(
        directory, SOURCE, SOURCE_SHA, IMAGE_SHA, bytes.fromhex("3c0000000f050f0b"), 613)
    for stock, image in images.items():
        test.assertEqual(image.read_bytes(), reference)
        for index,n in enumerate((0,233,235)):
            leaf = directory / f"private-intent-{stock}-{index}"
            fd = os.open(leaf,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"wb",buffering=0) as file:
                out = subprocess.run([image],input=b"x"*n,stdout=file,stderr=subprocess.PIPE,env={},timeout=4)
                test.assertEqual((out.returncode,out.stderr,file.tell(),leaf.read_bytes()),(70,b"",0,b""))
        leaf = directory / f"private-intent-{stock}-positive"
        fd = os.open(leaf,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        expected = bytes(range(234))
        with os.fdopen(fd,"wb",buffering=0) as file:
            good = subprocess.run([image],input=expected,stdout=file,stderr=subprocess.PIPE,env={},timeout=4)
            test.assertEqual((good.returncode,good.stderr,file.tell(),leaf.read_bytes()),(0,b"",234,expected))
            denied = subprocess.run([image],input=expected,stdout=file,stderr=subprocess.PIPE,env={},timeout=4)
            test.assertEqual((denied.returncode,denied.stderr,file.tell(),leaf.read_bytes()),(70,b"",234,expected))
    return reference, images


def verify(test, workspace, binary, images, reference, clean_env):
    for stock, image in images.items():
        command = [binary, "--exact", SELECT, "--nocapture", "--test-threads=1"]
        result = subprocess.run(command,cwd=workspace,env={**clean_env,KEY:str(image)},
                                capture_output=True,timeout=30)
        test.assertEqual(result.returncode,0,(result.stdout+result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed",result.stdout)
        test.assertEqual(result.stderr,b"")
        rows = [line.removeprefix(f"test {SELECT} ... ".encode())
                for line in result.stdout.splitlines()]
        tags = [line for line in rows if line.startswith(b"HIA_INIT_WRITE_")]
        test.assertEqual(tags,[b"HIA_INIT_WRITE_HELD_SYNCED",b"HIA_INIT_WRITE_PROFILE legacy",
                               b"HIA_INIT_WRITE_HELD_SYNCED",b"HIA_INIT_WRITE_PROFILE authenticated"])
        test.assertEqual(image.read_bytes(),reference)
        print(f"Original Node initialization marker write/sync {stock}: both original storage profiles",
              flush=True)
