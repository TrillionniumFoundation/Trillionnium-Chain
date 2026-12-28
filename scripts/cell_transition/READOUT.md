# Choose one readout from an approved catalog

This Python 3.11+ helper assembles a small model with a common prefix and
one version-specific suffix. The caller supplies a captured HCX1 view,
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
