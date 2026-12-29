# Fixed 5.27.1 base and LoRA material profile

This finite example uses the existing TCM1, TCD1, TMR1, TMT1, TMA1, TCV1,
TCV2, CTS1 and BEP52 Storage V2 / release content V3 implementations. It adds
no wire protocol, storage schema, CURRENT pointer, permission or execution path.
The historical `real_model_release` example is unchanged.

The exact public SmolLM2 revision and the actual trial-0002 candidate LoRA are
separate Base and Adapter members. All seven upstream files, the original base
material manifest, three adapter files and actual composition bytes are pinned.
The entire actual safetensors roster must pass the ordinary strict reader:
272 BF16 base tensors and 120 F32 adapter tensors. A canonical CTS1 includes the
complete declared model version, tensor contract and composition member.

The environment closure contains three **external prerequisite descriptions**:
the fixed CPU profile, exact 46-package requirements lock, and the 32-source
manifest from the separately verified CPU runtime. It does not contain Python,
installed libraries or an executable sandbox. The example performs no inference.

## Modes

- `prepare --materials ROOT --runtime DIR --output NEW`: verify every input,
  create task-owned snapshots and pack both baseline and successor into one
  cache. Construct and read back independently pinned control metadata.
- `warm --control FILE --control-sha256 SHA --materials ROOT --runtime DIR
  --output NEW`: start with an empty receiver cache and open only the baseline
  base files and external prerequisite descriptions. Do not inspect the adapter
  directory. Require every candidate adapter/composition chunk to be absent.
- `serve --control FILE --control-sha256 SHA --root PREPARED --output NEW
  --bind IP --peer IP --run ID`: use the existing release source owner and expose
  exactly four changed members to one explicitly configured private peer.
- `fetch --control FILE --control-sha256 SHA --root WARMED --endpoints FILE
  --endpoints-sha256 SHA --source IP --run ID`: recheck adapter absence, rebuild
  the baseline process-local selection, preserve it on incomplete successor
  refusal, fetch the four deltas and validate the entire complete version.
  Select the successor with the existing one-slot CAS, reject wrong snapshot,
  wrong generation and stale tickets, and expose named typed tensor views.
  Export `materialized/base` and `materialized/adapter` only from this cache.
- `readback --control FILE --control-sha256 SHA --root RECEIVER --output NEW`:
  independently reopen the receiver cache read-only with no network calls,
  verify all content, admit the typed successor and export it again.
- `serve-complete` accepts the same options as `serve`, but exposes every member
  of the complete successor through a distinct pinned endpoint profile and
  source-operation domain. It does not require or assume a prewarmed receiver.
- `fetch-complete` accepts the same options as `fetch`, with `--root NEW`
  required to be absent. It validates the complete endpoint profile before
  creating a cache, requires zero initial rows, receives every member, and uses
  the same original content owner for full readback. Complete CTS1 admission,
  typed views, atomic TMA1 publication and materialization follow under the
  original deadline. `readback` can then reopen this persisted receiver in a
  separate process after the source exits. The new process independently
  admits the release; it does not restore a prior process-local selection.

`serve` / `fetch` retain their incremental behavior. Complete and incremental
endpoint profiles are not interchangeable, even when their control pin and run
identifier match. Complete mode still uses one peer and sequential member
scheduling, with a 16-request window within each member. It claims a cold
application CAS, not a cold operating-system page cache or calibrated throughput.

Complete source profile V2 prepares every complete member under the same
source-work owner before binding or advertising its endpoints. Serving consumes
those prepared seeds once, retains their original work and CPU charges, and
re-reads and validates each requested chunk. This prevents full-file source
preparation from consuming a receiver's unchanged 10-second handshake timeout.
The 360-second operation deadline and 30-second source CPU budget are unchanged.
Preparation phases and per-member serving observations are retained separately.

Each mode has one original 360-second deadline. Network requests retain the
10-second bound, a 16-request window and the unchanged complete-release owner.
Every pack call is additionally bounded by the earlier of the original deadline
and 60 seconds. SQLite's original five-second writer budget remains unchanged.
Warm base preparation is a distinct, measured phase; it is not network traffic.

The fixed source serves members in canonical order and the receiver fetches
members in that order. The request window operates within one member. Phase
observations retain elapsed time, process CPU and Linux block-operation counters.
They are not a calibrated throughput benchmark. The incremental fetch still
checks cached base members; full readback, typed admission and materialization
still scan or output approximately 272 MB. A network-byte reduction therefore
does not establish the same end-to-end speedup.

The ordinary `fetch_tensor_model_to_file` publishes a create-only atomic TMA1
completion marker after full typed cache validation, using no peers and a zero
response-byte budget. This marker describes the model closure, not durable
CURRENT or the availability of the external execution environment. A late
filesystem completion can leave the marker even when the overall command fails;
the authoritative process outcome must still be checked.

## Claims and limits

The intended evidence is a new receiver cache, real Base/Adapter file membership,
complete container checks, no mixed-version local selection, zero base payload
bytes on the incremental network fetch, and actual cache-only file materialization.
The consumer has no argument granting access to the original material directory.
The prior opaque transfer is a separate bootstrap observation.

Named tensor views are borrowed only after full closure residency. They are not
per-tensor or per-Neuron cold network loading. Configured peers use no DHT. Same
operator/private-LAN hosts do not establish independent operators, WAN service,
paid availability, model quality or consensus. A restarted residency manager has
no selection until independently admitted again.

The source remains an unintegrated development overlay. The ordinary distributed
inventory check and historical publication-source gate currently refuse this
candidate; their errors are retained in audit evidence. No gate, historical
source pin or cryptographic research workflow is changed to obtain a pass.


### Materialization observation V2

`trnm-cell-materialization-observation-v2` / `version: 2` replaces the
inherited `original_materials_directory_available_to_consumer` field. That old
field was ambiguous: configured user processes retain their operating-system
file authority, including possible access to other material directories on
the same host. Old frozen receipts must be retained with this erratum.

The V2 object states
`original_materials_directory_argument_supplied: false` and
`filesystem_access_isolation_enforced: false`. It records that the consumer
entrypoint uses the newly populated Cell cache without an original-materials
input argument. It makes no sandbox or filesystem isolation claim. Full wire
counters and exact member payload observations establish actual network data
transfer separately from these input-scope fields.
