# Composed Circuit guards and useful-work audit

## Result

The latest retained Cell cap candidate, PR #1068 at
`36827a4cc7a36c8202de453a3b849f44d10e6f35`, did not include the serial timing
and internal verifier count guards already published separately in PR #1066 at
`2c90edce4b2afc9f269e1d693708a1ce8a5c4ac3`. Its own plan explicitly retained
that continuation as an integration item. This change combines the original
timing relation and six tests with the newer per-Cell runtime and publication
guards. It does not replace either guard family or change their limits.

On the unchanged #1068 implementation, the six original timing methods produced
39 expected assertion failures. On the composed implementation, the Circuit,
intake, payment and loop identity suites passed 111 methods with no skips in
0.852 seconds as reported by unittest. The original four cold rows remain
accepted. These checks make no model calls, training steps or native payments.
They validate retained evidence and the existing publication refusal boundary.

The serial node durations must be finite and nonnegative, provider duration must
equal the ordered sum, total duration must cover the serial generations, and
this last-answer profile must have zero internal verifier calls. These nested
durations are not summed as additional billed CPU or authenticated cost.
Per-Cell input/output limits and native-chat requirements from #1068 remain.

## Reproduction

```bash
bash scripts/project-preflight.sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=scripts python3 -m unittest test_dev_circuit_evaluation test_dev_intake_evaluation test_dev_evaluation_payment test_dev_loop_identity -v
```

`parent-red.log.gz` preserves the expected failures with the six tests added to
the unchanged parent implementation. `composed-green.log.gz` records the actual
combined run. `SOURCE.json` binds the exact implementation, test bytes, logs
and inspected source identities. Earlier PR evidence retains its own source
and is not relabelled as an execution of this composition.

## Repository audit snapshot

The GitHub default branch is `main` at
`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` (2026-11-15), while the latest
learning and HIA work remains on distinct candidates. The recorded branch
inventory contains 151 branches. The selected HIA candidate is
`59fbb2fd2535b7ef51d9dffa6107755a430462f5`. This is an inventory and a focused
source audit of the native Cell execution, learning/evaluation contract,
candidate identities, Circuit evidence, source composition, qualification and
adoption boundaries; it is not a proof of every repository line.

The current implementation supports several useful building blocks:

- `cell_native_v1.rs` independently replays bounded integer Cell execution,
  model and state changes, dataflow segments and five W1 proofs. Its verification
  explicitly does not consume the operation, commit a checkpoint, grant
  FinalUse, verify subsequent model use or award consensus work.
- `store/task_operation_v2.rs` and its reconciliation module bind native tasks,
  exact contracts, version fences and cold-reopened payment observations.
  The learning contract tests distinguish a service fee from a useful-learning
  reward, retain `actual_consumer_use_verified=false` and award zero chainwork.
- `dev_loop_identity.py` binds the same model family, parent, candidate, router,
  runtime, data, evaluation and release. It deliberately leaves dependency
  closure and consumer execution authority unproved.
- `dev_circuit_evaluation.py` recomputes semantic JSON answers, route decisions,
  complete node/token work and original input/relay relations. Structural
  consistency does not authenticate model execution or independent users.
- The existing typed PFT readout has explicit feature-program, normalization,
  time-semantics and weight identities. This is bounded inference preparation,
  separate from native adoption and from training efficacy.

The original paid Circuit capture has one future record, one retention record,
two Cells (`source`, `reader`), at most 24 input tokens and one output token per
call, and a 128-byte relay cap. It shows one candidate-only future success and
one both-success retention observation. Those engineering facts cannot establish
generalization, user independence, a scaling law or foundation-model capability.

## Remaining system blockers

1. Freeze and integrate one cross-repository candidate. The current default
   branch, learning candidate and HIA candidate are distinct. This composition
   resolves one known fork between two evaluation guards only.
2. Collect authorized independent user trajectories, freeze candidates before
   withheld tasks are revealed, and test actual B/C use of A's update. An
   authenticated key alone does not establish independent administration,
   genuine demand or Sybil resistance; the v4 lifecycle says so explicitly.
3. Bind full deployed dependencies and real Cold/Adopt/FinalUse, including
   revocation, replay, interrupted execution and rollback. Receipt equality or
   an isolated native service fee cannot supply those missing owner actions.
4. Separate paid computation, useful held-out model gain and fork-choice
   security. `model-source-composition-v6.json` covers a fixed finite source
   policy and leaves unknown common control, public rewards, prospective
   acceptance and Shapley fairness unaccepted.
5. Close the joint consensus resource model. All 13 declared obligations in
   `joint-consensus-qualification-v1.json` remain open, with unknown lifetime
   failure bound. Full replay of matrix work does not prove an all-algorithm
   classical or quantum work lower bound.

`config/consensus-mainline.json` still records no active consensus
implementation and false work qualification, testnet, release and production
readiness. These existing qualification values and all earlier failures are
preserved. The change edits Python guards and documentation only; whole Rust,
hosted CI, native crypto, deployed inference and independent learning acceptance
are separate obligations, not implied by the 111 local tests.
