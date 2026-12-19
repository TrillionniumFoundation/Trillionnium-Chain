"""Portable CHB1 bytes/precedence compared to the preserved locked Rust oracle."""
from hashlib import sha256, sha512
from pathlib import Path

from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_host_handoff_descriptor.hepta"
MODULE = Path("trillionnium/crates/trnm-data-availability/src/cell/host_handoff.rs")
TESTS = MODULE.with_suffix("") / "tests.rs"
RUST = Path(__file__).with_name("rust_da_cell_host_handoff_descriptor_probe.rs")
CASE = "cell::host_handoff::tests::"
ORIGINAL = ("host_handoff_chb1_keeps_both_contexts_and_rejects_old_wire_aliases",
            "host_handoff_cpv4_and_both_real_sealed_scopes_are_required_for_exact_fd_data",
            "hia_chb1_old_strict_decode_reference")
ACTUAL_RELEASE = b"    let independent = value.commitment().unwrap();\n"
ACTUAL_WIRE = ACTUAL_RELEASE + b"    hia_observe_chb1(&value.encode().unwrap(), independent);\n"
VECTOR = b"    assert_eq!(vector.encode().unwrap().len(), 492);\n"
VECTOR_WIRE = VECTOR + b"    hia_observe_chb1(&vector.encode().unwrap(), vector.commitment().unwrap());\n"
DOMAIN = b"TRNM/Cell/HostSealedDualContext/v1\0"
GOLDEN = "2de70ca8e4b01971ec058bc7449c8c63f7a05bd49e829524cb5cf0d381c74d08e0b0863c11c673c5bc7e0efac3d049ad54cd947d400fb77490fc22e9428df4cc"


def instrument(root):
    module = (root / MODULE).read_bytes()
    tests = (root / TESTS).read_bytes()
    if (sha256(module).hexdigest(),sha256(tests).hexdigest()) != (
        "6a3e976808c1045d5a3056e9ab264720b9c2cdbe8144cf85ce0f47e477ff7a19",
        "51166b7155c14f21048d4bd249576317884c97bb81dd6fce304cfcd42b46be63",
    ) or (module,tests) != ((ROOT/MODULE).read_bytes(),(ROOT/TESTS).read_bytes()):
        raise ValueError("changed frozen CHB1 module or exact references")
    if tests.count(ACTUAL_RELEASE) != 1 or tests.count(VECTOR) != 1:
        raise ValueError("changed original CHB1 fixture observations")
    observed = tests.replace(ACTUAL_RELEASE,ACTUAL_WIRE).replace(VECTOR,VECTOR_WIRE)
    if observed.replace(VECTOR_WIRE,VECTOR).replace(ACTUAL_WIRE,ACTUAL_RELEASE) != tests:
        raise ValueError("not an observation-only original CHB1 test overlay")
    return observed + RUST.read_bytes()


def verify(test, root, binary):
    cases = []
    for name in ORIGINAL:
        result = run([binary,"--exact",CASE+name,"--nocapture","--test-threads=1"],
                     cwd=root,timeout=45)
        test.assertIn(b"1 passed; 0 failed",result.stdout)
        test.assertEqual(result.stderr,b"")
        found = [line.split(b"HIA_CHB1 ",1)[1].split(b" ",3)
                 for line in result.stdout.splitlines() if b"HIA_CHB1 " in line]
        test.assertTrue(found)
        if name != ORIGINAL[-1]:
            test.assertEqual(len(found),1)
            test.assertEqual(found[0][0],b"0")
        for status,pin,wire,accepted in found:
            expected, raw, canonical = [bytes.fromhex(x.decode()) for x in (pin,wire,accepted)]
            code = int(status)
            if not code:
                test.assertEqual(raw,canonical)
                test.assertEqual(sha512(DOMAIN+raw).digest(),expected)
            cases.append((expected+raw,code,canonical))
    test.assertEqual(set(code for _,code,_ in cases),set(range(13)))
    test.assertEqual(cases[0][0][:64].hex(),GOLDEN)
    test.assertEqual((len(cases[0][2]),max(len(w) for _,code,w in cases if not code)),(492,1023))
    baseline_wire = cases[0][0]
    guard = bytes([0xa5])*1030
    scratch = bytes([0xc7])*131232
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            test.assertEqual(native.exports,frozenset({"f0"} if stock=="selfhost" else
                                                       {"f0","ch_text_char","sha512_rotr64"}))
            spec = [("f0",(raw,guard,scratch)) for raw,_,_ in cases]
            for result,(frame,code,canonical) in zip(
                native.call_many(spec,timeout=45),cases,strict=True,
            ):
                result.require_returned()
                test.assertEqual((result.value,result.arguments[:2]),
                    (code,[frame,canonical+guard[len(canonical):]]))
            for payload,output,arena in ((baseline_wire,guard[:491],scratch),
                                         (baseline_wire,guard,scratch[:-1]),
                                         (baseline_wire[:63],guard,scratch)):
                result = native.call("f0",(payload,output,arena)).require_returned()
                test.assertEqual((result.value,result.arguments[:2]),(100,[payload,output]))
            test.assertEqual(sha256(native.library.read_bytes()).hexdigest(),native.artifact_sha256)
    return {"original_chb1_oracle_cases_per_stock":len(cases),
            "original_chb1_status_categories":len({code for _,code,_ in cases}),
            "original_chb1_cpv4_sealed_pair_fixture_per_stock":1}
