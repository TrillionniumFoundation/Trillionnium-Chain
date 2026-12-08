"""One-use native child for the private live publication transaction test."""
import sys

from hia.tests.test_node_history_reorg_publication_events import SOURCE
from hia.tests.native_support import NativeModule


def main(backend):
    if backend not in ("direct", "selfhost"):
        raise ValueError("unexpected backend")
    with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
        if native.receipt["chain_migration"]["backend"] != backend:
            raise ValueError("unbound backend")
        out = sys.stdout.buffer
        out.write(b"PRE0")
        out.flush()
        wire = sys.stdin.buffer.read(6147)
        if len(wire) < 2 or wire[0] != wire[1] or wire[0] not in (3, 5) or len(wire) != 2 + 96 * wire[0]:
            raise ValueError("unexpected real publication frame")
        args = (wire, b"output sentinel", b"scratch sentinel")
        result = native.call("f0", args)
        result.require_returned()
        if result.value not in (0, 1) or result.arguments != list(args):
            raise ValueError("unexpected native publication result")
        out.write(b"PRE1" + bytes([result.value]) + wire)
        out.flush()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise ValueError("backend required")
    main(sys.argv[1])
