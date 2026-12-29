# Strict provenance with paired native next use V3

`scripts/dev_native_head_provenance_pair_v3.py` composes the existing
[V2 provenance admission](NATIVE_HEAD_PROVENANCE_ADMISSION_V2.md) with the
[retained-parent next-use reader](NATIVE_HEAD_NEXT_USE_PAIR_V1.md). It is an
explicit local research profile. The V1 and V2 source bytes and semantics stay
unchanged. The generic owned-process collector is used only to measure normal
native head evaluation.

## State and observation invariants

1. Validate the independently pinned admission and complete V3 profile before
   archive creation or native dispatch. V2's transitive cluster/event/outcome
   components permit exactly one evaluation or next-use row each. A renamed
   task referring to the same declared source does not become another sample.
2. Capture admission, build declaration, nested plans and all seven reader /
   collector source files into a new private archive. The unchanged V2 runner
   receives only the captured paths. Existing destinations are never resumed.
3. Finish the V2 parent evaluation, candidate evaluation and selected next use.
   These determine the original Selection or NoUpdate. Only then execute a
   fourth cold process evaluating the retained parent on the exact same later
   rows. Four collector identities must differ and share one boot domain.
4. Preserve the original decision even if the selected candidate loses the
   later paired comparison. A negative later observation remains negative.
5. Bind the nested V1 run to its actual archive location. Review the complete
   V2 archive, fourth-arm request, original executable,
   source bytes, outputs, process costs and outer inventory. Rehashed metadata
   cannot change the retained parent, cost record or false authority flags.
6. Any failed or uncertain execution records `FAILED_OR_UNKNOWN_NOT_NOUPDATE`.
   It does not create a success completion or permit another dispatch into the
   same archive. This is a local create-only boundary, not distributed once-only
   execution or an atomic adversarial-filesystem snapshot.

For the strict profile there is one later observation per declared component.
The reported paired quality difference is therefore

\[
\widehat\Delta_{\mathrm{later}}=\frac{1}{K}\sum_{k=1}^K
\left(\mathbf1\{a^{\rm selected}_k=y_k\}-\mathbf1\{a^{\rm parent}_k=y_k\}\right).
\]

The exact rational result and every underlying observation are retained. This
quantity describes the declared batch. It supplies no statistical independence,
confidence bound, real-user utility or population generalization conclusion.

## Execution

Prepare the V3 profile with `plan --admission FILE --admission-sha256 SHA
--private-output FILE`. Freeze its original bytes independently. Execute with
`execute --admission FILE --build-manifest FILE --profile FILE --output NEW_DIR
--admission-sha256 SHA --profile-sha256 SHA`. Read back with `review --output DIR`
and the same independent admission and profile pins.

The profile namespace is `trnm-native-head-provenance-pair-profile-v3` and the
completion namespace is `trnm-native-head-provenance-pair-completion-v3`.
`PROVENANCE_PAIR_COMPLETION.json` binds the entire archive, including the
unchanged nested `PROVENANCE_COMPLETION.json` and V1 `COMPLETION.json`.

## Validation scope

The seven `ProvenancePairInputTests` cover admission composition, caller-path
replacement, build mismatch, nested-plan alteration, create-only output and
failure boundaries. Their intercepted boundary intentionally fails and never
constructs a successful native output.

The four `ActualNativeProvenancePairTests` require Linux for the real collector.
Three execute the original native ELF for positive Selection, NoUpdate and
later regression; the fourth uses the real failing `false` executable to check
failure retention. Positive model tests require `TRNM_NATIVE_HEAD_EVAL`,
`TRNM_NATIVE_HEAD_BUILD_MANIFEST`, `TRNM_NATIVE_HEAD_CHAIN_COMMIT` and
`TRNM_NATIVE_HEAD_CHAIN_TREE`; absence is a skip. Set
`TRNM_NATIVE_PROVENANCE_PAIR_ARTIFACTS` to a new directory to retain every file.
The built-in input is a controlled two-feature protocol fixture, with manually
specified head coefficients and supplied features. It is not a learned encoder,
real training trajectory, foundation-model forward or ordinary Agentd request.

Native observations must identify their own frozen commit/tree, exact ELF and
original build declaration. A passing source or input suite is not a native
qualification. Batch costs cover the owned collector and its descendants;
source/build preparation, training, storage, networking, energy and per-component
cost allocation are not measured. All authentication, learning, reward,
adoption, FinalUse, production and redispatch authority flags remain false.
