from pathlib import Path
from hashlib import sha256
import json,sys

if len(sys.argv) != 4:
    raise SystemExit("usage: verify_composition.py STOCK LN2_ONLY RADIX_ONLY")
stock,ln2,radix=(Path(p).read_bytes() for p in sys.argv[1:])
root=Path(__file__).resolve().parent
receipt=json.loads((root/"composition-receipt.json").read_bytes())
sha=lambda b:sha256(b).hexdigest()
for key,value in [("stock_sha256",stock),("ln2_only_sha256",ln2),("radix_only_sha256",radix)]:
    assert sha(value)==receipt[key]

def split(s):
    a=s.index(b"fn blog_fraction(");b=s.index(b"fn blog_copy(",a)
    return s[:a],s[a:b],s[b:]

s0,sf,s1=split(stock);r0,rf,r1=split(radix);l0,lf,l1=split(ln2)
assert s0==r0 and s1==r1 and sf==lf
combined=l0+rf+l1
assert sha(combined)==receipt["combined_sha256"]
assert combined==(root/"candidate-logarithm.hepta").read_bytes()
print("exact nonoverlapping source composition verified")
