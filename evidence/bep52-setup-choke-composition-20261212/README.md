# BEP52 V2 setup and choke timing composition

This candidate combines the two existing sibling changes on base
`1461a5cb87070e791ec1ea979a3cafa946a56c14` (#1085), using
`68b9154d8453d595886419862410b368f656ec36` (#1083) as a read-only reference.
Their common stack base is `a1ec973d8be0927f2ad3ee877074f67cc8e27770`.
The existing V2 parallel transport and release-owner API predate this slice.
The [source record](source-record.json) binds the two changed production files,
the existing test module declaration and the two new test modules to the frozen
18,035-byte core patch. This record grants no production or system qualification.

## Scope and preserved bounds

Unix retains bounded nonblocking connection, handshake, metadata and data
service from #1085. The first choke deadline starts when that peer actually
receives data-phase service. A genuine unchoked-to-choked transition fixes one
new episode deadline; repeated choke and ordinary control frames do not renew
it. The effective service deadline remains the minimum of the original pending
request or chunk deadline, the current fixed choke episode and the original
owner deadline. Pending completion does not renew an unfinished episode.

The same socket, frame cursor and mutable caller owner move from setup to data
service. Cancellation remains latched, and connection, wire and frame charges
are not refunded. Original chunk verification, CAS insertion and complete
ordered payload verification stay on the existing paths. Non-Unix keeps its
bounded serial connection/metadata setup and shares data-phase choke tracking;
this is not a measured non-Unix setup improvement.

## Observed validation and retained failures

The parent operator reported native execution in HeptaRuntime desktop job
`1a26cc66298-10ced-10470`, under the original pinned Rust 1.95.0/Cargo graph:
three new timing methods and one new complete positive V2 storage-consumer
method passed. The complete transfer method uses four distinct original chunks,
a 251-byte tail, valid reverse-batch replies and ordinary choke/unchoke cycles
at windows 1, 16 and 64. It checks complete CAS/readback and a warm fetch using
the same owner. These widths are cases within one method, not extra test counts.
The test invokes the public V2 storage transport; it does not exercise the
higher-level `CellBep52ReleaseSessionV2::fetch_member_parallel` consumer.

The same desktop activity reported strict DA Clippy for library/tests/examples,
workspace formatting and the locked 26-package graph passing. It reported eight
commands passing in total and identical before/after hashes for 1,958 materialized
tracked files. See the [attributed desktop report](desktop-reported-validation.json)
for the exact job and parent-owned raw-log path. This compact report does not
recreate raw logs or convert a relayed report into an independent rerun. Metadata
in this directory and the plan/current pins were added after that native run;
the final committed-source binding remains with the parent publication workflow.

Two earlier local compiler attempts ended with exit 101 and SIGKILL before any
new test ran. Both complete stderr files, empty stdout files and original command
records are retained unchanged:

- [Local command records](local-native-attempts.json)
- [First stderr](local-native-first.stderr) and [first stdout](local-native-first.stdout)
- [Second stderr](local-native-second.stderr) and [second stdout](local-native-second.stdout)

The exact kernel/resource cause was not established. The later desktop success
does not relabel either local attempt as passing. No further local native compile
retry was used to obtain this metadata handoff.

## Source correspondence and remaining scope

Refresh only current-source correspondence rows, the two current required
addition paths and their aggregate digest constants, plus the normal generated
Rust inventory. Preserve all checker function bodies, the frozen 2,613 pins and
2,517 required paths, qualification fields and existing control roster. This is
source pin maintenance, not a new acceptance rule. Final exact-source checks are
required after metadata composition.

No throughput result, independent peer-failure-domain result, partial-model
availability guarantee, model efficacy, PoN security, whole-chain PQ or production
activation follows. A finite experiment using the actual release owner, cold and
warm complete chunk CAS, source budgets and persistence costs is a separate
follow-up. The existing sole development plan remains authoritative.

## Local metadata handoff checks

The original preflight, generated inventory check, locked 26-package metadata,
DA package formatting, diff whitespace and the original 18 synthetic current-map
metadata controls pass. See [pin review](metadata-pin-review.json),
[static review](local-static-review.json) and [command records](local-metadata-checks.json).
All 1,314 declared files present in this sparse view match their current pins;
1,358 other declared files are not materialized. The unchanged full corpus reader
therefore refuses at the first missing workflow, and local workspace formatting
stops at a missing original fuzz helper. Both original stderr/stdout pairs are
retained. Neither refusal is presented as a full gate pass. The earlier desktop
workspace-format success and the final complete-source checks remain separate
observations. Only digest/added-roster literals changed in the current reader;
its remaining AST, frozen guard bytes and existing test roster are unchanged.
