# Cell producer to the ordinary Hepta host

`scripts/run_llm_cell_native_handoff.py --consumer-mode cell-host-v2` prepares the
existing eleven-file SmolLM byte plan, calls the actual `trnm-cell fetch-closure`,
then execs the existing `hepta-neural-agentd --host-format cell-v2`. Its default
`original-v1` mode retains the original unavailable-consumer failure.

This mode requires the Hepta Cell-v2 host and shared startup-deadline changes. It
does not merge the separate PQ source branch, operate an issuer, create a Fleet,
change CURRENT, qualify a product or claim feedback rounds. The original native
host replays those owners and rejects missing or ineligible configurations.

Execution profiles are explicit. The original handoff-v2 schema uses a sealed
anonymous ELF; it remains useful for the data/exec-contract controls, but the
paired native Cell-v2 daemon rejects that image before aliases or model owners.
Its path-based helpers and original sandbox PID namespace cannot reopen an
anonymous image. For the ordinary daemon, the distinct handoff-v3 schema below
selects a protected installed ELF. Neither profile falls back to the other.

## Inputs owned outside the transport

Supply `--handoff-config ABSOLUTE_JSON --handoff-config-sha256 HEX`, in addition
to the original absolute paths and cache caps. The new strict JSON schema is
`pon-smollm-cell-host-handoff-v2`, with these exact fields:

| Field | Original owner input |
| --- | --- |
| `schema` | `pon-smollm-cell-host-handoff-v2` |
| `host` | `{path, sha256}` of the independently authorized complete `hepta-smollm-cognitive-cell-host-v2` host file |
| `executable` | `{path, sha256}` of the deployed native ELF `hepta-neural-agentd` |
| `workspace` | Exact canonical workspace already registered for that Agentd |
| `generation` | Independently selected model generation, matching the parent |
| `loader_profile` | Original independently pinned execution-profile digest |
| `context` | Exact `family`, `base`, `parent`, `tokenizer`, `layout`, `runtime` Cell context |
| `authentication` | Explicit content-cache or existing PQ authentication policy below |

The installed-image configuration uses schema `pon-smollm-cell-host-handoff-v3`
and adds exactly `execution_profile: "protected-installed-elf-v1"` to these
fields. The `executable` object still contains its independent `{path, sha256}`;
the host/Cell schemas and their original owner inputs are unchanged. Supplying
the new field under handoff-v2, omitting it under v3, or selecting an unknown
profile is rejected. Successful transport reports retain the chosen handoff
schema and explicitly record its execution profile.

The host file itself is never rewritten. It must already include its original
product-qualified descriptor, resource grant, journal and FinalUse configuration.
Its `sidecar.path` must be `OUTPUT/consumer-cell-sidecar.json`;
`dependency_closure.path` must be `OUTPUT/consumer-release.tcd1`. Its worker's
materials and adapter inputs must point to `OUTPUT/consumer-materials` and
`OUTPUT/consumer-parent`. Their expected hashes and the TCD1 domain id must be
supplied independently before this run. Producer-calculated hashes are compared
with those pins; they are never substituted into the owner file.

The original `HEPTA_FLEET_ROOT`, `HEPTA_AGENT_ID`, `HEPTA_AGENT_GENERATION`,
`HEPTA_AGENT_HOME`, `HEPTA_AGENT_RUN_ROOT` and `CODEX_HOME` process environment
must be present. The handoff does not change these values. The ordinary daemon
validates the existing Fleet's Starting generation, workspace and writer lock.
Missing configuration, executable, descriptor, issuer configuration or required
environment returns `NOT_CONFIGURED` before creating the output/cache. Invalid
schemas, digests or path bindings return `REJECTED`; neither failure falls back.
Linux executable memfd and byte/size sealing support are required; their absence
also returns `NOT_CONFIGURED`, without executing the mutable source path.
That memfd requirement belongs only to the v2 sealed-image profile. The explicit
v3 installed profile instead requires the following deployment conditions:

- The caller has one nonzero real/effective/saved/filesystem UID, and
  `CapEff`, `CapPrm`, `CapAmb` and `CapInh` are all zero. A nonzero bounding set
  alone is not mistaken for an active or inheritable capability.
  The observation uses `/proc/thread-self/status`, so it covers the calling
  thread's actual credentials even when it is not the process leader.
- The canonical regular ELF has one link, is owned by root, and neither its mode
  nor effective-identity access grants the caller write permission. SUID, SGID
  and any `security.capability` attribute are rejected.
- Every canonical ancestor is root-owned, has no group/other write bits and
  denies effective-identity writes by the caller. A writable temporary directory
  is not a protected installation location.

The bounded ELF is checked against the independent SHA-256 pin while retaining
the original FD. Immediately before exec, process privilege and installed-path
checks are repeated; the original FD is used, and no source-path fallback is
attempted. The native Cell-v2 pre-alias gate then compares the loaded image and
its reopenable path by device/inode. Original helper dispatch remains first and
the sandbox/user/PID namespaces are unchanged. This profile does not set global
privilege flags or manufacture a deployment permission.

The root installer must create and keep this exact protected version inode and
its canonical path stable for the owner's lifetime. Reusing an inode that an
untrusted caller previously opened for writing, then only changing its owner or
mode, does not revoke that caller's old writable FD and is outside this profile's
trusted installation procedure. A current stat cannot prove that history.
Root installation/updates, system interpreter
and libraries, and the existing trusted `CODEX_HOME/.env` remain part of the
trusted deployment. These checks exclude the ordinary unprivileged caller from
changing the installation; they do not make claims against a privileged installer
or replace the original model/FinalUse qualification.
Any `LD_*` or `GLIBC_TUNABLES` environment key is rejected before owner inputs
are opened and again on the exact environment snapshot passed to `execve`.
Empty values are also rejected: glibc's `LD_TRACE_LOADED_OBJECTS=` can exit
successfully without executing the program's main function.
The original Fleet/HEPTA/CODEX environment is preserved, not silently sanitized.

`authentication` is either exactly `{ "profile": "content-cache-v1" }`, or
`cell-pq-v2` with `authorization` and `signer_spki` pinned-file objects plus
`signer_key_id`, `generation`, `sequence`, `network`, `parameters`,
`key_not_before`, `key_expires` and nullable `key_revoked_at`. These are the
existing native CPR2 verifier inputs. No key or CPR2 signature is generated.
The initial pin checks retain the exact CPR2/SPKI bytes. Preparation publishes
these bytes into this run's canonical `0700` output directory as create-only
`0600` files; the native verifier receives only these snapshot paths. Replacing
the original authorization or key file after its pin check cannot change the
bytes passed to native admission. The enclosing deployment directory tree must
be trusted against rename/replacement; a private leaf alone does not protect an
ancestor writable by another principal. This is a deployment boundary, not a
claim of protection against a compromised same-UID process.
Failed PQ admission is terminal. CPR2 authenticates the embedded TCR1; the
original owner separately pins TCD1. Selecting this data policy does not change
the Hepta host's FinalUse algorithm or make the whole pair PQ qualified.

### Independent recovery inputs

The launcher now requires two additional, separate operator inputs for
`--consumer-mode cell-host-v2`, for both the sealed v2 probe and the protected
v3 image. The top-level native launcher forwards each flag exactly once.

```sh
--evidence-recovery-frontier-file /operator/recovery/frontier.json \
--evidence-recovery-frontier-trust-file /operator/trust/frontier-issuer.json
```

Use the original Agentd recovery frontier and its independent signer trust.
These example paths are placeholders. Neither file belongs to host JSON,
the Cell release, the cache, the Agentd environment, or the handoff record.
The flags are prohibited in `original-v1`. A plan opened only to inspect
metadata cannot dispatch an executable.

Both paths must be absolute and canonical. Supply two distinct, nonempty,
regular, singly linked files without group/other write permission. The maxima
are 65,536 and 8,192 bytes respectively. Keep both outside the Agent home,
run root, Fleet root, workspace and output. Before starting the transfer and
again before exec, the producer observes file identity, byte count, change
and modification timestamps, content digests and the original six Agentd
environment values. Drift aborts this launch. For rotation, start a fresh
launch with the new inputs. No persistent recovery authority is created.

The producer's two observations establish continuity only at the two sample
points. Hepta must reopen the files, authenticate them and enforce its own
history and recovery policy. The check cannot guarantee stability after
exec, administrator independence or durable monotonic state. The 35-second
transfer and 120-second startup budgets are unchanged. A matching argv probe
says nothing about the daemon's admission, generation adoption or actual use.

## Actual data and time boundaries

### Explicit installed-runtime input

The runtime-bound worker requires `--runtime-snapshot ABSOLUTE_JSON` and
`--runtime-snapshot-sha256 HEX` on the native handoff/release entry. This is the
independently selected `hepta-controlled-cold-runtime-snapshot-v2` document
captured by the existing Hepta runtime-snapshot owner; loading never generates
a replacement snapshot from whatever happens to be installed. The nested
cognitive owner uses `hepta-smollm-cognitive-host-v2` with a required
`worker.runtime_snapshot: {path, sha256}`. The outer Cell-v2 container and the
sealed/installed handoff containers keep their own unchanged transport fields.
An old owner schema, missing snapshot, changed digest or incompatible execution
profile is refused and needs a separately authorized new owner configuration.

`hepta-smollm-runtime-bound-execution-v2` commits the exact snapshot digest,
thirteen project source/configuration identities, existing model identities,
action vocabulary and unchanged CPU settings. It is a new execution namespace;
old execution-profile pins cannot be carried over. The worker-plan, Ready and
stop exchange use `hepta-smollm-neural-read-worker-v2`. Ready includes the
snapshot digest and twelve dependent source identities in addition to the
worker's own identity. This source closure includes `llm_base_material.py`, the
runtime helper, `contract_wire.py` and its four configuration documents.

Before spawning Python, the native host hashes the bounded interpreter and
installed file inventory under the original startup deadline/cancellation
owner. This unpacked CPython profile refuses adjacent startup ZIP archives,
`._pth` search overrides and changed bootstrap stdlib aliases. It rejects ELF
loader environment overrides before invoking the interpreter. The isolated
`-I -S -B` child verifies its snapshot and actual import roots; the pinned loader
executes the checked Python source bytes rather than an ambient bytecode cache.
Installed distribution metadata remains available through the standard finder.
Before Ready, the worker compares actual module origins and executable native
maps against the declared runtime/project files. No package-reported version
alone serves as executable identity.

These are byte/inventory observations with cooperative time bounds. They do
not keep an immutable operating-system namespace between check and use, prevent
a privileged writer from replacing native libraries, qualify a model, own VRAM
or establish FinalUse. Full inventory hashing consumes the existing startup
window; a large or slow installation can exhaust it. No new preparation,
transfer, startup or inference allowance is introduced. Historical research
entrypoints pinned to worker-v1 remain separate and do not inherit worker-v2
acceptance.

The producer exports all eleven actual native TCM1 manifests from its verified
cache. It checks the same owner source/profile/context, builds the existing
controlled sidecar and exact TCD1 with the adapter root depending on the ten
remaining files, and compares all independently supplied pins. Manifest exports
consume the original 120-second release-preparation window; they do not get a
new per-member preparation allowance. Authorization snapshots and TCD1 publication,
including their fsync calls, consume that same window. A post-publication expiry
leaves the handoff unprepared; any late files remain failed-run evidence and do
not enable acquisition or native host entry.

The existing aggregate transfer window remains **35 seconds**, from listener
announcement through TCD1 acquisition, all cache-only materializations and final
consumer readbacks. The producer now explicitly requests the separate
`trnm.cell.ready.v1` event and waits for all bounded cache readers to pass their
ordinary validation before its first fetch. This wait consumes that same
35-second window; it does not start a replacement window or spend a probe
connection. Listener and Ready addresses must match. Bounded, deadline-aware
pipe reads reject partial lines, EOF, wrong events and late completion, even if
both events arrive in one write. A Ready observation proves only completed local
startup, not WAN availability or model admission. Connection, response-byte and
cache caps remain aggregate.
Only the native TCD1 completion marker and rehashed files qualify this data step.
The finite provider exits before host entry. The sidecar is then published with
create-only protected-file semantics.

In the sealed v2 profile, the bounded native ELF is copied into a Linux memfd, sealed against writes and
size changes, and only then checked against its independent SHA-256 pin. That
sealed descriptor survives into `execve`; replacing the source path or rewriting
the same source inode cannot change the executed ELF. This pins the ELF image,
not its system ELF interpreter or shared libraries. The initial Python process,
its startup environment and the protected host/deployment remain trusted inputs;
the later loader check cannot undo code run when Python originally started.
The process attempts the ordinary host with its original environment and workspace.
The current sealed-image profile does not preserve the ordinary Hepta helper
re-execution paths across its unchanged sandbox PID namespace. Hepta candidate
`b93b7c3fc58d088baad281389547264894e864ef` therefore rejects this anonymous image
at its explicit Cell-v2 entry, before dotenv, helper aliases or model owners.
This profile remains **HOLD for ordinary host use**; a successful ELF argv probe
does not establish the real daemon's usability. The explicit handoff-v3 protected-installed profile retains the original image
FD and stable installed paths, and requires its own admission and actual native
tests. Its presence does not upgrade the sealed profile or prove model use.

When an ordinary compatible image reaches the original host, Hepta applies its
existing **120-second startup window**, shared with Cell verification,
qualification, FinalUse and physical loading. Transport completion does not
start a parallel inference owner or manufacture a successful receipt.


`handoff.json` ends at `transport-complete-handoff-pending` / `EXEC_REQUESTED` /
`UNVERIFIED`, with installation and FinalUse observations false. It is an immutable
transport record, not a live daemon status. The existing external supervisor and
original owner readbacks observe the exec'd daemon's later admission, use and
termination. An exec syscall failure is separately recorded as failed. OS-blocked
reads retain their owners until returning; this is not hard preemption evidence.

## Validation

Run the new producer controls with a freshly built native binary:

```sh
TRNM_CELL_BIN=/absolute/path/trnm-cell python3 scripts/ci/test_llm_cell_host_handoff.py -v
python3 scripts/ci/test_llm_cell_handoff_deadline.py -v
```

Installed-image permission/CLI controls use actual root-installed test copies
and the original nonroot CI caller:

```sh
bash scripts/ci/run_llm_cell_installed_host_controls.sh /absolute/path/trnm-cell /absolute/path/hepta-neural-agentd
```

This CI-only runner creates one new random directory under `/opt` through
existing noninteractive sudo permission, copies only the harmless argv probe and
the actual compiled native daemon, and removes that exact directory on exit.
SUID/SGID/capability rejection fixtures contain inert non-loadable bytes. It does
not install a service, change a user or alter a running deployment. If the local
environment cannot supply a real protected installation, deployment positives
are skipped/`NOT_CONFIGURED`; parser or writable-file rejections do not substitute
for those positives. The CI runner requires all eight installed-image controls,
including an actual v3 TCP transport to the harmless installed argv probe and
actual installed Hepta CLI/helper dispatch. Neither is a model qualification.

The native positive uses synthetic eleven-file bytes, actual TCP, TCD1 validation,
cache-only materialization and an ELF argv probe. The probe only verifies process
handoff; it is explicitly not a real Hepta model or use admission. Production
acceptance still requires real protected owner inputs and the ordinary daemon's
actual original-owner observations. An absent native test binary is a skipped
control, never passing native evidence.

The PQ swap control signs two real ML-DSA CPR2 statements for the same release:
the independently pinned A is withdrawn and B is allowed. After initial pinning,
it replaces A's source with B and later replaces the source SPKI. Native admission
still rejects the retained A before creating a consumer cache; a separate actual
native B acquisition succeeds from the verified producer cache. The ELF control
rewrites an echo probe's original inode with a false probe: execution from the
sealed descriptor retains echo's argv/exit behavior, and actual writes/grow/shrink
attempts fail. These test-only keys and probes confer no production authority.
Separate controls reject loader overrides both initially and when inserted
after configuration loading, before the actual exec call can be reached.
The empty-value control first reproduces the real glibc trace-only exit-zero
behavior with a harmless ELF probe, then verifies that this setting cannot reach
the handoff's exec call.

### Separate native receiver control

For a Linux development checkout, build both native executables from known
sources. Use a nonroot caller, an absolute `TRNM_CELL_BIN` and independently
recorded SHA-256 digests of both binaries. The existing probe fixture expects
an ordinary single-link ELF echo on PATH and whitespace-free temporary paths.

```sh
python3 -B scripts/ci/check_llm_cell_receiver_cli.py \
  --receiver "$HEPTA_RECEIVER_BIN" --receiver-sha256 "$HEPTA_RECEIVER_SHA256" \
  --cell-sha256 "$TRNM_CELL_SHA256"
```

This control runs the full synthetic TCP transfer into the sealed echo
probe, checks the argument vector and pending handoff record, then invokes
a separately compiled native receiver with the same files and arguments.
It requires the exact missing-input errors for neither file, only trust
and only frontier. Both flags must reach the deliberate invalid-generation
stop after the receiver decodes the host and opens its pinned artifacts.
Help must list both required flags. The original helper entry must still
report its argument count error. The control fails on a generic I/O error.

The invalid generation is restricted to these separate receiver calls.
No successful receiver launch, protected v3 installation, recovery admission,
training, adoption or FinalUse is established by this control. The installed
fixture suite and original owners remain required for their own claims.
