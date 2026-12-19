# Worker native inspection in its genuine donor context

The ca487 GitHub execution (run `49569043437`, artifact `16896990764`)
passed complete original reference suites 390 + 5 + 5, formatting and strict
Worker Clippy. The candidate stopped at the persisted source-roster check.
Of its 28 source entries, only the intentionally extended component manifest
differed from the genuine d762 native package. The original failing run remains
FAIL; its candidate suites were not executed.

The regression rebuilt the actual candidate from its original retained CI
Git bundle using exact Rust, offline dependencies and two build jobs.
The fresh ELF is 10,011,632 bytes, SHA256
`ebf7d0ce8ae4988fe642ce39987fe6e3b8a6f2b30e71cc7cd147fd4aaf1ec996`.
The unchanged original inspector reproduced the exact refusal in the genuine
candidate source directory. The new v10 helper then invoked that same inspector
in a separate process rooted at the genuine clean d762 donor. All nine roles,
49 native objects, 116 globals and complete section/relocation/cache checks
passed. Full donor source captures and native manifest/ELF identities were
unchanged across the successful inspection.

`regression.json` indexes the original results, rebuilt-candidate command,
one-field mismatch, raw inspection and source interval receipts.
`rebuilt-candidate-build.json`, `fixed-inspection.json` and
`exact-inspection-mismatch.json` retain the associated original JSON bytes.
The retained CI artifact lacked a candidate ELF because its old phase copied
the executable only after successful inspection. The new phase preserves each
real Worker/test executable before its inspection. The fresh regression ELF
is explicitly a rebuild; it is not relabeled as the missing CI binary.

This is a focused native inspection regression. The complete selected-candidate
test suites and full source-pair acceptance require their own fresh execution.
