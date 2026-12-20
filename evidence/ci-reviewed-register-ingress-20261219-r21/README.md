# Reviewed CI source registration and bounded context fixture

## Scope

This change is based on `7f8a1446177e9f39050548528f77f09feba1aec1`.
It repairs two source-validation maintenance problems and preserves the existing
`HOLD_NO_GO` status and all qualification fields.

The root-dependency register is a declaration and source-identity checker. The
current registration is refreshed only after an explicit comparison of all 46
declared files with the previous reviewed revision
`822b973426c3c40d6aab11c74ef7ee69f60257c3`. Forty-five files are byte-identical.
The remaining file, `trillionnium/crates/trnm-pon-node/Cargo.toml`, already
contains two payment/settlement feature-forwarding entries at the current base.
The lockfile is unchanged. The manifest, checker and expected current test
identity now bind this reviewed source set. Historical source identities remain
in the tests, including an additional refusal test for the preceding reviewed
registration. No runtime identity regeneration is introduced.

The authenticated-ingress workflow context test previously added a long
synthetic environment key to a 489,946-byte workflow. Its longest fixture
became 490,005 bytes and reached the existing 490,000-byte limit before the
context validation it intended to test. The fixture now uses `PROBE`;
that case is 489,991 bytes. Each fixture first asserts that it is inside the
unchanged limit, then checks the original job-context refusal. The actual
workflow, size limit and validation order are unchanged.

## Actual validation

Two separate original unittest commands completed:

- Root-dependency register: **57 passed**, including the original historical
  controls and the one added refusal case.
- Authenticated-ingress CI: **16 passed** after five tracked Python imports were
  materialized byte-for-byte from the fixed base commit.

The exact successful stderr streams are included as
[register-57.stderr](register-57.stderr) and
[ingress-16.stderr](ingress-16.stderr). Both successful commands returned zero
with empty stdout. [VALIDATION.json](VALIDATION.json) records source identities,
commands, counts, original result identities and the limits of the evidence.

The first combined management event retained the successful 57-test result but
failed when the ingress receipt test could not import the sparse checkout's
missing `hia` package. No substitute package or placeholder initializer was
created. Five actual tracked imports from the fixed commit were restored; the
57 tests were not repeated.

The subsequent ingress command passed all 16 tests, while its enclosing manager
retained `FAILED_POST_EVENT_IDENTITY`: the raw Git index serialization changed
from 8,774,454 to 8,774,446 bytes. The original pre-event raw index was not retained,
so the precise eight-byte representation difference is not established. This
failed management status has not been rewritten as a pass.

A separate read-only event then verified every one of the 53,109 index entries
(path, mode and blob identity) against the committed base tree. The staged diff
was empty. All 5,595 materialized source files, including the four reviewed
changes and five restored imports, matched the saved pre-test source inventory;
the complete present/absent inventory was unchanged. HEAD, tree, refs, status and
the raw index remained unchanged throughout that read-only verification. It ran
no tests and is reported separately from the earlier manager.

## Evidence boundaries

This publication contains the four source changes and a small public evidence
subset. Complete command streams, original failed manager records and full
source inventories are retained separately by the audit owner. The public
subset is not a complete replay environment.

No Rust production code, Cargo lockfile, workflow or algorithm is changed.
These functional source checks establish neither model quality nor consensus,
end-to-end authentication or production qualification. Existing unresolved
items and historical results retain their original meaning.
