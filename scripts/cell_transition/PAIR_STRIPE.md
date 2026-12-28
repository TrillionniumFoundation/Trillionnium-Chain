# Adjacent byte stripes for a fixed local archive

`pair_stripe.py` is an offline storage experiment for approved immutable bytes. It has no dependency on a deployment protocol. For each adjacent pair of source bytes it places the first byte in domain 0, the second in domain 1 and their XOR in domain 2. The final missing partner for odd length is treated as zero without storing padding. Any two domains reconstruct the input.

```python
from pair_stripe import encode, restore

source = b"abcdefghijklmnopq"
shards = encode(source)
missing = 0
available = {i: d for i, d in enumerate(shards) if i != missing}
def fetch(domain, offset, length):
    return available[domain][offset:offset+length]

pieces = restore(len(source), [(1, 5), (4, 12), (12, 17)], missing, fetch)
assert pieces == [source[1:5], source[4:12], source[12:17]]
```

The caller is responsible for an approved, immutable ordered chunk table and the exact total length. Provide half-open byte intervals into the concatenated stream. `restore` coalesces overlapping or adjacent ranges per surviving domain. A partial request can read a neighboring byte in the same stripe. Keep all bytes within one common access scope. Require the original full chunk and file checks after restoration. The code assumes one known planned omission, two available identical-generation survivors and ordinary successful reads. It provides no availability discovery, version authorization or authenticity by itself.

The example buffers the selected spans in memory. Large-scale use would need bounded streaming, versioned placement and recovery scheduling. Repacking or changing order can change stripe positions. Test with `python3 -SB -m unittest -v test_pair_stripe`.
