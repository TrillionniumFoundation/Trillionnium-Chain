# Bounded TCP replay of learned layouts

The [input builder](adapter_inputs.py) reads all 32 fitted adapters from
the [CPU archive](../README.md). Each trial starts with a complete parent
of 64 aligned FP32 base chunks and one zero-filled chunk. The target
either stores the adapter in that slot or folds it into the matrix and
retains an empty slot. This experiment uses **one 65-chunk manifest**
per version. The earlier outer-code experiment used separate single-chunk
manifests and shards. The two byte budgets describe different operations.

The [Rust test](layout_fetch_v1.rs) uses the original native M09 database,
TCX1 recipe encoding and decoding, bounded TCP server and delta fetch.
It alternates the order of the two layouts by seed within each condition.
The source manifest and caller pins are prepared in the same test. Only
chunk responses are fetched via TCP. Each trial uses a fresh consumer
database reopened after packing the parent, one local provider, one
request at a time, two seconds per request and an overall 15-second limit.
The cap is 70 connections and 70 × 16,393 response bytes for either layout.
The delta operation reserves both complete payloads and 130 chunks.

The client checks the manifest, byte counts and materialized result.
The test joins the provider, removes the provider database directory and
the first output, reopens the cache read-only, verifies both versions and
materializes the target a second time. The fixture's expected files are
kept separately for comparison. It accepts no model, grants no authority
and sends no bytes outside loopback. Both adopted and declined candidates
are evaluated as hypothetical transfer requests.

## Observations

A release-mode Linux run used Rust 1.95.0 in an isolated checkout at
`6cbb57f21b32488b17cf3eb191c6f35e3940e5bd`. The [64 records](trial1.jsonl)
match the [input roster](roster.json). The sender and receiver agree on
34,097,440 total application response bytes across 2,080 connections.
Every cold result matched. Each recipe was 2,872 bytes and was supplied
locally. It is excluded from the TCP counters. The receiver counts the
nine-byte header in each response. Requests, TCP/IP headers and any
retransmissions are outside these measurements.

| Layout | Trials | New payload per trial | Connections | Response bytes | Median fetch ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Separate factors | 32 | 16,384 | 1 | 16,393 | 3.7605 |
| Folded | 32 | 1,048,576 | 64 | 1,049,152 | 8.0960 |

All 32 pairs had shorter elapsed intervals with separate factors in this
run. Median within-pair saving was 4.2825 ms. The timer spans the native
delta fetch through materialization, including original base checks.
It excludes preparing a provider, recipe construction, the later cold
read and inference. The trials share one machine, code path and synthetic
family. No WAN latency, public service rate, independent replication or
chain TPS is measured. Use the selected layout's own semantics. The CPU
experiment observes FP32 differences between folded and separate execution.

Run `python3 -B summarize.py` and `python3 -OB test_summarize.py` from
this directory for the [reader](summarize.py) and [checks](test_summarize.py).
Run `bash scripts/experiments/adapter_layout_v1/tcp/run.sh` from a clean
project root on nonroot Linux with Python 3, NumPy 2.3.5 and Rust 1.95.0.
The [runner](run.sh) builds in a new temporary directory and checks fresh
output against that run's exact input bytes, including all folded results.
Different FP32 backends can produce different folded file digests.

## Second clean build

The [second capture](trial2.jsonl) comes from a new build at
`7660e8409f419f2704f5b4d5c2b6fd83c080417a`. The host was shared with
other work. All 64 records match the first run in every field except the
elapsed timer, including order, file and manifest IDs, counts and complete
response bytes. Median time was 6.396 ms with separate factors and 43.761
ms with the folded matrix. The median paired difference was 35.8875 ms.
All 32 pairs still favored separate factors. This large between-run
variation limits inference about the effect size. Neither run isolates
the cause of the change. Both captures remain separate. The reader
returns both summaries by default and one for a fresh run.
