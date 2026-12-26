# Pair the finite ML-DSA interoperability report with its Cargo build

In both observed profiles, the [unchanged report generator](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-crypto-primitives/tests/independent_backend/mldsa_native_differential.py#L238)
prints **0.1.1** for RustCrypto ml-dsa. The V10b lock, normal direct dependency selected by
Cargo metadata and compiler artifacts for the executed Rust example identify **0.1.3**.
The annotation keeps both labels and marks the mismatch. Consumers requiring
matching source labels should hold these records for correction. A similar literal
appears in [the separate two-oracle generator](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-crypto-primitives/tests/independent_backend/differential.py#L157).
That generator and any external Rust oracle require their own execution evidence.

| V10b Cargo profile | Rust binary SHA-256 prefix | Build observation | C checks | Rust checks | Vector set |
|---|---|---|---:|---:|---:|
| dev | ca22310e2ee6 | Existing target reported fresh | 391 | 396 | 210 |
| release | f83a038477a5 | New target compiled with optimization level 3 | 391 | 396 | 210 |

These local Linux x86-64 runs used rustc and Cargo 1.95.0 and a checked offline
dependency cache. Each used the same independent portable C implementation pinned to
834a90d5e846ffa1e1611bd24e160bb2e9b86d35. Its compiled image matched across runs.
The observation covers 20 fixed-seed signatures per build and the same 79 valid
and 131 invalid vectors. Repetition across profiles adds no new vectors.
Neither result certifies a deployment, an independent operator or the complete chain.

## What the annotation checks

The source recorder checked the complete V10b checkout before and after each of
metadata, example build and differential execution. The development profile reused a
previously compiled example. The optimized profile used a separate empty target.
The original C runner checked its inputs and binary bytes. [bind.py](bind.py)
joins the direct normal Cargo edge to the two library artifacts and the named
example in one successful build. It compares the example's path and digest to
the pre-run digest file, compiler output path, invocation, original test report,
stdout record and current bytes. The two library digests are post-run observations.
The evidence depends on the compiler, Cargo, source recorder and local host.
It supplies neither an independent build attestation nor a proof of machine-code
provenance. Preserve upstream results as written. For future runs, resolve the
version from the actual build and retain the separate observed field. If a build
or edge cannot be identified, leave the version unconfirmed.

## Review

From this directory, keep the sibling v10b_workspace_cpu helpers. Use Python 3.11 or newer.

```sh
python3 -B test_bind.py
python3 -B annotate.py | cmp - summary.json
python3 -B test_bind.py --source "$V10B"
```

The small public observations omit host paths. Their offline review verifies
consistency and the known mismatch. Live collection needs trusted private logs,
the original build products, a complete pinned checkout and the complete pinned
external C tree. Keep new output directories outside either source checkout.
Run with the indicated toolchain on PATH and the locked Cargo dependencies available.

```sh
bash observe.sh "$V10B" "$UPSTREAM" "$OUT_DEV" dev
bash observe.sh "$V10B" "$UPSTREAM" "$OUT_RELEASE" release
python3 -B bind.py "$V10B" "$OUT_DEV" | cmp - "$OUT_DEV/observed.json"
```

The convenience wrapper matches the observed command sequence, using a new warmed
development target for reproduction. It has been syntax checked. Original commands
ran with an equivalent in-session wrapper. Different paths and compilers can change
digests. The two recorded source observations retain their original identities.
