# Worker children source successor

This source successor admits one reviewed change to the three ordinary Worker
owner files. It does not edit the original identity transition contract or its
validator. The new contract is [source-transition.json](source-transition.json),
SHA-256 `08a7b71706a616542b65e138c448489ee2db1bd7ccf25467f16ed5db47392a87`.

## Two exact stages

The intermediate source is the real published Git commit
`c27883a1f33f76c5dfde82d4743d051f853a0f67`, tree
`42bd9e0f56f2ca832bf68b1794f1e4f9a5a28e50`. The complete predecessor files
are exactly the current endpoints of the original identity contract.

| Owner file | Children hunks | Original identity hunks |
| --- | ---: | ---: |
| `trillionnium/crates/trnm-worker-agent/Cargo.toml` | 1 | 1 |
| `trillionnium/crates/trnm-worker-agent/build.rs` | 2 | 2 |
| `trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs` | 4 | 5 |

The children edits add the opt-in feature, loader declaration/call, native
adapter, exact cfg branches around the original token loop, and ordinary
selection tests. Full byte identities, literal UTF-8 hunks and byte offsets
are checked in both directions. No other source edit is projected.

The original [identity contract](../worker_proc_source_v1/source-transition.json)
retains SHA-256
`61f632e3f372e32f141071b0c48054aa870e7443b5f649b6dc78a3a5964ab911`.
Its [validator](../worker_proc_source_v1/source_history.py) retains SHA-256
`cedca080b95ebae613b30276c5ad055c376419eaa6d407e008ba03779c891068`.
The unchanged validator actually runs in an owned temporary source view using
the exact c278 files and the original ten producer entrypoints. It proves the
real phase2 parent `350b9d52cbe33ebdfe728065b0b261e37e7850a3`, tree
`a99e011b83f73024c5cde2a7d7b5837afddc0ecd`, and its original 1/2/5 transition.
Both Git ancestry checks and actual trees/blobs remain required; replacement
objects and lazy fetching are disabled for the successor's Git reads.

The physical checkout is never rewritten into the historical view. Its input
bytes, modes and HEAD are checked across historical validation. Malformed or
changed contracts, an unrelated predecessor, changed original publishers,
unreviewed owner bytes and reordered or substituted transition chains refuse.

## Current publications

The x64 publisher remains
`hia.platform.worker_proc_source_v1.publish`. Its current proof uses
`trnm.worker-proc-children-current-source.v1` and binds both frozen contracts.
It requires the actual ordinary identity and children publications before
capturing its inputs. The children publication contributes all 32 inputs and
both native output files. All 18 retained x64 carriers and 56 output files,
the original native production commands, their deadlines and their fixed
archive bytes remain required. Any original identity proof is preserved.

The ARM publisher remains
`hia.platform.worker_proc_arm_source_v1.publish`. Its current proof uses
`trnm.worker-proc-children-current-arm-source.v1`. The finite additions in
[arm-source-additions.json](arm-source-additions.json) extend each source-name
union. Removing exactly those reviewed additions must recover the original
independent roster's count, byte length and SHA-256. The nine original roster
pins are unchanged. All nine native carriers, 30 outputs, nine original native
reports, the flush/snapshot reports, original producers and actual physical ARM
requirements remain required.

The Node publisher remains `hia.platform.node_integrated_source_v3.publish`.
It requires the 18 x64 carriers, the two identity outputs, the two children
outputs and all nine ARM carriers before emitting its six Node archives with
49 members. Original Node and TCP output-cycle refusals remain in place.

Source admission does not replace native production or execution. Stale
ordinary publications must be emitted again by their original producers.
An identity-only v1 proof cannot qualify the children source. Historical
results are not current qualification; ordinary ARM Worker execution and
native ARM children qualification remain false in these source proofs.

## Controls

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest -v hia.tests.test_worker_proc_children_source_history
```

The original Worker, ARM and Node publication suites remain required after
their complete current publications are emitted. The original identity source
controls still execute their unchanged validator on the exact intermediate
Git view; the new suite separately tests physical children sources and both
directions of the complete chain.
