"""Bind the actual original published bundle to both held native sessions."""
import os
from pathlib import Path

from hia.platform.cell_sealed_reader_session import build as reader
from hia.platform.cell_sealed_verifier_stream import build as verifier
from hia.tests import sealed_member_finalize_probe as finalize
from hia.tests import sealed_member_rewind_probe as rewind
from hia.tests import sealed_member_write_probe as write
from hia.tests import sealed_reader_session_probe as old_reader
from hia.tests.test_da_cell_adoption_transition import run

RUST = Path(__file__).with_name("rust_da_cell_sealed_bundle_native_flow.rs")
PREFIX = "cell::residency::sealed_loader::tests::"
TEST = "hia_complete_bundle_keeps_same_sealed_members_through_parser_sessions"
EXTENTS = (81,32847,33)

PHASES = (
    b"HIA_SEALED_WRITE",b"HIA_COMPOSED_HELD",b"HIA_SEALED_FINALIZE",
    b"HIA_PHYSICAL_HELD_BLOCK",b"HIA_PHYSICAL_HELD_FINAL",b"HIA_SEALED_REWIND",
    b"HIA_COMPOSED_PUBLISHED",b"HIA_M09_CSR_DROP",b"HIA_M09_CSR_PARSER",
    b"HIA_COMPOSED_DISPOSED",b"HIA_COMPOSED_CANCEL_BEGIN",b"HIA_COMPOSED_UNPUBLISHED",
    b"HIA_COMPOSED_CANCEL_REAP",
)
(W,H,F,V,D,R,P,X,T,Z,C,U,Q) = PHASES


def instrument(raw):
    leaf = old_reader.RUST.read_bytes()
    if not raw.endswith(leaf):
        raise ValueError("changing original held tensor fixture layer order")
    return raw + b"\n" + RUST.read_bytes()


def events(raw):
    result = []
    for line in raw.splitlines():
        for tag in PHASES:
            if tag in line:
                values = tuple(map(int,line.split(tag,1)[1].split()))
                result.append((tag,values))
    return result


def validate(test, trace, enabled):
    iterator = iter(trace)
    take = lambda: next(iterator)

    def exact(tag, expected):
        test.assertEqual(take(),(tag,expected))

    def writes(n):
        seen = 0
        while seen < n:
            tag,(start,count,end) = take()
            test.assertEqual((tag,start,end),(W,seen,seen+count))
            test.assertTrue(0 < count <= 65536 and end <= n)
            seen = end

    received = []
    for index,n in enumerate(EXTENTS):
        if enabled:
            writes(n)
        tag,before = take()
        test.assertEqual((tag,len(before),before[:2]),(H,10,(index,0)))
        dev,ino = before[3:5]
        test.assertEqual(before[6],n)
        test.assertEqual(before[7],0)
        test.assertEqual(before[9],n)
        if enabled:
            exact(F,(n,))
            exact(V,(0,n))
            exact(D,(1,))
            exact(R,(dev,ino,n,0))
        tag,sealed = take()
        test.assertEqual((tag,len(sealed),sealed[:2]),(H,10,(index,1)))
        test.assertEqual(sealed[2:5],before[2:5])
        test.assertEqual(sealed[5:],(0o100400,n,0,47,0))
        received.append((sealed[2],dev,ino,n))
    test.assertEqual(len({entry[1:3] for entry in received}),3)
    for index,(original_fd,dev,ino,n) in enumerate(received):
        exact(P,(index,original_fd,dev,ino,n))
        if enabled and index<2:
            exact(X,(4,))
            exact(T,(index,n,(12,32772)[index],(69,75)[index]))
    exact(Z,(3,))
    exact(C,())
    if enabled:
        writes(81)
        exact(F,(81,))
        exact(V,(0,81))
        exact(D,(1,))
        tag,anchor = take()
        test.assertEqual((tag,len(anchor),anchor[2:]),(R,4,(81,0)))
    tag,unpublished = take()
    test.assertEqual((tag,len(unpublished),unpublished[-1]),(U,3,81))
    if enabled:
        test.assertEqual(unpublished,anchor[:3])
    exact(Q,(1,))
    test.assertIsNone(next(iterator,None))


def verify(test,root,binary):
    old_scope = ("TRNM_TEST_SEALED_","TRNM_TEST_PHY","TRNM_TEST_M09_CSR_","TRNM_TEST_VERIFIER_")
    env = {k:v for k,v in os.environ.items() if not k.startswith(old_scope)}
    cmd = [binary,"--exact",PREFIX+TEST,"--nocapture","--test-threads=1"]

    def observed(current):
        result=run(cmd,cwd=root,env=current,timeout=45)
        test.assertIn(b"1 passed; 0 failed",result.stdout)
        test.assertEqual(result.stderr,b"")
        return events(result.stdout)

    validate(test,observed(env),False)
    for stock in ("direct","selfhost"):
        exact = {
            write.KEY:(root/f"sealed-original-writer-{stock}.elf",write.IMAGE),
            finalize.KEY:(root/f"sealed-original-finalizer-{stock}.elf",finalize.IMAGE),
            rewind.KEY:(root/f"sealed-original-rewind-{stock}.elf",rewind.IMAGE),
            "TRNM_TEST_PHYSICAL_VERIFIER_IMAGE":
                (root/"held-verifier-syscall-images"/f"verifier-{stock}.elf",verifier.IMAGE),
            "TRNM_TEST_M09_CSR_IMAGE":
                (root/"held-reader-session-syscall-images"/f"reader-{stock}.elf",reader.IMAGE),
        }
        for path,pin in exact.values():
            test.assertEqual(verifier.digest(path.read_bytes()),pin)
        validate(test,observed({**env,**{key:str(path) for key,(path,_) in exact.items()}}),True)
        for path,pin in exact.values():
            test.assertEqual(verifier.digest(path.read_bytes()),pin)
    return {"original_native_composed_published_members_per_stock":3,
            "original_native_composed_actual_tensor_parser_outcomes_per_stock":4,
            "original_native_composed_closed_unpublished_on_cancel_per_stock":1}
