"""Reproduce native fsync of the already-open original directory FD."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess

from hia.tests import test_sqlite_node_lock_acquire as fixed

PLATFORM = fixed.ROOT / "hia/platform/sqlite_node_init_dir_sync"
SOURCE = PLATFORM / "emit.hepta"
SOURCE_SHA = "f144602f57d01d33d2689701374a5878638ffa14f79aea66e3accdd6318844ff"
IMAGE_SHA = "3135fd586e59f581de66df2e36818168eae633ee28d91345618cb12b953fc2f0"
DRIVER = Path(__file__).with_name("rust_sqlite_node_init_dir_sync.rs")
SELECT = "store::native_ancestry_tests::private_native_directory_sync_follows_original_intent_and_commit_order"
KEY = "TRNM_TEST_INIT_DIR_SYNC_IMAGE"
ORIGINAL = b"""fn sync_dir(path: &Path) -> Result<()> {
    File::open(path)?.sync_all()?;
    Ok(())
}
"""
OVERLAY = b"""fn sync_dir(path: &Path) -> Result<()> {
    let original = File::open(path)?;
    #[cfg(test)]
    if native_ancestry_tests::private_sync_original_init_dir(&original,path)? {
        return Ok(());
    }
    original.sync_all()?;
    Ok(())
}
"""


def instrument(body):
    if body.count(ORIGINAL) != 1:
        raise ValueError("Original directory sync boundary changed")
    result = body.replace(ORIGINAL, OVERLAY)
    if result.replace(OVERLAY, ORIGINAL) != body:
        raise ValueError("Original directory sync is not restorable")
    return result


def prepare(test, directory):
    ref = fixed.reconstruct(directory, PLATFORM)
    test.assertEqual(sha256(ref).hexdigest(),IMAGE_SHA)
    images = fixed.metadata.SqliteNodeMetadata().emit(
        directory,SOURCE,SOURCE_SHA,IMAGE_SHA,bytes.fromhex("3c0000000f050f0b"),314)
    sample = directory / "private-directory-sync"
    sample.mkdir(mode=0o700)
    leaf = sample / "marker"
    payload = b"ordinary local fixture"
    leaf.write_bytes(payload)
    for image in images.values():
        test.assertEqual(image.read_bytes(),ref)
        d = os.open(sample,os.O_RDONLY|os.O_DIRECTORY)
        try:
            for args,wanted in (([image],0),([image,"unexpected"],70)):
                result = subprocess.run(args,stdin=d,env={},capture_output=True,timeout=5)
                test.assertEqual((result.returncode,result.stdout,result.stderr),(wanted,b"",b""))
                test.assertTrue(os.path.samestat(os.fstat(d),sample.stat()))
        finally:
            os.close(d)
        with leaf.open("rb") as r:
            result = subprocess.run([image],stdin=r,env={},capture_output=True,timeout=5)
            test.assertEqual((result.returncode,result.stdout,result.stderr,r.tell()),(70,b"",b"",0))
        test.assertEqual(leaf.read_bytes(),payload)
    return ref,images


def verify(test, workspace, binary, images, ref, clean_env):
    for stock,image in images.items():
        cmd=[binary,"--exact",SELECT,"--nocapture","--test-threads=1"]
        result=subprocess.run(cmd,cwd=workspace,env={**clean_env,KEY:str(image)},
                              capture_output=True,timeout=30)
        test.assertEqual(result.returncode,0,(result.stdout+result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed",result.stdout)
        test.assertEqual(result.stderr,b"")
        rows=[x.removeprefix(f"test {SELECT} ... ".encode()) for x in result.stdout.splitlines()]
        observed=[x for x in rows if x.startswith(b"HIA_INIT_DIR_")]
        pair=[b"HIA_INIT_DIR_SYNC 1 1",b"HIA_INIT_DIR_SYNC 2 0"]
        test.assertEqual(observed,pair+[b"HIA_INIT_DIR_PROFILE legacy"]+pair+
                         [b"HIA_INIT_DIR_PROFILE authenticated"])
        test.assertEqual(image.read_bytes(),ref)
        print(f"Original Node directory sync {stock}: after marker creation and after commit/removal",
              flush=True)
