"""Fixed executable physical reads on the genuine frozen original memfd."""
import os
from pathlib import Path
import re
import struct
import subprocess

from hia.platform.build import inspect_executable, sha256
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_pread_elf.hepta"
PROBE = Path(__file__).with_name("rust_da_cell_sealed_member_pread_probe.rs")
TESTS = Path("trillionnium/crates/trnm-data-availability/src/cell/residency/sealed_loader/tests.rs")
TESTS_SHA = "4e100a4b194d253231d722491061dc869f0d64d00d1a990cc27c02492ec2b127"
TEST = "independent_reader_cursors_and_failed_seek_do_not_change_other_readers"
EXPECTED = {
    "direct": "TRNM_TEST_M09_PREAD_DIRECT",
    "selfhost": "TRNM_TEST_M09_PREAD_SELFHOST",
}
ANCHOR = b"    assert_eq!(b.stream_position().unwrap(), u64::MAX);\n"
ADDED = b"    observe_hia_physical_pread(&bundle);\n"
IMAGE_LEN = 448
IMAGE_SHA = "ae2625ce2776fee2445473d71413b2972bf0ea5c6a894391a792942897ff18c0"
RECORD = struct.Struct("<Q16s")
CANARY = b"\xa5"


def instrument(root):
    original = (root / TESTS).read_bytes()
    if sha256(original) != TESTS_SHA or original != (ROOT / TESTS).read_bytes():
        raise ValueError("changed original sealed cursor fixture")
    start = original.index(b"fn "+TEST.encode()+b"()")
    stop = original.index(b"\n#[test]", start)
    before = original[start:stop]
    if before.count(ANCHOR) != 1:
        raise ValueError("expected exact evidence-only original fixture point")
    leaf = b"\n" + PROBE.read_bytes()
    annotated = original[:start]+before.replace(ANCHOR, ANCHOR+ADDED)+original[stop:]+leaf
    if annotated.removesuffix(leaf).replace(ANCHOR+ADDED, ANCHOR) != original:
        raise ValueError("unexpected sealed fixture overlay")
    return annotated


def verify(test, root, binary):
    env, images = os.environ.copy(), {}
    for stock, key in EXPECTED.items():
        guard = CANARY*(IMAGE_LEN+7)
        with NativeModule(SOURCE, byte_exports=("f0",), backend=stock) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            cases = [(b"", guard), (b"", guard[:IMAGE_LEN-1]), (b"x", guard)]
            good, *bad = native.call_many([("f0",(request, output, b"scratch"))
                                          for request, output in cases])
            raw = good.require_returned().arguments[1][:IMAGE_LEN]
            test.assertEqual((good.value, good.arguments),
                             (IMAGE_LEN, [b"",raw+guard[IMAGE_LEN:],b"scratch"]))
            test.assertEqual(sha256(raw), IMAGE_SHA)
            test.assertEqual(inspect_executable(raw)["load_flags"],"RX")
            test.assertEqual([v.start() for v in re.finditer(b"\x0f\x05",raw[176:])],
                             [0x11,0xd6,0xf2,0x108])
            for observed, (request, output) in zip(bad, cases[1:], strict=True):
                observed.require_returned()
                test.assertEqual((observed.value, observed.arguments),
                                 (0,[request,output,b"scratch"]))
        path = root / ("original-pread-" + stock + ".elf")
        path.write_bytes(raw)
        path.chmod(0o500)
        images[stock] = path
        env[key] = str(path)
        wrong = subprocess.run([path], stdin=subprocess.DEVNULL, env={},
                               capture_output=True, timeout=4)
        test.assertEqual((wrong.returncode, wrong.stdout, wrong.stderr), (74,b"",b""))
    observed = run([binary,"--exact","cell::residency::sealed_loader::tests::"+TEST,
                    "--nocapture","--test-threads=1"], cwd=root, env=env, timeout=50)
    test.assertIn(b"1 passed; 0 failed", observed.stdout)
    test.assertEqual(observed.stderr,b"")
    reports = {}
    for line in observed.stdout.splitlines():
        if b"HIA_M09_PREAD " not in line:
            continue
        stock, extent, before, after, data = line.split(b"HIA_M09_PREAD ",1)[1].split()
        stock = stock.decode("ascii")
        test.assertIn(stock, EXPECTED)
        test.assertNotIn(stock, reports)
        test.assertIn(int(extent),range(16397,65537))
        test.assertEqual((int(before),int(after)),(0,0))
        transcript = bytes.fromhex(data.decode("ascii"))
        test.assertEqual(len(transcript),3*RECORD.size)
        for (count, raw), exact in zip(RECORD.iter_unpack(transcript), (16,3,0), strict=True):
            test.assertEqual(count,exact)
            test.assertEqual(raw[count:], CANARY*(16-count))
        reports[stock] = (int(extent), transcript)
        test.assertEqual(sha256(images[stock].read_bytes()),IMAGE_SHA)
    test.assertEqual(set(reports),set(EXPECTED))
    test.assertEqual(reports["direct"],reports["selfhost"])
    extent, transcript = reports["direct"]
    return {"original_physical_pread_counts_per_stock":[16,3,0],
            "original_physical_pread_extent":extent,
            "original_physical_pread_transcript_sha256":sha256(transcript),
            "sealed_member_physical_pread_image_sha256":IMAGE_SHA}
