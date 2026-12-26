# Integrated x64 Node and Worker evidence

The first integrated code candidate is `fb533828c6ea15e9711baea9df7b2a43748490c7`, a merge of
`1851ea0373889c0b6d3ef2705f13ef6b23a44986` and
`9e081861ec1b6eccb6c6ff6fb828c2f2fb64dfa4`.

## Source and emission

[Node publication](node-publication.json) records six freshly rebuilt archive
groups and 4,685 captured source inputs. The groups contain 29 initialization,
2 directory-sync, 2 database-metadata, 2 owner-metadata, 12 path-primitives, and
2 existing-owner objects. All archive members, complete executable text,
symbols, relocations and producer receipts passed the unchanged validators.

[Worker publication](worker-publication.json) records the actual rebuilding and
installation of all eleven active v6 archives. Their machine archive and member
bytes match the retained predecessors. Current caller bindings include the
reviewed shell integration inverse and the distinct leaf interface. The prior
v5 metadata remains unchanged.

## Ack diagnostic correction

The corrected code candidate is `7afff1eb6fb4d45c2daf5957d2c88ee579b01bc3`.
The retained generic Ack diagnostic factory failed on both x64 and AArch64
because its invalid UTF-8 fragment used the slice parser's ending width for a
streaming parser error. The correction preserves the required closing quote,
uses the streaming failure position, and checks the entire synthetic extent
with checked arithmetic. The ordinary Ack history domain remains unchanged.

[Native diagnostic regression](ack-diagnostic-native-regression.json) records
the exact original failure and all six corrected tests on real Linux AArch64,
including the unchanged original five tests, twelve position vectors and the
terminator byte-bound refusal. This is a focused native module result; the
ordinary Worker Cargo matrix is recorded separately.

[Fresh Node publication after the correction](node-publication-after-ack.json)
rebuilds all six groups and captures the corrected module among the same 4,685
source inputs. The [archive comparison](node-after-ack-archive-comparison.json)
confirms that all 49 published members keep their original machine bytes.
The [first refresh invocation](node-failed-attempt-r4.json) was refused because
its pinned-toolchain environment variable was absent; no archive was installed.
The successful invocation explicitly set `HIA_TOOLCHAIN_ROOT` to the clean
locked Hepta checkout and used the pinned native compiler.

## Native execution

[Worker native execution](worker-native-execution.json) contains actual Rust
1.95.0/Linux x86-64 executions for the borrowed-pipe state machine, leaf-name
classification, boundary refusal and co-linking of the original full-path API
with the new leaf API. The four executables passed ten tests, including 22,456
pipe event/budget traces, errno values 1–4095, 1,140 ASCII case variants,
11,264 raw-byte substitutions and 2,048 deterministic UTF-8 paths.

[Published Node archive execution](node-directory-native-execution.json)
relinks the final published archive into its original C controls. It passes
993 step cases and seven descriptor ownership cases, including refusal without
closing the caller's descriptor.

## Git publication

The [administrator-channel push receipt](github-push-7aff.json) records the
normal fast-forward from `1851ea037388` to `7afff1eb6fb4` on
`feature/chain-hia-native`, including a matching remote readback. The first
network attempt failed during its account-identity read before Git push ran;
the subsequent normal push completed. The branch remains a development
integration, with runtime acceptance recorded by its separate test reports.

## Preserved observations and scope

The [first Node emission attempt](node-failed-attempt-r1.json) stopped when the
shared workspace ran out of disk space. Its partial output was retained in the
separate temporary filesystem. The [second attempt](node-failed-attempt-r2.json)
exposed a standalone-module import dependency in an unchanged retained
validator. A scoped module alias fixed the integration without changing the
validator's bytes or acceptance conditions. The third fresh attempt completed
all six groups and installed their bindings.

[Checkout observations](checkout-observations.json) distinguish the 43 passing
source-integrity controls from the full local repository check, which requires
historical evidence files omitted from this sparse checkout. Every Markdown
link in the materialized documents resolves to an indexed file or directory;
that index check is recorded separately from a full materialized-repository
check.

Emission and these finite native controls do not establish whole-Node,
whole-Worker, whole-chain, production activation or legacy-package retirement.
The integrated Cargo execution records are added after testing the exact
committed candidate.
