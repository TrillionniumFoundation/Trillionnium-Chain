# Cell pinned BitTorrent v2 TCP peer V1

Status: bounded native network component for the existing PN5 candidate. This
adds an explicit TCP transfer path to [the offline BEP52 binding](CELL_BEP52_BINDING_V1.md).
An explicit one-hop, read-only UDP DHT query can return bounded candidate hints.
Production, public discovery, independent custody, WAN SLA and ordinary Hepta
execution remain `HOLD_NO_GO`.

## Boundary and authority

`fetch_cell_bep52` accepts an independently constructed `CellBep52BindingV1`, an
explicit list of at most eight caller-approved socket addresses, a local peer
identifier and one mutable `CellBep52PeerSessionV1`. It obtains raw payload bytes
over real TCP, validates each actual TCM1 chunk, stores it in `CellStoreV1`, and
performs the existing complete ordered payload verification before success.
Interrupted transfers retain only verified cache chunks and can resume under
the same session reservation. Repeated chunk digests are downloaded once.

`CellBep52SeedV1::prepare` performs a complete source-cache readback and builds
the bounded hash tree. `serve_connection` serves one TCP stream already accepted
by the owner. Every served chunk is read and hashed again. Preparation is a
historical observation, not an ongoing custody certificate. A caller controls
the listener, accepted peers, process lifetime, storage ownership and export
authorization. This component never starts an accept loop or a detached job.

There is no authority in a peer identifier, handshake, magnet or successful
download. The connection is plaintext and the peer is unauthenticated. Existing
PQ publication approval, current revocation, loader admission and Runtime
FinalUse remain owner obligations. Private models require an explicitly
authorized export policy before this transport is exposed. No model bytes are
advertised or published automatically by constructing a descriptor or seed.

## Optional independently pinned TCV2 content

`fetch_cell_bep52_with_content` accepts a `PinnedCellVersionContentV2` in
addition to the same binding, endpoints and original session. The pinned view
comes from the independent owner's complete loader context and 64-byte TCV2
root. A provider cannot select the expected root through a peer response.

This entry point checks exact full manifest membership before any cache or
socket activity. Every cached chunk and received piece must satisfy the pinned
SHA-512 chunk record as well as its original TCM1 declaration. A received piece
is checked before CAS publication. The final ordered readback computes the
original SHA-256 and domain-separated TCV2 SHA-512 full payload digests in one
scan of the actual cache bytes. All checks retain the original absolute
deadline, cancellation and cumulative socket reservation.

An inconsistent strong chunk record rejects a valid legacy piece without
inserting a payload chunk. Already admitted manifest metadata may remain. A
later whole-payload mismatch returns no successful fetch observation while
retaining previously verified chunks and the consumed network budget.

The original `fetch_cell_bep52` retains its TCM1 semantics. The new entry point
observes one complete manifest; it does not authenticate a publisher, verify
the other model/environment members, freeze future CAS bytes or grant
FinalUse. CPV4, complete-version readback, the actual sealed-loader handoff and
the current execution owner's decisions remain separate required checks.

## Implemented wire profile

The implementation uses the standard framing described by
[BEP52](https://www.bittorrent.org/beps/bep_0052.html), the negotiated extension
envelope in [BEP10](https://www.bittorrent.org/beps/bep_0010.html), and
[BEP9 metadata exchange](https://www.bittorrent.org/beps/bep_0009.html).

| Surface | Contract |
| --- | --- |
| TCP handshake | 68 bytes, standard protocol identifier, BEP10 flag, 20-byte truncated v2 infohash and peer identifier |
| Full identity | Metadata must hash to the full independently pinned 32-byte SHA-256 infohash and equal the exact TCM1-derived canonical info dictionary |
| Metadata negotiation | Each peer advertises its own `ut_metadata` ID; the response/request direction uses the receiver's ID |
| Metadata size | Exact pinned info-dictionary size, at most 256 bytes; no peer-driven allocation or arbitrary torrent parser |
| Metadata request | BEP9 piece zero, matching response index and total size; data is outside the bencoded header |
| Piece requests | Standard `request` / `piece` / `reject` messages with exact request correlation and chunk length/hash checks |
| Availability | Bounded `bitfield` and `have` hints; no chunk approval from a hint, and spare bit/range/duplicate-bitfield refusal |
| Hash service | Standard `hash request`, `hashes`, `hash reject`; leaf/piece layer zero, aligned power-of-two ranges of 2–512 hashes, exact root and bounded proof layers |
| Cancellation | Caller cancellation is latched at observation and checked throughout socket and cache phases |
| Local storage | Existing CAS quota, verified reads, deadline-aware writes and complete payload verification |

The profile has one `cell.bin`, 16 KiB pieces, at most 16,384 leaves and at most
256 MiB of raw payload. A single short piece is valid. BEP9 transfers the info
dictionary only: external piece layers are not part of that exchange. The
downloader already has all independently pinned TCM1 chunk hashes and verifies
the actual bytes against those pins. It does not treat a missing external
piece-layers dictionary as a new source of trust. The seeder can serve BEP52
hash ranges, including zero padding and the appropriate upper siblings.

The network bencode parser is limited to bounded protocol headers. It requires
canonical lengths and integers, sorted unique dictionary keys, at most eight
nested levels and 128 values. Unknown extension names are ignored after bounded
parsing. Later extension handshakes are ignored, as BEP10 permits; this connection
retains its initial ID mapping. Unknown BEP9 message types are ignored under the
same message/byte/deadline accounting.

This is an explicit download connection and a separately prepared seed
connection. It does not implement tit-for-tat, general torrent layouts, uTP,
trackers, peer exchange, encryption, hybrid SHA-1 torrents, automatic endpoint
discovery or an always-running swarm owner. Requests are sequential; there is
no unbounded upload queue. Unsolicited piece/hash responses are refused.

## One original reservation

The session is non-cloneable and carries a nonzero caller operation ID, an
absolute deadline, per-request timeout, connection count, total receive/send
bytes and combined incoming/outgoing message allowance. None is replenished
between peers, metadata exchange, chunks or continued calls. The operation ID
labels accounting; it is not a signed capability or a persistent idempotency
ledger. The enclosing owner must recover that durable identity before resuming
after a process restart.

| Bound | Maximum admitted |
| --- | ---: |
| Explicit endpoints per fetch | 8, no duplicates, unspecified/multicast address or zero port |
| Connections per session | 8 |
| Per-request timeout | 10 ms through 30 s |
| Absolute remaining lifetime at session construction | 24 h |
| Combined frame attempts | 100,000 |
| One frame body | 17,408 bytes |
| One extension-handshake body | 4,096 bytes |
| Receive or send allowance | 8 × 256 MiB + 8 × 1 MiB |
| Prepared hash tree | At most 32,767 SHA-256 digests |

Limits are ceilings, not defaults or a new acceptance service contract. The
owner must supply the existing operation's remaining budget. In particular,
this component does not extend the original four-second Host contract, replace
the separate 30-second attack campaign, or turn a caller-selected 24-hour ceiling
into a qualified SLA.

Socket counters measure bytes actually read/written, including partial and
invalid messages. Oversized lengths are rejected after reading the four-byte
prefix and before allocating or reading the announced body. Failed peers remain
refused in the same download session. Bounded refusal descriptions remain
available after failure; these include local or transport errors, not a fraud
verdict. Keepalives consume message budget. Message counters
count admitted frame attempts, including an attempt that fails or observes EOF.
Request and TCP/IP overhead not passed through the socket application interface
is outside receive-byte accounting; send bytes are recorded separately.

Blocking TCP reads/writes use short timeout slices and recheck cancellation
and the original deadline. A fragmented response cannot reset its request
deadline. TCP connection establishment is bounded by the remaining original
request deadline and observes cancellation at its next checkpoint. SQLite and
filesystem operations retain the existing cooperative deadline semantics; this
is not a kernel CPU/RSS/PID reservation or preemption guarantee.

## Explicit read-only DHT candidate query

`query_cell_bep52_dht_peers` sends one [BEP5](https://www.bittorrent.org/beps/bep_0005.html)
`get_peers` query to exactly one caller-approved IPv4 bootstrap endpoint. The
query carries [BEP43](https://www.bittorrent.org/beps/bep_0043.html) `ro=1`, so
cooperating nodes should not add the caller as a routable DHT node. A query
exposes the truncated content identifier to that endpoint; the caller must
authorize that disclosure. The call does not send `announce_peer`, retain a
write token, answer unsolicited queries, contact a returned node, or start a
routing-table maintenance task.

The original session jointly limits TCP connections and UDP queries to at most
eight. Each query has exactly one outgoing and one incoming datagram attempt,
no retransmission and one hop. The caller supplies an eight-byte correlation
ID that cannot be reused in the same session. A connected UDP socket admits
the configured response endpoint; the returned source address and echoed
transaction bytes are also checked. These are correlation checks, not peer
authentication or protection against a capable network attacker.
The single UDP send uses the remaining request deadline; cancellation is
observed at the following checkpoint. UDP receive waits use short timeout slices.

Accepted response payloads are at most 1,200 bytes. Before a query is sent,
65,536 bytes must remain in the original receive allowance. This conservative
reservation permits reading an entire IPv4 UDP payload, including a malformed
or oversized one, before charging its actual size and refusing it. Unused
capacity is retained. No oversized datagram is silently truncated and counted
as a shorter successful message. Packets discarded by the OS source filter,
IP/UDP headers and retransmissions are outside application-byte counters.

The strict header parser admits at most 32 compact peer candidates and eight
compact node candidates. It rejects malformed widths, duplicates, zero ports,
unspecified, limited broadcast (`255.255.255.255`) and multicast addresses.
Subnet-directed broadcast detection remains the enclosing endpoint policy's
responsibility. Return values are explicitly
named `CellBep52DhtHintsV1` and `CellBep52DhtNodeHintV1`. The report's full
infohash is the caller's original lookup context; BEP5 itself queries only its
20-byte prefix. Every future TCP transfer still needs exact full metadata and
the independent TCM1 pins. A DHT result supplies no provider signature, release
selection, current permission or independence evidence.

This is a bounded query seam, not an iterative public DHT implementation.
Returned candidates can only be used after the enclosing owner independently
applies its endpoint/export policy. The authenticated Cell discovery directory
and its durable identity/sequence history are not populated from these hints.

## Verification and retained limits

Native tests use real loopback TCP sockets. They include an independently
written byte-level peer with metadata extension ID 17, transfer to the ordinary
CAS, complete payload readback and materialization, cached resume and repeated
chunk deduplication. Negative tests cover a matching 20-byte handshake followed
by wrong full metadata, a metadata size bomb, an oversized frame, a partial
header, a keepalive flood, a slowly fragmented handshake, exact byte exhaustion,
latched cancellation, unsolicited pieces and a corrupt first peer followed by
successful repair from the next peer within the same reservation. Hash-service
tests cover padding, proof siblings and wrong-root rejection. A manifest whose
individual chunks are valid but whole-payload digest is wrong still fails.
UDP tests exercise actual read-only query bytes, wrong-source filtering,
transaction mismatches, error responses, full oversized-datagram accounting,
non-followed node hints, replayed query IDs, exact reservation bounds and
candidate/parser limits.
Strong-content controls use real TCP peers and a ready local listener: a wrong
owner root or foreign manifest is refused before dialing, a legacy-valid piece
with a wrong strong chunk record inserts zero payload rows, a cached hit cannot
bypass that check, and a valid strong transfer completes actual readback and
cached continuation. A wrong full SHA-512 record still rejects success after
all individually valid chunks have been stored. These controls retain failure
bytes, refusal state and the original deadline.

These tests establish local wire behavior and integration with the existing
cache. They do not establish interoperability with an independently operated
public BitTorrent implementation, public DHT availability, Sybil/eclipse
resistance, independent operator placement, funded renewal, a 72-hour custody
campaign, WAN p95/p99 or PQ transport security.

The next network qualification needs independently operated peers, third-party
client captures, the original resource/service contracts, failures in the
denominator and current owner/export admission. Public discovery remains an
explicit open gate: the one-hop UDP query does not establish a routing network,
independent operators or resistance to DHT eclipse/Sybil attacks.

## Explicit continuations and entrypoint map

The wire, limits and one-hop query specified above belong to the original V1
entrypoints. The reviewed current source at `91fa7f9b46085e0de5ac86ec05570e65043acc80`
provides the separately selected library continuations below. A later profile is not an automatic upgrade of V1, and
library availability does not establish ordinary CLI or Hepta integration.

| Selected profile or API | Source and entrypoint | Current boundary |
| --- | --- | --- |
| `cell-bep52-binding-v1` | [Offline binding](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52.rs): `CellBep52BindingV1` | Pinned descriptor, magnet and companion-proof construction; no network owner. |
| `cell-bep52-pinned-tcp-v1` | [Original peer](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs): `fetch_cell_bep52`, `fetch_cell_bep52_with_content`, `CellBep52SeedV1` | The original 16 KiB-piece, 256 MiB single-member profile and session reservation remain in force. |
| `cell-bep52-storage-binding-v2` / `cell-bep52-storage-native-wire-v2` | [Storage mapping](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs) and [peer](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer.rs): `CellBep52StorageBindingV2`, `fetch_cell_bep52_storage_v2` | BEP52 16 KiB leaves map to independently checked TCM1 storage chunks. The caller's original session budgets still limit the transfer. |
| Explicit windowed / parallel storage fetch | [Request window](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/window.rs) and [parallel data phase](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs): `fetch_cell_bep52_storage_windowed_v2`, `fetch_cell_bep52_storage_parallel_v1` | Window at most 64; at most eight parallel peers. Original-chunk staging is bounded by eight times 4 MiB; socket/frame/metadata buffers and SQLite are additional resources. Unix setup is interleaved; other targets retain bounded serial setup. |
| Ready, service quantum, scheduled, batch and bounded idle wait | [Parallel storage](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs): `fetch_cell_bep52_storage_parallel_ready_quantum_v1`, `fetch_cell_bep52_storage_parallel_ready_batch_v1`, `fetch_cell_bep52_storage_parallel_ready_scheduled_v1`, `fetch_cell_bep52_storage_parallel_ready_wait_v1` (Unix wait) | Separate explicit library choices; fixed one-step or up-to-64-step service quantum and named schedule/wait reports do not renew the original deadline or owner quota. Batch publication preserves complete checked storage-chunk validation. No throughput guarantee. |
| Bounded storage and release source sessions | [Storage mapping exports](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs) and [Release source exports](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer.rs): `CellBep52StorageSourceSessionV1`, `CellBep52StorageRosterSourceSessionV1`, `CellBep52ReleaseSourceSessionV1`, `CellBep52ReleasePartialSourceSessionV1` | Explicit bounded source work and admitted partial/roster members; no autonomous listener, custody or owner grant. Complete version acquisition still requires independently verified ordered content. |
| `cell-bep52-complete-release-tcp-v2` | [Complete release](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs): `CellBep52ReleasePlanV2`, `CellBep52ReleaseSessionV2` | One exact TCV1 model/environment union, at most 16 GiB and 4096 storage chunks. Members, retries, discovery and complete readbacks retain shared original reservations. |
| `cell-bep52-release-parallel-data-v1` | [Release parallel selector](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/parallel.rs): `CellBep52ReleaseParallelPeersV1` | Explicit per-member parallel acquisition under that complete-release owner; no new release authority or replenished budget. |
| `cell-bep52-complete-release-content-v3` | [Strong complete-content release](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3.rs): `CellBep52ReleaseContentPlanV3`, `CellBep52ReleaseContentSessionV3` | Separately pinned complete strong-content library owner and Linux sealed-content readback. It is not selected by the TCV1 CLI below, and does not grant FinalUse, funding or production activation. |
| Unix member schedule | [Release entrypoints](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs): `CellBep52ReleaseMemberScheduleV1` | Explicit bounded library member scheduling under an original complete-release session. This is distinct from CLI per-member parallel data and does not run the scheduled member library API automatically. |
| One-hop query / bounded iterative lookup | [BEP5 query](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/dht.rs) and [lookup](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/dht/lookup.rs) | Separate read-only IPv4 APIs; their exact difference is specified below. Neither starts a public DHT service or automatically dials returned peers. |
| Ordinary `trnm-cell` CLI | [Command table and usage](../../../../trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs) | Exposes `single-request-v1`, `persistent-v2` and `persistent-rarest-v3` TCQ transports, plus the explicit experimental `fetch-bep52-release` configured-peer complete-release command documented below. BEP52 seed/lookup remain separate library APIs. |

These are source-level capability and limit descriptions, not new execution
receipts. In particular, the complete-release 16 GiB bound applies to its whole
declared model/environment payload; it is neither a per-cell allowance nor the
total capacity of a decentralized storage network. Smaller caller reservations
continue to apply. Increasing a limit or selecting a transport does not supply
missing model dependencies, a new tensor codec or actual loader compatibility.

### One-hop query and opt-in bounded iterative lookup

`query_cell_bep52_dht_peers` and `query_cell_bep52_storage_dht_peers` each query
one caller-approved endpoint. They return bounded hints without following the
advertised nodes, preserving the one-hop contract above.

`lookup_cell_bep52_dht_peers` and `lookup_cell_bep52_storage_dht_peers_v2`
(the latter also exposed as `lookup_cell_bep52_storage_dht_peers`) are
explicit continuations that can follow admitted `nodes` advertisements. Each
lookup makes at most eight queries and collects at most 32 peer candidates.
The owner selects the conservative public-IPv4 policy or an exact allowlist of
1..64 IPv4 endpoints. Bootstrap endpoints are checked before socket activity;
bootstrap queries precede discovered nodes, which are ordered by XOR distance.
The lookup deduplicates node IDs and endpoints and correlates each queried
advertisement with the returned node ID. These correlations grant no provider
identity, independence, custody or model-use authority.

The caller supplies fresh, unpredictable, nonzero transaction IDs, each consumed
at most once within the original session. All UDP queries and subsequent explicit TCP
acquisition share its attempt, byte/message, absolute-deadline and cancellation
state. A complete-release owner exposes this continuation through
`CellBep52ReleaseSessionV2::lookup_member_dht`; its original version, mapping and
loader pins remain independently supplied. A new member or lookup does not
reset earlier costs or failures.

The iterative helper remains a finite read-only client: it sends no
`announce_peer`, persists no routing table, implements no IPv6 lookup and
starts no long-running swarm or serving owner. Returned endpoints still need
the enclosing owner's export and endpoint policy before acquisition. The
original one-hop API is not silently redirected through the iterative helper.

The [lookup controls](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/dht/lookup/tests.rs)
include admitted second-hop traversal, query limits, cyclic advertisements,
endpoint policy, transaction reuse, cancellation and the original deadline.
The [release controls](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/tests.rs)
cover complete membership and shared reservations across real TCP members and
failed readbacks. Test source is distinct from an execution result on a pinned
build. Independent-client interoperability has a separate bounded local
observation; WAN, independent custody, full Hepta owner composition and the
[complete-version network acceptance](CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md)
remain separate qualification exits.

## Ordinary complete-release CLI

This section documents the explicit experimental complete-release command.
Execution evidence is recorded separately from this interface specification;
the command requires caller-supplied release inputs and configured peers.
The implementation is in the
[CLI dispatch](../../../../trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs)
and [BEP52 module](../../../../trillionnium/crates/trnm-data-availability/src/bin/cell_bep52/mod.rs).
It selects the existing complete-release transport owner without selecting a
consensus revision, model version or final-use authority. The implementation
requires Unix descriptor I/O; the non-Unix branch returns an unsupported error.

### Invocation template

The variables below must come from the existing release/loader owner, the local
cache owner and an explicitly chosen resource budget. They are placeholders,
not fixture values or discovered public peers. Each `${NAME:?...}` expansion
stops the shell when that value has not been supplied. Prepare the owner JSON
and every referenced CBM2 file before invoking the command.

```bash
"${TRNM_CELL_BIN:?path to the compiled command}" fetch-bep52-release \
  --experimental-profile cell-bep52-complete-release-tcp-v2 \
  --store "${CELL_CACHE_DB:?caller controlled cache path}" \
  --version-file "${OWNER_TCV1_FILE:?owner supplied TCV1 file}" \
  --version "${OWNER_VERSION_HEX128:?independent complete version pin}" \
  --plan "${OWNER_PLAN_HEX128:?independent complete mapping plan pin}" \
  --owner-file "${OWNER_INPUT_JSON:?owner input JSON path}" \
  --operation "${OPERATION_HEX64:?nonzero operation identifier}" \
  --peer-id "${LOCAL_PEER_HEX40:?local BEP52 peer identifier}" \
  --output "${ABSENT_TCV1_MARKER:?new completion marker path}" \
  --overall-ms "${OVERALL_MS:?whole invocation duration in milliseconds}" \
  --request-ms "${REQUEST_MS:?per request timeout in milliseconds}" \
  --max-connections "${MAX_CONNECTIONS:?shared connection allowance}" \
  --max-received-bytes "${MAX_RECEIVED_BYTES:?shared received byte allowance}" \
  --max-sent-bytes "${MAX_SENT_BYTES:?shared sent byte allowance}" \
  --max-messages "${MAX_MESSAGES:?shared message allowance}" \
  --max-readback-bytes "${MAX_READBACK_BYTES:?complete readback byte allowance}" \
  --max-readback-chunks "${MAX_READBACK_CHUNKS:?complete readback chunk allowance}" \
  --cache-max-bytes "${CACHE_MAX_BYTES:?persisted logical cache cap}" \
  --cache-max-chunks "${CACHE_MAX_CHUNKS:?persisted cache chunk row cap}" \
  --cache-max-manifests "${CACHE_MAX_MANIFESTS:?persisted cache manifest row cap}" \
  --cache-max-db-bytes "${CACHE_MAX_DB_BYTES:?persisted main database image cap}"
```

Every listed base option is required. `--seconds N` may replace `--overall-ms N`;
exactly one of these duration options is accepted. Options are `--key value`
pairs; duplicate keys, unknown keys and missing values are refused. There is no
implicit unlimited budget and no option to skip the final complete readback.
By default the command selects the original serial member acquisition. To
explicitly select per-member parallel data, add all three options below to the
same invocation and retain every original owner pin and budget:

```bash
--member-profile cell-bep52-release-parallel-data-v1 \
--max-peers "${MAX_MEMBER_PEERS:?1 through 8}" \
--request-window "${MEMBER_REQUEST_WINDOW:?1 through 64}"
```

These three options form one explicit selection: a missing or unknown profile,
out-of-range limits or stray scheduling arguments are refused. The owner
roster for **every** member is checked against `--max-peers` before cache open
or dial, including a later member that would otherwise oversubscribe.
Each admitted member uses the existing `fetch_member_parallel` call on the
same `CellBep52ReleaseSessionV2`; the outer canonical member iteration, absolute
deadline, cumulative connections/wire/frames and final readback are unchanged.
This command invokes neither DHT discovery nor the separate scheduled-member,
ready-quantum, ready-batch or idle-wait library entrypoints.

### Independent pins and owner inputs

The command receives expected identities from its caller. It does not derive
an expected pin from just-downloaded metadata, a magnet link or a peer's claim
and then treat that value as independent admission. The APIs below identify
the existing producer-side values; they do not supply a missing owner or
constitute authorization to select a version.

| Input | Exact meaning and representation |
|---|---|
| `--version-file` | Nonempty canonical TCV1 bytes, including the complete model/environment manifest union. Maximum 8,388,608 bytes. |
| `--version` | Independent `CellVersionManifestV1::commitment()` value: 64 bytes encoded as 128 ASCII hexadecimal characters. This parser accepts either letter case. |
| `--plan` | Independent `CellBep52ReleasePlanV2::commitment()` value for that entire version and every CBM2 binding: 64 bytes / 128 hexadecimal characters. It is not a filename or an individual member's mapping ID. |
| `--owner-file` | JSON with schema `trnm.cell.bep52.release-cli-input.v1`, described below. Nonempty; at most 1,048,576 bytes. |
| `--operation` | Caller-provided operation identifier: nonzero 32 bytes, encoded as exactly 64 lowercase hexadecimal characters. Reusing it in a new process does not resume the previous reservation. |
| `--peer-id` | Local peer identifier: 20 bytes / 40 ASCII hexadecimal characters, either letter case. Supplying this field does not authenticate a remote operator or grant release authority. |

The JSON is a local view of existing owner inputs, not a new network protocol
or persistent adoption record. All four top-level fields are required. Unknown
fields are refused at every object level. Use JSON integers for the integer
fields, not strings containing numbers.

| JSON path | Type and contract |
|---|---|
| `schema` | Exact string `trnm.cell.bep52.release-cli-input.v1`. |
| `model` | Required loader-input object for the independently selected model closure. |
| `environment` | Separate required loader-input object for the environment closure; it is not inferred from `model`. |
| `members` | Array with exactly `version.manifests().len()` entries, in the TCV1 manifest order. Every entry must identify the matching manifest. Missing, duplicate, reordered or unrelated entries are refused. |
| `members[i].manifest` | Exact TCM1 manifest ID from the admitted version, as a 32-byte lowercase hexadecimal digest. |
| `members[i].mapping` | Independently supplied `CellBep52StorageBindingV2::mapping_id()`, as a 32-byte lowercase hexadecimal digest. |
| `members[i].mapping_file` | Absolute UTF-8 path to the corresponding CBM2 bytes. The file is nonempty and bounded by 524,340 bytes (`52 + 16,384 × 32`). |
| `members[i].peers` | Array of at most eight distinct explicit `SocketAddr` strings. Use numeric IPv4 with a port, or bracketed IPv6 with a port; hostnames are not resolved. Port zero, unspecified and multicast IPs are refused. An empty array selects cache-only acquisition for that member. |

Both `model` and `environment` contain the following fields; neither object may
omit a field or borrow the other object's policy implicitly:

| Loader field | Type and contract |
|---|---|
| `closure_id` | Independent 32-byte lowercase hexadecimal closure ID. Must match the corresponding closure in the admitted TCV1. |
| `selected_generation` | Unsigned 64-bit JSON integer matching the selected closure generation; the original closure contract requires a positive generation. |
| `loader_profile` | Independent 32-byte lowercase hexadecimal format/shape/ABI profile ID. The original closure contract requires a nonzero profile. Matching it is metadata admission, not execution of a tensor loader. |
| `required_roles` | Nonempty, duplicate-free array using only `base`, `tokenizer`, `preprocessor`, `adapter`, `router`, `configuration`. Every required role must be present in that closure. |
| `max_payload_bytes` | Positive unsigned 64-bit JSON integer: that owner's closure payload allowance. It must cover the selected closure's declared file payload. |
| `max_chunks` | Positive unsigned 64-bit JSON integer: that owner's version-member chunk allowance. It must cover the actual manifests belonging to that closure. |
| `context` | Required object containing all six fields in the following table. |

| Context field | Type and contract |
|---|---|
| `family` | Model-family string, not a digest. Length 1–64 ASCII bytes; only letters, digits, `.`, `_`, `-`. It must match the corresponding release context. |
| `base` | Independently selected 32-byte lowercase hexadecimal dependency digest. |
| `parent` | Independently selected 32-byte lowercase hexadecimal parent digest. |
| `tokenizer` | Independently selected 32-byte lowercase hexadecimal tokenizer digest. |
| `layout` | Independently selected 32-byte lowercase hexadecimal layout digest. |
| `runtime` | Independently selected 32-byte lowercase hexadecimal runtime digest. |

Here, a “32-byte lowercase hexadecimal digest” means exactly 64 characters
drawn from `0–9` and `a–f`. These fields retain their existing owner meanings;
the CLI does not manufacture a nonzero dependency for an initial/empty parent
or repair a mismatched context. A model's payload and generation cannot be
substituted for the environment's independent inputs. The exact admission rules
are implemented by [version](../../../../trillionnium/crates/trnm-data-availability/src/cell/version.rs),
[closure](../../../../trillionnium/crates/trnm-data-availability/src/cell/closure.rs)
and [mapping](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage.rs).

Owner JSON, TCV1, both contexts, all member mapping files and endpoint lists are
validated before opening the writable cache or dialing. Input files are read
through bounded Unix file descriptors with `O_NOFOLLOW | O_NONBLOCK`; final
symlinks, FIFOs/nonregular files, empty files and over-limit files are refused.
The reader checks the observed length again after reading. It does not claim a
transactional snapshot across unrelated files or hard-real-time filesystem I/O.

### Session, cache and destination bounds

One Session covers the canonical member sequence, failures, retries, refusals
and the final complete readback. The existing complete-release profile caps the
whole canonical model/environment union at 16 GiB and 4,096 storage chunks; it
does not grant a separate 16 GiB allowance to each cell. Actual caller and cache
limits may be lower.

| Option | Accepted bound and accounting scope |
|---|---|
| `--overall-ms` / `--seconds` | Positive duration, at most 86,400 seconds. One absolute deadline starts at the BEP52 fetch entry and is not renewed per file, member, retry or readback. |
| `--request-ms` | Integer milliseconds in `[10, 30,000]`, subject to the remaining original deadline. |
| `--max-connections` | Shared integer allowance in `[1, 1,024]`. Failed connection attempts are not refunded. |
| `--max-received-bytes`, `--max-sent-bytes` | Each in `[1, 34,426,847,232]` bytes. The cap is `2 × 16 GiB + 64 MiB`; it covers the original accounted wire bytes, including partial/rejected traffic, not TCP/IP headers. |
| `--max-messages` | Shared sent-plus-received message allowance in `[1, 8,500,000]`. The receipt reports the two directions separately. |
| `--max-readback-bytes` | Must cover the actual complete union payload; maximum 128 GiB. This is the original final-readback reservation, not a total process/cache I/O cap. |
| `--max-readback-chunks` | Must cover the complete union chunk count; maximum 32,768. |
| Readback attempts | Fixed by this command to one; no argv option replenishes it. |
| `--cache-max-bytes` | Persisted logical cache cap in `[1, 1,099,511,627,776]` bytes, including chunk payload, manifest wire and keys. |
| `--cache-max-chunks`, `--cache-max-manifests` | Each persisted row cap in `[1, 1,048,576]`. |
| `--cache-max-db-bytes` | Persisted main DB-image cap in `[262,144, 2,199,023,255,552]` bytes, divisible by 4,096. It is not a global disk-space reservation. |

The four cache caps are required even when reopening a cache, and must match
its persisted TCL4/schema4 configuration. SQLite WAL/SHM bounds retain their
separate original accounting. Choose caps for the real complete payload plus
metadata/key overhead; no fixture-size defaults are supplied by this command.
See the original [release limits](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs)
and [cache configuration](../../../../trillionnium/crates/trnm-data-availability/src/cell/cache_budget.rs).

`--store` and `--output` use existing, caller-controlled parent directories.
Relative paths are resolved through their canonical parent; the actual
operations retain that canonical parent plus the original filename. Final
symlinks/nonregular files, empty filenames, `.` and `..` are refused. The output
must be absent and must not be the canonical cache path or its `-wal`, `-shm` or
`-journal` sidecar. These checks do not provide protection against an actor who
can replace the parent directory or private temporary name while the operation
runs. Filesystem ownership and a stable trusted parent remain caller premises.

Only successful `verify_complete` may publish the marker. This includes a full
content reread on cache-only invocations; manifest-only cache metadata is
insufficient. Publication writes the exact original TCV1 wire bytes to a new
temporary file in the output directory, syncs that file, hard-links it to the
absent destination, syncs the directory and removes the temporary name. A target
that appears during the operation is never overwritten. The private temporary
basename is `.trnm-bep52-release-<process-id>.partial`; selecting that same output
basename is refused during publication.

### Completion and failure output

Before a Session is successfully constructed, argument, path, owner-input or
admission errors return a nonzero exit status and an error on stderr. They do
not create a Session JSON receipt. After construction, failures inside cache
open, member fetch, full readback or publication are captured in a single JSON
object on stdout, followed by a newline, provided stdout remains writable and
the process can complete reporting. The original error also reaches stderr and
exit status 1. Successful completion returns 0. Signals, host termination or
stdout failure can leave no complete JSON; this output is not a durable result
journal.

| JSON field/group | Meaning |
|---|---|
| `schema` | `trnm.cell.bep52.release-fetch.v1`. |
| `profile`, `experimental`, `reservation_scope` | `cell-bep52-complete-release-tcp-v2`, `true`, `single-invocation`. |
| `operation`, `version`, `plan` | The admitted identifiers, rendered as lowercase hex. |
| `success`, `error` | Outcome of the cache/fetch/readback/publication operation; `error` is null on success or a string on failure. Check the process exit status as well as a complete JSON object. |
| `stage` | `cache-open`, `fetch-member`, `complete-readback`, `marker-publication`, or `complete`. |
| `failed_member` | Zero-based canonical member index while a member fails; otherwise null. |
| `members` | Successfully returned member observations only: each has `manifest`, `cached_chunks`, `downloaded_chunks`, `downloaded_bytes`. An unsuccessful member may already have retained valid cache bytes; these successful-member counters do not measure all writes from failed work. |
| `payload_bytes`, `chunks`, `elapsed_ms` | Admitted complete-plan payload/count and elapsed observation from fetch entry. They are not measured throughput or total process resource use. |
| `usage` | Exact original counters: `connection_attempts`, `dht_query_attempts`, `received_bytes`, `sent_bytes`, `received_messages`, `sent_messages`, `refused_connections`, `refused_dht_queries`, `completed_fetches`. This command does not invoke DHT; the shared receipt keeps those original fields. |
| `readback` | `reserved_bytes`, `reserved_chunks`, `attempts`, `completed` for the final complete-readback owner. Earlier metadata/cache/member work is not included in this readback-only reservation. |
| `refusals` | Retained peer refusal observations, each with `peer` and `error`; failures do not reset the Session budget. |
| `content_verified` | `readback.completed == 1`; a successful full content observation, not final-use permission. |
| `marker_linked` | Whether the exact marker was already linked by this invocation. A subsequent sync, cleanup or late failure does not clear this fact or erase the marker. |
| Authority fields | `selection_authority`, `typed_load_authority`, `use_authority`, `funding_authority`, `production_activation` all remain false. |

The distinction between `content_verified`, `marker_linked` and `success` is
intentional. For example, a racing existing destination can yield verified
content but failed publication; a directory-sync or cleanup failure after the
link can yield `marker_linked=true` with `success=false`. The caller must retain
the failure and reconcile the actual destination through its existing owner.
Dynamic fault-injection coverage of late branches is recorded separately.

The marker is exact TCV1 metadata after full content readback; it is neither an
assembled tensor checkpoint nor a persisted CURRENT/adoption record. With the explicit parallel member profile, the receipt uses schema
`trnm.cell.bep52.release-fetch-parallel.v1` and also includes `member_profile`,
`max_peers` and `request_window`. Each returned member adds `parallel` with
`peak_active_peers`, `peak_staged_payload_bytes` and `supplying_endpoints`.
These are observed per-member resource/report fields, not a measured throughput
or independent custody certificate. Without this selection the serial schema
and member fields remain unchanged.

Repeating
the same operation ID in another process creates a fresh single-invocation
reservation. The command does not provide persistent budgets, cross-process
cancellation, unknown-effect recovery, typed tensor loading, FinalUse or funds
authority. Source controls, prior Node ELF results and source-carrier delivery
cannot substitute for exact-source CLI execution or establish WAN
interoperability, long-term availability, throughput or Hepta product integration.


### Independent bounded current controls

The current ordinary CLI sources (dispatch `a8b5dd1712962ffdab72a6d5865df370e39a3654`,
module `032fae164b395f596c19cb28a5911b4600683525`, tests
`291773924ab863dd75a6cd04ca99d4615bb7ae9d`) executed all 11 original/current
CLI controls in each default and normal-diagnostics-enabled all-targets profile
on the pinned local Rust 1.95 candidate `28083a037c415f146809184bc5789f2a76ce8dd8`
(DA crate tree `d42e1414f2828d311bc8bb51c61683f086078b69`; feature/default full
raw-log SHA-256 `236651c10ceeed76690abeb7ea199f4d974721e97e2ec4b1a91b352b4a54f9c7` /
`23c613e35267de4774a2da6ea124ace6626c3bd366902e6e9cdd0d17d4e002ff`).
The full native profiles completed 1,247 and 1,229 tests respectively, zero
failures and two ignored in each, with both strict Clippy profiles and original
format check passing. Four explicit parallel CLI controls cover complete
release with warm-byte recheck, unchanged shared connection budget and no
partial marker, invalid schedule/later-member oversubscription before I/O,
and unavailable-source retry under one deadline. This is local source/control
qualification only: no historical throughput numbers, WAN SLA, public discovery,
private model material, loader authority, funding or production activation
are inferred.
