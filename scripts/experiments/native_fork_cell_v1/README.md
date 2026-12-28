# Following a native V6 fork into a resident Cell read

This experiment connects the original revision 17 quorum and continuity
configuration, ordinary PNW1 maintenance packets, funded M06 releases and
the current TCV1 loader on one Linux host. It uses historical public training
and scoring rows. Every address is loopback. The snapshots are replayed
after the node run. The active chain does not commit this experiment's TCV1
mapping. The experiment grants no current-use authorization, independent
evaluation, external settlement or Hepta service activation.

## Observations

The input is the reviewed native tree at
`11fe9cb8a315f42dc2c4e74c5b20764de029ffd2`. These are three distinct
observed states of the same run. The last state follows an alternative
branch beginning at height 184. All of its 22 packets completed real
maintenance, admission and activation processing.

| Snapshot | Visible generation | Active release prefix | Public hits | Settlement observation |
|---|---:|---|---:|---|
| First paid round | 76 | 6eacd22e | 24 / 25 | Two 500 unit claims |
| Second paid round | 204 | 488a4da5 | 25 / 25 | Two 500 unit claims |
| Heavier branch | 205 | 6eacd22e | 24 / 25 | First release restored, second absent |

There were 204 main packets, including the intervening continuity work.
Each round used two matching reveals and one missing reveal per candidate.
The two standalone second-round models each scored 23. Their combined
update reached 25. An equal-work fork at height 204 kept the existing tip
and state. At 205 the selected model changed, and the local generation
advanced. Each paid snapshot and the final active state survived a cold
reopen. The original second-round state remained retrievable at its old tip.

An initial assertion expected the fully claimed first release to remain
in the second active state. The first run failed on the absent key.
The existing executor retires a fully claimed non-current release. The
corrected test explicitly checks its removal, then compares the surviving
record to the original first paid snapshot in full. The separate first
four-test control passed. The corrected consensus-only replay passed.
The combined one-test replay and the combined full five-test executable
produced byte-identical JSON, SHA256
`2630afd02c972d032630db2fdfcb812ef41eb9b315fcdaed18960c98667b7f85`.

## What was loaded

The native store supplies the complete 7,756-byte ILM2 object. In this
fixture a 3,644-byte prefix, a 1,028-byte expert range and a 3,084-byte
suffix cover it exactly. The TCV1 version adds one 52-byte numeric
descriptor. The second model retains the first model root as its parent.
The loader profile binds the release, artifact and local runtime description.
A local packer distributes the data then closes and deletes its scratch
store. All providers know the manifests. None can supply the full version
individually. This uses fixed peer addresses and a local version catalog.

| Persistent V3 acquisition | Cold | Second version |
|---|---:|---:|
| Connections | 3 | 3 |
| Requests | 20 | 7 |
| Providers supplying payload | 3 | 1 |
| Chunks reused | 0 | 3 |
| Downloaded payload bytes | 7,808 | 1,028 |
| Application response bytes | 9,052 | 1,883 |

Response bytes and connection counts agree between the providers and the
receiver. The saved 6,780 payload bytes and 7,169 response bytes measure
incremental reuse in this layout. Request bytes, transport headers,
discovery and network maintenance are outside these response counters.
A single changed expert and a pre-populated receiver are strong assumptions.
The observation cannot establish WAN rates, long-term custody, one-provider
availability under failure or production throughput.

The receiver is reopened read-only after deleting all three provider stores.
The two versions occupy five unique resident chunks. The receiver store is
then removed before classification. Each snapshot selects exactly one
compatible version. A handle refuses the other version's pins. The resident
bytes decode through the real ILM2 decoder, match the original artifact
and round-trip exactly. The classifier checks that the base, router and
unused coefficient ranges are zero before using the two active rows. The
Python reference redoes both perceptron fits from the pinned public inputs,
builds all 3,855 coefficients, compares both artifact identifiers and every
prediction, and checks the final selection. There is no unseen-data claim.

## Repeat

Run `bash scripts/experiments/native_fork_cell_v1/run.sh` from a clean,
unprivileged Linux checkout with Rust 1.95.0. The script exports committed
inputs, adds one private test module to a disposable copy and preserves all
four original tests. It checks formatting, tests, complete measured JSON and
strict Clippy in an isolated target directory. It prints the retained output
directory. Production code and the repository test roster remain unchanged.
Offline readers are `python3 -OB scripts/experiments/native_fork_cell_v1/readback.py`
and `python3 -OB scripts/experiments/native_fork_cell_v1/test_readback.py`.
