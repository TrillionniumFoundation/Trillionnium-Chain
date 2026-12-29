# Mixed cold-read layout planner

This offline research tool minimizes expected bidirectional application bytes
for small immutable files. It does not fetch data or authorize reads. Run it
with Python 3.10 or later and the standard library.

```sh
python3 -ISBO piece_layout.py 18200 21300 15100 15100
python3 -ISBO piece_layout.py 9835 39002 12345 11000 --minimum 1 --weights 5 1 0 3
python3 -ISBO test_piece_layout.py
```

Arguments are positive file lengths in bytes. IDs start at zero. Each file is
placed exactly once. Groups contain ordered, unpadded concatenations. A read
requests either all files with probability p or a single file with probability
1-p. Singleton weights default to equal shares. Each request starts without
cached data. Distinct pieces are charged independently. Cross-file deduplication,
repeated digests, manifest publication and local extraction costs are outside
the model. Published examples can impose additional manifest, object-count,
input or schedule restrictions. Check those separately before use.

## Modes and units

- `--scope whole` charges every piece of each touched object. It matches the
  complete-manifest accounting boundary. After validation, extracting a member
  still needs an approved mapping from offsets to complete member identities.
- `--scope cover` budgets just the pieces intersecting the member. This is a
  hypothetical transport estimate. The regular complete-object readback still
  needs the rest of the object. The estimate does not certify a partial load.
- `--minimum` defaults to 3 pieces per object, the local pair example's input
  minimum. Set 1 to price smaller groups under an explicit driver adaptation.
  All objects are limited to 11 pieces. An empty list means no feasible layout.

Use 16,384-byte pieces, including a positive, unpadded last piece. Position i
belongs to provider i modulo 3, restarting at zero per object. A short session
carries one or two requested pieces of the same object from one provider.
Two pieces fit the 32,768-byte in-flight and pending budget, and sessions can
be serialized. If provider j supplies n_j pieces it needs at least ceil(n_j/2)
sessions. Pair its positions in order, leaving at most one singleton, to meet
that bound. Connections cannot be shared between objects. This is a byte
objective only. No throughput, deadline or latency bound follows.

For object length L and total pieces N, the fixed name and encoding in
`src/cell/bep52.rs` give 146 + decimal_digits(L) bytes of info. The short
exchange modeled on the ledger example charges 139 outgoing bytes and
178 + info + ceil(N/8) incoming bytes per session. The bitmap describes
the entire object. Each query adds 17 outgoing bytes, 13 incoming bytes
and the piece body. These are application frames, excluding IP, TCP,
discovery, storage I/O and any separate authorization or index transfers.
The two-piece session assumption is a planning option, not a claim about
the grouping selected by an installed client.

## Optimality and output

For a remaining set, enumerate each subset containing its least ID, in all
internal orders, and recurse on the complement. Each unordered collection
of groups has exactly one such decomposition. For equal weighted singleton
and full cost totals retain one witness and add counts. This loses no
solution because those totals add across disjoint groups. The solver intersects
the linear inequalities against every alternative using rational arithmetic.
The reported closed interval [low, high] contains every p where that line is
optimal, including isolated ties. The count is the number of layouts for that
line. The first example switches at 34910/36347, with eight layouts below
the switch and 24 above it. At the switch both lines are optimal.

For programmatic use, `optimize(lengths, weights=None, scope="whole", minimum=3)`
returns solution records. Use keyword arguments after lengths. Each record
has `low`, `high`, `full`, `singleton`, `count`, `example` and
`expected(Fraction(...))`. The search grows factorially. The independent
small-instance test uses permutations with cuts, enumerates legal pairings,
and evaluates all pairwise crossings and open intervals between them.
