"""Build-only execution of the real native HIA carrier emitter."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys

MAGIC = b"WR16ELF!"


def main():
    request = json.load(sys.stdin)
    raw = Path(request["image"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != request["sha256"]:
        raise ValueError("Native emitter image differs")
    expected = request["object_bytes"]
    if type(expected) is not int or not 64 <= expected <= 65536:
        raise ValueError("Bounded emitter object extent required")
    captured = os.memfd_create("generation-witness-request-v16-emitter", os.MFD_ALLOW_SEALING)
    position = 0
    while position < len(raw):
        written = os.write(captured, raw[position:])
        if written <= 0:
            raise OSError("Short emitter image capture")
        position += written
    fcntl.fcntl(captured, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
    # Keep the sealed descriptor live for the whole image/entry lifetime.
    image = ctypes.CDLL("/proc/self/fd/" + str(captured))
    entry = image.f0
    entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    entry.restype = ctypes.c_uint64
    incoming = ctypes.create_string_buffer(MAGIC)
    capacity = expected + 8
    outgoing = ctypes.create_string_buffer(b"\xa5" * (capacity + 32), capacity + 32)
    work = ctypes.create_string_buffer(1)
    code = entry(incoming, len(MAGIC), outgoing, capacity, work, 0)
    if code != 0 or incoming.raw != MAGIC + b"\0":
        raise ValueError("Native HIA emitter failed or changed its input")
    emitted = outgoing.raw
    size = int.from_bytes(emitted[:8], "little")
    if size != expected or emitted[capacity:] != b"\xa5" * 32:
        raise ValueError("Native HIA emission extent or output guard differs")
    result = emitted[8:8 + size]
    if not result.startswith(b"\x7fELF\x02\x01"):
        raise ValueError("Native HIA emitter did not produce ELF64")
    loaded = [name for name in sys.modules if name.startswith("hepta")]
    if loaded:
        raise ValueError("Host compiler loaded in the native execution host")
    with Path(request["output"]).open("xb") as stream:
        stream.write(result)
    print(json.dumps({
        "status": "PASS", "object_bytes": size,
        "object_sha256": hashlib.sha256(result).hexdigest(),
        "emitter_image_sha256": request["sha256"], "full_return": code,
        "input_and_output_guards": True, "host_compiler_modules_loaded": loaded,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
