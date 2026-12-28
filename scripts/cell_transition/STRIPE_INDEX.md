# Optional PB90-1 index for full G3 reads

This is an offline Python helper. It owns no grants, discovery, storage, network
or publication. There is no implicit fallback. Keep published mode whenever
the caller requires the original anchor and delta. Choose policies outside this
module under an existing, explicit full G3 grant.

## Profile and pins

Use immutable volumes 0, 1, 2 and an independently supplied tuple of twelve
byte lengths, each in 2..65535. Entries 0 through 8 are common. The last
three lengths belong to heads G1, G2 and G3. The only changed member is the
last. The owner already retains the ten G3 members in their approved order.

Each volume begins with the same 356-byte G1 HCT1, 72-byte G1-to-G3 HSD1 and
72-byte G1-to-G2 HSD1 in that order. The remainder of volume d contains
`pack(G1)[d]`, `pack([G2_head])[d]` and `pack([G3_head])[d]` from
`stripe_batch.py`. This narrow layout is called PB90-1 here. All releases
have ten rows in HCT1 profile zero. The external ticket fixes the volume
identities, layout, approved lengths and complete catalog digests. Readers
must bind source versions and optional views to the correct immutable snapshot.
Never take an expected digest from the response being accepted.

* `published` reads the first 428 bytes and checks the complete G1 anchor and
  expanded G3 against their independent pins before calling the payload reader.
* `project` joins byte intervals [0,321) and [393,428). These are the common
  prefix and G3 final row. It checks the complete G3 catalog before calling
  the payload reader. It does not check the G1 anchor or HSD1 envelope.
* `derive` is only for an independently authorized full-object reader allowed
  to materialize all members in private memory before validating a catalog.
  It reconstructs canonical HCT1 from all ten ordered members. It cannot
  establish prior permission to fetch, or validate an archival envelope.

All three reconstruct the complete canonical G3 catalog and compare it to the
independent G3 pin via `expand` before returning anything. Do not use this
for a partial grant, arbitrary deltas, streaming release, an untrusted layout
or an interface that requires a different validation order. No mode validates
the entire volume when it only reads ranges.

## Example

```python
from stripe_index import choose, recover, requests, views

# The caller supplies pinned lengths, forecast counts by omitted domain,
# byte-equivalent call cost, capacity, independent pins and an exact reader.
choice = choose(lengths, [10, 10, 10], budget=1058, rpc=500,
                policies=("published",))
mask = choice["mask"]
extra = views(lengths, mask, approved_g3, pin=g3_pin)
# If nonempty, the owner must first install these optional copies under
# the same domain and complete G3 grant, then bind them to this snapshot.
plan = requests(lengths, missing, policy=choice["policy"], mask=mask)
items = recover(lengths, missing, read, pin=g3_pin, anchor_pin=g1_pin,
                policy=choice["policy"], mask=mask)
```

`read(domain, object_name, offset, count)` returns exactly that many bytes.
The two names are `volume` and `view`. A mask of zero uses the old volumes
directly. Bits 0, 1 and 2 select private, contiguous copies of just the G3
stripe at the corresponding domain. Bit 3 selects a shorter domain-2 suffix
containing the G3 parity core for the head followed by the individual tails.
Bits 2 and 3 are mutually exclusive. A domain can hold at most one view.
Optional copies are direct, single-level objects and do not change old bytes.

For a forecast vector, the selector minimizes extra stored bytes counted
once, plus exact requested bytes, plus `rpc` times the total number of reads
and additional writes. It enumerates just twelve masks for each explicitly
permitted policy. Ties prefer lower storage, writes, reads, payload, then
lexical policy and numeric mask. The budget covers view payload bytes only.
The score assumes an owner with all ten members, one write per nonempty
view, prebound identities and no setup reads. It excludes processing,
additional relay hops, control messages, retention and existing storage.
Account for such costs separately. No online learning or measured policy
is implied. Run the positive tests from this directory with Python 3.10+
using `python3 -B -m unittest test_stripe_index`.
