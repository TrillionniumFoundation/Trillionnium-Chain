"""No new provider op, SQL or bytes: fixed private 64-row held-fold carrier."""
import ctypes
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import resource
import struct
import sys

spec = spec_from_file_location("history_cte_64",
                               Path(__file__).with_name("fixture_host_64.py"))
base = module_from_spec(spec)
spec.loader.exec_module(base)


def drive(reader, provider, mode, *, fixture_dispatch=None):
    transport = base.fixture.transport
    ptr, u64 = ctypes.c_void_p, ctypes.c_uint64
    step = transport.bind(reader, "f0", u64, ptr, u64, ptr, u64, ptr, u64)
    make = transport.bind(provider, "trnm_task_provider_new", ptr)
    free = transport.bind(provider, "trnm_task_provider_free", None, ptr)
    reset = transport.bind(provider, "trnm_task_provider_reset", u64, ptr)
    fetch = transport.bind(provider, "trnm_task_provider", u64, ptr, u64, ptr, u64, ptr, u64)
    state = ctypes.create_string_buffer(65536)
    response = ctypes.create_string_buffer(128)
    addr = ctypes.addressof(state)
    owner = make()
    if not owner:
        raise MemoryError("Mechanical provider allocation")
    raw = struct.pack("<Q", mode)
    log, statements = [], []
    try:
        for turn in range(832):
            arg = ctypes.create_string_buffer(raw)
            status = step(arg, len(raw), state, len(state), None, 0)
            phase, op, size, published = struct.unpack_from("<4Q", state)
            if status != 198:
                if status == 0:
                    if not 72 <= published <= 584 or phase != 7:
                        raise ValueError("Unexpected private fold publication")
                elif status not in (40, 100) or published or (status == 40 and phase != 11):
                    raise ValueError("Unexpected private fold refusal")
                released = reset(owner)
                if status in (0, 40) and released:
                    raise ValueError("Native close must leave no retained provider resources")
                result = ctypes.string_at(addr + 4096, published).hex() if not status else None
                return dict(status=status, released=released, log=log, sql=statements,
                            result=result)
            if published or op not in (2, 3, 5, 6, 7, 8, 9, 13) or not 8 <= size <= 1340:
                raise ValueError("Outside the existing 64-row provider profile")
            if op == 2:
                opening = ctypes.string_at(addr + 256, size)
                if turn or opening != struct.pack("<QQ", 6, 8) + b":memory:":
                    raise ValueError("Only the fixed private in-memory database may open")
            if op == 5:
                pin = sha256(ctypes.string_at(addr + 272, size - 16)).hexdigest()
                if len(statements) >= len(base.SQL) or pin != base.SQL[len(statements)]:
                    raise ValueError("Outside the six existing SQL literals")
                statements.append(pin)
            if fixture_dispatch is None:
                length = fetch(owner, op, addr + 256, size, response, len(response))
            else:
                # The isolated file witness replaces only the verified synthetic
                # open target; it cannot supply SQL or a successful reply.
                request = ctypes.string_at(addr + 256, size)
                length = fixture_dispatch(owner, fetch, phase, op, request, response)
            if not 24 <= length <= len(response):
                raise ValueError("Unrecognized mechanical provider response")
            raw = ctypes.string_at(response, length)
            log.append([phase, op, length, struct.unpack_from("<Q", raw)[0]])
        raise ValueError("Bounded held history fold did not finish")
    finally:
        free(owner)


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    msg = json.load(sys.stdin)
    if set(msg) != {"reader", "provider", "mode"} or type(msg["mode"]) is not int or not 0 <= msg["mode"] <= 3:
        raise ValueError("Only fixed 64-row fixture modes are supported")
    transport = base.fixture.transport
    with (transport.sealed_library(*msg["reader"]) as reader,
          transport.sealed_library(*msg["provider"]) as provider):
        print(json.dumps(drive(reader, provider, msg["mode"])))


if __name__ == "__main__":
    main()
