"""Actual direct+selfhost f0 against the original Cargo-built Rust function."""
import argparse
import ctypes
import hashlib
import json
import pathlib
import struct
import subprocess

PREFIX = bytes.fromhex("308207b2300b0609608648016503040312038207a100")
MAX = 1 << 20
OUT, WORK = 4096, 131328
A5 = bytes([0xA5])
DOMAIN = b"TRNM/PoN/PQKey/v1\0"


def raw(fill):
    return PREFIX + bytes([fill]) * 1952


def corpus():
    for pos in range(len(PREFIX)):
        for byte in range(256):
            base = bytearray(raw(19))
            base[pos] = byte
            yield bytes(base)
    for n in [0, 1, 21, 22, 23, 1952, 1973, 1974, 1975, 4096, MAX - 64]:
        yield (raw(0) + bytes(max(0, n - 1974)))[:n]
    for byte in range(256):
        yield raw(byte)


def descriptor(spki):
    return b"TRNMPQF1" + bytes(8) + struct.pack("<Q", len(spki)) + bytes(40) + spki


def backend(path):
    lib = ctypes.CDLL(str(path.resolve()))
    f = lib.f0
    f.restype = ctypes.c_uint32
    f.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
    return f


def call(f, desc, offset=16, out=OUT, work=WORK, invalid=False):
    i = ctypes.create_string_buffer(A5 * offset + desc + A5 * 16)
    o = ctypes.create_string_buffer(A5 * (offset + out + 16))
    w = ctypes.create_string_buffer(A5 * (offset + work + 16))
    before = i.raw
    status = f(ctypes.byref(i, offset), len(desc), ctypes.byref(o, offset), out,
               ctypes.byref(w, offset), work)
    assert i.raw == before
    assert o.raw[:offset] == w.raw[:offset] == A5 * offset
    assert o.raw[offset + out:] == w.raw[offset + work:] == A5 * 16 + b"\0"
    result = o.raw[offset:offset + out]
    scratch = w.raw[offset:offset + work]
    if invalid:
        assert status == 0xfffffffd, hex(status)
        assert result == A5 * out and scratch == A5 * work
        return "ABI_REFUSED"
    assert scratch == bytes(work)
    assert result[status:] == A5 * (out - status)
    if status == 56:
        assert struct.unpack("<QQQ", result[:24]) == (0, 32, 0)
        return "OK " + result[24:56].hex()
    assert status == 24 and struct.unpack("<QQQ", result[:24]) == (10, 0, 0)
    return "ERR PublicKeyDer"


def abi_controls():
    desc = descriptor(raw(19))
    for pos, val in [(0, 0), (8, 7), (9, 1), (16, 0), (24, 1), (63, 1)]:
        test = bytearray(desc)
        test[pos] = val
        yield bytes(test), OUT, WORK
    yield desc[:63], OUT, WORK
    yield desc + b"x", OUT, WORK
    yield desc, OUT - 1, WORK
    yield desc, OUT, WORK - 1


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "direct", "selfhost", "output"):
        ap.add_argument("--" + name, required=True, type=pathlib.Path)
    a = ap.parse_args()
    cases = list(corpus())
    run = subprocess.run([str(a.original.resolve())],
                         input="".join(x.hex() + "\n" for x in cases).encode(),
                         stdout=subprocess.PIPE, check=True)
    expected = run.stdout.decode("ascii").splitlines()
    assert len(expected) == len(cases)
    fns = {"direct": backend(a.direct), "selfhost": backend(a.selfhost)}
    report = {"schema": "trnm.hia.pq-public-spki-differential.v1",
              "corpus": len(cases), "backend_comparisons": {},
              "original_stdout_sha256": hashlib.sha256(run.stdout).hexdigest(),
              "original_stdout_bytes": len(run.stdout),
              "original_executable_sha256": sha(a.original),
              "shared_objects": {n: sha(getattr(a, n)) for n in fns}}
    for name, f in fns.items():
        accepted = rejected = 0
        for idx, (spki, rust) in enumerate(zip(cases, expected)):
            native = call(f, descriptor(spki), offset=16 + idx % 8)
            assert native == rust, (name, idx, native, rust)
            if rust.startswith("OK "):
                assert native == "OK " + hashlib.sha256(DOMAIN + spki).hexdigest()
                assert native != "OK " + hashlib.sha256(spki).hexdigest()
                accepted += 1
            else:
                rejected += 1
        controls = list(abi_controls())
        for desc, out, work in controls:
            call(f, desc, out=out, work=work, invalid=True)
        report["backend_comparisons"][name] = {
            "matched": len(cases), "accepted": accepted, "rejected": rejected,
            "abi_refusals": len(controls), "alignment_residues": 8,
            "input_guard_output_tail_scratch_readback": True}
    report["cryptographic_authority_qualified"] = False
    a.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
