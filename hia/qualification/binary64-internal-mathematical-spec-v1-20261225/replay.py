"""Finite numerical specification differential for eight internal binary64 helpers.

This is a mathematical reference, not an original Rust oracle or an ABI/f0 test.
Public domain: hia/src/math/README.md. Internal encoded parameters are explicitly
derived from the unchanged helper callers; out-of-domain values are not assigned
floating semantics. Refusal coverage here is valid()'s value-domain predicate,
not allocation, descriptor, parser or public f0 protocol qualification.
"""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import argparse
import hashlib
import json
import random
import subprocess
import sys

MASK = (1 << 64) - 1
SIGN = 1 << 63
FRACTION = (1 << 52) - 1
HIDDEN = 1 << 52
INF = 0x7ff0000000000000
SOURCE_COMMIT = "a3933ffdcace0a35006150ecd823acf4f1070801"
PINS = {
    "hia/src/math/binary64.hepta": "41c31d06178483a4181f07b95426b88b6dc3b43d",
    "hia/src/math/README.md": "e0789d73eff5e1ecd4d887bd63cfea4215825936",
    "hia/tests/test_binary64.py": "6c53d5700fcead1cd0a4fa10e8b8873f7cb2aa4a",
    "hia/tests/native_support.py": "bcb626e1705c99db0ce98c0f19d1cb9fb0b158e0",
    "hia/tools/toolchain.py": "fcb35ce207397b5b0bf78dec5ba8b2a38a3424e8",
    "hia/components.json": "c90fc158da92ac97bf57b749a66a949882e62005",
    "hia/toolchain.lock.json": "72455394a26b79b134218b1f3a6d010ac9f7c0f6",
}
DOMAIN = {
    "valid": "all u64 encodings; +finite including zero and -0 admitted only",
    "jam": "u64 value and shift; quotient with discarded-remainder sticky bit",
    "mantissa": "admitted nonzero finite; normalized 53-bit integer",
    "exponent": "admitted nonzero finite; normalized exponent encoded with bias 5119",
    "product_low": "all u64 pairs, exact unsigned product modulo 2^64",
    "product_high": "all u64 pairs, exact unsigned product divided by 2^64",
    "pack": "sign 0 or 2^63, normalized 2^55<=S<2^56, reachable encoded exponent 2971..7217; RN-even of S*2^(E-5174)",
    "ratio": "u64 numerator, strictly positive u64 denominator; independently round each operand to binary64, then RN-even of their exact quotient",
    "outside": "malformed pack, negative/nonfinite decoders, zero divisor, full signed IEEE, public f0 and physical ARM64 not qualified",
}
def sha(data):
    return hashlib.sha256(data).hexdigest()

def encoding(obj):
    return (json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n").encode()

def scale(n, exponent):
    return Fraction(n << exponent, 1) if exponent >= 0 else Fraction(n, 1 << -exponent)

def nearest(x):
    q, r = divmod(x.numerator, x.denominator)
    return q + int(2*r > x.denominator or (2*r == x.denominator and q % 2 == 1))

def ieee_positive(x):
    """Exact rational -> positive binary64; nearest, ties even, no hardware float."""
    assert x >= 0
    if not x:
        return 0
    e = x.numerator.bit_length() - x.denominator.bit_length()
    if x < scale(1, e):
        e -= 1
    if e < -1022:
        return nearest(x * scale(1, 1074))
    if e > 1023:
        return INF
    m = nearest(x * scale(1, 52-e))
    if m == 1 << 53:
        m //= 2
        e += 1
    return INF if e > 1023 else (e + 1023) * HIDDEN + (m-HIDDEN)

def decode_positive(bits):
    exp, f = divmod(bits, HIDDEN)
    assert 0 <= exp < 2047
    return scale(f, -1074) if exp == 0 else scale(HIDDEN + f, exp - 1075)

def validity(word):
    return int(word <= INF-1 or word == SIGN)

def jam(word, shift):
    # For d>=64 the exact quotient is zero and the remainder is word;
    # this bound avoids allocating an enormous 2**u64 exponent.
    q, r = (0, word) if shift >= 64 else divmod(word, 1 << shift)
    return q | int(r != 0)

def normalized(word):
    val = decode_positive(word)
    assert val > 0
    e = val.numerator.bit_length() - val.denominator.bit_length()
    if val < scale(1,e):
        e -= 1
    mantissa = val * scale(1,52-e)
    assert mantissa.denominator == 1 and HIDDEN <= mantissa < 2*HIDDEN
    return int(mantissa), e + 5119

def ratio(a,b):
    assert b > 0
    return ieee_positive(decode_positive(ieee_positive(Fraction(a))) /
                         decode_positive(ieee_positive(Fraction(b))))

def near(p, d, upper):
    return {p+x for x in range(-d,d+1) if 0 <= p+x <= upper}

def corpus():
    rng = random.Random(0xB16420261225)
    rows = {}
    def add(op, args, expected):
        key = ("fp64_"+op, tuple(args))
        assert key not in rows or rows[key] == expected
        assert all(0 <= a <= MASK for a in args) and 0 <= expected <= MASK
        rows[key] = expected
    # Every exponent, both signs, fraction boundaries incl quiet/signaling NaN.
    fractions = (0,1,2,(1<<51)-1,1<<51,(1<<51)+1,FRACTION-1,FRACTION)
    vals = {(sign*SIGN)|(e<<52)|f for sign in (0,1)
            for e in range(2048) for f in fractions}
    vals |= {rng.getrandbits(64) for _ in range(1024)}
    for word in sorted(vals):
        add("valid",(word,),validity(word))
    # Nonzero admitted decomposition: every exponent field, all selected
    # fractions and subnormal normalization transitions, plus deterministic random.
    decode = {(e<<52)|f for e in range(2047) for f in fractions} - {0}
    for e in range(52):
        decode |= near(1<<e,2,FRACTION)-{0}
    decode |= {(rng.randrange(2047)<<52)|rng.getrandbits(52) for _ in range(2048)}
    decode.discard(0)
    for word in sorted(decode):
        m,e = normalized(word)
        add("mantissa",(word,),m)
        add("exponent",(word,),e)
    # Full shift distances 0..65 and remaining saturation boundary samples.
    words = {0,1,MASK,0xaaaaaaaaaaaaaaaa,0x5555555555555555}
    for e in range(64):
        words |= near(1<<e,1,MASK)
    words |= {rng.getrandbits(64) for _ in range(256)}
    for word in sorted(words):
        for d in (*range(66),127,128,255,MASK):
            add("jam",(word,d),jam(word,d))
    # Exact 128-bit multiplication, around limb/carry boundaries and random pairs.
    carry = {0,1,2,MASK,0xaaaaaaaaaaaaaaaa,0x5555555555555555}
    for e in (1,16,31,32,33,52,53,63,64):
        carry |= near(1<<e,2,MASK)
    pairs = {(a,b) for a in carry for b in carry}
    pairs |= {(rng.getrandbits(64),rng.getrandbits(64)) for _ in range(2048)}
    for a,b in sorted(pairs):
        hi,lo = divmod(a*b,1<<64)
        add("product_low",(a,b),lo); add("product_high",(a,b),hi)
    # RN-even on normalized G/R/S values. Every normal exponent and every
    # reachable underflow/overflow exponent; ties with even/odd retained LSB,
    # carry and largest-finite boundary, and both exact sign masks.
    significands = {1<<55,(1<<55)+1,(1<<55)+3,(1<<55)+4,(1<<55)+5,
                    (1<<55)+11,(1<<55)+12,(1<<55)+13,
                    (1<<56)-5,(1<<56)-4,(1<<56)-3,(1<<56)-1}
    # All exponent values; representative edge pattern for each and extra
    # exact midpoint values at the subnormal/normal/overflow transitions.
    for e in range(2971,7218):
        for s in sorted(significands):
            for sign in (0,SIGN):
                add("pack",(sign,e,s),sign|ieee_positive(scale(s,e-5174)))
    for e in (2971,4043,4044,4045,4046,4095,4096,4097,4098,6141,6142,6143,7217):
        for delta in range(-32,33):
            for base in ((1<<55),(1<<56)-1,(1<<55)+(1<<54)):
                s=base+delta
                if 1<<55 <= s < 1<<56:
                    for sign in (0,SIGN):
                        add("pack",(sign,e,s),sign|ieee_positive(scale(s,e-5174)))
    # The ratio contract is separately rounded inputs, generally not exact a/b.
    ratio_words = {0,1,2,3,MASK}
    for e in (1,31,32,51,52,53,54,55,63,64):
        ratio_words |= near(1<<e,3,MASK)
    ratio_pairs={(a,b) for a in ratio_words for b in ratio_words if b}
    ratio_pairs |= {(rng.getrandbits(64),rng.randrange(1,1<<64)) for _ in range(4096)}
    for a,b in sorted(ratio_pairs):
        add("ratio",(a,b),ratio(a,b))
    return [(name,list(args),value) for (name,args),value in sorted(rows.items())]

def verify_pins(root):
    out={}
    for name, expected in PINS.items():
        git_blob=subprocess.check_output(["git","-C",str(root),"rev-parse",SOURCE_COMMIT+":"+name],text=True).strip()
        assert git_blob == expected, name
        p=root/name
        if p.is_file():
            data=p.read_bytes()
            assert hashlib.sha1((f"blob {len(data)}\\0").encode().replace(b"\\0", b"\0")+data).hexdigest()==expected,name
            physical=True
        elif name == "hia/src/math/README.md":
            data=subprocess.check_output(["git","-C",str(root),"show",SOURCE_COMMIT+":"+name])
            physical=False
        else:
            raise AssertionError("required source unavailable: "+name)
        out[name]={"git_blob":expected,"sha256":sha(data),"bytes":len(data),"physical":physical}
    return out

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument("--report",type=Path,required=True)
    ns=parser.parse_args()
    root=ns.source_root.resolve()
    pins=verify_pins(root)
    sys.path.insert(0,str(root))
    from hia.tests.native_support import NativeModule
    rows=corpus()
    counts=Counter(name for name,_,_ in rows)
    digest=hashlib.sha256()
    for row in rows: digest.update(encoding(row))
    invalid=sum(name=="fp64_valid" and not want for name,_,want in rows)
    double_round=sum(name=="fp64_ratio" and want!=ieee_positive(Fraction(*args)) for name,args,want in rows)
    report={"schema":"trnm.binary64.internal-mathematical-spec-differential.v1",
            "source_commit":SOURCE_COMMIT,"pins":pins,"domain":DOMAIN,
            "reference_kind":"independent exact Python integer/Fraction equations, not original Rust",
            "total_rows":len(rows),"per_export":dict(counts),"valid_negative_controls":invalid,
            "ratio_distinct_from_exact_a_over_b":double_round,"corpus_sha256":digest.hexdigest(),
            "backends":{},"whole_chain_native":False,"physical_arm64_qualified":False,
            "original_public_f0_rerun":False,"production_activation":False}
    assert len(counts)==8 and invalid>0 and double_round>0
    for backend in ("direct","selfhost"):
        result={"completed_rows":0,"per_export":{},"mismatches":[]}
        report["backends"][backend]=result
        try:
            with NativeModule(root/"hia/src/math/binary64.hepta",backend=backend) as native:
                result["artifact_sha256"]=native.artifact_sha256
                result["artifact_bytes"]=native.library.stat().st_size
                result["export_names"]=sorted(native.exports)
                assert set(counts)<=native.exports,"required scalar export unavailable"
                observed=Counter()
                actual_digest=hashlib.sha256()
                for offset in range(0,len(rows),512):
                    group=rows[offset:offset+512]
                    answers=native.call_many([(n,a) for n,a,_ in group],timeout=60)
                    assert len(answers)==len(group)
                    for (name,args,want),answer in zip(group,answers):
                        answer.require_returned()
                        got=answer.value
                        actual_digest.update(encoding([name,args,got]))
                        observed[name]+=1
                        if got!=want:
                            result["mismatches"].append({"export":name,"args":args,"want":want,"got":got})
                    result["completed_rows"]+=len(group)
                result["per_export"]=dict(observed)
                result["actual_sha256"]=actual_digest.hexdigest()
                result["status"]="PASS" if not result["mismatches"] and observed==counts and result["actual_sha256"]==report["corpus_sha256"] else "MISMATCH"
        except Exception as exc:
            result["status"]="REFUSED_OR_FAILED"
            result["failure_type"]=type(exc).__name__
        print(backend,result["status"],result["completed_rows"],len(result["mismatches"]),flush=True)
    verify_pins(root)
    report["status"]="PASS" if all(x["status"]=="PASS" for x in report["backends"].values()) else "HOLD"
    ns.report.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(report["status"],len(rows),dict(counts),invalid,double_round,sha(ns.report.read_bytes()),flush=True)
    return int(report["status"]!="PASS")

if __name__=="__main__":
    raise SystemExit(main())
