"""Exact original typed Auth Delta canonical tuple versus both HIA stocks."""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
from hia.tests.native_support import NativeModule

DRIVER = Path(__file__).with_name("rust_delta_tuple_json_oracle.rs")
SOURCE = Path(__file__).resolve().parents[1] / "src/node/sqlite_delta_tuple_json.hepta"
SELECT = "store::native_authenticated::private_original_auth_delta_tuple_canonical_json"
MARK = b"HIA_AUTH_DELTA_TUPLE "

def verify(test, workspace, binary, env):
    old = subprocess.run([binary,"--exact",SELECT,"--nocapture","--test-threads=1"],
                         cwd=workspace,env=env,capture_output=True,timeout=50)
    test.assertEqual((old.returncode,old.stderr),(0,b""),(old.stdout+old.stderr).decode())
    test.assertIn(b"1 passed; 0 failed",old.stdout)
    prefix = f"test {SELECT} ... ".encode()
    rows = [line.removeprefix(prefix)[len(MARK):].split() for line in old.stdout.splitlines()
            if line.removeprefix(prefix).startswith(MARK)]
    test.assertEqual([int(n) for n,*_ in rows],list(range(12)))
    corpus = [(int(status),bytes.fromhex(frame.decode()),bytes.fromhex(result.decode()))
              for _,status,frame,result in rows]
    test.assertEqual([status for status,_,_ in corpus[:3]],[4095,4096,65002])
    test.assertEqual([len(result) for _,_,result in corpus[:3]],[4095,4096,4097])
    test.assertEqual([status for status,_,_ in corpus[9:]],[65001,65002,65001])
    test.assertEqual([x[2] for x in corpus[3:5]],[b'["",null,[]]',b'["",[],null]'])
    guard = b"\xa5"*4100
    work = b"\x7d"*13
    none = 0xffffffff
    hdr = lambda k,b,a: struct.pack("<4sIIII",b"ABR1",1,k,b,a)
    controls = [(b"",guard,65001,b""),(b"ABR1"+bytes(16),guard,65001,b""),
                (b"ABR1"+struct.pack("<IQI",2,1,0),guard,65001,b""),
                (b"ORD1"+corpus[4][1][4:],guard,65001,b""),(corpus[0][1][:-1],guard,65001,b""),
                (corp:=corpus[1][1],guard[:4095],65003,b""),(corp+b"x",guard,65001,b""),
                (corpus[2][1],b"",65002,b""),(hdr(1,none,none)+b"\xff",guard,65001,b""),
                (hdr(2,none,none)+b"\xc0\xaf",guard,65001,b""),
                (hdr(3,none,none)+b"\xed\xa0\x80",guard,65001,b""),
                (hdr(4,none,none)+b"\xf4\x90\x80\x80",guard,65001,b""),
                (hdr(1,none,0)+b"k",guard[:1],65003,b"")]
    wanted = [(frame,guard,status,result if status<=4096 else b"")
              for status,frame,result in corpus]+controls
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,backend=stock,byte_exports=("f0",)) as native:
            exports = {"f0","json_short_escape","value_integer_size"} if stock == "direct" else {"f0"}
            test.assertEqual(native.exports,frozenset(exports))
            calls=native.call_many([("f0",(i,o,work)) for i,o,_,_ in wanted])
            for observation,(i,o,status,result) in zip(calls,wanted,strict=True):
                observation.require_returned()
                test.assertEqual((observation.value,*observation.arguments),
                                 (status,i,result+o[len(result):],work),stock)
            print(f"Original Auth Delta tuple {stock}: {len(corpus)} exact typed rows "
                  f"and {len(controls)} atomic guards; source={sha256(SOURCE.read_bytes()).hexdigest()} "
                  f"image={native.artifact_sha256}",flush=True)
