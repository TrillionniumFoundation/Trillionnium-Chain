# Retained-panel source composition

The mixture caller in #1089 at `894037b88c5a9c92913ee6519ba540f837264961`
and the bounded-file fix in #1088 at `572335fc6c8ba22980e010a4edc06f094195ff15`
were siblings on `2ef39f13e29ebd34967d27861b581bacf5ae9293`. This continuation
composes the existing bounded hashing function and its original regression
onto the mixture caller without altering its measurement or ledger backend.

The unchanged #1089 implementation hashes 8,388,815 bytes after admitting a
207-byte regular file in the original deterministic append interleaving.
The fixed loop consumes only the original `st_size`, refuses premature EOF,
and retains the original final descriptor stat comparison. The test mutates
a real file and keeps actual reads and SHA-256 updates.

## Observed checks

- The original two-method growth group records one expected failure and one
  pass in `growth_red.*`.
- The composed V1/V2, namespace, FIFO and growth suite passes all 43 methods
  without skips in `composed_green.*`. Its implementation SHA-256 is
  `806f7a3997b87493db975aecd86449ab0be793b4c6a13a4208e6346c0f80c949`.
- The first joint command misspelled a module name: 39 actual passes plus one
  loader error. `first_composed_invocation_failed.*` retains that command
  failure; the corrected 43-method run is separate.
- The new test initially had one extra terminal newline from patch transport.
  Removing that newline gives the exact upstream test blob
  `fa1a86b5fd7d3f13ab0515d69acc9d46b19a21c4`. The normalization record retains
  both identities. No test or production AST changed during normalization.
- `source_composition_review.json` records that only `file_digest` changed;
  the other 27 top-level definitions, including the complete native caller,
  measurement, enrollment and V1/V2 paths, have identical ASTs.
- Project preflight passes with the unchanged 26-package workspace. No Rust
  production or test source is changed.

These are source-composition and local resource-bound observations. No model
training, inference, native panel campaign, payment, sampling authentication
or global-risk-owner qualification was executed. The earlier 14-case native
mixture qualification keeps its original caller identity. A new caller source
requires fresh enrollment; historical source-pinned runs do not inherit this
source change. The separate #1088 workflow and generated-source-inventory
changes are not part of this narrow continuation.
