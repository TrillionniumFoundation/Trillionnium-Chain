# Preserve exact input differences before a historical control is refused

Base: `da605300b1c8c6810b27805236e3aedb00a3c519`.

GitHub run `48513754597`, job `149119779399`, retained artifact
`16407937116` ended before native compilation with
`IDENTICAL_GROUP_TESTS_LOCK_AND_PROFILE_REQUIRED`. The original failed result
has no executed native controls. It must not be counted as a reproduced
historical control or as evidence that the current fixed native implementation
failed. The original artifact and gate remain unchanged.

The runner now writes a separately versioned
`pon-original-budget-input-comparison-v1` sidecar. It retains each assigned
subject/driver file identity and all unequal paths before enforcing the original
equality requirement. Missing inputs produce an explicitly incomplete sidecar.
A sidecar publication failure cannot erase the primary input-read error from
the main report. No report schema, accepted source pair, historical source,
lockfile, profile, native test, assertion, deadline or qualification flag changes.

Validation on the changed source: all **47** existing and new Python evidence
reader/mock orchestration controls passed, with zero failures, errors or skips.
Four new controls cover multiple mismatches, an unreadable input, identical
inputs, and a secondary sidecar-write error. Native executions in the mocked
runner are simulated; this is not a Rust test, work-proof benchmark or security
qualification. The small Python subprocess capture control is real.

`receipt.json` binds both changed source files before and after the run and
records the actual commands, exit codes and raw output hashes. The named
`.stdout`/`.stderr` files are the complete streams. Project preflight and
`git diff --check` also passed. An independent source review prompted the
primary-error-preservation improvement.

The remaining historical/current input mismatch needs a separately justified
matched-source experiment. This repair deliberately keeps that gate closed.
