# Source-only research reconciliation

This opt-in package restores the original W1 current-v3 research program from
[the exact historical source tree](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/333100a43639326f7156956f85d10717521e1aec/formal/pon-nakamoto-v1/w1_current_v3).
The original manifest, Rust sources, and README are preserved byte-for-byte.
The [original configuration](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/333100a43639326f7156956f85d10717521e1aec/config/pon/w1-risc0-migration-current-v3.json)
is likewise preserved with **all qualification flags false**. The package
stays outside the default Chain workspace.

The old README's historical migration observation is available at the
[immutable historical report](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/333100a43639326f7156956f85d10717521e1aec/docs/security/RISC0_MIGRATION_CURRENT_V3_20261218.md).
That source records original fresh proof generation and later independently
executed verification, along with earlier failures and unresolved migration
conditions. Those observations remain historical; the old evidence archive,
receipts other than the already-retained original v2 test input, and HIA
research artifacts are not restored or relabeled by this package.

The [original research lock](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/333100a43639326f7156956f85d10717521e1aec/formal/pon-nakamoto-v1/w1_current_v3/Cargo.lock)
(Git blob `be7976e96402db7ae617a31c4dfd15cb0103c815`,
SHA-256 `c5528eff9a5585cd38e8fb42ca31dd46f949a25947a14beb092b49a23ac9359d`)
is frozen as historical evidence. On current Chain source
`7ed7968f4e2e594fee33c9e8b389751ade6bd144`, the original lock was
actually rejected by Cargo with --locked. The independent current-source
lock is newly resolved, not an original proof dependency identity.
The only package version replacement is ML-DSA 0.1.1 → 0.1.3, and
the superseded duplicate thiserror 1.0.69 and thiserror-impl 1.0.69
are removed because current Chain protocol uses thiserror 2.
Feature-derived zeroize dependencies are retained. All 11 locked RISC Zero
family package identities and archive checksums, and all common exact
package-key checksums, are unchanged. The separately scoped lock now has
307 records; SHA-256 is
`82aa886317a8bb553122fbc50e56fa74025c08bf8667a1d597f2e26010103930`.

The original fixed five public v2 test files are already retained in Chain;
the program independently checks their existing byte and SHA-256 pins. Do
not regenerate or reinterpret them as new proof evidence. Rebuilding a guest,
generating a new normal proof, independently verifying that new proof, and
approval of migration or production use are separate obligations. No
current proof use, deployment, post-quantum claim, or consensus admission
is authorized.

## Current-source local native observation (not proof or admission)

The isolated current-source candidate was actually compiled on Linux x86-64
with Rust 1.95.0 and a locked offline graph, bounded by a 2-CPU cgroup and
8-GiB memory limit. The original four profile tests and ten relation tests
passed with zero failures, ignored tests or filtered tests. Strict all-target
Clippy and format checks passed. The original stale-lock failure was preserved.
The profile test log SHA-256 is
`576a5ecfca4f4ae30f7a4565c802d851aeec46fdb65482f78d073af010d48b3e`;
the original relation test log SHA-256 is
`a3d95e128a16c220ce2551554ef2403119125691bfc9f6b53e905a909f7c85f1`;
the strict Clippy log SHA-256 is
`d2e3e73c6fe80090ad69f3bd403fb06343a82744983a32a5e55c8880cd869dae`.
These are local native test observations, not hosted CI or a transferable
proof receipt. The original full relation, retained guest ImageID, selected
3.2.0 verifier context and old-profile refusal were tested. No new normal
proof was generated or independently verified in this run.

The current aggregate source `6b9de63e890dee32e15f284adfe3bd02fa6da7b0`
has byte-identical tested W1 relation/image/wire source, original v2 fixtures,
crypto/protocol crate trees, and workspace lock/manifest compared with the
tested 7ed source. This source equivalence is not a new whole-chain test.
