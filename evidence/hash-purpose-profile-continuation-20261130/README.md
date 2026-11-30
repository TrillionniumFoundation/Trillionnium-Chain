# Hash-purpose selected-profile source continuation — 2026-11-30

This is a source-consistency repair on top of Chain PR #1043, parent
`84391b147bca0b183a1108f2a7439c7e8b910fc3`, tree
`ffe604c2e1fee6e64b0597b94549c95b54451e88`. It retains the prior archived
admission correction. No cryptographic or production qualification is granted.

## Original hosted failure

At exact #1042 source `fac333f1ba9c0c376a0987f65bb2a8181a437130`, the original
CPQ1 run [46346496454](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46346496454)
failed at `hash-purpose-controls` on ARM64 (job `141609879222`) and X64
(job `141609879659`). Both original 33-method runs contain one error and one
failed assertion: the selected-profile JSON no longer matches its old reviewed
source pin. The independently recorded tested tree is
`d52b633e616e02dd61d7ef61588fb47e6810ef32` on both machines.

Original artifacts are retained in the archive, not replaced by a prose result:

- ARM64 artifact `15344765864`, 178,946 bytes, SHA-256
  `ecfb423f686e80c67b29790893014108f4ccd9e997dc7ebc5c63273b551e76c7`.
- X64 artifact `15344850752`, 180,517 bytes, SHA-256
  `f788d3589d77fc30326b4e531f6171b57c48a39bd5e577539a8092fd16bb4152`.

The artifact includes each original archive plus its full extracted source
receipts and raw child command streams. The local original 33-method run
reproduces the same one error and one failed assertion.

## Reviewed change

`SOURCE_REVIEW.json` records the sole changed input among 31 declared sources.
The selected-profile JSON is 2,378 bytes in both versions. Its mapping reference
changes from 51,950 bytes / `cdeb71748f624e6270eb3dad4e1e2d61619ef6f9d6beaab3bf082c1c38fb5939`
to 52,806 bytes / `d05a61be2ba0335b53c66327007fae470cf2eb9731c1ce14b2a06d3b2f100176`.
Its actual profile, image, FRI parameters, exclusions and theorem limitations
are unchanged. The other 30 source inputs retain their exact existing hashes.
This PR does not change that profile JSON or the mapping it references.

The hash-purpose manifest now pins the existing profile JSON's current SHA-256,
and the reader's independent reviewed-source-map literal follows this explicit
review. The 19-use semantic digest remains
`29189f8e96a255472577479d46204b2b403a1f8e27806da6aa616e417ced0b5b`.
The reader never regenerates pins. Existing tests that reject self-repinning,
semantic changes, omitted sources and promoted qualification remain unchanged.

The current corpus map updates the existing manifest, reader and sole-plan rows.
Its 2,613 frozen paths, 60 replacements, 34 additions and 2,647-path union remain
unchanged. The two current-reader identity literals follow those exact bytes.
`PRESERVATION.json` records function-AST and original-test preservation, old
sole-plan byte suffix preservation, and unchanged qualification.

## Local verification and limits

See `RESULTS.json` for completed counts and `RAW_EVIDENCE.tar.gz` for the original
stdout, stderr, command receipts, before/after sources and source patch. The
candidate original hash-purpose controls pass 33/33, CPQ current-gate controls
pass 8/8, and mandatory named metadata controls pass 131/131 (18 current + 113
frozen), with zero failures, errors or skips. Preflight passes for 26 packages,
and the exact-parent patch check passes;
full source readers preserve HOLD and the original bounded-profile guards.
A first local CPQ reader call encountered two missing historical README files
in this partial checkout. That failure is retained. Hydrating the exact #1043
blobs, without altering any guard, lets the complete reader pass.

The native Cargo suites and strict Clippy must still run on the new exact
published commit. The archive is not a new hosted-native result. Source checks,
metadata tests and hash widths do not certify cryptography, useful learning,
independent users, Hepta FinalUse, native payment, reward, consensus credit or
production activation. All original false/null qualification values remain.
