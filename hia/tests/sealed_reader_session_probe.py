"""Frozen actual original parser, private held reader cursor and cleanup."""
import os
from pathlib import Path

from hia.platform.cell_sealed_reader_session import build
from hia.tests import sealed_parser_on_demand_probe as demand
from hia.tests.test_da_cell_adoption_transition import run

RUST = Path(__file__).with_name("rust_da_cell_sealed_reader_session.rs")
OBSERVE = b"        observe_hia_sealed_parser_session(&bundle, &root, &contract, index, &readback);\n"
PREFIX = "cell::residency::sealed_loader::tests::"


def instrument(raw):
    anchor = demand.DEMAND
    if raw.count(anchor) != 1:
        raise ValueError("changed exact frozen demanded-parser test")
    suffix = b"\n" + RUST.read_bytes()
    changed = raw.replace(anchor,anchor+OBSERVE)+suffix
    if changed.removesuffix(suffix).replace(anchor+OBSERVE,anchor) != raw:
        raise ValueError("held parser fixture projection is not reversible")
    return changed


def verify(test,root,binary):
    images = build.build(root/"held-reader-session-syscall-images")
    env = {k:v for k,v in os.environ.items() if not k.startswith(("TRNM_TEST_M09_DEMAND_",
                                                                "TRNM_TEST_M09_CSR_"))}
    for image in images.values():
        for name,marker,records,dropped in (
            (demand.TEST,b"HIA_M09_CSR_PARSER ",[(0,81,12,69),(1,32847,32772,75)],[4,4]),
            ("hia_native_sealed_reader_sessions_have_independent_original_positions",
                b"HIA_M09_CSR_INDEPENDENT ",[(7,5,0)],[5]),
        ):
            ran = run([binary,"--exact",PREFIX+name,"--nocapture","--test-threads=1"],
                      cwd=root,env={**env,"TRNM_TEST_M09_CSR_IMAGE":str(image)},timeout=45)
            test.assertIn(b"1 passed; 0 failed",ran.stdout)
            test.assertEqual(ran.stderr,b"")
            get = lambda token: [tuple(map(int,r.split(token,1)[1].split()))
                                 for r in ran.stdout.splitlines() if token in r]
            test.assertEqual(get(marker),records)
            test.assertEqual(get(b"HIA_M09_CSR_DROP "),[(n,) for n in dropped])
        test.assertEqual(build.digest(image.read_bytes()),build.IMAGE)
    return {"physical_persistent_sealed_reader_parser_cases_per_emitter":4,
            "physical_persistent_sealed_reader_independent_cursor_operations_per_emitter":12,
            "physical_persistent_sealed_reader_graceful_drops_per_emitter":3,
            "physical_persistent_sealed_reader_elf_sha256":build.IMAGE}
