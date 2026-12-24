"""Wide canonical typed Auth Delta, exact frozen original Rust bytes."""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
from hia.tests.native_support import NativeModule
from hia.tests import sqlite_delta_tuple_json_probe as old

DRIVER=Path(__file__).with_name("rust_sqlite_auth_delta_wide_oracle.rs")
SOURCE=Path(__file__).resolve().parents[1]/"src/node/sqlite_delta_tuple_json_wide.hepta"
SELECT="store::native_authenticated::private_original_auth_delta_tuple_wide"

def capture(test,binary,workspace,env,selector,label):
    row=subprocess.run([binary,"--exact",selector,"--nocapture","--test-threads=1"],
                       cwd=workspace,env=env,capture_output=True,timeout=45)
    test.assertEqual((row.returncode,row.stderr),(0,b""),(row.stdout+row.stderr)[-3500:].decode())
    test.assertIn(b"1 passed; 0 failed",row.stdout)
    prefix=f"test {selector} ... ".encode()
    return [x.removeprefix(prefix)[len(label):].split() for x in row.stdout.splitlines()
            if x.removeprefix(prefix).startswith(label)]

def verify(test,workspace,binary,env):
    wide=capture(test,binary,workspace,env,SELECT,b"HIA_DTR2_ORIGINAL ")
    prior=capture(test,binary,workspace,env,old.SELECT,old.MARK)
    test.assertEqual([int(row[0]) for row in wide],[0,1,2])
    test.assertEqual([int(row[0]) for row in prior],list(range(12)))
    wide=[(bytes.fromhex(i.decode()),bytes.fromhex(o.decode())) for _,i,o in wide]
    test.assertEqual([len(o) for _,o in wide],[33736,33732,972])
    test.assertEqual([len(i) for i,_ in wide[:2]],[8372,8372])
    out=b"\xa5"*33740
    scratch=b"\x7d"*17
    cases=[(i,out,len(o),o) for i,o in wide]
    cases.extend((bytes.fromhex(i.decode()),out,65001 if int(k)==65001 else len(bytes.fromhex(o.decode())),
                  b"" if int(k)==65001 else bytes.fromhex(o.decode())) for _,k,i,o in prior)
    bad=lambda n,key: struct.pack("<4sIIII",b"ABR1",1,n,0xffffffff,0xffffffff)+key
    controls=[(wide[0][0],out[:33735],65003,b""),(wide[1][0],out[:33731],65003,b""),
              (wide[0][0]+b"x",out,65001,b""),(wide[0][0][:-1],out,65001,b""),
              (bad(1,b"\xff"),out,65001,b""),(bad(2,b"\xc0\xaf"),out,65001,b""),
              (bad(3,b"\xed\xa0\x80"),out,65001,b""),(bad(4,b"\xf4\x90\x80\x80"),out,65001,b"")]
    cases+=controls
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,backend=stock,byte_exports=("f0",)) as native:
            exports={"f0","json_short_escape","value_integer_size"} if stock=="direct" else {"f0"}
            test.assertEqual(native.exports,frozenset(exports))
            for j in range(0,len(cases),4):
                batch=cases[j:j+4]
                ex=native.call_many([("f0",(i,o,scratch)) for i,o,_,_ in batch])
                for a,(i,o,status,expected) in zip(ex,batch,strict=True):
                    a.require_returned()
                    test.assertEqual((a.value,*a.arguments),(status,i,expected+o[len(expected):],scratch))
            print(f"Original Auth wide Delta {stock}: 33736 exact typed bytes, 33732 canonical inner JSON; "
                  f"15 original typed cases and 8 guards; source={sha256(SOURCE.read_bytes()).hexdigest()} "
                  f"image={native.artifact_sha256}",flush=True)
