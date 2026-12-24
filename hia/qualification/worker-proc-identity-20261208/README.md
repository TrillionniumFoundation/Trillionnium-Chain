# Exact Worker process identity qualification

The actual source commit is
[`0d089ed255d5881794044603634062ee7994cafd`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/0d089ed255d5881794044603634062ee7994cafd).
The [component contract](../../src/worker_agent/PROC_IDENTITY.md) describes the
unchanged original parser, its private ABI and the remaining owner operations.

The [development report](report.json) binds the two completed tests to that
exact clean commit and tree. Rust 1.95.0 compiled the selected, unchanged
original `Identity` and `parse_identity` declarations. Each of the Direct and
Selfhost native backends matched all **366 original observations**, including
three genuine procfs rows from an owned child: invalid UTF-8, a live identity
and its unreaped zombie identity. Another **15 native controls** checked
input limits, error precedence and preservation of output/scratch bytes.
Both tests passed in **1.251485034 seconds**, with no failures, errors or skips.

The exact original-source and component-partition suites subsequently passed
all **60 tests** in **54.685 seconds**. Two earlier 60-test attempts each had
two genuine source-binding errors: the isolated sparse checkout first omitted
the tracked formal directory, then two original q24 source manifests. Those
files were hydrated unchanged, the entire 4,164-input source roster was
checked, and the full suite was rerun. Both failed logs remain in the archive;
no predicate, test roster or budget was weakened.

The [canonical evidence archive](worker-proc-identity-evidence.tar.xz) retains:

- Both native machine images and all build receipts, including the exact
  composed source identities and explicitly declared helper sources.
- The actual compiled original fixture and executable, original request and
  response streams, and their byte counts and SHA-256 values.
- Every native input and actual observation, complete test logs, source
  copies, the execution collector and the subsequent packaging script.
- A member manifest independently checked by reading every archive member
  back after construction, plus the earlier remote original observation.

The source commit uses the pinned compiler SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
Direct and Selfhost shared-object hashes are respectively
`da2945b062f7974127ae8c8594935939aa6660cc566117230d1a7c0336d6b5b3`
and `93d0e847837886fdb12ef99cb3e9aa330707cffc48e37ac4a97260e61381447b`.

This qualification covers the parser's real native execution. The test
orchestrator acquired the procfs rows; native descriptor acquisition, pidfd
ownership, descendant supervision, cleanup and complete Worker integration
are separate operations. No hosted CI success, old-package retirement,
whole-chain native replacement or production activation is inferred.
