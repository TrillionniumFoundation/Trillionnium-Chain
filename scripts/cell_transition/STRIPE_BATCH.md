# Batched reads for independent member stripes

This standard-library experiment builds on `pair_stripe.py` and `member_stripe.py`. It keeps adjacent members independently decodable. It is a local provider-side layout and an optional one-level representation for an existing ten-member HCT1 catalog. It does not define a network protocol, storage policy, access grant, or production persistence format.

## Immutable segments

Call `pack` on an ordered list of positive-length byte strings. The first two outputs concatenate the even and odd bytes of each member, restarting the pair at every boundary. The third stores all parity cores, followed by the single extra parity byte of each odd-length member in member order. Total storage is unchanged relative to separate stripes. Keep the ordered lengths with the approved segment identity. This layout cannot be inferred merely from the lengths of three older files. Store new segments in a separate namespace.

```python
from stripe_batch import pack, fetch_members

items = [b"abc", b"xy", b"1234", b"last"]
segments = pack(items)
missing = 0
remaining = {i: data for i, data in enumerate(segments) if i != missing}

def read(domain, offset, count):
    return remaining[domain][offset:offset + count]

result = fetch_members(list(map(len, items)), [3, 0], missing, read)
assert result == [items[3], items[0]]
```

Supply only already authorized indices. The provider retains the segment handles. A partial reader should receive just its verified outputs. Reads combine adjacent authorized byte ranges but never fill an unselected gap. Repeated indices reuse the same read in one call. For a complete segment the required ranges are contiguous on each of two participating domains. A partial odd-length request may require a separate tail range. Do not infer network packet counts from calls to `read`.

## Small catalogs

For the independent-member profile, `compact(anchor, target)` accepts two complete HCT1 catalogs. When smaller, it returns HSD1, the four-byte tag followed by the 32-byte anchor digest, one changed-row count and that many standard 35-byte HCT1 rows in order. Otherwise it returns the complete target. A one-row change takes 72 bytes. Keep the original, complete anchor until all dependent catalogs expire.

`expand(record, expected, anchor=None)` needs the approved full target SHA-256 hex digest from the caller. Supply the stable full anchor for a delta. Check the reconstructed catalog and every complete member against independent approved identities. This helper does not supply those identities or decide the current version. It requires positive member lengths and exactly the ten ordered member IDs of the fixed profile. Choose immutable segment mappings outside this helper.

## Tests

From this directory run `python3 -SB -m unittest -v test_pair_stripe test_member_stripe test_stripe_batch`. The tests use synthetic inputs and include every subset of three members with lengths one through four under each single planned omission.
