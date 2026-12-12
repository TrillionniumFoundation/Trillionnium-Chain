"""Prerequisite exact original Auth typed Delta root versus both stock HIA."""
from pathlib import Path
import subprocess
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/node/sqlite_auth_delta_root.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_auth_delta_root.rs")
SELECT = "store::native_authenticated::private_original_auth_delta_root_canonical_row_oracle"


def verify(test, workspace, binary, env):
    old = subprocess.run([binary,"--exact",SELECT,"--nocapture","--test-threads=1"],
                         cwd=workspace,env=env,capture_output=True,timeout=70)
    test.assertEqual(old.returncode,0,(old.stdout+old.stderr).decode())
    test.assertIn(b"1 passed; 0 failed",old.stdout)
    test.assertEqual(old.stderr,b"")
    marker = b"HIA_AUTH_DELTA_ROOT_ORIGINAL "
    prefix = b"test " + SELECT.encode("ascii") + b" ... "
    labels = []
    for line in old.stdout.splitlines():
        line = line.removeprefix(prefix)
        if line.startswith(marker):
            labels.append(line[len(marker):].split())
    test.assertEqual([int(index) for index,*_ in labels],list(range(14)))
    corpus = [(bool(int(supported)),bytes.fromhex(root.decode()),bytes.fromhex(frame.decode()))
              for _,supported,root,frame in labels]
    test.assertEqual([supported for supported,*_ in corpus],[True]*12+[False,False])
    test.assertNotEqual(corpus[5][1],corpus[9][1])
    guard, arena = b"\xa5"*36,b"\x7d"*1668
    for backend in ("direct","selfhost"):
        with NativeModule(SOURCE,backend=backend,byte_exports=("f0",)) as native:
            # The original stock Direct retains this pure rotate helper as
            # a scalar export; only f0 is admitted by this probe as byte ABI.
            exports = {"f0", "tr_sha_rotr"} if backend == "direct" else {"f0"}
            test.assertEqual(native.exports, frozenset(exports))
            rows = [(frame,guard,arena) for _,_,frame in corpus]
            controls = [(b"",guard,arena,1),(b"ADR1"+bytes(4)+b"x",guard,arena,1),
                        (b"ADR1\x01\0\0\0"+bytes(4),guard,arena,1),
                        (corpus[8][2][:-1],guard,arena,1),
                        (corpus[0][2],guard[:31],arena,2),
                        (corpus[0][2],guard,arena[:1663],2)]
            execs = native.call_many([("f0",x) for x in rows]
                                     +[("f0",(raw,out,scratch)) for raw,out,scratch,_ in controls])
            for observation,(supported,root,frame) in zip(execs[:len(rows)],corpus,strict=True):
                observation.require_returned()
                wanted = root+guard[32:] if supported else guard
                got_i,got_o,got_w = observation.arguments
                test.assertEqual((observation.value,got_i,got_o,got_w[1664:]),
                                 (0 if supported else 1,frame,wanted,arena[1664:]),backend)
            for observation,(raw,out,scratch,status) in zip(execs[len(rows):],controls,strict=True):
                observation.require_returned()
                want_w = scratch if status==2 else scratch[1664:]
                got_w = observation.arguments[2] if status==2 else observation.arguments[2][1664:]
                test.assertEqual((observation.value,*observation.arguments[:2],got_w),(status,raw,out,want_w))
            print(f"Original Auth typed Delta root prerequisite {backend}: 14 actual Rust typed cases, "
                  f"exact 0–8 folds and profile rejection, 6 held guard controls; image={native.artifact_sha256}",flush=True)
