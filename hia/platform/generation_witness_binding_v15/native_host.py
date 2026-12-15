"""Observe actual v15 native bytes without importing original or compiler code."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    need(len(sys.argv) == 2, "One captured request path required")
    request = json.loads(Path(sys.argv[1]).read_bytes())
    image_path = Path(request["image"])
    image = image_path.read_bytes()
    need(sha(image) == request["sha256"], "Actual native image changed before capture")
    output = Path(request["output"])
    need(output.is_absolute() and output.resolve() == output and not output.exists(),
         "Fresh canonical native observation directory required")
    output.mkdir(mode=0o700)
    fd = os.memfd_create("generation-binding-v15-observer", os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
    with os.fdopen(fd, "w+b", closefd=True) as captured:
        captured.write(image)
        captured.flush()
        need(fcntl.fcntl(fd, fcntl.F_ADD_SEALS, 15) == 0, "Native capture sealing failed")
        need(fcntl.fcntl(fd, fcntl.F_GET_SEALS) == 15, "Native capture seals differ")
        library = ctypes.CDLL("/proc/self/fd/" + str(fd), mode=os.RTLD_NOW | os.RTLD_LOCAL)
        function = library.f0
        function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        function.restype = ctypes.c_uint64
        rows = []
        for index, case in enumerate(request["cases"]):
            raw = bytes.fromhex(case["request_hex"])
            need(len(raw) <= 16384, "Fixed qualification corpus input extent")
            guard = b"\xa5" * 32
            incoming = ctypes.create_string_buffer(raw + guard)
            outgoing = ctypes.create_string_buffer(b"\xa5" * (8192 + 32))
            scratch = ctypes.create_string_buffer(b"\xa5" * (131328 + 32))
            code = function(incoming, len(raw), outgoing, 8192, scratch, 131328)
            actual = outgoing.raw[:8192]
            row = {
                "case": case["case"], "op": case["op"], "full_return": code,
                "abi_status": code >> 32, "status": code & 0xFFFFFFFF,
                "input_unchanged": incoming.raw == raw + guard + b"\0",
                "output_guard": outgoing.raw[8192:] == guard + b"\0",
                "scratch_guard": scratch.raw[131328:] == guard + b"\0",
                "request_bytes": len(raw), "request_sha256": sha(raw),
                "output_bytes": len(actual), "output_sha256": sha(actual),
                "output_file": f"{index:02}.output.raw",
                "request_file": f"{index:02}.input.raw",
            }
            (output / row["request_file"]).write_bytes(raw)
            (output / row["output_file"]).write_bytes(actual)
            rows.append(row)
            need(code >> 32 == 0 and row["input_unchanged"] and row["output_guard"]
                 and row["scratch_guard"], "Actual native ABI or buffer guard failed")
        forbidden = sorted(name for name in sys.modules
                           if name == "hepta" or name.startswith(("hepta.", "hia.", "trnm_")))
        need(not forbidden, "Observer imported a business implementation or compiler")
        need(image_path.read_bytes() == image, "Actual native image changed during execution")
        result = {
            "schema": "trnm.generation-witness-binding-native-observation.v15",
            "status": "NATIVE_OBSERVED", "image_sha256": sha(image),
            "image_bytes": len(image), "sealed_memfd": True, "cases": rows,
            "host_business_modules_loaded": forbidden,
            "original_oracle_result_available": False,
        }
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
