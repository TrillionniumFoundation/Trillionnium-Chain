"""Execute an actual compiled HIA emitter in a separate, sealed-image process."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

request = json.load(sys.stdin)
raw = Path(request["image"]).read_bytes()
if hashlib.sha256(raw).hexdigest() != request["sha256"]:
    raise ValueError("Emitter image identity differs")
held = os.memfd_create("pq-prepared-v2-emitter", os.MFD_ALLOW_SEALING)
try:
    with os.fdopen(os.dup(held), "wb") as stream:
        stream.write(raw)
    fcntl.fcntl(held, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
    library = ctypes.CDLL("/proc/self/fd/" + str(held))
finally:
    os.close(held)
entry = getattr(library, request["symbol"])
entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
entry.restype = ctypes.c_uint64
incoming = ctypes.create_string_buffer(request["tag"].encode())
outgoing = ctypes.create_string_buffer(1 << 20)
work = ctypes.create_string_buffer(1)
code = entry(incoming, 8, outgoing, len(outgoing), work, 0)
if code:
    raise ValueError("Actual HIA emitter refused: " + str(code))
size = int.from_bytes(outgoing.raw[:8], "little")
if not 0 < size <= len(outgoing) - 8:
    raise ValueError("Emitted extent differs")
result = outgoing.raw[8:8 + size]
if not result.startswith(b"\x7fELF\x02\x01"):
    raise ValueError("Emitter did not produce ELF64")
with Path(request["output"]).open("xb") as stream:
    stream.write(result)
print(json.dumps({"status": "EMITTED", "bytes": size,
                  "sha256": hashlib.sha256(result).hexdigest(),
                  "host_compiler_modules_loaded": [name for name in sys.modules if name.startswith("hepta")]},
                 sort_keys=True))
