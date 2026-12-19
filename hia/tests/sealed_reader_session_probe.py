"""Frozen actual original parser, private held reader cursor and cleanup."""
import os
from pathlib import Path

from hia.platform.cell_sealed_reader_session import build
from hia.tests import sealed_parser_on_demand_probe as demand
from hia.tests import sealed_member_rewind_probe as rewind
from hia.tests.test_da_cell_adoption_transition import run

RUST = Path(__file__).with_name("rust_da_cell_sealed_reader_session.rs")
OBSERVE = b"        observe_hia_sealed_parser_session(&bundle, &root, &contract, index, &readback);\n"
PREFIX = "cell::residency::sealed_loader::tests::"
BASE = b"            tensor(ELEMENTS),\n"
PAD = b"            hia_test_large_header_tensor(tensor(ELEMENTS)),\n"


def instrument(raw):
    anchor = demand.DEMAND
    if raw.count(anchor) != 1 or raw.count(BASE) != 1:
        raise ValueError("changed exact frozen demanded-parser test")
    suffix = b"\n" + RUST.read_bytes()
    changed = raw.replace(anchor,anchor+OBSERVE).replace(BASE,PAD)+suffix
    if changed.removesuffix(suffix).replace(anchor+OBSERVE,anchor).replace(PAD,BASE) != raw:
        raise ValueError("held parser fixture projection is not reversible")
    return changed


def instrument_loader(raw):
    # The earlier CSC1 witness owns a smaller private 65,536B input wire.
    # Keep it exact for all old fixtures; omit only its observation (not
    # any original cap/admission) for the new separately pinned extent.
    before = rewind.OBSERVE_ONLY_IN_CSC1
    after = before.replace(
        b'var_os("TRNM_TEST_SEALED_REWIND_IMAGE").is_none() {',
        b'var_os("TRNM_TEST_SEALED_REWIND_IMAGE").is_none() && '
        b'!(std::env::var_os("TRNM_TEST_M09_CSR_LARGE_HEADER_ONLY").is_some() '
        b'&& declared.payload_bytes == 98317) {',
    )
    if raw.count(before) != 1 or before == after:
        raise ValueError("changed exact legacy observation guard")
    edited = raw.replace(before,after)
    if edited.replace(after,before) != raw:
        raise ValueError("large fixture overlay is not reversible")
    return edited


def verify(test,root,binary):
    images = build.build(root/"held-reader-session-syscall-images")
    env = {k:v for k,v in os.environ.items() if not k.startswith(("TRNM_TEST_M09_DEMAND_",
                                                                "TRNM_TEST_M09_CSR_"))}
    for image in images.values():
        for name,marker,records,dropped in (
            (demand.TEST,b"HIA_M09_CSR_PARSER ",[(0,81,12,69),(1,32847,32772,75)],[4,4]),
            ("hia_native_sealed_reader_sessions_have_independent_original_positions",
                b"HIA_M09_CSR_INDEPENDENT ",[(7,5,0)],[5]),
            ("hia_native_sealed_reader_returns_short_progress_for_original_large_header",
                b"HIA_M09_CSR_LARGE_HEADER ",[(98317,65536,1,0)],[]),
        ):
            ready = {**env,"TRNM_TEST_M09_CSR_IMAGE":str(image)}
            large = marker == b"HIA_M09_CSR_LARGE_HEADER "
            if large:
                ready["TRNM_TEST_M09_CSR_LARGE_HEADER_ONLY"] = "1"
            ran = run([binary,"--exact",PREFIX+name,"--nocapture","--test-threads=1"],
                      cwd=root,env=ready,timeout=45)
            test.assertIn(b"1 passed; 0 failed",ran.stdout)
            test.assertEqual(ran.stderr,b"")
            get = lambda token: [tuple(map(int,r.split(token,1)[1].split()))
                                 for r in ran.stdout.splitlines() if token in r]
            test.assertEqual(get(marker),records)
            test.assertEqual(get(b"HIA_M09_CSR_PARTIAL "),[(65537,65536,65536)] if large else [])
            test.assertEqual(get(b"HIA_M09_CSR_DROP "),[(n,) for n in dropped])
        test.assertEqual(build.digest(image.read_bytes()),build.IMAGE)
    return {"physical_persistent_sealed_reader_parser_cases_per_emitter":5,
            "physical_persistent_sealed_reader_large_header_per_emitter":1,
            "physical_persistent_sealed_reader_independent_cursor_operations_per_emitter":12,
            "physical_persistent_sealed_reader_graceful_drops_per_emitter":3,
            "physical_persistent_sealed_reader_elf_sha256":build.IMAGE}
