"""Actual unchanged held loader caller, with a socket-free pinned native verifier."""
from pathlib import Path
import os

from hia.platform.cell_sealed_verifier_stream import build
from hia.tests import sealed_member_digest_probe as original
from hia.tests.test_da_cell_adoption_transition import run

RUST = Path(__file__).with_name("rust_da_cell_sealed_verifier_stream.rs")
ANCHOR = b'    if std::env::var_os("TRNM_TEST_SEALED_DIGEST_IMAGE").is_some()\n'
INJECT = b'''    if let Some(image) = std::env::var_os("TRNM_TEST_PHYSICAL_VERIFIER_IMAGE") {
        return hia_physical_verify_sealed(file, declared, deadline, cancelled, image, false);
    }
'''


def instrument(raw):
    if raw.count(ANCHOR) != 1:
        raise ValueError("changed exact original test dispatch")
    changed = raw.replace(ANCHOR, INJECT+ANCHOR)
    if changed.replace(INJECT+ANCHOR,ANCHOR) != raw:
        raise ValueError("original verifier is not byte-exact outside the test substitution")
    return changed + b"\n" + RUST.read_bytes()


def verify(test,root,binary):
    controls = (("hia_original_physical_verification_keeps_held_member",
                 [(0,65536),(65536,65536),(131072,1)]*2+[(0,65536)], [3,3], [1]),
                ("tests::complete_bundle_binds_declaration_and_real_kernel_seals",
                 [(0,81),(0,32847),(0,33)], [1,1,1], []),
                ("tests::copied_byte_corruption_is_rejected_by_postseal_full_hash_without_partial_bundle",
                 [(0,81),(0,32847)], [1,1], []))
    stem = original.ORIGINAL.removesuffix("tests::")
    env = {key:value for key,value in os.environ.items() if not key.startswith((
        "TRNM_TEST_PHYSICAL_VERIFIER_", "TRNM_TEST_SEALED_STREAM_", "TRNM_TEST_SEALED_DIGEST_"))}
    images = build.build(root/"held-verifier-syscall-images")
    for image in images.values():
        for case, blocks, finals, reaps in controls:
            result = run([binary,"--exact",stem+case,"--nocapture","--test-threads=1"],
                         cwd=root,env={**env,"TRNM_TEST_PHYSICAL_VERIFIER_IMAGE":str(image)},timeout=45)
            test.assertIn(b"1 passed; 0 failed",result.stdout)
            test.assertEqual(result.stderr,b"")
            def records(tag):
                return [tuple(map(int,line.split(tag,1)[1].split()))
                        for line in result.stdout.splitlines() if tag in line]
            test.assertEqual(records(b"HIA_PHYSICAL_HELD_BLOCK "),blocks)
            test.assertEqual(records(b"HIA_PHYSICAL_HELD_FINAL "),[(n,) for n in finals])
            test.assertEqual(records(b"HIA_PHYSICAL_HELD_REAP "),[(n,) for n in reaps])
            if case.startswith("hia_"):
                test.assertIn(b"HIA_PHYSICAL_HELD_DESCRIPTOR 131073 0 ",result.stdout)
        test.assertEqual(build.digest(image.read_bytes()),build.IMAGE)
    return {"original_native_physical_sealed_verifier_cases_per_emitter":len(controls),
            "original_native_physical_sealed_verifier_blocks_per_emitter":12,
            "original_native_physical_sealed_verifier_cancel_reaps_per_emitter":1,
            "native_physical_sealed_verifier_elf_sha256":build.IMAGE}
