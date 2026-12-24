"""Feed stock-emitted native reads into the unchanged original tensor verifier."""
import os
from pathlib import Path
import re
import subprocess

from hia.platform.build import inspect_executable, sha256
from hia.tests.native_support import NativeModule
from hia.tests.sealed_member_pread_probe import TESTS
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_parser_spout_elf.hepta"
PROBE = Path(__file__).with_name("rust_da_cell_sealed_parser_spout_probe.rs")
TEST = "native_tensor_parser_reads_declared_sealed_container"
IMAGE_SHA = "a85923dadc0855b66d204fa0f6f8a88c6a3b1a80c1732e8cc345a65e7d633dba"
IMAGE_LEN = 416
STOCKS = {"direct":"TRNM_TEST_M09_PARSER_DIRECT","selfhost":"TRNM_TEST_M09_PARSER_SELFHOST"}
ANCHOR = b"        assert_eq!(readback.tensor_count, 1);\n"
OBSERVE = b"        observe_hia_sealed_parser_spout(&bundle, &root, &contract, index, &readback, &fixture.payloads[index]);\n"


def instrument(raw):
    a = raw.index(b"fn "+TEST.encode()+b"()")
    b = raw.index(b"\n#[test]", a)
    part = raw[a:b]
    if part.count(ANCHOR) != 1:
        raise ValueError("unexpected exact tensor observer anchor")
    leaf = b"\n"+PROBE.read_bytes()
    out = raw[:a]+part.replace(ANCHOR,ANCHOR+OBSERVE)+raw[b:]+leaf
    if out.removesuffix(leaf).replace(ANCHOR+OBSERVE,ANCHOR) != raw:
        raise ValueError("frozen test content changed outside its observation")
    return out


def verify(test, root, binary):
    env, images = os.environ.copy(), {}
    for stock, var in STOCKS.items():
        guard = b"\xa5"*(IMAGE_LEN+7)
        with NativeModule(SOURCE, byte_exports=("f0",), backend=stock) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            acted = native.call("f0",(b"", guard, b"scratch")).require_returned()
            raw = acted.arguments[1][:IMAGE_LEN]
            test.assertEqual((acted.value,acted.arguments),(IMAGE_LEN,[b"",raw+guard[IMAGE_LEN:],b"scratch"]))
            test.assertEqual(sha256(raw),IMAGE_SHA)
            test.assertEqual(inspect_executable(raw)["load_flags"],"RX")
            test.assertEqual([v.start() for v in re.finditer(b"\x0f\x05",raw[176:])],
                             [0x11,0x5c,0xaa,0xdb,0xe8])
        p = root / ("native-parser-spout-" + stock + ".elf")
        p.write_bytes(raw)
        p.chmod(0o500)
        env[var], images[stock] = str(p), p
        wrong = subprocess.run([p], stdin=subprocess.DEVNULL, env={}, capture_output=True, timeout=4)
        test.assertEqual((wrong.returncode,wrong.stdout,wrong.stderr),(74,b"",b""))
    result = run([binary,"--exact","cell::residency::sealed_loader::tests::"+TEST,
                  "--nocapture","--test-threads=1"], cwd=root, env=env, timeout=45)
    test.assertIn(b"1 passed; 0 failed", result.stdout)
    test.assertEqual(result.stderr,b"")
    by_stock = {stock:{} for stock in STOCKS}
    for line in result.stdout.splitlines():
        if b"HIA_M09_SPOUT " not in line:
            continue
        stock, index, extent, offset, consumed, rejected, digest = line.split(b"HIA_M09_SPOUT ",1)[1].split()
        i, size, pos, accepted, rejected = map(int,(index,extent,offset,consumed,rejected))
        rows = by_stock[stock.decode("ascii")]
        test.assertNotIn(i,rows)
        test.assertEqual((pos,accepted),(0,size))
        test.assertTrue(8 < rejected < size <= 65536)
        test.assertRegex(digest,rb"^[0-9a-f]{64}$")
        rows[i] = (size,rejected,digest.decode("ascii"))
    for stock, rows in by_stock.items():
        test.assertEqual(set(rows),{0,1})
        test.assertEqual(sha256(images[stock].read_bytes()),IMAGE_SHA)
    test.assertEqual(by_stock["direct"],by_stock["selfhost"])
    return {"original_native_fed_tensor_accepted_per_stock":2,
            "original_native_fed_tensor_refused_per_stock":2,
            "original_native_fed_tensor_members":by_stock["direct"],
            "sealed_tensor_reader_spout_image_sha256":IMAGE_SHA}
