# Retained Node public differential

The retained Node exposes Release Finality V2 through its public Rust
library; no shipped CLI dispatches this operation. The test starts a
disposable executable linked directly against the actual default-feature
Node library compiled from the locked repository. The executable only
reads three files, calls the existing public function, and writes a
test-local binary observation of the returned public getters. This is not
a published CLI protocol or a change to the original library.

The positive test compares the complete returned context and statement
fields, context/statement identity, commit view and both signer counts
with actual native raw-preparation, pair and subject parsing outputs.
Corrupted commit, wrong pin and noncanonical raw bytes must fail closed.
Original authority flags are asserted only on the original returned
type. The HIA comparison does not construct that Rust type or claim
model, retention, deployment or activation authority.
