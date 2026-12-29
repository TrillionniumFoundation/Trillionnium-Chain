# Direct append and progress reporting experiments

This directory holds two independent review candidates for the native source
tree `30663bb31803fd1fe41c4e4a07c8b8626c3c54cd`. Both changes live in
disposable copies during review. Neither enters the normal build. The
consensus rules, source pins, activation flags and qualification stay intact.

## Reproduce the focused checks

Use Linux, Git, Python 3.10+, Rust 1.95.0, rustfmt, Clippy and a populated
offline Cargo cache for the checked-in lockfile. From the repository root run

```sh
python3 -B formal/throughput-v1/legacy_append_trial/replay.py
python3 -B formal/throughput-v1/legacy_append_trial/replay.py --build
```

Use a temporary directory with enough room for an isolated build. The first
command checks the source tree and contents of all selected tracked files,
applies three zero-context diffs in a temporary directory, verifies every
resulting file against its expected digest, and discards the copy. Run
the supplied driver rather than applying these line-number diffs manually.
The second command repeats those checks and adds formatting, locked graph
resolution, six named tests and strict Clippy on the node library, integration
test and example. There is no production key, deployment, remote peer,
repinning or clock-policy change. This selection does not run the full suite.

## Direct append

The profile selector in `trnm-pon-node/src/store.rs` limits the proposal to the
ordinary Legacy path on a direct atomic extension. At the final check before
commit, preserve the configured account profile check and complete account
validation. Use the existing complete-input arithmetic on the actual state just
read from the database. The comparison to the recorded root remains mandatory.
The separate staging choice and the authenticated, PQ and permanent account
growth profiles retain their existing selection. Revisit this scope when the
caller set changes.

Equivalence assumes that the existing arithmetic agrees with ordinary root
calculation for every eligible complete input and every valid local history.
For a successful extension, both paths read the same state and record, preserve
the validation steps, compute the same root under that assumption and perform
the same equality comparison. Applying this argument inductively also requires
the local arithmetic history to remain valid. Tests compare the ordinary root
after every height for repeated and new recipients. They compare packets,
events, generations and complete active states between retained and freshly
opened nodes. Timings can affect which deadlines are met. These tests establish
positive examples only. They do not prove the premise for every history,
recovery across crashes, or general equivalence of all error paths.

A single development history of 960 transfers in ten blocks and six empty
successors was replayed on loopback in four alternating pairs with independent
databases. In the six empty extensions the two final persisted-state checks
averaged 104.122 ms versus 5.994 ms per height. Across all heights the
producer-admission to peer-acknowledgment interval averaged 289.286 ms versus
205.640 ms. The latter includes variation outside the selected calls. The
instrumented builds and four repeats measure one history on one host. They do
not provide an independently sampled capacity estimate. All 16 databases
reopened normally with the same complete state and 256 exact stored packet
comparisons. SQL slot traversal counts were unchanged. Larger states still
incur complete reads. The driver here reproduces functional checks only.

Five records in `config/pon` contain the original digest of `store.rs`,
including the joint consensus, current source correspondence, authority,
hash-use and lifetime records. Review their scopes independently before any
native adoption. The canonical source remains unchanged.

## Progress output

The example serializes the borrowed records slice directly with fields in
the default sorted JSON key order. Existing records already contain JSON
values. The same serializer therefore visits equal elements in the same order
under the locked features, preserving the file format. Check the key order
again before enabling insertion-ordered maps. The regression covers empty
and nested records. In separate instrumented runs 284 pairs of output files
were byte-identical. Encoder time decreased by 30.88% and 29.15%. The
example still rewrites the complete record array and this result alone does
not establish a decrease in end-to-end confirmation latency.
