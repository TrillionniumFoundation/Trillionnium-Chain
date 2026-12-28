# Estimating a transfer from an approved history

Run the following tests from this directory using Python 3.10 or later.

```sh
python3 -B -m unittest test_history_store test_transfer_selector test_history_transfer
```

Use `history_transfer.plan` for small, already owner-checked TCV2 releases.
`prior` is the ordered prefix of (wire, pin) pairs for revisions 1 through n.
`target` is another approved pair. A query gives a target member locator
as bytes and two byte offsets with the upper end excluded.

```python
from history_transfer import plan

result = plan(history, prior, target, [(locator, 0, 1)], probability="1/2")
planned = result["transport"]["selected"]
```

The prefix is explicit. Reading it checks every requested archive view and
can cost much more than a small byte request. A later entry in the same
database earns no credit unless the caller includes it. An empty prefix
models a cold start. The estimate takes no writer lock and reserves nothing.
For a committed append use the full, still current prefix and the original
archive API. Only the append receipt reports what was actually added.

## Accounting

Let K be the set of complete chunk keys in those views and T the target key
set. Under the append-only single-writer contract, with the given prefix equal
to the complete archive, a successful one-entry append fetches one copy of
each key in T minus K. The archive indexes the same tuple of length and both
content identifiers. The shared readback table keeps each inserted chunk
until the append ends. The predicted byte count is the sum of these lengths.
Metadata contributes the target wire length once if the pin is new. A second
ordinal for an earlier pin adds no logical payload or metadata bytes.

`full_new_parts`, `full_new_bytes` and `full_new_wire_bytes` report the three
append estimates separately. The `transport` field uses the units and
assumptions in [TRANSFER_SELECTOR.md](TRANSFER_SELECTOR.md). Indices in
`order` refer to the returned list of locator hex strings. With zero fees and
certain full consumption, one ordinary request per missing piece attains
the minimum byte count. Leaves must carry at least the same payload to
complete each piece, plus their framing. At partial consumption the best
choice can change.

This adapter assumes a common effective width, distinct unpaid pieces,
no earlier partial leaves and no cached mapping. A one-piece file needs no
internal boundary. Its declared width can differ as long as the effective
width still produces one piece. Repeated paid positions remain free.
Repeated unpaid keys and incompatible widths are outside this cost model.
The exact selector can retain many schedules. Keep instances small.

There is no discovery, transfer, availability vote or version switch here.
A partial result cannot be passed to an execution consumer. Source authority,
transport integrity checks, complete readback and activation policy remain
with the existing owners.
