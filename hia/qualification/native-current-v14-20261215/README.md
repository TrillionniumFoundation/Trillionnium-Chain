# Native current-readback composition v14

The actual normal regression passed on ai395 under Runtime job
`1a27a4c3439-10ced-1dc19`, in 91.996 seconds. It freshly built and executed
Selfhost and Direct, then executed the separately compiled, unchanged v11
original public oracle. The source was **b328 plus the published ca487 Worker
workflow and staged v14 implementation/CI**. These observations retain that
source identity; the new public CI workflow runs again on its exact triggering
commit.

## Original observations

| Observation | Actual total |
| --- | ---: |
| Native readback / Witness Current calls | 14 / 14 |
| Readback / Witness HIA stages | 56 / 126 |
| Physical effect calls / real clock reads | 112 / 56 |
| Sign and self-verify / reply verify / transport | 14 / 14 / 14 |
| Complete separately closed SQLite snapshots | 28 |
| Private native owner pairs | 4 |
| Independent original public comparisons | 7 |
| Original readback fields compared | 9 |
| Proof callbacks | 0 |

All 1,950 captured source records were identical before and after execution.
The original 250,000,000 ns Current limit was retained. The normal cases cover
prepared, repeated, appended and cancelled records, a cold owner/service,
a valid unknown record and a subsequent known record on the same owner.
Real ML-DSA-65 signing/self-verification, reply verification, UnixStream and
DurableWitness executed. The retained traces connect the signed point,
v13 private `last_verified`, the HIA-framed v11 input and both snapshot
checkpoints. Original fixture writers still use their actual Rust authority
and mutation APIs; their setup calls are separate from the seven independent
public comparisons.

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| Original result.json | 1,125,067 | `464f3737c7aa72dfd1637409a2e7558c2a44826fa16592e1406d9b28da0e1ca2` |
| Selfhost linked image | 2,546,552 | `3f3ab38a8862751049a9454e2e8dcad7bcc667c17bd36837848c2f91f30cdd7e` |
| Direct linked image | 2,573,936 | `c92fab47dc47b8f0d8deea6002ea0b3bdaad267e249d611f9856152edc0b98ba` |
| Compact original-receipt archive | 130,648 | `c32873443254f528cdc21effb906ab77a6e9dafe8fd43d11c7b744b0ac1882f2` |

`v14-normal-original-receipts.tar.xz` contains seven original JSON receipts,
individually indexed by `receipt-manifest.json`. The complete 2,051-file,
219.6 MB execution directory remains at ai395 `/var/tmp/c010-v14-01`.
Native images and raw audit spans are in that complete directory and are
not included in this compact archive. The public workflow retains its own
complete exact-head success or failure output as a GitHub Actions artifact.

## Source controls

The unchanged migration-inventory and component-partition suites passed all
88 tests in 191.001 seconds. `source-controls-03.log` is the original output.
The two earlier outputs are preserved: the restored Worker source scope
initially omitted 18 original formal inputs and two original q24 source
records, and the first command did not set the fixed compiler source root.
Those exact Git-bound inputs were restored; the tests and partitioner were
not edited. Full test discovery then reported 2,321 tests and zero import
errors, and the original component source capture admitted 6,210 records.

The private v14 ABI qualifies the normal composition. Canonical authority
construction, physical crypto/transport providers, inherited deadlines,
Advance/CAS, complete error equivalence, full Node integration and package
retirement retain their explicit boundaries. All nine repository completion
gates remain open; whole-chain and production flags remain false.
