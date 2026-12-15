# Private ML-DSA-65 derived-key cache

Two additive, self-contained HIA programs now implement preparation of the
actual derived public-key values and a verification continuation that consumes
them. They are separate from the earlier prepared-handle preflight. No frozen
owner, frozen mathematical helper, global component graph, root capacity,
signed domain or stored release format changes.

This is a source-first handoff. The actual Core checker accepted the preparation
program's 48 functions and the verification program's 41 functions. Neither new
program has been compiled to a native image or executed on a signature. Original
Rust comparison, actual owner integration and complete owner qualification
remain pending.

## Exact original contract

The generator binds the unchanged files at commit
017149cc83a910426d39eda5f1e63e515c7e8e2f and the original locked ml-dsa 0.1.1
archive, whose Cargo checksum is
add6b9d92e496f16f4526d68ff29da1483aba4b119baeab8bed3b9e3544a6f3d.
It checks both that lock entry and five exact archive members without extracting
the package into a vendor tree.

The original call chain is PqNativeVerifier::from_pinned_spki, followed by
VerifyingKey&lt;MlDsa65&gt;::new_from_slice and VerifyingKey::decode. The Rust
constructor expands A_hat, computes NTT(2^13 times t1), and computes
tr = SHAKE256(encoded public key, 64). Its verify path reads those retained
values. The existing HIA pa_public_init retains raw public-key bytes, while
mo_external_verify calls a path that computes them again. Reusing that old
handle alone therefore does not reproduce the original prepared computations.

These new files are the concrete implementation cut:

| File | Responsibility |
| --- | --- |
| [generate_ml_dsa65_prepared_v1.py](../../tools/generate_ml_dsa65_prepared_v1.py) | Exact source pins, four explicit private adaptations, complete dependency closure and deterministic generation |
| [ml_dsa65_prepared_key_v1.hepta](../../src/crypto/ml_dsa65_prepared_key_v1.hepta) | SPKI and key-ID admission, preparation and publication of actual derived values |
| [ml_dsa65_cached_verify_v1.hepta](../../src/crypto/ml_dsa65_cached_verify_v1.hepta) | Real signature verification using an immutable prepared value |
| [cache-source-binding.json](cache-source-binding.json) | Original file, crate member, retained function and generated function identities |

The exact constructor helper pf_key_id still checks the 1,974-byte SPKI and
computes the project key ID. The new HIA compares that ID with the supplied pin.
It then invokes unchanged md_sample_a exactly 30 times, unchanged md_t1_row
exactly six times, and the original Keccak helpers for tr. Sampled matrix
coefficients already represent A_hat; the constructor does not apply another
forward NTT to them.

## Immutable cache layout

The cache is exactly 36,992 bytes of private, key-bound data. Every polynomial
has 256 little-endian u32 coefficients in the existing HIA representation.

| Offset | Bytes | Value and lifetime |
| ---: | ---: | --- |
| 0 | 8 | P65CACHE tag, written only after all derivations succeed |
| 8 | 8 | Little-endian parameter identifier 65 |
| 16 | 32 | SPKI-derived key ID, compared with the construction pin |
| 48 | 8 | Little-endian cache extent 36,992 |
| 56 | 8 | Little-endian private format version 1 |
| 64 | 64 | tr, SHAKE256 of the exact 1,952-byte raw public key |
| 128 | 30,720 | A_hat, six rows by five columns, row-major |
| 30,848 | 6,144 | t1_2d_hat, six rows |

The cache contains neither a signature nor a previous authorization result.
Its tag and key ID are internal consistency fields, not a public capability,
trusted receipt or authentication of arbitrary caller-owned memory. Only the
future private constructor may attach this value to an actual held verifier.
The future C lifetime layer must not accept a caller-provided cache or
caller-provided success flag.

The old raw SPKI remains owned by the existing verifier for public-key getters
and the original cheap quorum preflight. The new cache does not duplicate it.
At the existing maximum of five roles with sixteen keys each, cache payloads
sum to 2,959,360 bytes. This is memory arithmetic for the existing contract;
it neither changes nor independently authorizes any root key-count capacity.

## Preparation transport and publication

The preparation entry uses the existing three-buffer foreign ABI: immutable
input, mutable unpublished cache, and mutable workspace.

The input is exactly 2,014 bytes:

| Offset | Bytes | Input |
| ---: | ---: | --- |
| 0 | 8 | P65PREP1 tag |
| 8 | 32 | Expected key ID from the actual validated root construction |
| 40 | 1,974 | Exact SPKI |

The raw public key begins at offset 62 and ends at 2,014. The first 32,768 bytes
of workspace are initialized before use and cleared on every admitted business
return. Output beyond the 36,992-byte cache extent is untouched.

After SPKI and pin admission, the constructor writes tr, all thirty matrix
polynomials, and all six transformed t1 rows. It publishes the ready tag last.
An admitted business failure clears the entire cache extent. A caller must
publish the owner only after the call itself returns zero; observing a tag
alone is not a publication or concurrency protocol.

## Cached verification continuation

The verification entry takes an immutable cache, a packet passed through the
ABI's mutable second slot but borrowed read-only, and a separate mutable
32,768-byte workspace. It never writes the cache or packet. The packet is:

| Offset | Bytes | Input |
| ---: | ---: | --- |
| 0 | 8 | P65VRFY1 tag |
| 8 | 32 | Key ID obtained from the held verifier selected by current-role preflight |
| 40 | 8 | Little-endian signature extent, exactly 3,309 |
| 48 | 8 | Little-endian exact message extent |
| 56 | 3,309 | Actual signature bytes |
| 3,365 | Message extent | Actual message bytes |

The complete packet is bounded to 1,048,576 bytes because the unchanged
keccak_update helper bounds its end offset. This is a private release-message
primitive. It does not establish unbounded general PqNativeVerifier message
parity. The original release metadata and compressed root signing messages
fit this domain without changing their signed bytes.

Four original functions receive narrowly recorded private adaptations:

| Private function | Original function | Exact change |
| --- | --- | --- |
| pc_matrix_row | md_matrix_row | Load a prepared A_hat polynomial into the same scratch location before the unchanged matrix product loop |
| pc_reconstruct_row | md_reconstruct_row | Select the cached matrix and t1 sources; preserve subtraction, inverse NTT, hint recovery and packing |
| pc_mu | mo_mu | Copy retained tr to the original scratch offset, then preserve the original pure-ML-DSA empty-context and actual-message hash continuation |
| pc_verify_parts | mo_verify_parts | Call the cached mu and row functions; preserve original signature processing, control flow and final comparison |

The generator asserts that the verification closure contains no md_sample_a,
md_t1_row, original mo_mu, original md_matrix_row, pf_key_id or tr_sha_init.
It also asserts that preparation includes the actual original expansion and
key-admission helpers. These are source facts, not measurements of a native
binary.

Every verification still decodes and checks the actual signature's hints and
z, samples c, computes NTT(c) and NTT(z), multiplies A_hat by z_hat, subtracts
c_hat times t1_2d_hat, computes the inverse NTT, applies hints, encodes w1 and
compares the actual challenge digest. There is no shortcut based on an external
verified flag.

The unchanged per-signature scratch regions remain distinct from the cache:

| Scratch offset | Extent for ML-DSA-65 | Per-signature use |
| ---: | ---: | --- |
| 0 | 232 | Keccak state |
| 512 | 64 | Read-only cached tr copied into work |
| 576 | 64 | New mu for this message |
| 640 | 48 | New challenge digest |
| 1,024 | Small temporary region | Domain bytes and XOF scratch |
| 2,048 | 1,024 | Actual signature challenge polynomial and its NTT |
| 3,072 | 1,024 | One cached A_hat polynomial used by the original product loop |
| 4,096 | 5,120 | Actual signature z polynomials and their NTT |
| 12,288 | 6,144 | Per-signature matrix-product and reconstructed rows |
| 20,480 | 6,144 | Cached t1_2d_hat rows copied into the original working region |
| 28,672 | 1,536 | Actual signature hint rows |
| 30,720 | 768 | Reconstructed w1 encoding |

Copying cached rows into these original locations deliberately preserves the
frozen mathematical loops. The design avoids repeated expansion and NTT(t1);
it makes no claim about elapsed-time speedup, allocation equivalence or service
budgets.

## Actual owner integration remains separate

No sidecar has been attached to an owner in this handoff. The remaining owner
implementation must preserve the following lifecycle:

1. During actual root construction, prepare each actual immutable public key
   after the original SPKI and key-ID checks, and attach the completed map only
   after every required preparation succeeds.
2. Bind each sidecar to the exact actual held verifier and current immutable
   verifier map. Keep role membership, thresholds, time, checkpoint and all
   other authorization decisions in their existing HIA paths.
3. Keep the same owner borrow throughout cheap quorum preflight, every actual
   signature verification, and same-call acceptance continuation. A successful
   signature return stays an internal result of that call.
4. For root rotation, prepare the complete new map as the original Rust root
   validation does. Publish it only with successful rotation. Failed rotation
   retains the old map, and old values remain alive until outstanding borrows
   finish. Generation changes do not authorize cross-map cache substitution.
5. A reconstruction API may share immutable caches only with the exact pinned
   initial root through the corresponding actual ownership mechanism. It must
   rebuild authorization state and reverify events. No current result, signature
   result, clock floor, checkpoint or history is reusable from this cache.

## Reproduction and remaining validation

Generation requires the actual locked archive as an explicit input:

    python -B hia/tools/generate_ml_dsa65_prepared_v1.py \
      --hia-root /absolute/original/hia \
      --ml-dsa-crate /absolute/cache/ml-dsa-0.1.1.crate \
      --output /absolute/staging

The same command with --check performs a deterministic byte comparison against
the two sources and their binding. It does not build or execute either program.
The source binding therefore keeps native and runtime qualification fields
false. Separate observations identify any actual checks that subsequently ran.

The first light runtime plan uses only the already retained normal signed
input corpus, whose SHA-256 is
f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3.
For the actual keys and original signing messages, a standalone harness will
prepare each key once, invoke cached verification for each actual signature,
and compare the results with the unchanged old HIA verifier. It will check
input/cache immutability, output tails, workspace clearing and buffer guards,
then reuse one immutable cache for multiple actual messages. Root rotation
uses separately prepared new-root keys. No malformed inputs or historical
failure experiments are needed for this normal path.

The independent full Rust reference must then replay the same input-only
corpus through the original APIs. A match with only the old HIA verifier
cannot substitute for that comparison. The later actual sidecar integration
needs its own source-bound full-owner gate and actual lifetime observations.

Native compilation, normal signature execution, original Rust comparison,
prepared-expansion work qualification, full owner integration, allocator/panic
parity, production activation and retirement are all pending.
