# Rust-only consolidation source audit (2026-12-25)

This is a source-only audit snapshot of the original 134 mixed Rust refs against
candidate `e7678c80e103f9c104e785a4fb9323dd81788f1c`. It does not inspect or
publish any private historical evidence. Nine separately reviewed original
Rust heads are already strict ancestors of that candidate, not of main.
HIA refs are outside scope.

Of 6,200 previously divergent non-evidence branch/path pairs, 3,198 now have an
exact current Git blob-or-absence match. The remaining 3,002 pairs represent
400 distinct old blob variants over 291 paths. All 400 old source blobs were
available and compared to actual committed current source.

- 30 old variants are exact prefixes of their current file and 65 are ordered
  line subsequences. These are structural observations, not proof that every
  operation or changed caller is semantically equivalent.
- 47 variants have no current file under that path, principally old
  historical fixture-bound tests and external integration candidates. Some
  functionality moved to current modules or independent fresh fixtures;
  a missing path is not itself a missing capability.
- 255 variants need actual semantic review; two are shorter exact current
  prefixes and one a current ordered subsequence. Current stronger guards,
  generated inventory and updated dependency selectors must not be reverted
  merely to obtain an old blob match.

See [the source-only structural ledger](RUST_SOURCE_VARIANT_AUDIT_20261225.json)
and [the separately reviewed no-rollback mappings](RUST_SOURCE_NO_ROLLBACK_REVIEW_20261225.tsv).
The second ledger gives concrete current protections and the scope of actual
tests, keeping host-environment failures separate.

This audit grants no authority to delete a remote branch: ancestry in verified
actual main, exact source-equivalence/adaptation or a separately authorized
archive strategy, current remote head, and no ongoing unique work must be
considered. It does not declare historical mixed branches merged.
