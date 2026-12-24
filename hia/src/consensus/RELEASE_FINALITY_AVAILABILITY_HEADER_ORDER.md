# Native ordered Release Finality V2 availability certificate header

This first availability-phase entry consumes the immutable original
bundle, committee, and context as the established `RLFL0001` envelope.
It composes the existing ordered loads, committee, trusted-context, bundle
and [statement phase](RELEASE_FINALITY_STATEMENT_ORDER.md). No external
classification or caller-produced verification facts are accepted.

After the statement prefix succeeds, the new native phase follows the
unchanged public reader's first certificate in order:

1. Exact availability certificate shape (`body`, `votes`) and exact nested
   body shape (`context`, `view`, `phase`, `value`). Shape mismatch is 25.
2. Decode the unsigned view from zero through 2^63−1 (Integer=16).
3. Check phase, decode/compare context digest, then decode/compare statement
   value digest, then require availability view zero. A phase or valid
   digest mismatch or nonzero view is Certificate=20; reached bad digest
   syntax is Digest=26. Later fields do not mask an earlier refusal.
4. Require a votes array and element count from the already verified quorum
   through the already verified committee size (Vote=21). Count traversal
   only skips structurally valid JSON values. It does not inspect any vote
   shape, nested body, signer, or signature. It may stop as soon as another
   element puts the count above the committee size.

Success atomically publishes the existing 408-byte statement facts followed
by availability view and structural vote count (two u64 LE fields, 424
bytes total). Failures leave output unchanged; success preserves its suffix.
The caller scratch bound remains 17,088 bytes, with no writes beyond it.
Internal staging is disjoint and released inside the call. Direct retains
the 1 MiB incoming bound; wide observations are confined to the existing
explicit Selfhost private profile. Local transport, allocation and
workspace failures are not relabeled as retained Rust semantic errors.

```bash
python -m unittest hia.tests.test_release_finality_availability_header_order -v
```

The locked original differential checks exact staged bytes and public
error classes. It intentionally observes prefix success when an individual
vote signature, later vote shape or commit certificate would make the
original public operation fail. The output is not acceptance of a vote,
availability certificate, or complete finality bundle. The remaining
certificate stages must preserve per-vote body/signer/signature checks
in their original sequence; validating all later votes first would change
error precedence. No trusted-source or production Node authority is added.
