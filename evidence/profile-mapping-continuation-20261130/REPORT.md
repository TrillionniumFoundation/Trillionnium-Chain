# Current proof-profile mapping continuation

## Problem and source identity

Parent: e0991042067e775e90ad9604a4bf1890b8cdc754, tree 0c46be992070170f9f40d12832287591eceeb163 (PR #1041).
The retained current QROM mapping is 52,806 bytes with SHA256 d05a61be2ba0335b53c66327007fae470cf2eb9731c1ce14b2a06d3b2f100176. Three consumers still bound its former 51,950 bytes / cdeb71748f624e6270eb3dad4e1e2d61619ef6f9d6beaab3bf082c1c38fb5939.
The strict bounded reader consequently refused the mapping before the other controls could run. The local original 39-test profile suite reproduced the hosted failure: six failures and 26 errors, exit 1. The full original local stderr is included, including negative-control mismatches masked by the stale byte cap.

Hosted observations:
- [Proof-profile head job 141585853821](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46338978324/job/141585853821).
- [Repository-truth head job 141585853617](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46338978154/job/141585853617): upstream-security suite ran 14 tests, one error from the same stale mapping bound.

## Change

Eight existing paths change. The proof-profile contract, upstream-security register and route registry bind the actual current mapping. The independently pinned route source-set digest, profile descriptor in the workflow/test and the explicit six affected current-corpus rows are updated together. The current-corpus reader binds the resulting map and union.

The mapping itself is unchanged by this continuation. Its reviewed parent change records the native Dalek lock continuation. The current source roster remains 146 selected local inputs; the profile descriptor still binds the same 16 project and six saved proof inputs. Their source identities remain subject to the existing readers.

The original frozen corpus of 2,613 entries is unchanged. The current union still has 60 replacements, 34 additions and 2,647 entries.
New current-map SHA256: 3e825dcf7d38e3fec1e1688edda55fcd47d8141612c83d4823ad6b8c7f838f6f.
New union SHA256: 17e38411dcaa8c1760ae3f0739a0f90d76f41cc78b0b2857ce1f53465d27e176.
New selected profile descriptor: ec0905baff7184b9a4a5d2a2359e04af8ee8feaea28707988a7e89fcacadaff1.
New route source-set digest: a3c0e1d013e2b5675c9b0f8bad11512b90b43adc217540c6b345788608fbadba.

No refusal branch, byte cap, proof parameter, historical proof fixture, legacy BASE, approved-profile list, pressure-test budget or production activation is changed. All eight paths retain their parent's 100644 mode.

## Actual validation

On an isolated exact-parent checkout on ROG, Python 3.14:
- project-preflight: exit 0, 26 packages.
- Before change: original proof-profile suite, 39 tests, failures=6/errors=26, exit 1.
- After change: original proof-profile suite 39/39, upstream-security 14/14, route audit 28/28. All 81 tests pass.
- Exact expected-descriptor reader: exit 0.
- Scoped diff check: exit 0.
- Eight candidate byte hashes are identical before and after the successful gates.
- Durable PTY dpty-1c94acc9b89ce9dd3e30947d99421496b0e13ac80815a34521320767094b9efa ended exit 0 with complete archived output.
- Gate receipt SHA256: 192a3a277c9a5cb667b029575387e6af791c3fc3dde3cd10d9a3fb052bb94256.

The reader still returns PROFILE_BOUND_UPSTREAM_REVOKED_HOLD; current_proof_use_eligible, production_activation and whole_chain_pq_qualified are false. Successful source correspondence does not qualify the withdrawn upstream proof system.

Two earlier full sparse-worktree patch-export attempts failed while reading an unrelated missing promisor blob. The first happened after the before suite and candidate write, the second before any after-suite execution. Those attempts are preserved. The successful run exports and checks exactly the eight changed paths with --no-renames and performs all three original suites against actual hydrated files. It does not interpret a patch-export failure as a test failure or claim that the sparse checkout verifies all repository bytes.

The full 2,647-entry current corpus is validated here at the declared-map / union-identity level in the controller, not as an entire locally materialized source tree. The original hosted complete-source gates remain required on the published commit. No hosted result for a different commit is inherited.

## Evidence and publication

EVIDENCE.tar.xz contains the original before failure, successful raw stdout/stderr, exact-descriptor output, source manifests, selected-input hydration records, scoped patch, the runner and both parent/candidate bytes of the eight files. FILES.json binds every archive member.
The two hosted failures are represented by explicitly labelled excerpts plus original complete-log byte counts, hashes and source URLs. Those excerpts are not presented as the complete hosted logs.
The attached RESULTS.json and source manifest allow independent correspondence checks. Later hosted results must name their actual source commit.

GitHub publication uses the session's authorized connector after the requested HeptaRuntime channel failed to return. No merge, protection change or deployment is performed.
