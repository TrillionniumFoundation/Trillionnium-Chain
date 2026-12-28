# Pricing complete content shared across TCV2 locations

Use `history_content_transfer.plan` when multiple target positions can
reference the same unpaid complete chunk. This opt-in offline estimator uses
the TCH1 history reader and the same input contract as `history_transfer`.
The original estimator and its callers remain unchanged.

## Usage

Use Python 3.10+ with `scripts/cell_transition` on the import path.
Supply an already authorized TCH1 prefix in revision order, a separately
approved target, and half-open target ranges. A locator is a TCM1 identifier
in bytes. The upstream owner must validate the complete version, loader
contexts and permissions before calling the estimator.

```python
from fractions import Fraction
from history_content_transfer import plan

report = plan(
    history,
    approved_prefix,                 # [(wire_bytes, pin_bytes), ...]
    (target_wire, target_pin),
    [(locator, 3, 10), (locator, 7, 11)],
    fee=512,
    probability=Fraction(1, 3),
    include_bands=False,
)
print(report["transport"]["selected"])
print(report["full_new_parts"], report["full_new_bytes"])
```

If all unpaid positions have different content, the report is the ordinary
position-based report. Otherwise `transport.content_groups` is present.
It has one entry per complete identity, ordered by first occurrence in
the target's sorted locator roster. Its entries align with `transport.order`
and the action list in each schedule. Slots are zero-based
`(locator_index, piece_index)` pairs. Each order entry is a representative
slot. A consumer that assumes one action per position must understand this
field before using a grouped report.

| Action | Initial charge | Additional charge if the complete target is needed |
| --- | --- | --- |
| `hit` | None, already in the approved prefix | None |
| `later-block` | None | One full chunk |
| `block` | One full chunk | None |
| `leaves-rest` | All requested location proofs and bodies | Remaining offsets from one group member |
| `leaves-block` | All requested location proofs and bodies | One full chunk |

Each group's `positions` lists all of its slots. For a leaf action, use
`leaves` as triples of file index, piece index and leaf offset within that
piece. For `leaves-rest`, use `fill_from` and `remaining` for continuation.
These lists describe alternatives. A block action pays only the block.
Charge one cold mapping bundle when the initial read uses any leaves.

## Accounting and limits

A complete identity is the entire `Chunk(size, legacy, content)` tuple.
Prefix credits use the declared TCH1 revisions and their readback checks.
Later writes in the same archive confer no additional credit. A callback
that delivers a complete chunk must verify it before serving every
occurrence. Recheck each complete file before accepting a complete release.

Repeated ranges at the same slot share intersecting 16 KiB leaves. The
same offset at a different slot still pays its own body, request and CBL2
proof. Only the later completion may combine offsets already received for
one identity. For this action, fetch each still missing offset from the
member with the shortest position proof. Assemble and verify the complete
chunk before sharing. This model never moves a proof to another location
or generates a proof locally.

The mapping bundle costs `84 * files + 32 * positions` bytes and one logical
request. A leaf costs its actual length plus `109 + 32 * file_tree_height`
proof bytes and one request. A complete block costs its size and one
request. The `now` and `add` arrays each hold bytes and request count.
The separate `full_new_wire_bytes` field reports new TCV2 metadata for an
append to the supplied prefix. Pin distribution, framing, provider
discovery, retries and local compute are outside these totals.

For a fixed continuation probability, minimize the initial cost plus that
probability times the additional cost. Each logical request adds `fee`
byte-equivalents. With `include_bands=False`, a fixed probability is
required. The grouped estimator makes a linear number of schedule
comparisons in the number of distinct identities after forming each menu.
Ignoring mapping cost gives independent minima. Every schedule with an
initial leaf pays the same bundle once. The only other competing class
is the schedule using complete chunks exclusively. Comparing these two
candidates settles the shared charge exactly.

The default returns the lower envelope of expected costs. With no point
probability, `interval=(0, 1)` minimizes worst regret using the two endpoints.
At each endpoint, regret compares with the best schedule for that endpoint.
A fixed schedule's regret is a maximum of affine differences, hence convex.
The frontier for this mode may grow combinatorially. Use small inputs or the
fixed-probability compact path.

Assumptions include one effective storage width, cold mappings, no held
partial leaves, retained initial reads, and equal access to all requested
and completion locations. There is no network transport, authorization
decision, archive update, model loading or availability guarantee here.

## Reproduce

From the repository root, run the normal project preflight and then the
positive tests, which use temporary local SQLite files.

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest discover -s scripts/cell_transition -p test_history_content_transfer.py -v
python3 -BO -m unittest discover -s scripts/cell_transition -p test_history_content_transfer.py -v
```

The tests use synthetic inputs built with the public framing helpers.
They compare exact phase costs, check independent small action products,
and perform real archive appends, reopens and rollback.
