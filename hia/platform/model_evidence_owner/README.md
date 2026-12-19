# Capacity preparation for the same-process evidence owner

The current implemented boundary is a mechanically verified block-parameter
projection of the frozen candidate owner. It changes only unused internal block
parameters and the corresponding control-flow edge arguments. Every original
operation, defining instruction, possible trap, memory access, call, branch,
return, function signature and operation order remains present.

The independent verifier checks the actual before/after graphs without trusting
the liveness computation. The pinned Core admits both graphs, and the unchanged
native compiler compiles both. Complete before/after function sources, parameter
maps, compiler pipes, native images and unchanged-cap ELF binding are retained.
The 128-function and 1,048,576-byte complete ELF limits remain unchanged.

`qualify_projection.py` executes the complete original Rust crate again, including
its retained tests and fresh producers, and compares all 280 candidate/legacy
State/View histories with the projected owner. Separate adversarial controls
reject removed live parameters, altered operations/order, altered control flow,
and relaxed signatures/effects. Actual native memory/division traps remain traps
after projection; a deliberately unsafe definition-removal counterexample is
both rejected by the proof and observed to behave differently.

This is capacity preparation for the subsequent complete
`model_evidence_v3::admit` State/View operation. That operation, evidence policy
installation, public freeze, evaluator pinning, final contribution insertion and
outer transaction atomicity are not implemented here yet and are not claimed.
The original candidate owner directory remains byte-for-byte frozen.
