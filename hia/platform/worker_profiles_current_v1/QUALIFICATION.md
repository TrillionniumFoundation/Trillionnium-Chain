# Ordinary Worker native profile qualification

This controller restores current, explicitly selected TaskLock, Ack append, Log
append and ingress-update publications while preserving the original producers,
historical publications, selector meanings, ordinary Worker source and tests.
It also qualifies coexistence with the current decisions and clock publications.

## Required common source checkpoint

Install the additive current producer and consumer source at one reviewed
checkpoint after the planned Node registry, workspace and CI-compatibility
changes. Freeze every source file, including this complete platform directory,
before generating publication metadata. Do not update source hashes to claim a
native rebuild: run all four real producers and preserve their original static
consumer results. Every rebuilt archive must equal its retained historical
archive byte for byte. Log append must use the freshly rebuilt Ack package and
prove the same complete owner, reader, object, linker and publication bytes.

The four boundary build-module redirects change the decisions and clock source
closures. Rebuild those real publications at the same checkpoint, verify their
machine objects and archives against the preceding qualified products, and
install their regenerated bindings before ordinary Worker qualification.
The earlier immutable publications remain historical evidence.

## Execution order

Run the original project development preflight. With the pinned Hepta checkout,
native compiler and Rust toolchain, invoke these modules from the checkout:

```sh
python3 -m hia.platform.worker_profiles_current_v1.build --output /owned/current-native
python3 -m hia.platform.worker_profiles_current_v1.install_publication --produced /owned/current-native --receipt /owned/current-installation.json
```

The installation destination must be absent. Both output paths must be outside
the checkout. Complete the real decisions and clock rebuild, exact machine-byte
comparison and binding installation at this same source checkpoint. Then run:

```sh
python3 -m hia.platform.worker_profiles_current_v1.qualify \
  --output /owned/current-worker-qualification \
  --targets /owned/current-worker-targets \
  --produced /owned/current-native \
  --decisions-native /owned/current-decisions-native \
  --clock-native /owned/current-clock-native \
  --parent FULL_COMMON_PARENT_COMMIT \
  --baseline-report /owned/qualified-parent/result.json \
  --baseline-report-sha256 EXACT_PARENT_REPORT_SHA256
```

The baseline must be a previously completed ordinary Worker qualification. Its
fixed report identity supplies the actual complete default test rosters; an old
hard-coded test count cannot substitute for the current parent roster. All
output and target roots must be fresh, canonical and outside the checkout.
Keep failures and retries in different evidence directories.

## Exact positive matrix

| Mode | Selected ordinary native configuration |
| --- | --- |
| default | No current native selector |
| feature-unselected | All three Cargo features, no native selector |
| task-lock | TaskLock |
| ack | Ack append |
| log-and-ack | Log append with the same Ack append |
| ingress | Ingress update |
| four-combined | TaskLock, Ack append, Log append and ingress update |
| decisions | Current decisions and clock |
| all-current | All four restored configurations with current decisions and clock |

Private-only selectors are cleared and are not advertised as ordinary Worker
support. Every mode executes all three original complete Worker test suites.
The retained tests, their internal parallelism and the original 500 ms journal
lock deadline remain unchanged. Each mode also runs strict Clippy on only the
three Worker packages. Original workspace formatting is checked separately.
There is no Node, research, all-workspace test or production-activation target.

## Identity and behavioral evidence

Cargo JSON binds each ordinary, unit-test and integration executable to its
declared package, target kind, source path, features and build profile. Every
actual executable is inspected before execution and preserved separately from
the mutable Cargo target cache. Original default dependency and test rosters
are checked for all nine modes. The complete paired Log branch observations
must equal the original default observations.

The existing exact native inspectors remain in use. Additional checks cover
the complete TaskLock adapter with its four retained relocations, the complete
HIA path body, actual ELF load mappings and all native Ack/Log/ingress regions.
Producer object bytes must equal actual archive members. The original Ack
owner and reader must be identical across the standalone and Log packages.

Configuration refusal tests use the real compiled Cargo build script and
isolated copied source. Missing features, unknown selectors, unsupported
targets, source and archive drift, changed current adapters and altered shared
Ack dependencies must fail with the expected diagnostic and no native staging.
ELF mutation controls are inspected only; mutated images are never executed.
After all controls and formatting, every actual ordinary and test executable
is re-read against its identity recorded during the completed profile.
All original source and native input bytes are rechecked.

## Reporting boundaries

A native producer PASS proves its producer and original static-consumer scope.
A pure-controller PASS proves only those Python contracts. Ordinary Worker
qualification is a separate actual execution gate and must retain every raw
command stream and complete report. The preparation manifest records which
gates have actually run; this document is not a completion claim.

Whole Worker native conversion, whole chain native conversion, Node native
conversion, production activation and package retirement remain unaccepted.
Historical failures stay failed. Any later source change requires a new
qualification and source binding at the new exact checkpoint.
