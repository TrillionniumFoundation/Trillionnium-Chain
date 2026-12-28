# Choose one readout from an approved catalog

This Python 3.11+ helper assembles a small model with a common prefix and
one version-specific suffix, or replaces selected complete rows. The caller supplies a captured HCX1 view,
permission to use the selected model, and an independently pinned target
digest. Existing [catalog](CATALOG_VIEW.md) and [retention](VERIFIED_WINDOW.md)
rules still apply. No service is started and no live model is installed.

```sh
python3 -ISB scripts/cell_transition/test_readout.py
```

## Shape and selection

For bytes D in a captured directory, the chosen model is D[0:n] followed
by D[a:b] with 0 < n <= a < b <= len(D). The requested model is limited to
n+b-a bytes. When a equals n, a cold load uses one adjacent range. Otherwise
it uses two ranges on the same captured view. Align all breakpoints with
member boundaries to avoid reading unselected portions of touched members.
A child source may need to check its entire snapshot on first use.

```python
from readout import Selection, assemble

view = book.capture()
choice = Selection(authorized_directory, n, a, b, approved_model_sha256)
loaded = assemble(view, choice, approve=reader_policy, limit=maximum_model_bytes,
                  pair=(0, 2), serial=1, chunk=2048, exchange=exchange)
```

The application authorizes the epoch and complete selection before assembly
and again after checking the resulting bytes. The callback must check
the reader's current permission to use both components, including any
bytes supplied locally. The application also approves the directory and
child requests, and supplies an authorized transport to approved sources.
A subsequent selection can occur while an earlier reader finishes. Apply
any requirement for the latest selection again at the point of publication.

To reuse an authorized immutable prefix, pass prefix=loaded.model[:n] on
a later load in the same application scope. The prefix is never inferred
from the version, length or presence in a cache. The final whole-model
digest is checked on every assembly. A target digest cannot attest to
quality, training procedure, availability or release authority.

## Costs

The result reports its captured epoch, the complete immutable model,
the number of caller-supplied prefix bytes reused and all range receipts.
Add receipt.delivered across receipts and then add reused to get model
length. receipt.verified counts fresh whole-member verification. A local
window hit can contribute to delivered while adding zero to verified.
The caller budgets the prefix, temporary spool, complete model, directory,
window cache and transport separately. The limit bounds output length only.
The routine is intended for small in-memory models. Use streaming consumers
for multi-gigabyte artifacts. End-to-end publication, durable selection,
network discovery, and evaluation remain separate responsibilities.

## Fixed-width updates

For a row-major matrix with one bias per output, one possible canonical
representation is the matrix with the bias appended as a final column.
Four rows of 1,024 little-endian float32 weights plus one bias each occupy
16,400 bytes. Updating one row delivers 4,100 bytes before any directory,
member, transport and source overhead. The caller must bind model, layout,
numerical profile, generation, parent and result independently. The helper
treats the representation as bytes.

```python
from readout import RowUpdate, update_rows

# Each tuple names the destination row and its source offset in a page book.
plan = RowUpdate(approved_root, parent_pin, result_pin, 4100, ((0, offset),))
result = update_rows(view, parent_bytes, plan, approve=reader_policy,
                     limit=16400, pair=(1, 2), serial=4, chunk=2048,
                     fetch_page=fetch, exchange=exchange)
```

Use the same optional fetch_page argument on assemble for a
[paged catalog](PAGED_CATALOG.md). Omit it for a flat catalog. Page
receipts report page fetches separately from child requests. A root
is supplied before reading. Cache policy remains per reader scope.

Row indices must be strictly increasing. Source offsets are absolute
within one captured selection. The result starts as a copy of the
approved parent. Writes for row i affect only the half-open interval
[i*w, (i+1)*w), where w is the row size. Thus each unselected row
preserves its exact parent bytes and the selected rows are disjoint.
The complete parent and complete result digests are checked every time.
The helper retains a full working copy and materializes an immutable
result. Its limit counts output bytes. It does not automate in-place
model migration, training, publication or recovery.
