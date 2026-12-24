# Typed single-phase release finality certificate

`release_finality_certificate.hepta` implements the bounded, ordered checks
of the retained Rust
[release-finality V2 phase certificate](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs).
For one availability or commit phase, it validates the enclosing body,
the quorum count, every actual nested body and strictly ordered distinct
signer, and the original strict signature over the canonical nested body.
It publishes the original pair of facts: enclosing view and observed
signer count. An earlier bad signature wins over a later malformed typed
body. No results are published on a partial walk.

The caller is responsible for canonical JSON shape and syntax, independently
trusted context and statement pins, committee identity and key validation,
and safe quorum selection for this roster. This kernel checks the supplied
typed roster is strictly ordered and unique, admits only members, and
counts actual verified votes against that roster and quorum. It does
not derive the committee/context ID, combine the two phases, decide model
quality or certify long-term retention. No checked fact grants signing,
installation or production authority.

## Private ABI

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32`. All integers
except phase tags are u64 little endian. Exact bounded extent is required;
input remains immutable. The HIA-owned 288-byte staging buffer holds only
checked body identities and the current signer/signature for exact reuse of
the native strict vote verifier, and is dropped on success or any refusal.
The first 140,800 caller scratch bytes may change when a signature is
checked. The suffix is untouched. The entire output remains unchanged on
any refusal; success writes view at offset 0 and signer count at offset 8.

| Input offset | Width | Field |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFC0001` |
| 8 | 2 | Actual enclosing phase and expected phase, tags 0 availability, 1 commit |
| 10 | 6 | Reserved zero |
| 16 | 8 | Enclosing view |
| 24 | 64 | Enclosing context and statement IDs, 32 bytes each |
| 88 | 64 | Owner-expected context and statement IDs, 32 bytes each |
| 152 | 8 | Owner-validated positive quorum, at most member count |
| 160 | 8 | Member count, 1 through 32 |
| 168 | 8 | Vote count, 0 through 32 |
| 176 | 32 × members | Prevalidated strictly increasing roster keys |
| After roster | 176 × votes | Nested vote rows |

Each nested vote row contains: phase tag at 0, seven reserved zero bytes,
view at 8, context at 16, statement at 48, signer at 80, signature at 112.
All keys and signatures are already decoded original bytes. The typed
checks match the original order for admitted local framing. Framing and
resource statuses have no original equivalent.

| Status | Meaning |
| --- | --- |
| 0 | This typed phase certificate passes; view and count published |
| 1 | Malformed private frame, roster order or typed tags |
| 2 | Output capacity after successful verification |
| 3 | Insufficient private scratch |
| 4 | Native allocation refused |
| 5 | Unexpected crypto library failure |
| 16 | Original `Integer` |
| 17 | Original `Certificate` |
| 18 | Original `Vote` |
| 19 | Original `Signature` |

Qualification calls the original private Rust certificate function from the
complete unchanged original source using exact locked Node dependencies,
and runs original fixture and maximum-roster synthetic controls through
both independent native emitters. The synthetic fixture seeds are public
test-only values and fixture signatures confer no permission.
