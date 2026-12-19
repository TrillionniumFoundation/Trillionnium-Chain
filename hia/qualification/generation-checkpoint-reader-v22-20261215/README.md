# Physical generation checkpoint reader V22

The publication worktree actually rebuilt and executed both native backends
from `b2f1a3cbc9fa10c843239175f0d11c17fd96bcf5` plus the explicit checkpoint
source and inventory overlay. All 187 bound producer inputs remained unchanged.
The independent original source was clean commit
`44741f8fbd3315f1a2abdc567d715149cbdac898`, with Rust tree
`590c080d68b458b7cfc574ed368bb7bfc271a63c`; all 1,754 original input identities
remained unchanged. This run is not relabeled as execution of a later commit.

`result.json` records 12 actual native reads, comprising eight successful
complete 72-byte checkpoints and four inconsistent-history refusals. Each
backend read four successive physical journal histories at the same SQLite
path, observing three checkpoint changes. Six independently materialized
original databases were then read by a freshly compiled original public Rust
method. Every native observation completed before the first oracle invocation.
No expected checkpoint or Witness response was an input to the native reader.

| Backend | Actual image bytes | SHA-256 |
| --- | ---: | --- |
| Selfhost | 2,390,312 | `6d663060eb85453b90491488fa42ad25ee1e790d4feb6b234c1ca2ef7551a69c` |
| Direct | 2,413,016 | `f808b5b220f2edc66c1d96ae2ac83656de613fb00ae8ad73688458205ba8f3de` |

Both identities equal the earlier independently rebuilt checkpoint qualification
images. Each image contains four native HIA objects and three unchanged physical
provider objects. The HIA emitter's actual output, complete linked machine text,
every permitted relocation, actual SQLite call targets and sole public export
were checked. Original Cargo and compiler outputs are retained by the full
execution directory, along with the real database observations, raw HIA audit
states and command streams. The JSON files here retain their identities and
results, not a substitute execution.

The independent public CI driver rechecks 23 qualification command stream pairs
and ten build command stream pairs per backend, then verifies the actual images,
linked machine instructions, raw snapshot metadata/history, complete published
checkpoints and unchanged output guards. Its retained-evidence review also
refused seven deliberate changes to scope, counts, image freshness, oracle
inputs, case coverage, command streams and returned checkpoint bytes. That
review adds zero native calls and is explicitly distinct from fresh public CI.

Two ordinary layouts are reflected in the reader: Cargo's root library may be a
hard link to its own fresh private dependency artifact; a payload-root failure
stops the original snapshot continuation before the malformed row is complete.
Successful histories require the entire physical snapshot. The inconsistent
payload case requires its completed metadata prefix, refusal and wholly
unchanged caller output; it does not claim a complete successful snapshot.

The workflow `generation-checkpoint-v22.yml` checks out its exact triggering
producer, the genuine original source and the pinned Hepta source. It prepares
the original locked inputs, rebuilds everything and executes the full native and
original comparison afresh. Both successful and failed outputs are uploaded.
Missing inputs or mismatched evidence fail the job.

This unit supplies the physical reads needed by the separate V22 mutation
coordinator. The test fixture materializer is not a native writer. This result
does not qualify durable successor creation, Witness CAS, complete error-domain
equivalence or production Node activation. All nine whole-chain completion
gates remain open and all 26 original packages remain retained.
