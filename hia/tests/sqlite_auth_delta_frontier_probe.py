"""Pinned native streaming Auth fold, exact original typed preimages and peaks."""
import ctypes as c
from hashlib import sha256
from pathlib import Path
import subprocess
from hia.tests.native_support import NativeModule

DRIVER=Path(__file__).with_name("rust_sqlite_auth_delta_frontier_oracle.rs")
SOURCE=Path(__file__).resolve().parents[1]/"src/node/sqlite_auth_delta_frontier.hepta"
SELECT="store::native_authenticated::private_original_auth_delta_frontier_stream_oracle"
COUNTS=(0,1,2,3,5,7,8,9,13,127,255,256,257,511,512,513,65535,65536,65537,131071,131072)
CAP=131072

def original(test,workspace,binary,env):
    done=subprocess.run([binary,"--exact",SELECT,"--nocapture","--test-threads=1"],
                        cwd=workspace,env=env,capture_output=True,timeout=85)
    test.assertEqual((done.returncode,done.stderr),(0,b""),(done.stdout+done.stderr)[-4000:].decode())
    test.assertIn(b"1 passed; 0 failed",done.stdout)
    test.assertLessEqual(len(done.stdout),28*1024*1024)
    values=[]; expected={}; wide=[]
    prefix=f"test {SELECT} ... ".encode()
    for line in done.stdout.splitlines():
        line=line.removeprefix(prefix)
        if line.startswith(b"HIA_ADF_ROW "):
            _,i,raw=line.split()
            test.assertEqual(int(i),len(values))
            item=bytes.fromhex(raw.decode())
            test.assertTrue(1<=len(item)<=96)
            values.append(item)
        elif line.startswith(b"HIA_ADF_EXPECT "):
            _,i,raw=line.split()
            test.assertNotIn(int(i),expected)
            expected[int(i)]=bytes.fromhex(raw.decode())
        elif line.startswith(b"HIA_ADF_WIDE "):
            _,hash_value,raw=line.split()
            wide.append((bytes.fromhex(hash_value.decode()),bytes.fromhex(raw.decode())))
    test.assertEqual((len(values),tuple(expected),len(wide)),(CAP,COUNTS,1))
    test.assertTrue(all(len(h)==32 for h in expected.values()))
    test.assertTrue(4096<len(wide[0][1])<=33736)
    return values,expected,wide[0]

def verify(test,workspace,binary,env):
    rows,expected,(wide_root,wide_row)=original(test,workspace,binary,env)
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,backend=stock,byte_exports=("f0",)) as native:
            exports={"f0","adf_append_level","adf_finish_next","adf_offset","tr_sha_rotr"} if stock=="direct" else {"f0"}
            test.assertEqual(native.exports,frozenset(exports))
            # One generated, in-process, readback-checked fixture library per stock;
            # no user path or external image, and one persistent bounded work span.
            image=native.library
            test.assertEqual(image.resolve(strict=True),image)
            exact=sha256(image.read_bytes()).hexdigest()
            test.assertEqual(exact,native.artifact_sha256)
            library=c.CDLL(str(image))
            call=library.f0
            ptr=c.POINTER(c.c_uint8)
            call.argtypes=[ptr,c.c_uint64,ptr,c.c_uint64,ptr,c.c_uint64]
            call.restype=c.c_uint64
            tail=b"\x7d"*4
            def start():
                return (c.c_uint8*2068).from_buffer_copy(bytes(2064)+tail)
            def exec_(work,raw,out=b"\xa5"*36):
                source=(c.c_uint8*len(raw)).from_buffer_copy(raw)
                result=(c.c_uint8*len(out)).from_buffer_copy(out)
                status=call(source,len(raw),result,len(out),work,len(work))
                test.assertEqual(bytes(source),raw)
                test.assertEqual(bytes(work[2064:]),tail)
                return status,bytes(result)
            arena=start(); a5=b"\xa5"*36
            test.assertEqual(exec_(arena,b"\x01x"),(1,a5))
            test.assertEqual(bytes(arena),bytes(2064)+tail)
            test.assertEqual(exec_(arena,b"\x00"),(0,a5))
            saved=bytes(arena)
            for bad,status,out in [(b"\x00",1,a5),(b"\x01",1,a5),(b"\x02",2,a5[:31]),
                                   (b"\x02x",1,a5),(b"\x03",1,a5),
                                   (b"\x01"+bytes(33737),1,a5)]:
                test.assertEqual(exec_(arena,bad,out),(status,out))
                test.assertEqual(bytes(arena),saved)
            def finish(want):
                old=bytes(arena[1408:1984])+bytes(arena[2048:2064])
                test.assertEqual(exec_(arena,b"\x02"),(0,want+a5[32:]))
                test.assertEqual(bytes(arena[1408:1984])+bytes(arena[2048:2064]),old)
            finish(expected[0])
            for i,item in enumerate(rows,1):
                test.assertEqual(exec_(arena,b"\x01"+item),(0,a5))
                if i in expected:
                    test.assertEqual(int.from_bytes(bytes(arena[2056:2064]),"little"),i)
                    finish(expected[i])
            saved=bytes(arena)
            test.assertEqual(exec_(arena,b"\x01x"),(1,a5))
            test.assertEqual(bytes(arena),saved)
            arena=start();test.assertEqual(exec_(arena,b"\x00"),(0,a5))
            for value in (rows[0],wide_row,rows[2]):
                test.assertEqual(exec_(arena,b"\x01"+value),(0,a5))
            finish(wide_root)
            test.assertEqual(sha256(image.read_bytes()).hexdigest(),exact)
            print(f"Original original Auth frontier {stock}: {CAP} actual typed rows, {len(COUNTS)} "
                  f"peak folds and {len(wide_row)}-byte old canonical row; image={exact}",flush=True)
