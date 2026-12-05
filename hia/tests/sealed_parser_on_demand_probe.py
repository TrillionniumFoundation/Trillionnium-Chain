"""Actual unchanged parser requests to the original sealed FD, on demand."""
import os
from pathlib import Path
import re
import subprocess

from hia.platform.build import inspect_executable, sha256
from hia.tests.native_support import NativeModule
from hia.tests.sealed_parser_spout_probe import TEST, OBSERVE
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_parser_on_demand_elf.hepta"
PROBE = Path(__file__).with_name("rust_da_cell_sealed_parser_on_demand_probe.rs")
DEMAND = b"        observe_hia_sealed_parser_demand(&bundle, &root, &contract, index, &readback);\n"
SIZE = 480
IMAGE = "d1a419fc28b32c7bc2c66396a3a6f14516be8fac9d3fe3dac76c6e52e8254c84"
STOCKS = {"direct":"TRNM_TEST_M09_DEMAND_DIRECT","selfhost":"TRNM_TEST_M09_DEMAND_SELFHOST"}


def instrument(raw):
    if raw.count(OBSERVE) != 1:
        raise ValueError("unexpected exact retained tensor fixture")
    leaf = b"\n" + PROBE.read_bytes()
    result = raw.replace(OBSERVE, OBSERVE + DEMAND) + leaf
    if result.removesuffix(leaf).replace(OBSERVE+DEMAND, OBSERVE) != raw:
        raise ValueError("changed original tensor fixture outside observe call")
    return result


def build(test, root):
    env, images = os.environ.copy(), {}
    for stock, var in STOCKS.items():
        guard = b"\xa5"*(SIZE+7)
        with NativeModule(SOURCE, byte_exports=("f0",), backend=stock) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            got = native.call("f0",(b"",guard,b"scratch")).require_returned()
            raw = got.arguments[1][:SIZE]
            test.assertEqual((got.value,got.arguments),(SIZE,[b"",raw+guard[SIZE:],b"scratch"]))
            test.assertEqual(sha256(raw),IMAGE)
            test.assertEqual(inspect_executable(raw)["load_flags"],"RX")
            test.assertEqual([m.start() for m in re.finditer(b"\x0f\x05",raw[176:])],
                             [0x11,0x5c,0x87,0xa2,0xfa,0x113,0x128])
        p = root / ("sealed-on-demand-" + stock + ".elf")
        p.write_bytes(raw)
        p.chmod(0o500)
        env[var], images[stock] = str(p), p
        wrong = subprocess.run([p],stdin=subprocess.DEVNULL,env={},capture_output=True,timeout=4)
        test.assertEqual((wrong.returncode,wrong.stdout,wrong.stderr),(74,b"",b""))
    return env, images


def verify(test, root, binary, prepared):
    env, images = prepared
    result = run([binary,"--exact","cell::residency::sealed_loader::tests::"+TEST,
                  "--nocapture","--test-threads=1"],cwd=root,env=env,timeout=45)
    test.assertIn(b"1 passed; 0 failed",result.stdout)
    test.assertEqual(result.stderr,b"")
    actual = {stock:{} for stock in STOCKS}
    for line in result.stdout.splitlines():
        if b"HIA_M09_DEMAND " not in line:
            continue
        stock,index,extent,offset,accepted,refused=line.split(b"HIA_M09_DEMAND ",1)[1].split()
        i,n,pos = map(int,(index,extent,offset))
        parse = lambda series: [tuple(map(int,x.split(b":"))) for x in series.split(b",")]
        yes,no = parse(accepted),parse(refused)
        rows=actual[stock.decode("ascii")]
        test.assertNotIn(i,rows)
        test.assertIn(i,(0,1))
        test.assertEqual((n,pos),([81,32847][i],0))
        header=[61,67][i]
        test.assertEqual(no,[(0,8,8,8),(8,header,header,header)])
        weights = []
        at, remaining = (header+8,n-header-8)
        while remaining:
            count = min(4096,remaining)
            weights.append((at,remaining,count,count))
            at += count
            remaining -= count
        test.assertEqual(yes,no+weights+[(n,1,1,0)])
        rows[i]=(len(yes),len(no))
    for stock, rows in actual.items():
        test.assertEqual(set(rows),{0,1})
        test.assertEqual(sha256(images[stock].read_bytes()),IMAGE)
    test.assertEqual(actual["direct"],actual["selfhost"])
    return {"original_native_on_demand_accepted_refused_calls_per_stock":actual["direct"],
            "original_native_on_demand_same_fd_refusals_per_stock":14,
            "sealed_tensor_on_demand_image_sha256":IMAGE}
