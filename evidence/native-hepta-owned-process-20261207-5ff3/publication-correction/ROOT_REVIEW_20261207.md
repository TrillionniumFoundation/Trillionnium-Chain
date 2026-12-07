# Root source review: owned native process boundary

This is a separately dated review note transcribed from the root agent's
2026-12-07 messages. Root read the complete Stage 5b adapter, native entry,
tests and boundary document. Root did not independently rerun these experiments.

The fixed pre-exec kernel CPU cap materially constrains the launched process.
The same-PID exec and cumulative CPU domain are the relevant implementation
properties. The standard-library, dynamic-dependency, same-UID and administrator
trust boundaries are explicitly retained.

One integration limit deserves an explicit statement: KERNEL_PREEXEC.json is
a same-UID filesystem record and can be modified by an arbitrary executed ELF.
It is not an independently owned, unforgeable kernel attestation. Rewriting
that JSON does not raise the already installed hard CPU limit, but the JSON
and output-shape checks cannot prove the caller-selected ELF implements the
reviewed native predictor. The current candidate returns historical data only
and keeps all authority flags false.

The next typed target integration must bind an owner-recognized fixed native
implementation and its actual invocation. It must not upgrade a caller-selected
executable hash, successful output shape or cold history into a fresh
PanelPrediction, source permission, independent utility or settlement.
