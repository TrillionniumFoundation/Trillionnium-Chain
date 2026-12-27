# TAP 21 SDK exchange using the measured Chain executables

The [unchanged SDK runner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-crypto-primitives/tests/independent_backend/tuf_sdk_differential.py)
returned success for both [recorded Chain builds](../v10b_mldsa_identity).
The same 132 expectations were observed per profile. No result grants production
activation, release authority, deployment identity or full updater qualification.
The SDK's generic key dispatcher did not register this ML-DSA type by default.
These checks use the direct signer and verifier APIs.

| Endpoint | Accepted | Declined as specified | Total |
|---|---:|---:|---:|
| SDK 1.5.1 | 42 | 24 | 66 |
| Rust metadata adapter | 37 | 29 | 66 |

Each row uses the endpoint's own scope. The SDK supports more metadata
values than the bounded product profile permits. The two sides matched
their individual expectations, including the 18 positive seed/metadata
combinations. Repeating the corpus with the second build adds no new cases.

## Inputs and recorded scope

The initial local Python package version 50.0.0 did not meet the runner's
required version. A separate local package directory was installed offline
from the one wheel with the exact digest in the V10b
[model environment file](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/scripts/ci/model-runtime-current-cpu-v2-requirements.txt).
Installed package files were compared to the wheel and the imported extension
was hashed. The observed Python was 3.12.16 on Linux x86-64, cryptography
50.0.2 with OpenSSL 4.0.3. CFFI 2.1.1 differed from that environment file's
2.0.0. The comparison exercises the isolated SDK runner only.

The SDK tree is pinned to [15064ca6](https://github.com/secure-systems-lab/securesystemslib/tree/15064ca640222edba024af9f13191fa5dbad3825/securesystemslib).
The runner checked all 46 files and recorded 34 loaded module digests.
Each original JSON output is preserved with the matching stdout digest and
oracle identity. The executable hashes differ, while the case decisions
and imported SDK files agree. The evidence does not include third-party
software distributions, an updater state machine or any deployed keys.

## Recheck

From this directory, execute

    python3 -B test_sdk.py
    python3 -B verify_sdk.py

With the original separate V10b checkout and the SDK source tree, also run

    python3 -B verify_sdk.py --source "$V" --sdk "$SDK"

The offline checks recover the original summary bytes, compare individual
decisions and bind both examples to the earlier Cargo observations. They
do not launch a new SDK process. The optional source check also compares
the SDK subtree and imported modules to the pinned Git object bytes.

To repeat one original public control in a freshly provisioned environment,
use one recorded example per invocation and a new output file. Use only
the public test materials, with the original project and SDK versions.

    runner="$V/trillionnium/crates/trnm-crypto-primitives/tests/independent_backend"
    python3 -B "$runner/tuf_sdk_differential.py" --source "$SDK" \
      --chain-oracle "$EXAMPLE" --report "$NEW_REPORT"

A fresh report has its own wall time and executable identity. Preserve it separately.
