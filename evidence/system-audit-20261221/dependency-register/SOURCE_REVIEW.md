# Root dependency register: reviewed source continuation

## Outcome and scope

Target source: `98103e9187cf7ef7c1c6c548c238d98cd6b2d5f2`.
Previous declared review: `822b973426c3c40d6aab11c74ef7ee69f60257c3`.

The unchanged 56-test suite reproduced four failures and one error caused by the
Node Cargo manifest differing from its declared reviewed hash. The candidate
passes 57 tests, including preservation and refusal of the preceding exact
snapshot. This is source inventory maintenance. It grants no product, deployment,
transitive dependency or cryptographic qualification.

The semantic repair changes three files: the fixed register, its fixed checker
constants, and its regression tests. The complete publication patch also updates
only their three Git blob pins in the existing outer corpus. It changes no Rust source, Cargo file,
lockfile, crypto parameter, signature/verification rule, qualification flag or
gate predicate. The root README and its existing owner constraint are untouched.

## Review of the actual Cargo delta

The previous and current files were compared using the declared review commit
and the target source. The root workspace manifest and Cargo.lock are byte
identical:

| Input | SHA-256 at both revisions |
| --- | --- |
| trillionnium/Cargo.toml | 839b96802937793163c55ca63cc03837331bc53382d033840076d424c845e4e9 |
| trillionnium/Cargo.lock | 994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87 |

Among the register's 46 declared inputs, only
`trillionnium/crates/trnm-pon-node/Cargo.toml` differs. Its two added lines expose
`hia-generation-payment-native` and `hia-generation-settlement-native`.
The package metadata, dependency declarations, target dependencies, existing
features, default feature list and the two PQ feature mappings are unchanged.

The transitive manifest review covered Node, trnm-service-settlement and
trnm-generation-prepare-boundary. Their non-feature TOML data is identical to
the previous review. Their existing feature entries also remain identical.

| Selected new feature | Explicit path |
| --- | --- |
| Node payment | Node checked-bulk-fold + service-settlement payment |
| service-settlement payment | existing checked-bulk-fold + boundary payment |
| boundary payment | existing native + checked-bulk-fold |
| Node settlement | Node checked-bulk-fold + service-settlement settlement |
| service-settlement settlement | existing checked-bulk-fold + boundary settlement |
| boundary settlement | existing native + checked-bulk-fold |

Each of these three packages retains `default = []`. The existing boundary
`native` feature selects its already declared optional serde_json dependency.
Relative to the previously available checked-bulk-fold profile, the new paths
add payment/settlement feature selections, not new dependency packages or versions.

Source references:

- [Previous Node manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/822b973426c3c40d6aab11c74ef7ee69f60257c3/trillionnium/crates/trnm-pon-node/Cargo.toml)
- [Current Node manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/98103e9187cf7ef7c1c6c548c238d98cd6b2d5f2/trillionnium/crates/trnm-pon-node/Cargo.toml)
- [Current service manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/98103e9187cf7ef7c1c6c548c238d98cd6b2d5f2/trillionnium/crates/trnm-service-settlement/Cargo.toml)
- [Current boundary manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/98103e9187cf7ef7c1c6c548c238d98cd6b2d5f2/trillionnium/crates/trnm-generation-prepare-boundary/Cargo.toml)

## Implementation selections inspected

The service's existing methods select payment GP41, settlement GS42 and payment
readback GR43 wrappers only under the new features. The payment/readback wrappers
decode their typed query and call the borrowed original
`NativeFundingOwnerV1::observe_payment`. The settlement wrapper calls the
borrowed original `NativeGenerationOwnerV2::check_settlement_wire` with the
complete wire. They retain the caller's SQLite connection and recovery fences.

The boundary build script explicitly selects the payment V41, reobserve V43 and
settlement V42 builders. It keeps the Linux x86_64 GNU target restriction and the
explicit direct/selfhost backend selection. This review records those source
selections; it does not establish HIA runtime equivalence or production readiness.

Relevant files and exact Git blob/SHA-256 identities are recorded in
`validation.json`. No new cryptographic algorithm implementation or parameter
change was found among the 46 declared inputs. The declaration's
`transitive_dependency_closure_proved = false` remains unchanged; the review
does not promote a limited source list into a complete dependency proof.

## Fixed review identities

| Identity | Previous | Candidate |
| --- | --- | --- |
| review base | 822b973426c3c40d6aab11c74ef7ee69f60257c3 | 98103e9187cf7ef7c1c6c548c238d98cd6b2d5f2 |
| Node manifest SHA-256 | 3b9528aefbefdf75ed232cb48f495087dca0742054170ff9ec96ed2d9ec5e1a0 | 85e1469ad6e5b23c8e31771f16c364202ba054b3d6321081120c07fc9938dddb |
| canonical 46-input snapshot SHA-256 | 7858f121ad6fda2a4c242739fa4a1f9ecc8d86cbf21fcc1eba297f4a98cd8cad | 71463724da7252037b54f041556be80469f7c00f50be87a25f438c289f554388 |

The new snapshot is a literal checked-in constant. No runtime hash regeneration,
fallback, optional check, accepted range or gate relaxation is added.

The added test reconstructs the previous map with its original review base,
verifies the exact previous canonical digest, and verifies refusal by the current
validator. Relabelling that previous map with the new review base also refuses
because its frozen snapshot does not match. The previous Node manifest is also
added to the existing individually refused superseded-pin cases.

## Validation and evidence boundaries

Preflight `--audit` passed before preparation on the unchanged source repository.

The local validation fixture includes all 50 inputs needed by this suite. Its
source files match the target Git inputs: unchanged files came from the verified
5c2631ba sparse checkout and six absent formal inputs were fetched at 98103e.
The complete three-commit comparison between those commits changes none of these
50 paths. This is a targeted source fixture, not a full checkout. File identities
are recorded in `fixture-inputs.json`.

Run from the fixture root:

```sh
python3 -m unittest discover -s scripts/ci -p test_pq_root_dependency_register.py -v
python3 scripts/ci/pq_root_dependency_register.py --root .
```

- Before repair: 56 tests, four failures and one error, exit 1.
- After repair: 57 tests, zero failures/errors, exit 0.
- CLI inspection: exit 0, status HOLD, all 46 declared files checked.
- Patch whitespace, clean-base apply, applied-byte equality and reverse-apply
  checks all pass.
- The earlier fixture setup error from an initially omitted supporting JSON file
  is separately retained in baseline-tests.log; baseline-complete-inputs-tests.log
  is the exact reproduction of the repository's four-failure/one-error result.

The inspection still reports false for whole-chain qualification, production
activation, M15 production integration, transitive dependency closure and
source-revision attestation. Failure bounds remain unset.

Cargo metadata/compilation was not run because this environment has no cargo
executable. Full repository CI, hosted-head checks, prospective-merge checks and
HIA runtime acceptance were not rerun or claimed. The patch was not applied to
the shared checkout, and no commit, push or workflow dispatch was performed.

## Explicit outer pins and remaining fixed references

The final four-file patch is reviewed-dependency-register-with-outer-pins-98103e.patch.
Its SHA-256 is ba983185313ccf8679707771c832bc48f1196fda26869695c99cdbdcb9297877.

The target corpus contains 3,828 pinned blobs. Only the three reviewed paths'
blob values change. The other 3,825 pins, complete roster, assertions, provenance,
qualification data and every non-pin field remain exactly unchanged. The original
project-boundary regression suite passes all 28 tests, including refusal of stale
staged or pushed source despite a repaired mutable worktree. This is not a full
staged/push preflight over all 3,828 actual files; that remains for the full checkout.

Additional fixed references were found and deliberately left unchanged:

- config/pon/pq128-lifetime-composition-current-v3.json, input_manifests.root:
  review 822b973426c3c40d6aab11c74ef7ee69f60257c3 and register SHA-256
  f7d5acafefc33571663b483c0fbd17b55d33be98fcc1df4336de5aa4c2c2ac9a.
- scripts/ci/pq_lifetime_composition.py, INPUTS.root.sha256 at line 42, retains
  that same SHA-256. Its ordinary input-byte comparison at lines 461-464 rejects
  a changed input. The candidate register has SHA-256
  b480f2802ca8144495e6966ced88a0af31f0037fcda4f1b81aff3375cae00173.
- config/pon/pq128-lifetime-composition-v2.json retains its historical review
  975af9eb4a7f15b405de602552fa05021a176c11 and historical input identity unchanged.

No composition inspection, arithmetic, hardness or quantum analysis was executed,
and no such gate was changed. Consequently this patch repairs the targeted register
and its explicit outer source pins; it does not close the whole required baseline.
See four-file-validation.json and outer-pin-deltas.json for exact identities.
