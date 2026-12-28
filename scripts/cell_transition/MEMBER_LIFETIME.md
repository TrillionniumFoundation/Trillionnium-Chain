# Lifetime of approved immutable source members

Python 3.11+ experiment on the [member stream](MEMBER_STREAM.md). It adds an
in-process choice for callers that already hold immutable member bytes.
The existing Source callback path still audits every row at construction.
Neither path approves a release or publishes a snapshot.

```sh
python3 -ISB scripts/cell_transition/test_member_lifetime.py
python3 -ISB scripts/cell_transition/test_member_stream.py
```

## Use

Create one FrozenSources pool per authorized scope, process and domain.
Serialize all operations, including closure. Supply a non-reentrant
authorization callback that checks the **current** reader and the requested
release and domain against independently approved policy. Its result must
be True at each open and each serve. Close the scope when authorization or
data ownership changes. Pinning and content checking alone do not authorize
reads. The caller also controls receiver admission and publication.

```python
from member_stream import FrozenSources

pool = FrozenSources(domain=d, chunk=4096, capacity=800000, handles=3,
                     authorize=authorize_current_reader)
try:
    with pool.open(release=g, pin=approved_pin, wire=approved_catalog,
                   members=immutable_tuple) as source:
        answer = source.serve(binary_query)
finally:
    pool.close()
```

To share a member across generations, keep both version handles open during
the handoff. Pass exactly the same bytes object for every shared member.
Use a tuple of ten bytes objects in catalog order. Prepare missing content
using stage_stream and the same ordered exchange contract as Source.
The original pin, catalog, release, query and response checks still apply.
The receiver verifies every new complete member by independent readback.

## What is reused

On each open the catalog is parsed and checked against its independent pin.
Every member must match the declared length. A new object receives the same
whole-member digest pass as Source, using bounded reads. A live reference
to that identical immutable object supplies its previously observed digest.
The digest is compared with **each** row in the new pinned catalog. Equal
bytes in different objects require separate passes. Reordering or repeated
references do not duplicate the audit. There is no cache keyed only by a
name, path, revision number or expected digest.

The lookup is rebuilt from currently open handles for each new binding and
is discarded before open returns. Closing the last owner removes the
object from the pool even if an external caller still owns it. Reopening
after that requires a fresh audit. Close handles explicitly. A new process
must construct fresh pools, approvals and handles. Do not copy, pickle,
fork-share or persist a pool. No cross-restart credit is provided.

`checked` and `reused` count cumulative member bytes at successful openings.
`served` counts bytes read from underlying member spans while answering
requests, including adjacent pair data. `retained` counts the logical length
of unique member objects held by live handles in this pool. Capacity limits
this quantity, and handles limits the number of open catalogs. Caller-owned
buffers, Python overhead, receiver storage and transport are additional.
Opening a new version can require space for both old and new content.

The optimization addresses repeated source audits only. It does not reduce
wire bytes or change the receiving queue. Immutable bytes keep whole members
resident. Prefer the existing bounded Source when that memory is unavailable.
