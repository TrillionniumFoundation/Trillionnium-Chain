"""Fixed native NOEXEC creation then exact original verifier by inheritance."""
import os
from pathlib import Path
import re
import subprocess

from hia.platform.build import inspect_executable, sha256
from hia.tests.native_support import NativeModule
from hia.tests.sealed_member_pread_probe import TEST, ADDED
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_creator_elf.hepta"
PROBE = Path(__file__).with_name("rust_da_cell_sealed_member_creator_probe.rs")
CREATOR = b"    observe_hia_memfd_creator(&bundle);\n"
SIZE = 1024
IMAGE = "ac23a80bc2733fd082ca32d1086b93443cd7799805c915b715c89048eb2abec9"
STOCKS = {"direct":"TRNM_TEST_M09_CREATOR_DIRECT","selfhost":"TRNM_TEST_M09_CREATOR_SELFHOST"}


def instrument(raw):
    if raw.count(ADDED)!=1:
        raise ValueError("unexpected exact held original loader test")
    leaf = b"\n"+PROBE.read_bytes()
    checked = raw.replace(ADDED,ADDED+CREATOR)+leaf
    if checked.removesuffix(leaf).replace(ADDED+CREATOR,ADDED)!=raw:
        raise ValueError("unexpected original test overlay")
    return checked


def verify(test, root, binary):
    original = binary.read_bytes()
    env, images = os.environ.copy(), {}
    for stock,key in STOCKS.items():
        guard = b"\xa5"*(SIZE+7)
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            test.assertEqual(native.exports,frozenset({"f0"}))
            value = native.call("f0",(b"",guard,b"scratch")).require_returned()
            raw = value.arguments[1][:SIZE]
            test.assertEqual((value.value,value.arguments),(SIZE,[b"",raw+guard[SIZE:],b"scratch"]))
            test.assertEqual(sha256(raw),IMAGE)
            test.assertEqual(inspect_executable(raw)["load_flags"],"RX")
            test.assertEqual([m.start() for m in re.finditer(b"\x0f\x05",raw[176:])],
                [0x11,0x47,0x6f,0xaa,0xbf,0xe9,0x103,0x11d,0x130,0x164,0x1d5,0x1ef,0x20e,0x2a3,0x2af])
        p=root/("sealed-member-creator-"+stock+".elf")
        p.write_bytes(raw)
        p.chmod(0o500)
        env[key],images[stock]=str(p),p
        with binary.open("rb") as exact:
            wrong=subprocess.run([p],stdin=subprocess.DEVNULL,stderr=exact,stdout=subprocess.PIPE,
                                 env={},timeout=4)
        test.assertEqual((wrong.returncode,wrong.stdout),(74,b""))
    observed=run([binary,"--exact","cell::residency::sealed_loader::tests::"+TEST,
                  "--nocapture","--test-threads=1"],cwd=root,env=env,timeout=45)
    test.assertIn(b"1 passed; 0 failed",observed.stdout)
    test.assertEqual(observed.stderr,b"")
    original_refusal=run([binary,"--exact","cell::residency::sealed_loader::tests::"
                          "copied_byte_corruption_is_rejected_by_postseal_full_hash_without_partial_bundle",
                          "--nocapture","--test-threads=1"],cwd=root,env=env,timeout=45)
    test.assertIn(b"1 passed; 0 failed",original_refusal.stdout)
    test.assertEqual(original_refusal.stderr,b"")
    rows, tensors, refusals = {}, {}, set()
    for line in observed.stdout.splitlines():
        if b"HIA_CREATOR_CASE " in line:
            stock,extent,digest=line.split(b"HIA_CREATOR_CASE ",1)[1].split()
            key=stock.decode("ascii")
            test.assertIn(key,STOCKS)
            test.assertNotIn(key,rows)
            test.assertEqual(extent,b"32847")
            test.assertRegex(digest,rb"^[0-9a-f]{128}$")
            rows[key]=digest
        if b"HIA_CREATOR_TENSOR_CASE " in line:
            stock, contract, model, index, count, extent, sha, refusal = line.split(
                b"HIA_CREATOR_TENSOR_CASE ",1)[1].split()
            key = stock.decode("ascii")
            test.assertIn(key, STOCKS)
            test.assertNotIn(key, tensors)
            for identity in (contract, model, sha):
                test.assertRegex(identity,rb"^[0-9a-f]{64}$")
            test.assertEqual((index,count,extent,refusal),(b"1",b"1",b"32847",b"75"))
            tensors[key] = [value.decode("ascii") for value in
                            (contract,model,index,count,extent,sha,refusal)]
        if b"HIA_CREATOR_REFUSALS " in line:
            stock, *cases = line.split(b"HIA_CREATOR_REFUSALS ",1)[1].split()
            key = stock.decode("ascii")
            test.assertIn(key,STOCKS)
            test.assertNotIn(key,refusals)
            test.assertEqual(cases,[b"digest",b"mode",b"seals",b"extent"])
            refusals.add(key)
    test.assertEqual(refusals,set(STOCKS))
    test.assertEqual(set(tensors),set(STOCKS))
    test.assertEqual(tensors["direct"],tensors["selfhost"])
    test.assertEqual(set(rows),set(STOCKS))
    test.assertEqual(rows["direct"],rows["selfhost"])
    for p in images.values():
        test.assertEqual(sha256(p.read_bytes()),IMAGE)
    test.assertEqual(binary.read_bytes(),original)
    return {"original_raw_fd_verifier_bytes_per_stock":32847,
            "original_memfd_creator_content_sha512":rows["direct"].decode("ascii"),
            "sealed_member_creator_image_sha256":IMAGE,
            "created_memfd_original_tensor_stock_crossings":4,
            "created_memfd_original_digest_refusals":len(refusals),
            "created_memfd_no_output_physical_refusals_per_stock":3,
            "original_file_to_seal_failure_fixture":"PASS",
            "created_memfd_original_tensor_exact_readback":tensors["direct"]}
