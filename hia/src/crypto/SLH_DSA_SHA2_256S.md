# Native SLH-DSA-SHA2-256s verification

This module implements the complete SHA2-256s public signature-verification
arithmetic for the Pure, empty-context profile used by the original RootV3
OpenSSL EVP method. It reconstructs FORS, WOTS+, all eight XMSS trees and the
hypertree root from the full signature. It does not accept a caller-supplied
digest, intermediate root, verification flag or success receipt.

## Original contract and standards

The original reference is
trillionnium/crates/trnm-crypto-primitives/src/pq_root_v3.rs, specifically
DualFamilyRosterV3::verify_signature for RootSuiteV3::SlhDsaSha2_256s.
That method imports and round-trips the canonical SPKI, constructs
openssl::sign::Verifier::new_without_digest, and calls verify_oneshot on
the original message. Its default EVP context is empty and its message mode
is Pure SLH-DSA.

The independent algorithm specification is [FIPS 205](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.205.pdf),
particularly Algorithms 8, 11, 13, 17, 20 and 25, the SHA2 instantiation in
section 11.2, and the SHA2-256s row of Table 2. The fixed parameters are
n=32, h=64, d=8, h'=8, a=14, k=22, lg(w)=4, len=67, m=47.
The public key is 64 bytes and the signature is exactly 29,792 bytes.

[OpenSSL's SLH-DSA documentation](https://docs.openssl.org/3.5/man7/EVP_SIGNATURE-SLH-DSA/)
defines the Pure encoding, empty default context, deterministic-signing
option, and explicit message-encoding bypass used only to construct negative
controls. This module always hashes 00 || 00 || message in its outer
Pure encoding. It has no selectable context or prehash mode.

## Private borrowed-buffer ABI

The sole tested byte export is f0(input, output, work) -> u32.
All three buffers belong to the caller; this function allocates no owner and
retains no references after returning.

Input starts with four little-endian u64 words: public-key length (64),
signature length (29,792), message length (0 through 33,024), and reserved
zero. The header is followed by the 64 raw public-key bytes
PK.seed || PK.root, the complete signature, and the original message.
No trailing bytes are accepted. The maximum input extent is 62,912 bytes.
These framing words are a private test/component ABI, not RootV3 wire bytes.

The message cap is the original MAX_MESSAGE_BYTES_V3. Empty messages are
accepted by this low-level primitive, matching the private EVP method;
the original public quorum API separately rejects empty messages.
Raw keys bypass SPKI transport only at this arithmetic boundary. A future
RootV3 owner must perform the existing exact SPKI, suite and identity checks
before invoking this primitive.

Output requires 32 bytes. Only after every authentication step completes and
the reconstructed root equals the supplied public root are those 32 bytes
written. Output after byte 32 is unchanged. Every refusal leaves all output
bytes unchanged. Input is always unchanged.

Work requires 136,192 bytes. Entry validates the complete frame and both
mutable extents before writing work. Short buffers and malformed framing
leave all three buffers unchanged. Validly framed but invalid signatures may
change scratch; work after byte 136,192 is always unchanged.

| Status | Meaning |
| --- | --- |
| 0 | Complete reconstructed root equals PK.root; output contains that root. |
| 1 | Mathematically rejected signature. |
| 100 | Malformed private frame, lengths, reserved word or message extent. |
| 102 | Output or work buffer too short. |
| 103 | An internal native SHA helper rejected the fixed bounded operation. |

## Arithmetic and scratch layout

The implementation uses the existing native SHA-256 and SHA-512 components.
It never delegates verification to Rust, OpenSSL, Python, a subprocess or a
host callback. The Rust/OpenSSL and hashlib implementations are test oracles.

H_msg computes SHA-512 over R || PK.seed || PK.root || 00 || 00 || M,
then one MGF1 SHA-512 block over R || PK.seed || inner || 00000000 and keeps
47 bytes. The first 39 bytes contain the 22 fourteen-bit FORS indices, the
next seven bytes select the 56-bit tree, and the last byte selects the leaf.
The final four unused bits in the FORS digest region are ignored as required.

The complete 22-byte compressed address is rewritten before each hash;
changing address type never retains stale WOTS/FORS fields. F uses
SHA-256 with the seed padded to 64 bytes. H and T_l use the first 32 bytes
of SHA-512 with the seed padded to 128 bytes. FORS hashes all 22 roots.
WOTS+ reconstructs 64 message chains and three checksum chains, and hashes
all 67 endpoints. XMSS uses the leaf index to order every sibling pair.
Each hypertree layer consumes the next eight bits of the tree index.

| Work range | Role |
| --- | --- |
| 0 through 131,231 | Existing native SHA state, schedule and digest workspace. |
| 132,256 through 132,383 | Public seed and zero padding. |
| 132,384 through 132,405 | Complete compressed address. |
| 132,416 through 132,479 | Ordered authentication pair. |
| 132,480 through 132,511 | Current node. |
| 132,512 through 133,215 | 22 FORS roots. |
| 133,216 through 135,359 | 67 WOTS+ endpoints. |
| 135,360 through 135,426 | 67 message/checksum digits. |
| 135,440 through 135,486 | Complete 47-byte message digest. |
| 135,504 through 135,567 | Inner SHA-512 digest. |
| 135,568 through 135,575 | Pure prefix and MGF1 zero counter. |
| 135,600 through 136,143 | Public diagnostic FORS, WOTS+ and XMSS roots. |

The public intermediate roots support independent test comparisons. They are
scratch observations, not authorization receipts, retained capabilities or
proofs that another signature was checked.

## Scope

This is the missing SLH mathematical primitive, not a complete RootV3 owner.
It does not establish a trusted roster, enforce the ML-DSA-87 AND SLH 2-of-3
quorums, reserve the shared verification budget, apply a RootState transition,
consume a nonce, persist a journal or authorize an external effect. Those
responsibilities remain with their corresponding owners and migration gates.
The source adds no signing API and makes no side-channel or FIPS validation
claim.

## Independent verification suite

The complete CI-compatible test suite consumes the repository's existing
scripts/ci/prepare_pq_provider.sh preparation: OpenSSL 3.5.9 from the exact
source archive SHA-256
603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a.
It requires the explicit TRNM_HIA_SLH_PROVIDER_ENVIRONMENT and
TRNM_HIA_SLH_PROVIDER_RECEIPT paths. Missing preparation is a test failure.

The existing ML-DSA provider reader checks the successful real smoke,
source pin, preparation script and actual executable, configuration headers
and static archive identities. The SLH test additionally checks the exact
provider path roster and rejects extra or duplicate environment fields,
changed receipts, linked inputs and unbound Cargo/Rust/loader/OpenSSL
overrides. Cargo must report static=ssl and static=crypto from that exact
prefix. The original Rust adapter explicitly links that directory, both
executables must have no dynamic libcrypto/libssl dependency, and the real
Rust EVP entry asserts the same exact OpenSSL version. All prepared identities
and inputs are checked again after the complete native differential run.
No system-provider fallback or test skip exists. The original RootV3 source's
minimum OpenSSL requirement and its actual verification method remain unchanged.

The test-only Rust fixture appends a caller to a byte-identical original
pq_root_v3.rs. It uses the original six-key roster constructor, locates the
supplied canonical SHA2-256s SPKI, and calls the unchanged private signature
method. Other roster members are inert shape fixtures and never grant any
authority. No verification method or branch is replaced.

A separate hashlib implementation checks all public FIPS intermediate roots.
It is additional localization evidence, not a replacement for the original
EVP acceptance oracle. The native implementation uses no test-oracle code.

This source exposes a reusable slh_verify core and a mechanical f0 wrapper,
so a future native owner can include the same admission and arithmetic body
without duplicating it.

The recovered files form a fresh candidate. A prior development observation
on OpenSSL 3.5.9 with one signature does not qualify this source or host.
Only a successful new run of the complete suite establishes this candidate's
development result. Global migration and production-activation gates remain
separate.

The earlier recovered-host run used OpenSSL 3.5.5, whose pkeyutl refused an
empty input buffer before reaching EVP. That complete run remains a separate
development observation. The CI provider run retains the real Rust OpenSSL
Signer::new_without_digest(...).sign_oneshot_to_vec(&[]) empty-message fixture
with the same temporary private key and prepared static library. That
signature is randomized. Other positive
message lengths retain explicit deterministic CLI signing, with a separate
randomized nonempty case. The unchanged original private verifier accepts or
rejects every supplied signature, including the empty-message signature.


### Running with the existing pinned provider

The ML-DSA component job already prepares this provider. Assign this module's
two test methods to that same disjoint component shard and give its normal
qualification step the two explicit environment paths:

    TRNM_HIA_SLH_PROVIDER_ENVIRONMENT="$RUNNER_TEMP/hia-ml-dsa/provider.env"
    TRNM_HIA_SLH_PROVIDER_RECEIPT="$RUNNER_TEMP/hia-ml-dsa/provider-receipts/pq-provider/provider.json"

For an isolated development run, first run project preflight, create a fresh
RUNNER_TEMP directory and an empty absolute GITHUB_ENV file, and invoke the
unchanged scripts/ci/prepare_pq_provider.sh with TRNM_CI_RECEIPT_DIR set to a
fresh observation directory. Export the two SLH path variables to those
actual outputs and run:

    python3 -B -m unittest hia.tests.test_slh_dsa_sha2_256s -v

The test records 30 real-preparation integrity refusal controls separately
from the 131 original verification observations and both native backends.
The native byte module does not depend on any OpenSSL binary or receipt.
