"""Test-only bounded process side of the original-owner HIA fence."""
import json
from hashlib import sha256
import sys
import time
import resource

from hia.tests.native_support import NativeModule
from hia.tests import test_node_history_native_delta_row as retained
from hia.tests import test_node_history_persistent_state_merge_head as writer

LIMIT = 65536
PAD, SCRATCH = writer.PAD, writer.SCRATCH


def read_message():
    raw = sys.stdin.buffer.readline(LIMIT + 1)
    if not raw.endswith(b"\n") or len(raw) > LIMIT:
        raise ValueError("Missing bounded owner request")
    return json.loads(raw)

def serve(backend):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with (NativeModule(writer.SOURCE, backend=backend, byte_exports=("f0",)) as w,
          NativeModule(retained.SOURCE, backend=backend, byte_exports=("f0",)) as r):
        sealed = tuple((m.artifact_sha256, sha256(m.source.read_bytes()).hexdigest()) for m in (w, r))
        for m in (w, r):
            if m.exports != {"f0"} or m.receipt["chain_migration"]["backend"] != backend:
                raise ValueError("Unbound native owner worker")
        pair = sha256(bytes.fromhex("".join(elf + source for elf, source in sealed))).hexdigest()
        print(json.dumps({"pair": pair, "artifacts_and_sources": sealed, "libraries": [str(w.library), str(r.library)]}), flush=True)
        # Read only an inherited pipe; no database path or handle.
        req = read_message()
        mode = req["mode"]
        if req["pair"] != pair or mode not in {"ok", "wrong", "missing", "timeout"}:
            raise ValueError("Wrong owner exchange identity")
        groups = (req["heads"], req["rows"])
        if any(not 0 < len(group) <= 32 for group in groups):
            raise ValueError("Invalid owner batch extent")
        answers = []
        for module, (elf, source), frames in zip((w, r), sealed, groups, strict=True):
            if (sha256(module.library.read_bytes()).hexdigest() != elf
                    or sha256(module.source.read_bytes()).hexdigest() != source):
                raise ValueError("Owner worker image/source changed")
            calls = module.call_many([("f0", (bytes(frame), PAD, SCRATCH)) for frame in frames], timeout=2)
            output = []
            for call in calls:
                call.require_returned()
                output.append([call.value, *map(list, call.arguments)])
            answers.append(output)
        if mode == "missing":
            return
        if mode == "timeout":
            time.sleep(3.25)
            return
        if mode == "wrong":
            answers[1][-1][0] ^= 1
        payload = json.dumps({"pair": pair, "packet": req["packet"], "mode": mode, "answers": answers},
                             separators=(",", ":")).encode() + b"\n"
        if len(payload) > LIMIT:
            raise ValueError("Owner response exceeds bounded frame")
        sys.stdout.buffer.write(payload)
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    serve(*sys.argv[1:])
