"""Replace only both digest computations in a temporary frozen original owner."""
import os
from pathlib import Path
import struct
import sys

from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run
from hia.tests.sealed_member_digest_worker import DOMAIN
from hia.tests import sealed_member_digest_stream_probe as stream
import hashlib

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_digest.hepta"
RUST = Path(__file__).with_name("rust_da_cell_sealed_member_digest_probe.rs")
WORKER = Path(__file__).with_name("sealed_member_digest_worker.py")
SITE = b"            let payload_sha512 = verify_sealed_member(&file, declared, deadline, cancelled)?;\n"
OLD_INIT = b"""    let mut full = Sha256::new();
    let mut content = Sha512::new();
    content.update(CONTENT_DOMAIN_V2);
    content.update(declared.payload_bytes.to_be_bytes());
"""
OLD_UPDATES = b"        full.update(&buffer[..length]);\n        content.update(&buffer[..length]);\n"
OLD_FINAL = b"""    require(
        <[u8; 32]>::from(full.finalize()) == declared.payload_sha256,
        "sealed loader complete payload digest",
    )?;
    let observed = content.finalize().into();
"""
HOOKS = (
    (b"fn verify_sealed_member(", b"fn verify_sealed_member_native_test("),
    (OLD_INIT,b"    let mut digests = None;\n    let mut stream = HiaSealedDigestStream::start(declared.payload_bytes)?;\n"),
    (OLD_UPDATES,b"""        if let Some(held) = stream.as_mut() {
            held.push(&buffer[..length],offset,cancelled)?;
        } else {
            digests = Some(hia_sealed_digest_block(&buffer[..length], declared, offset)?);
        }
"""),
    (OLD_FINAL,b"""    let (raw_hash, observed) = if let Some(held) = stream {
        held.finish(offset)?
    } else {
        digests.ok_or(CellErrorV1::Invalid("test native sealed digest missing block"))?
    };
    require(
        raw_hash == declared.payload_sha256,
        "sealed loader complete payload digest",
    )?;
"""),
)
ORIGINAL = "cell::residency::sealed_loader::tests::"
CASES = (
    ("complete_bundle_binds_declaration_and_real_kernel_seals", [(81,1),(32847,1),(33,1)]),
    ("copied_byte_corruption_is_rejected_by_postseal_full_hash_without_partial_bundle", [(81,1),(32847,0)]),
)


def instrument(raw):
    first = raw.index(b"fn verify_sealed_member(")
    last = raw.index(b"\n#[cfg(test)]\nmod tests;", first)
    scope = raw[first:last]
    edited = scope
    for before, after in HOOKS:
        if scope.count(before) != 1:
            raise ValueError("Changed original held descriptor digest boundary")
        edited = edited.replace(before,after)
    restored = edited
    for before, after in reversed(HOOKS):
        restored = restored.replace(after,before)
    if restored != scope:
        raise ValueError("Changed original held descriptor source without exact restore")
    if raw.count(SITE) != 1:
        raise ValueError("Changed exact original held verifier call")
    replacement = (b"            #[cfg(not(test))]\n"+SITE+b"            #[cfg(test)]\n"
                   +SITE.replace(b"verify_sealed_member(",b"hia_sealed_digest_dispatch("))
    result = raw.replace(SITE,replacement) + b"\n#[cfg(test)]\n"+edited+b"\n"+RUST.read_bytes()
    if scope not in result or not result.removesuffix(b"\n#[cfg(test)]\n"+edited+b"\n"+RUST.read_bytes()
                            ).replace(replacement,SITE) == raw:
        raise ValueError("Independent original held verifier or other implementation changed")
    return result+b"\n"+stream.RUST.read_bytes()


def verify(test,root,binary):
    no_delegate = {k:v for k,v in os.environ.items() if not k.startswith("TRNM_TEST_SEALED_DIGEST_")}
    for case, _ in CASES:
        baseline=run([binary,"--exact",ORIGINAL+case,"--nocapture","--test-threads=1"],
                     cwd=root,env=no_delegate,timeout=45)
        test.assertIn(b"1 passed; 0 failed", baseline.stdout)
        test.assertNotIn(b"HIA_SEALED_DIGEST ",baseline.stdout)
        test.assertEqual(baseline.stderr,b"")
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            # Direct also exports two imported pure scalar rotates; Selfhost exposes only f0.
            expected_exports = {"f0"} if stock == "selfhost" else {"f0","tr_sha_rotr","sha512_rotr64"}
            test.assertEqual(native.exports,frozenset(expected_exports))
            env = {**os.environ,"TRNM_TEST_SEALED_DIGEST_IMAGE":str(native.library),
                   "TRNM_TEST_SEALED_DIGEST_IMAGE_SHA":native.artifact_sha256,
                   "TRNM_TEST_SEALED_DIGEST_PYTHON":sys.executable,
                   "TRNM_TEST_SEALED_DIGEST_WORKER":str(WORKER)}
            cases = []
            for n in (1,19,20,21,55,56,57,63,64,65,75,76,77,91,92,93,127,128,129,4096,65535,65536):
                data=bytes(range(256))*(n//256)+bytes(range(n%256))
                frame=struct.pack("<Q",n)+data
                truth=hashlib.sha256(data).digest()+hashlib.sha512(DOMAIN+n.to_bytes(8,"big")+data).digest()
                cases.append((frame,b"\xa5"*103,b"\xc7"*131264,0,truth+b"\xa5"*7))
            frame=cases[0][0]
            for raw,out,space,status in ((b"",103,131264,101),(frame+b"x",103,131264,101),
                                          (frame,95,131264,100),(frame,103,131263,100),
                                          (struct.pack("<Q",65537)+bytes(65537),103,131264,101)):
                cases.append((raw,b"\xa5"*out,b"\xc7"*space,status,b"\xa5"*out))
            native_cases = [("f0",(frame,out,space)) for frame,out,space,_,_ in cases]
            for case,expected in zip(native.call_many(native_cases,timeout=20),cases,strict=True):
                frame,old,space,status,out=expected
                case.require_returned()
                test.assertEqual((case.value,case.arguments[:2]),(status,[frame,out]))
                if status:
                    test.assertEqual(case.arguments[2],space)
            for case, wanted in CASES:
                original=run([binary,"--exact",ORIGINAL+case,"--nocapture","--test-threads=1"],
                             cwd=root,env=env,timeout=45)
                test.assertIn(b"1 passed; 0 failed",original.stdout)
                test.assertEqual(original.stderr,b"")
                actual=[tuple(map(int,line.split(b"HIA_SEALED_DIGEST ",1)[1].split()))
                        for line in original.stdout.splitlines() if b"HIA_SEALED_DIGEST " in line]
                test.assertEqual(actual,wanted)
            test.assertEqual(hashlib.sha256(native.library.read_bytes()).hexdigest(),native.artifact_sha256)
    return {"original_sealed_digest_positive_members_per_stock":3,
            "original_sealed_digest_rollback_members_per_stock":2,
            "native_sealed_digest_cases_per_stock":len(cases)}
