"""Exact frozen original typed Option<Vec<u8>> serialization vs both stocks."""
from hashlib import sha256
from pathlib import Path
import subprocess
from hia.tests.native_support import NativeModule

DRIVER = Path(__file__).with_name("rust_delta_option_bytes_json_oracle.rs")
SOURCE = Path(__file__).resolve().parents[1] / "src/node/sqlite_delta_option_bytes_json.hepta"
SELECT = "store::native_authenticated::private_original_delta_option_bytes_json"
MARK = b"HIA_DELTA_OPTION_BYTES "

def verify(test, workspace, binary, env):
    old = subprocess.run([binary,"--exact",SELECT,"--nocapture","--test-threads=1"],
                         cwd=workspace,env=env,capture_output=True,timeout=45)
    test.assertEqual((old.returncode,old.stderr),(0,b""),(old.stdout+old.stderr).decode())
    test.assertIn(b"1 passed; 0 failed",old.stdout)
    prefix = f"test {SELECT} ... ".encode()
    rows = [line.removeprefix(prefix)[len(MARK):].split() for line in old.stdout.splitlines()
            if line.removeprefix(prefix).startswith(MARK)]
    test.assertEqual([int(n) for n,*_ in rows],list(range(266)))
    corpus = [(bool(int(supported)),bytes.fromhex(frame.decode()),bytes.fromhex(result.decode()))
              for _,supported,frame,result in rows]
    test.assertEqual([i for i,(use,_,_) in enumerate(corpus) if not use],[5,7,8,9])
    test.assertEqual([result for _,_,result in corpus[:3]],[b"null",b"[]",b"[0,9,10,99,100,255]"])
    test.assertEqual([len(result) for _,_,result in corpus[4:6]],[4096,4097])
    test.assertEqual(corpus[4][1][0],1)
    guard = b"\xa5"*4100
    work = b"\x7d"*15
    controls = [(b"",guard,65001,b""),(b"\x02",guard,65001,b""),
                (b"\x00\x00",guard,65001,b""),(b"\x00",guard[:3],65003,b""),
                (b"\x01",guard[:1],65003,b""),(b"\x01",guard[:2],2,b"[]"),
                (corpus[4][1],guard[:4095],65003,b""),
                (corpus[5][1],b"",65002,b""),
                (b"\x00"+bytes(4097),b"",65001,b""),
                (b"\x01"+bytes(4097),b"",65002,b"")]
    wanted = [(frame,guard,len(result) if use else 65002,result if use else b"")
              for use,frame,result in corpus] + controls
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,backend=stock,byte_exports=("f0",)) as native:
            exports = {"f0","value_integer_size"} if stock == "direct" else {"f0"}
            test.assertEqual(native.exports,frozenset(exports))
            for start in range(0,len(wanted),32):
                batch=wanted[start:start+32]
                calls=native.call_many([("f0",(i,o,work)) for i,o,_,_ in batch])
                for observation,(i,o,status,result) in zip(calls,batch,strict=True):
                    observation.require_returned()
                    test.assertEqual((observation.value,*observation.arguments),
                                     (status,i,result+o[len(result):],work))
            print(f"Original Auth Delta Option bytes {stock}: {len(corpus)} exact typed cases "
                  f"and {len(controls)} atomic guards; source={sha256(SOURCE.read_bytes()).hexdigest()} "
                  f"image={native.artifact_sha256}",flush=True)
