# Native Cell train → held paired numeric assessment

The offline regression builds one bounded Cell candidate from actual
`CCT00001` text training, uses the emitted candidate weights in the
published canonical serializer, and forwards the trained and baseline
models over the same separately generated held feature probes. It also
scores a dry (zero remaining steps) candidate against the same baseline.
The native bridge below binds the two actual ordinary reports to predeclared
held task IDs, group IDs, and labels, then sends its exact emitted frame to
the existing native paired assessor. The host does not compute a logit,
select a predicted class, or provide a score. No expected original bytes
are substituted for native intermediate output.

The independent reference compiles and calls the existing source-pinned
unchanged original Rust Cell `execute` fixture, canonicalizes the actual Rust
models, and evaluates their held reports using the locked Rust
`PreparedModel::new`, `prepare_batch`, and `ordinary` library. The separate
pinned original formal Python `evaluation.assess` computes the expected
score from those Rust prediction classes and the same predeclared labels.
Neither oracle is called by the native images. The proof compares all
numeric stage outputs and the final paired score byte-for-byte under both
stock emitters. Four predeclared cohorts exercise improvement, regression,
fractional group means, and an insufficient cluster count. The dry
candidate is a zero-gain control.

## Private HPE1 bridge

The bridge consumes a three-loan `f0(readbuf, mutbuf, mutbuf)` call. The
immutable input starts with `HPE1`, with the same five remaining header
bytes as EAS1 (1–64 rows, future claim, comparisons, and LE16 minimum
clusters). The next section has exactly one 102-byte metadata record per
row: the EAS1 row minus its two prediction slots. Its shape is thus
96 bytes of task/source/file identities, the held label, then the two
presence flags and three reserved bytes. Next come all 26-byte ordinary
candidate records, then all 26-byte ordinary baseline records, in the same
row order. The exact input length is `9 + 154 × rows`. The fixture constructs
both forward calls from the same immutable held feature list.

Each ordinary record contains three bounded signed logits, an in-range
route, and a class matching the lowest-index maximum. The bridge validates
every record before writing and constructs the canonical EAS1 output
`9 + 104 × rows`; the original native assessor still validates EAS1 policy and
held metadata. It writes only the exact produced prefix. Status 100 is
bad shape, 102 is short output, and 103 is an invalid ordinary record. A
refusal preserves the entire output; input and unused scratch never
change. This bridge detects malformed values, not forged internally
consistent ordinary reports or unbound row order.

This is an explicit multi-call, byte-level qualification seam, not a
one-call production composition. The first reuse obstacle is physical shape and extent, not a general
mutable-to-read-only call prohibition. CCT reserves 933,376 bytes of scratch
and outputs a training report; ordinary inference needs a newly laid out
16,452–81,216-byte packet. It and the assessor check the length of their
whole input loan, while their existing entry signatures accept neither
start nor length arguments. A faithful private fusion needs bounded,
offset-aware stage helpers or pinned support for checked subloans. The
stock caps and published entries are unchanged. This proof does not authenticate sample
provenance, held-window independence, actual model quality, control
selection, a work proof, adoption, rewards, service ownership, persistence,
or restart behavior.

    python3 -B -m unittest -v hia.tests.test_cell_train_held_paired_score
