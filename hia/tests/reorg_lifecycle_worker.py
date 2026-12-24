"""Private fixed-shape cooperator for the disposable original Node test."""
from pathlib import Path
import sys
import time

from hia.tests.native_support import NativeModule

EXTENT = 544
SOURCE = Path(__file__).resolve().parents[1] / "src/node/reorg_lifecycle_selection.hepta"


def main(backend, mode):
    if backend not in {"direct", "selfhost"} or mode not in {"ok", "wrong", "eof", "timeout"}:
        raise ValueError("Unexpected disposable reorg worker controls")
    with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as module:
        if module.receipt["chain_migration"]["backend"] != backend:
            raise ValueError("Unbound reorg backend")
        out = sys.stdout.buffer
        out.write(b"RCR0")
        out.flush()
        wire = sys.stdin.buffer.read(EXTENT + 1)
        if len(wire) != EXTENT or wire[:4] != b"RCL1":
            raise ValueError("Invalid fixed-size original lifecycle row")
        args = (wire, b"output guard", b"work guard")
        call = module.call("f0", args)
        call.require_returned()
        if call.value != 0 or call.arguments != list(args):
            raise ValueError("The actual paired HIA row failed on the valid original state")
        if mode == "timeout":
            time.sleep(12)
            raise RuntimeError("Timer control was not terminated")
        if mode == "eof":
            return
        # Mutate one echoed byte only after executing the genuine accepted
        # fixture. The owner must refuse foreign receipts before committing.
        echo = wire if mode == "ok" else wire[:-1] + bytes((wire[-1] ^ 1,))
        out.write(b"RCR1\x00" + echo)
        out.flush()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise ValueError("Backend and mode required")
    main(*sys.argv[1:])
