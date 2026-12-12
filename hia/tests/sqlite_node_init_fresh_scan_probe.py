"""Source-only draft of reversible original fresh-directory scan integration."""
from hashlib import sha256
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.tests import test_sqlite_node_lock_acquire as fixed
from hia.tests.test_node_history_persistent_full_owner import HOOK_ANCHOR, INCLUDE, OBSERVATION, TEST_ANCHOR

EXPECTED = "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820"
STAGE = b"""            for entry in fs::read_dir(&directory)? {
                let name = entry?.file_name();
                ensure(
                    name == "owner.lock"
                        || (required_owner_marker.is_some()
                            && name == "owner-task-policy.required"),
                    "NAMESPACE_NOT_EMPTY",
                )?;
            }
"""
START = b"""            #[cfg(not(test))]
            let private_hia_scanned = false;
            #[cfg(test)]
            let private_hia_scanned = native_ancestry_tests::private_native_fresh_scan(
                &directory, &metadata, &owner, required_owner_marker.is_none(),
            )?;
            if !private_hia_scanned {
"""
END = b"            }\n"


def instrument(raw):
    base = raw.replace(OBSERVATION, b"", 1).replace(INCLUDE, b"", 1)
    if (sha256(base).hexdigest() != EXPECTED or raw.count(STAGE) != 1
            or raw.count(OBSERVATION+HOOK_ANCHOR)!=1 or raw.count(INCLUDE+TEST_ANCHOR)!=1):
        raise ValueError("Pinned original fixture scan differs")
    changed = raw.replace(STAGE, START+STAGE+END)
    if changed.count(START+STAGE+END)!=1 or changed.replace(START+STAGE+END,STAGE)!=raw:
        raise ValueError("Original scan cannot be restored")
    return changed


PLATFORM = fixed.ROOT / "hia/platform/sqlite_node_init_fresh_scan"
DRIVER = Path(__file__).with_name("rust_sqlite_node_init_fresh_scan.rs")
SOURCE_SHA = "8bea6b1d24200823ff39e0a56c400e7da5abeb9d05ad0b4e1a14415efa37b93f"
IMAGE_SHA = "c970dcbd1c218b62f98aa333ae93b3e1f83d8496fb50715eefc0b0dd88cc4d6f"
SELECT = "store::native_ancestry_tests::private_native_original_fresh_scan_ordinary_roster"
KEY = "TRNM_TEST_INIT_FRESH_SCAN_IMAGE"


def prepare(test, directory):
    proof = fixed.reconstruct(directory, PLATFORM)
    test.assertEqual(sha256(proof).hexdigest(),IMAGE_SHA)
    images = fixed.metadata.SqliteNodeMetadata().emit(
        directory, PLATFORM/"emit.hepta", SOURCE_SHA, IMAGE_SHA,
        bytes.fromhex("3c0000000f050f0b"),576,
    )
    for stock,image in images.items():
        test.assertEqual(image.read_bytes(),proof)
        for extra,status in ((False,0),(True,71)):
            place=directory/(stock+str(extra))
            place.mkdir(mode=0o700)
            owner,note=place/"owner.lock",place/"notes.txt"
            with owner.open("xb+") as lock:
                lock.write(b"ordinary original lock fixture")
                lock.flush()
                fcntl.flock(lock,fcntl.LOCK_EX)
                if extra:
                    note.write_bytes(b"ordinary private note")
                fd=os.open(place,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
                try:
                    test.assertTrue(os.path.samestat(os.fstat(fd),place.stat()))
                    result=subprocess.run([image],stdin=fd,env={},capture_output=True,timeout=4)
                    test.assertEqual((result.returncode,result.stdout,result.stderr),(status,b"",b""))
                    test.assertTrue(os.path.samestat(os.fstat(fd),place.stat()))
                finally:
                    os.close(fd)
                with owner.open("rb") as other, test.assertRaises(BlockingIOError):
                    fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
                test.assertEqual(owner.read_bytes(),b"ordinary original lock fixture")
                test.assertEqual(sorted(p.name for p in place.iterdir()),
                                 ["notes.txt","owner.lock"] if extra else ["owner.lock"])
                if extra:
                    test.assertEqual(note.read_bytes(),b"ordinary private note")
            print(f"Fresh directory {stock}: ordinary held profile {status}; parent lock stayed held",flush=True)
    return proof,images


def run_original(test, directory, proof, images):
    workspace,[(store, stable),(probe, old_probe)] = fixed.metadata.make_overlay(directory)
    staged=instrument(stable)
    source=DRIVER.read_bytes()
    combined=old_probe+b"\n"+source
    store.write_bytes(staged)
    probe.write_bytes(combined)
    binary=fixed.metadata.compile_owner(directory, workspace)
    binary_sha=sha256(binary.read_bytes()).hexdigest()
    for stock,image in images.items():
        result=subprocess.run([binary,"--exact",SELECT,"--nocapture","--test-threads=1"],
                              cwd=workspace,env={**os.environ,KEY:str(image)},
                              capture_output=True,timeout=40)
        test.assertEqual(result.returncode,0,(result.stdout+result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed",result.stdout)
        test.assertEqual(result.stderr,b"")
        rows = [line.removeprefix(f"test {SELECT} ... ".encode()) for line in result.stdout.splitlines()]
        test.assertEqual([x for x in rows if x.startswith(b"HIA_FRESH_SCAN ")],
                         [b"HIA_FRESH_SCAN normal", b"HIA_FRESH_SCAN nonempty"]*2)
        test.assertEqual(image.read_bytes(),proof)
        print("Fresh directory original",stock,"archive",binary_sha,
              "raw stdout",sha256(result.stdout).hexdigest(),flush=True)
    test.assertEqual(store.read_bytes(),staged)
    test.assertEqual(instrument(stable),staged)
    test.assertEqual(probe.read_bytes(),combined)
    test.assertEqual(DRIVER.read_bytes(),source)
    test.assertEqual(sha256(binary.read_bytes()).hexdigest(),binary_sha)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-node",action="store_true",
                        help="Compile and run the exact original private Node fixture")
    args=parser.parse_args()
    test=unittest.TestCase()
    with tempfile.TemporaryDirectory(prefix="trnm-private-original-fresh-scan-") as d:
        directory=Path(d)
        proof,images=prepare(test,directory)
        if args.original_node:
            run_original(test,directory,proof,images)


if __name__=="__main__":
    main()
