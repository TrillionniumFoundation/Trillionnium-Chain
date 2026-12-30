# Original Executor reference qualification on the current source

This evidence supports the source wiring change in the `native-executor` job of
`.github/workflows/hia-native-migration.yml`. The job creates a detached sparse
worktree at the real ancestor `1309b9fd38d95090447a0e9c5f0dd7b52b52ac87` for the
unchanged original-reference qualifier. Its current HIA implementation and Rust
adapter continue to come from the candidate checkout.

The original qualifier returned
**PASS_WITH_EXPLICIT_ORIGINAL_SAFETY_DEFECT** after all **5,274 original corpus
cases and 5,274 HIA native calls**, with the original source pins and command
budgets unchanged. It recorded 27 expected original-version panics, 131 original
unsafe cases, and 181 established model differences across all seven strategies:

| Strategy | Recorded model differences |
| --- | ---: |
| 0 | 13 |
| 1 | 29 |
| 2 | 11 |
| 3 | 9 |
| 4 | 17 |
| 5 | 14 |
| 6 | 88 |

The 181 differences and 131 unsafe cases are the original qualifier's explicit
categories, not newly waived failures. This result does not establish a whole
Executor-crate native rewrite, a whole-chain native rewrite, production
activation, or success of a new GitHub Actions run.

## Source and checkout evidence

The complete original six-file reference pins match the historical commit.
Actual Cargo metadata from the complete 1,710-file historical Cargo workspace
and the 599-file sparse reference was compared after normalizing only the two
worktree root paths. All 28 workspace packages and the full normalized metadata
matched. The 822 admitted current candidate inputs and the historical source
remained unchanged throughout the original qualifier execution.

The actual failed predecessor CI job used an initially empty Chain repository,
`fetch-depth: 0`, and an unfiltered fetch of all branches and tags. The separately
shallow, filtered Hepta checkout is a different repository. The pinned checkout
action's source and actual bundled runtime were also inspected. The historical
reference is a verified ancestor of the current Chain HEAD. These observations
are recorded in `checkout-history-admission.json`; a new remote CI result is
still pending.

The installed workflow is 491,224 bytes with SHA-256
`869411fce88c7bb8eeb7f829fe9eb75e757fd75827e27d820dcdd2afca94e631`.
The minimal diff changes only the existing `native-executor` run block. All
other jobs, the original qualifier, source pins, command scope, time budgets and
failure evidence handling remain unchanged. The source installation receipt
also records an unchanged Git index and HEAD.

## Files and complete archive

`executor-original.json` and `driver-result.json` are byte-for-byte copies of
the actual original result and controller report. The historical metadata
receipt, checkout admission, workflow diff/review, source installation receipt
and complete evidence seal are also preserved here. `inventory.json` records
the exact identities of this compact evidence set.

The complete external archive is identified in `archive-identity.json`. It
contains 3,392 regular members, including the full current/reference inputs,
original command streams, failed preparation attempts, and three retained
actual Cargo artifacts. Its 28,828,491-byte compressed payload is not copied
into this directory.

The unchanged original NativeModule removed its own temporary HIA shared
object. Its actual run digest and receipt remain in the result; no subsequently
reconstructed shared object is represented as the executed artifact.
