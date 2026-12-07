# Native release and journal composition continuation

The committee component executes the unchanged original typed Release Finality V2 admission and derives the original committee identity in HIA machine code. It uses the pinned v8 toolchain and shared Ed25519/SHA helpers.

The [complete test log](committee-tests.log) records 252 actual original-Rust comparisons plus 13 ABI controls on each of the selfhost and direct emitters: 530 native calls, zero skips. The [development observation](committee-observation.json) retains the initial duplicate-SSA Core refusal and its correction. Source and artifact identities are observations for this component, not whole-chain acceptance. A fresh isolated publication-tree replay is recorded separately.

The source, exact input generator, unmodified original Rust reader adapter, and refusal/output-suffix checks are committed. Raw committee JSON, independently trusted context custody, durable Node ownership, full chain activation, and all nine whole-chain gates remain open. The original 26 packages and the two additional migration boundary crates remain present.

The first publication-tree suite ran 72 methods and failed one existing partition assertion: the hard-coded historical release total 31 had grown to 38 with the finality family. All other methods passed. The full [failure log](initial-publication-tests-failed.log) is retained. The corrected check preserves the original 31 methods and independently requires every discovered finality method to move together, retaining exact disjoint coverage and every original job deadline.

After preserving concurrent remote updates through `03ddede09ad96f388bd87df06c17d7a333a573eb`, the isolated publication tree passed 11 focused native, original-reference, partition and inventory methods in 27.554 seconds, with zero skips; see [final publication log](committee-publication-final.log). The earlier 72-method run also passed every composition-integrity negative control. Rust 1.95 rustfmt and all added Markdown file targets passed. The full repository-wide CI is separate from these finite local checks.
