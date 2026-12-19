"""Source-only proposal: native acquired identity at real post-open SQLite seam."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

from hia.tests import test_sqlite_node_metadata as fixed
from hia.tests.test_node_history_persistent_full_owner import HOOK_ANCHOR, INCLUDE, OBSERVATION, TEST_ANCHOR

PINS="9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820"
DRIVER=Path(__file__).with_name("rust_sqlite_node_postopen_metadata.rs")
SELECT="store::native_ancestry_tests::private_postopen_metadata_bound_to_original_live_sqlite"
START=b"        let dm = fs::metadata(&dbpath)?;\n"
COMPARE=b'            ensure(previous == (dm.dev(), dm.ino()), "NAMESPACE_CHANGED")?;'
FIELD=b"            database_id: (dm.dev(), dm.ino()),"
ANCHORS=(
    (START,START+b"""        #[cfg(not(test))]
        let dm_id = (dm.dev(),dm.ino());
        #[cfg(test)]
        let dm_id = native_ancestry_tests::private_postopen_db_identity(
            &directory, &metadata, &dbpath, &dm, &owner, &db, prior_inode,
        )?;
"""),
    (COMPARE,COMPARE.replace(b"(dm.dev(), dm.ino())",b"dm_id")),
    (FIELD,b"            database_id: dm_id,"),
)


def instrument(stable):
    frozen=stable.replace(OBSERVATION,b"",1).replace(INCLUDE,b"",1)
    if (sha256(frozen).hexdigest()!=PINS or stable.count(OBSERVATION+HOOK_ANCHOR)!=1
            or stable.count(INCLUDE+TEST_ANCHOR)!=1):
        raise ValueError("Exact retained original and test hook prerequisites differ")
    changed=stable
    for before,after in ANCHORS:
        if changed.count(before)!=1: raise ValueError("Ambiguous original DB identity anchor")
        changed=changed.replace(before,after)
    inverse=changed
    for before,after in reversed(ANCHORS):
        if inverse.count(after)!=1: raise ValueError("Ambiguous inverse DB identity anchor")
        inverse=inverse.replace(after,before)
    if inverse!=stable: raise ValueError("More than reversible fixture changes")
    return changed


def original(test,directory,images):
    workspace,[(store,stable),(probe,previous)] = fixed.make_overlay(directory)
    changed=instrument(stable)
    driver=DRIVER.read_bytes()
    combined=previous+b"\n"+driver
    store.write_bytes(changed)
    probe.write_bytes(combined)
    binary=fixed.compile_owner(directory,workspace)
    verify(test,workspace,binary,images,os.environ)
    test.assertEqual((store.read_bytes(),probe.read_bytes(),DRIVER.read_bytes()),(changed,combined,driver))


def prepare(directory):
    return fixed.SqliteNodeMetadata().emit(directory,fixed.SOURCE,fixed.SOURCE_SHA,
                                           fixed.IMAGE_SHA,fixed.DB_TAIL)


def verify(test,workspace,binary,images,environment):
    digest=sha256(binary.read_bytes()).hexdigest()
    test.assertEqual(set(images), {"direct", "selfhost"})
    for stock,image in images.items():
        answer=subprocess.run([binary,"--exact",SELECT,"--nocapture","--test-threads=1"],
            cwd=workspace,env={**environment,"TRNM_TEST_POSTOPEN_DB_IMAGE":str(image)},
            capture_output=True,timeout=35)
        test.assertEqual((answer.returncode,answer.stderr),(0,b""),answer.stdout.decode())
        test.assertIn(b"1 passed; 0 failed",answer.stdout)
        expected=[b"HIA_POSTOPEN_DB existing-sqlite owner-held native-identity-consumed",
                  b"HIA_POSTOPEN_DB legacy",
                  b"HIA_POSTOPEN_DB existing-sqlite owner-held native-identity-consumed",
                  b"HIA_POSTOPEN_DB authenticated"]
        rows=[row.removeprefix(f"test {SELECT} ... ".encode()) for row in answer.stdout.splitlines()]
        test.assertEqual([row for row in rows if row.startswith(b"HIA_POSTOPEN_DB ")],expected)
        test.assertEqual(sha256(image.read_bytes()).hexdigest(),fixed.IMAGE_SHA)
        print(f"Original SQLite post-open identity {stock}: Legacy/Auth cold connection, "
              f"held owner and native named dev/ino consumed; original_test={digest} "
              f"stdout={sha256(answer.stdout).hexdigest()}",flush=True)
    test.assertEqual(sha256(binary.read_bytes()).hexdigest(),digest)


def main():
    test=unittest.TestCase()
    with tempfile.TemporaryDirectory(prefix="trnm-postopen-held-original-") as t:
        directory=Path(t)
        original(test,directory,prepare(directory))


if __name__=="__main__":
    main()
