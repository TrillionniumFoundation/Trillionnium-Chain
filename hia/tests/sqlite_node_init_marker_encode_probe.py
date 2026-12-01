"""Qualify the pure HIA encoder in the original SQLite marker writer."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests.test_sqlite_node_lock_acquire import ROOT

SOURCE = ROOT / "hia/platform/sqlite_node_init_marker_encode/encode.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_node_init_marker_encode.rs")
WORKER = Path(__file__).with_name("sqlite_node_init_marker_encode_worker.py")
SELECT = "store::native_ancestry_tests::private_native_original_init_marker_bytes_drive_original_fresh_and_cold"
ANCHOR = b"""        let expected = canonical(
            &serde_json::json!({"schema":hex::encode(schema_id),"parameters":hex::encode(settings.parameters()),"genesis":hex::encode(settings.genesis())}),
        )?;
"""
HOOK = b"""        #[cfg(test)]
        let expected = native_ancestry_tests::private_marker_native_expected(&schema_id, &settings, expected);
"""


def instrument(body):
    if body.count(ANCHOR) != 1:
        raise ValueError("Original SQLite init encoder boundary changed")
    result = body.replace(ANCHOR, ANCHOR + HOOK)
    if result.replace(HOOK, b"") != body:
        raise ValueError("Original SQLite init encoder is not restorable")
    return result


def expected(raw):
    row = {k: raw[n:n+32].hex()
           for k,n in (("genesis",0),("parameters",32),("schema",64))}
    return json.dumps(row,sort_keys=True,separators=(",",":")).encode()


def verify(test, workspace, binary, clean_env, composed):
    guard = b"\xa5" * 241
    scratch = b"\xc7\xc7"
    cases = [(bytes((base+i)%256 for i in range(96)),guard,scratch)
             for base in (0,1,32,64,96,128,160,192,224,255)]
    cases += [(raw,out,scratch) for raw,out in ((b"",guard),(b"\0"*95,guard),
              (b"\0"*97,guard),(b"\0"*96,b"\xa5"*233),(b"\0"*96,b""),
              (b"\0"*96,b"\xa5"*234))]
    methods = [("f0", args) for args in cases]
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            exports = {"digit","f0"} if stock=="direct" else {"f0"}
            test.assertEqual(native.exports,frozenset(exports))
            test.assertEqual(native.receipt["chain_migration"]["backend"],stock)
            for (raw,out,space), actual in zip(cases,native.call_many(methods),strict=True):
                actual.require_returned()
                accepted = len(raw)==96 and len(out)>=234
                want = expected(raw) + out[234:] if accepted else out
                test.assertEqual((actual.value,actual.arguments),
                                 (234 if accepted else 0xfffffffe,[raw,want,space]))
            env = {**clean_env,"TRNM_TEST_INIT_ENCODE_PYTHON":sys.executable,
                   "TRNM_TEST_INIT_ENCODE_WORKER":str(WORKER),
                   "TRNM_TEST_INIT_ENCODE_IMAGE":str(native.library),
                   "TRNM_TEST_INIT_ENCODE_SHA":native.artifact_sha256}
            result = subprocess.run([binary,"--exact",SELECT,"--nocapture","--test-threads=1"],
                                    cwd=workspace,env=env,capture_output=True,timeout=30)
            test.assertEqual(result.returncode,0,(result.stdout+result.stderr).decode())
            test.assertIn(b"1 passed; 0 failed",result.stdout)
            test.assertEqual(result.stderr,b"")
            rows = [line.removeprefix(f"test {SELECT} ... ".encode())
                    for line in result.stdout.splitlines()]
            tags = [line for line in rows if line.startswith(b"HIA_INIT_ENCODE_")]
            test.assertEqual(len(tags),6)
            test.assertEqual([tags[2],tags[5]],
                             [b"HIA_INIT_ENCODE_PROFILE legacy",b"HIA_INIT_ENCODE_PROFILE authenticated"])
            for trial in (tags[0],tags[1],tags[3],tags[4]):
                test.assertRegex(trial,rb"^HIA_INIT_ENCODE_SOURCE [0-9a-f]{64}$")
            test.assertEqual(tags[0],tags[1])
            test.assertEqual(tags[3],tags[4])
            test.assertNotEqual(tags[0],tags[3])
            composed(stock,env)
            test.assertEqual(hashlib.sha256(native.library.read_bytes()).hexdigest(),native.artifact_sha256)
            print(f"Original Node initialization marker encode {stock}: {len(cases)} direct cases and both original storage profiles",
                  flush=True)
