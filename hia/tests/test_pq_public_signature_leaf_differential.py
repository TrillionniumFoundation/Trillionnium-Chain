"""Actual native PQ public verifier against unchanged Rust pq_auth reference."""
import argparse
from collections import Counter
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
VECTORS = ROOT / "trillionnium/crates/trnm-crypto-primitives/tests/fixtures/wycheproof/mldsa_65_verify_test.json"
VECTOR_SHA = "1ca235f61928421a173a171780beb00264ae9155dc33c52a11e1766cc7979034"
A5 = b"\xa5"
OUT, WORK = 64, 32768
REFUSED = 0xfffffffd


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rust(exe, cases):
    raw = b"".join((json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode() for x in cases)
    run = subprocess.run([str(exe.resolve())], input=raw, stdout=subprocess.PIPE, check=True)
    return [json.loads(line) for line in run.stdout.splitlines()], sha(raw), sha(run.stdout), len(run.stdout)


def case(pk, signature, message, context=b""):
    return dict(op="verify", pk=pk.hex(), signature=signature.hex(), message=message.hex(), context=context.hex())


def body(c):
    return tuple(bytes.fromhex(c[k]) for k in ("pk", "signature", "message", "context"))


def change(raw, index):
    return raw[:index] + bytes([raw[index] ^ 1]) + raw[index + 1:]


def descriptor(c):
    pk, sig, msg, ctx = body(c)
    return b"TRNMPQV1" + bytes(8) + struct.pack("<4Q", len(pk), len(sig), len(msg), len(ctx)) + bytes(16) + pk + sig + ctx + msg


def bind(path):
    f = ctypes.CDLL(str(path.resolve())).f0
    f.restype = ctypes.c_uint32
    f.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
    return f


def native(f, desc, offset=16, out=OUT, work=WORK, invalid=False, preflight=False):
    i = ctypes.create_string_buffer(A5 * offset + desc + A5 * 16)
    o = ctypes.create_string_buffer(A5 * (offset + out + 16))
    w = ctypes.create_string_buffer(A5 * (offset + work + 16))
    before = i.raw
    start = time.perf_counter_ns()
    r = f(ctypes.byref(i, offset), len(desc), ctypes.byref(o, offset), out, ctypes.byref(w, offset), work)
    elapsed = time.perf_counter_ns() - start
    assert i.raw == before
    assert o.raw[:offset] == w.raw[:offset] == A5 * offset
    assert o.raw[offset + out:] == w.raw[offset + work:] == A5 * 16 + b"\0"
    output, scratch = o.raw[offset:offset + out], w.raw[offset:offset + work]
    if invalid:
        assert r == REFUSED and output == A5 * out and scratch == A5 * work
        return None, elapsed
    assert r == 24 and output[24:] == A5 * (out - 24)
    code, a, b = struct.unpack("<3Q", output[:24])
    assert a == b == 0
    assert scratch == (A5 * work if preflight else bytes(work))
    return code, elapsed


def timing(values):
    values = sorted(values)
    return {"n": len(values), "min_ns": values[0], "median_ns": values[len(values)//2], "max_ns": values[-1]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "direct", "selfhost", "output"):
        ap.add_argument("--" + name, type=Path, required=True)
    a = ap.parse_args()
    vector_bytes = VECTORS.read_bytes()
    assert sha(vector_bytes) == VECTOR_SHA
    vectors = json.loads(vector_bytes)
    assert vectors["numberOfTests"] == 210
    items, labels, independent = [], [], {}
    def add(c, label, expected=None):
        if expected is not None:
            independent[len(items)] = expected
        items.append(c)
        labels.append(label)
    for group in vectors["testGroups"]:
        pk = bytes.fromhex(group["publicKeyDer"])[22:]
        for test in group["tests"]:
            sig, msg, ctx = (bytes.fromhex(test.get(k, "")) for k in ("sig", "msg", "ctx"))
            valid = test["result"] == "valid"
            add(case(pk, sig, msg, ctx), "wycheproof_context", valid)
            add(case(pk, sig, msg), "wycheproof_empty_context", valid and not ctx)
    message = b"TRNM/Independent/PublicVerifier/v1\0abc"
    messages = [b"", message, b"x", bytes(range(251))*261 + bytes(25), bytes(65536)]
    seeds = [0, 7, 42, 127, 255]
    sign = [{"op": "seed", "seed": (bytes([seed])*32).hex(), "message": m.hex()}
            for seed, m in zip(seeds, messages)]
    generated, _, generated_sha, _ = rust(a.original, sign)
    for m, result in zip(messages, generated):
        assert result["code"] == 0
        add(case(bytes.fromhex(result["spki"])[22:], bytes.fromhex(result["signature"]), m), "original_generated", True)
    result = generated[1]
    pk = bytes.fromhex(result["spki"])[22:]
    sig = bytes.fromhex(result["signature"])
    for i in range(len(sig)):
        add(case(pk, change(sig, i), message), "signature_each_byte", False)
    for i in range(len(pk)):
        add(case(change(pk, i), sig, message), "public_key_each_byte", False)
    for i in range(len(message)):
        add(case(pk, sig, change(message, i)), "message_each_byte", False)
    for ctx in (b"x", bytes(255), bytes(256)):
        add(case(pk, sig, message, ctx), "context_boundary", False)
    for n in (0, 1, 1951, 1952, 1953):
        for c in (0, 256):
            for ml in (0, 65537):
                for sl in (3308, 3309, 3310):
                    add(case((pk + bytes(1))[:n], (sig + bytes(1))[:sl], bytes(ml), bytes(c)), "error_precedence", False)
    expected, input_sha, rust_sha, rust_bytes = rust(a.original, items)
    assert len(expected) == len(items)
    for index, valid in independent.items():
        assert (expected[index]["code"] == 0) == valid, (index, labels[index], expected[index])
    exemplar = descriptor(case(pk, sig, message))
    invalid = [change(exemplar, pos) for pos in (0, 8, 16, 24, 32, 40, 48, 56)]
    invalid += [exemplar[:63], exemplar+b"x"]
    report = {"schema":"trnm.pq.public-verification-leaf.differential.v1",
              "vector_sha256":VECTOR_SHA, "counts":dict(Counter(labels)),
              "cases":len(items), "original_input_sha256":input_sha,
              "original_output_sha256":rust_sha, "original_output_bytes":rust_bytes,
              "original_generated_output_sha256":generated_sha,
              "original_executable_sha256":sha(a.original.read_bytes()),
              "backends":{}, "production_activation":False,
              "full_cryptography_gate_qualified":False}
    for name in ("direct", "selfhost"):
        path = getattr(a, name)
        f = bind(path)
        perf = []
        histogram = Counter()
        for index, (item, want) in enumerate(zip(items, expected)):
            pk0, s0, m0, c0 = body(item)
            preflight = len(pk0)!=1952 or len(c0)>255 or len(m0)>65536 or len(s0)!=3309
            code, elapsed = native(f, descriptor(item), 16+index%8, preflight=preflight)
            assert code == want["code"], (name,index,labels[index],code,want)
            histogram[str(code)] += 1
            if code==0:
                perf.append(elapsed)
        for desc in invalid:
            native(f,desc,invalid=True)
        native(f,exemplar,out=23,invalid=True)
        native(f,exemplar,work=32767,invalid=True)
        report["backends"][name] = {"matched":len(items), "codes":dict(histogram),
                                      "malformed_abi":len(invalid)+2, "alignment_residues":8,
                                      "guard_scratch_output_checked":True,
                                      "artifact_sha256":sha(path.read_bytes()),
                                      "accepted_public_observation_wall_time":timing(perf)}
    a.output.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True))


if __name__ == "__main__":
    main()
