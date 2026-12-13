# Complete private owner: static archive

This package builds the automatic v2, automatic v1, raw manual, and typed manual
entry points into one ordinary Linux x86-64 static archive. All entries share the
existing private mutex, File image, and statx cache. It is a packaging prerequisite
for a native Worker private caller; no Worker profile, production dispatch, or
activation changes here.

The existing dynamic owner is built first with the pinned self-hosted compiler.
Its sixteen genuine relocatable objects are the only archive inputs. Eleven of
those objects contain HIA business or clock-conversion code. No replacement C or
Rust implementation is introduced.

## Build and consume

Set the same `HIA_TOOLCHAIN_ROOT`, `HIA_NATIVE_COMPILER`, and
`HIA_NATIVE_COMPILER_SHA256` required by `build_owner.py`, then run from the
repository root:

```sh
python3 -B -m hia.platform.worker_private_automatic_submission_v2.static_owner \
  --output /absolute/new/owner-static
```

The output includes `owner.a`, the frozen `owner_sections.ld`,
`static-owner.json`, complete native build receipts, and both copies of the
reproducibly generated archive. A complete consumer uses the public v1/v2
headers and this linker arrangement:

```sh
cc -std=c11 -fPIE -pie caller.c \
  -Wl,--whole-archive /absolute/new/owner-static/owner.a \
  -Wl,--no-whole-archive \
  -Wl,-T,/absolute/new/owner-static/owner_sections.ld \
  -Wl,-z,noexecstack,-z,relro,-z,now -o caller
```

Add the appropriate header include paths. Link the archive once and preserve
the supplied section plan: the File RX image is exactly 8192 bytes; its adjacent
RW cache is exactly 4096 bytes. The final executable must retain separate RX
and RW mappings. Consumers must not export the private archive symbols through
`-rdynamic`. The supported complete-owner profile uses `--whole-archive` so
every public entry and all eleven HIA bodies remain present.

The archive imports exactly `__errno_location`, `calloc`, `clock_gettime`,
and `free`. Those are platform/runtime services, not host business callbacks.
The ordinary qualified executable dynamically links libc; this package does
not claim a completely static libc executable.

The six public entry points are unchanged:

- `trnm_worker_private_owner_context_v1`
- `trnm_worker_private_manual_append_v1`
- `trnm_worker_private_manual_submission_v1`
- `trnm_worker_private_automatic_submission_v1`
- `trnm_worker_private_automatic_submission_v2`
- `trnm_worker_private_automatic_diagnostic_release_v2`

Two nonpublic clock symbols collide with the existing frozen Ack archive.
Only the static copies rename `trnm_worker_now_ms_v1` to
`trnm_private_owner_now_ms_v2` and `wnow_millis_hia` to
`wpov2_millis_hia`. The strict object checker admits only these symbol-name
changes, preserving every instruction, constant, and relocation byte. Frozen
sources, dynamic objects, manifests, and v1 ABIs remain unchanged. An actual
partial link with the frozen Ack archive must also succeed.

## Ordinary consumer qualification

Use a fresh output directory:

```sh
python3 -B -m hia.platform.worker_private_automatic_submission_v2.qualify_static_owner \
  --output /absolute/new/owner-static-qualification
python3 -B -m hia.platform.worker_private_automatic_submission_v2.qualify_static_owner \
  --output /absolute/new/owner-static-qualification --verify
```

C11 and C++17, each at O0 and O2, compile both direct static and dynamic-image
transports. The existing fixed-clock fixture makes clock-dependent results
comparable. Each profile runs the frozen 24-call raw/manual/automatic reuse
sequence and the existing owned-diagnostic lifetime client. The latter checks
move, release, double release, unmapping, retained diagnostic validity across
later calls, and the existing ordinary forced-release-error branch.

The gate compares complete stdout and retained before/after filesystem bytes.
It also compares the complete published diagnostic payload and every stable
result word; device, inode, and memory-address words belong to separate
processes and are explicitly excluded from cross-process equality. It does
not replace the earlier original-Rust semantic qualification.

Every final static image is inspected for all eleven genuine HIA text bodies.
Only exact `R_X86_64_PLT32` calloc/free call fixups with addend -4 are admitted;
all instruction bytes are compared after resolving the actual PLT targets.
The gate checks one context/cache, all six public entries, exact File image,
runtime imports, PIE, RELRO, eager binding, non-executable stack, and absence
of writable executable mappings. Negative controls mutate one HIA byte, omit
the required section plan, and attempt a duplicate owner link. Rejected images
are never executed.

The `--verify` mode rechecks source hashes, archive/member identities, final
images, retained complete observations, and rejection evidence without executing
native code. Build receipts and raw failure output are retained.

This gate never uses ptrace, changes privileges, or retries the separately
denied named-inode observation. That existing gate remains open. Passing this
static prerequisite is not evidence that the complete Worker runtime or chain
has been rewritten.
