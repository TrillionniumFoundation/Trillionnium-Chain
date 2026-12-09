# Model evaluation freeze: exact-source retained evidence

The qualified source is commit `99c21b9708728475e67e30ae911974fad1f57991`.
This directory is an evidence-only successor. Its publication does not claim
whole-workspace CI for the successor commit or completion of the whole-chain HIA rewrite.

## Final gate

The exact source ran `python3 -B -m unittest
hia.platform.model_evaluation_freeze.test_integrity
hia.tests.test_model_evaluation_freeze`: three tests passed in 48.943 seconds.
The qualification used the actual complete original Rust crate and its public
freeze function, with unchanged production bodies and original profiles.
It compared 210 original cases with both native backends: 420 byte-equal
comparisons, plus 21 local controls per backend. Complete Value bytes and
both hashes were compared. Before/after source checks passed, including
4,400 distinct exact Git source files.

The admitted scope is `linear-model-evolution-dev-v5` with
`native-public-evaluation-quorum-dev-v2`, the original fixed 128 round blocks,
and typed ASCII caller values. Installed configuration authority, node tag-24
admission, State/View owner integration, runtime host proxy, and whole-chain
qualification remain unclaimed.

## Files and readback

- [Canonical archive](model-evaluation-freeze-99c21b9-evidence.tar.xz):
  17,170,352 bytes; SHA256
  `86658a39c98f0f5e3024a6597f5e748ae2a3e9705f0d9fcfaee18dd6c51a26f4`.
- [Member manifest](manifest.json): every payload member's size and SHA256,
  exact source manifests, qualification scope, and retained attempt descriptions.
- [Packaging receipt](archive-receipt.json): final gate identity and independent
  complete readback of all 281 archive members, including the internal manifest.

The archive retains the actual original Rust test executable, both native
ELFs, build receipts, source manifests, corpus, raw subprocess input/output
streams, command logs, and reports. Cargo targets and duplicate original
source copies remain on the qualification host; their complete source
manifests and exact Git byte verification are retained in the archive.

The first gate's missing-include source-admission failure remains under
`history/gate1`. The successful earlier gate remains under `history/gate2`
and is explicitly not the final exact-commit gate. Only `final` supports
the limited qualification above.
