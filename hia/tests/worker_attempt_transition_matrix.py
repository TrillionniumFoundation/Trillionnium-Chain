"""Compare bounded native attempt transitions to the whole frozen original loop."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from hia.tests import worker_adapter_tx_receipt_probe as original
from hia.tests.native_support import NativeModule

LEAF = Path(__file__).with_name("rust_worker_adapter_attempt_matrix.rs")
SOURCE = original.SOURCE.with_name("adapter_attempt_transition.hepta")
TEST = "hia_worker_original_transaction_attempt_matrix"
OUT, SCRATCH = b"\xa5" * 13, b"\xc7" * 17


def compile_original(root):
    main, _, tests = original.prepare(root)
    edited = main.encode() + LEAF.read_bytes()
    (root / original.MAIN).write_bytes(edited)
    binary = original.compile_worker(root)
    return binary, edited, tests


def oracle(binary, root):
    got = subprocess.run([binary, "--exact", TEST, "--nocapture", "--test-threads=1"],
                         cwd=root, capture_output=True, timeout=15,
                         env={k:v for k,v in os.environ.items() if k!="TRNM_TEST_CAPTURE_TX_RECEIPT"})
    if (got.returncode or got.stderr or len(got.stdout) > 512 * 1024
            or b"running 1 test" not in got.stdout or b"1 passed; 0 failed" not in got.stdout
            or got.stdout.count(b"HIA_WORKER_ATTEMPT_COLLECTION_ERR") != 1):
        raise ValueError((got.stdout + got.stderr)[-3000:].decode(errors="replace"))
    rows = [
        tuple(bytes.fromhex(word.decode()) for word in line.split(b"HIA_WORKER_ATTEMPT_MATRIX ", 1)[1].split())
        for line in got.stdout.splitlines() if b"HIA_WORKER_ATTEMPT_MATRIX " in line
    ]
    if len(rows) != 1620 or len({frame for frame,_ in rows}) != 1440 or any((len(frame),len(decision)) != (23,10) for frame,decision in rows):
        raise ValueError("incomplete exact original Worker attempt corpus")
    return rows


def check(native, rows):
    # Two stock engines must reproduce immutable input and unchanged output tail;
    # scratch is never touched by this pure transition.
    by_status = {x[1][0] for x in rows}
    if by_status != {0, 1, 2, 3}:
        raise ValueError("old Worker decisions did not exercise all classes")
    for offset in range(0, len(rows), 128):
        batch = rows[offset:offset+128]
        answers = native.call_many([("f0", (frame,OUT,SCRATCH)) for frame,_ in batch],timeout=15)
        for (frame,decision), result in zip(batch,answers,strict=True):
            result.require_returned()
            if (result.value,result.arguments) != (0,[frame,decision+OUT[10:],SCRATCH]):
                raise ValueError("stock diverged from exact Worker decision: "+frame.hex())
    frame = rows[0][0]
    impossible = frame[:7]+(1).to_bytes(4,"little")+frame[11:]
    wrong = [(frame[:-1],OUT,1), (frame+b"\0",OUT,1), (b"\x02"+frame[1:],OUT,1),
             (frame[:1]+b"\x02"+frame[2:],OUT,1), (frame[:2]+b"\x02"+frame[3:],OUT,1),
             (impossible,OUT,1), (frame,OUT[:9],2)]
    for (raw,out,rc), result in zip(wrong,native.call_many(
            [("f0",(raw,out,SCRATCH)) for raw,out,_ in wrong],timeout=15),strict=True):
        result.require_returned()
        if (result.value,result.arguments)!=(rc,[raw,out,SCRATCH]):
            raise ValueError("invalid bounded Worker decision changed output")


def verify(binary, root):
    rows = oracle(binary,root)
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            check(native,rows)
            print(f"{stock} original_cases={len(rows)} original_collection_err=1 "
                  f"invalid_controls=7 image_sha256={native.artifact_sha256}",flush=True)


def main():
    with tempfile.TemporaryDirectory(prefix="worker-attempt-original-") as temp:
        root = Path(temp)
        binary,edited,tests = compile_original(root)
        sha = hashlib.sha256(binary.read_bytes()).hexdigest()
        verify(binary,root)
        if ((root / original.MAIN).read_bytes(), (root / original.TESTS).read_bytes()) != (edited,tests):
            raise ValueError("original matrix inputs changed")
        if hashlib.sha256(binary.read_bytes()).hexdigest() != sha:
            raise ValueError("original matrix image changed")
        print(f"original_overlay_binary_sha256={sha}",flush=True)


if __name__=="__main__":
    main()
