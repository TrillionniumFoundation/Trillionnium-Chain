# Native signing matrix cache V24

V24 reuses the 30 public ML-DSA-65 A-hat polynomials during the rejection
attempts of one private signing call. A new HIA auth unit retains the original
sampler, polynomial arithmetic, rejection order, encoding and signature
self-verification. The original PQ authority and owner remain unchanged.

The cache begins at work offset 131328, holds 30720 bytes of polynomials and a
30-bit validity mask, and increases private work capacity to 162056 bytes.
It is cleared at signing initialization and at terminal cleanup. It is not a
persistent cache across keys or requests. Diagnostic helpers measure the same
stages independently and are not linked into the production owner.

## Actual native ownership

[owned_emitter.hepta](owned_emitter.hepta) is compiled and executed to emit the
owned carrier. The independent derivation checks its complete ELF against the
frozen original and admits only the two bytes that enlarge auth work capacity.
The original 55 public exports, ownership rules and the separate profile and
verifier workspace sizes stay unchanged. Four real native objects are linked;
their full machine text and relocations are checked in both plain and observed
images. The plain image contains no resource-observer callbacks.

[owned_lifecycle.py](owned_lifecycle.py) invokes the real owner with a separate
allocator observer. It checks every one of four allocation refusals in signing
and construction, consumed seeds, two deterministic signatures, streaming
signing and verification, and complete wiping of the 162056-byte workspace.
The observer marks three tail bytes after real HIA terminal cleanup so the
caller's final wipe is checked separately from the HIA clear.

The first development reader accidentally expected streaming operation 7 before
8. The unchanged original corpus and independent carrier instructions establish
8 as sign-statement and 7 as verify-frame. The corrected reader requires the
exact sequence `[8, 9, 10, 7, 9, 10]`, records every observed operation and retains
the original mapping check. The earlier failed observations remain failures;
the correction changes no runtime decision or acceptance limit.

## Independent original comparison

[qualify.py](qualify.py) builds and executes both native backends from fresh
outputs, runs the lifecycle observer, and runs a fixed public-owner signing
corpus without supplying original results to the native caller. Five owned
keys are reused across 50 inputs. Each input produces two actual signatures,
one successful verification and two explicit rejection observations.

The fixed inputs include 34 complete retained Witness messages followed by
16 cases covering four additional keys and messages of 0, 1, 251 and 1024 bytes.
The Witness inputs came from two retained signing-deadline failures and the
first 32 complete pairs in a fixed lexical diagnostic series. Inputs were not
selected by measured runtime. Their complete 34460-byte JSONL is pinned by
SHA-256 `5c1ee7501184cd33cfcad6711a8a05df104bd57d726cb36909d0a44590bbf883`.

A separate genuine original checkout supplies unchanged Rust production
methods. Its complete crypto library tests run with the original Cargo test
profile in a fresh locked offline target. A separate locked offline
`cargo build --lib --profile test` in that same target produces the actual
library used by the adapter. A test executable does not supply that library:
the first combined development run passed all original library tests, then
stopped because its test-only Cargo invocation had emitted no crypto rlib.
That run remains a failed observation. Its volatile raw evidence was not
recovered after the execution environment disconnected. Qualification after
source recovery is retained independently. A small adapter links the explicitly
built original libraries and runs after all native corpus calls. Complete public keys,
key identities and all signature bytes must match. Each native call retains
wall and process CPU times; neither timing is substituted for a whole Witness
request budget.

Run the bounded gate with the pinned HIA compiler, toolchain and Cargo cache
already available, with the platform tools resolved from `/usr/bin`:

```bash
python -B -m hia.platform.pq_sign_matrix_cache_v24.qualify \
  --output /absolute/fresh-evidence \
  --original-root /absolute/genuine-original-checkout \
  --rust-bin /absolute/pinned-rust/bin
python -B -m hia.platform.pq_sign_matrix_cache_v24.readback \
  --evidence /absolute/fresh-evidence \
  --source-root /absolute/current-chain-checkout
```

[readback.py](readback.py) rechecks actual command streams, source intervals,
linked images, resource observations and complete original/native output pairs.
The recorded evidence root binds both original Cargo target arguments. Readback
can check an extracted retention tree by locating the five linked rlibs at their
recorded relative paths and verifying their complete identities. Original
absolute command paths and result bytes remain unchanged; unrelated Cargo
build-cache files are not required for this readback.

The CI driver binds the same run to its exact triggering commit and fresh
prepared inputs. Historical local execution is not relabeled as execution of a
later Git commit.

## Remaining scope

This component qualifies a bounded signing corpus and resource lifecycle when
its gate passes. Complete PQ authentication coverage, stack/register erasure,
constant-time behavior, Witness transport and 250 ms request qualification,
default Node integration and whole-chain package retirement require their own
unchanged acceptance gates. No production activation is performed here.
