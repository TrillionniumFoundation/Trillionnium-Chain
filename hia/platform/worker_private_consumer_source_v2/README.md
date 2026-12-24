# Explicit private-consumer source domains, version 2

This prerequisite gives the current candidate and the frozen static-owner
reference separate source identities. It does not select an ordinary Worker
consumer, change an ABI, or qualify runtime equivalence. The first inverse is
the identity: the actual candidate `main.rs` must still be byte-for-byte equal
to the retained original. Any candidate edit to that file is refused.

## Historical raw inputs stay fixed

The TaskLock, Ack and Log manifests retain 109, 138 and 167 inputs. Their exact
union contains 231 paths, with identical identities for every overlap. The
eleven original manifest, Rust binding, hex archive and linker-script files
are checked against their raw byte lengths and SHA-256 values. The unchanged
historical generators must reproduce all three Rust bindings exactly in the
real reference process. No JSON normalization or generated replacement can
change these historical identities.

All sixteen existing Python gates that directly pin the raw Worker main are
also fixed by their complete raw file identities. Eleven of those gate files
are outside the 231-path manifest union, so this is an additional explicit
roster, without enlarging or rebinding any original manifest.

`original_main.rs` is the complete 70,819-byte Worker main payload. Its SHA-256
is `479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d`.
Qualification reads the real Git blob at commit
`906e6320803fc3218f0f3b87de4d1c714873b2c4` and verifies the original Rust tree
`738781c06b435f19267409b39bbda6eefcc90ca3`. That original body provenance is
separate from the newer static-owner reference commit.

## Actual candidate and reference checkouts

The candidate is the clean checkout containing this package. Its actual HEAD,
tree and raw active source files are captured. Every file is compared with its
genuine Git blob and executable mode. A dirty candidate must be committed
before qualification; the candidate commit is never borrowed from a different
checkout or claimed to include an uncommitted overlay.

The reference is a new local Git clone at the real published static-owner and
CI commit `cd269c1a2bec55c784a05e18c4673f8712e52206`, tree
`607d3e27a76c37020dd12953eb83198727f1a377`. The clone reads genuine objects from
the existing object database. Its independent origin is the canonical Chain
repository and it passes the unchanged project audit preflight. It is labeled
as this newer reference commit, never as the original Rust commit. No Git
commit is fabricated, no source body is replaced, and no module `ROOT` is
patched.

Both domains materialize and bind every active tracked path. Only the root
`evidence/`, root `qualification/`, and `hia/qualification/` archives are outside
this snapshot, with `hia/qualification/compiler-binding.json` retained. Their
real tree entries and omitted path-roster identity remain recorded. The full
active checkout includes all 28 workspace manifests and their local dependency
directories needed by the actual preflight. This does not claim that archived
qualification payloads have been materialized or that the full historical test
suite has run.

The unchanged static builder runs with its actual working directory set to
the reference checkout in a fresh Python process. Its 360-input source map is
retained before and after, inside the independently captured complete reference
map. Imported reference Python files are also checked against that map.
Candidate-only paths and any shared raw-byte differences are reported as such.
Reference bytes are never substituted into the candidate map.

## Exact archive reproduction

The existing static builder reproduces the complete 16-member archive,
including all 11 genuine HIA objects, six public entries and four declared
platform imports. The output must equal the already qualified archive:

| Output | Bytes | SHA-256 |
| --- | ---: | --- |
| Complete static owner | 1,381,714 | `324523d0509ea25ad66e270d12ab53cf6b37333e31cd0c53cb482aceef9a50e7` |
| Dynamic reference image | 1,378,752 | `67b553e01c9b106bbe979de71f081fbf550db9ea2c6775a4edc88f799b9e784b` |

The builder retains its real compiler/tool streams, deterministic archive
repeat, each archive-member readback, and genuine partial link with the frozen
Ack archive. This package adds source-domain qualification. It does not relabel
that packaging reproduction as a new execution of the existing C/C++ semantic
qualification or of the original Worker suites.

## Run and retained controls

Use the already pinned HIA toolchain and native compiler environment. Keep all
outputs outside either checkout. From a clean development branch:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_worker_private_consumer_source_v2
python3 -B -m hia.platform.worker_private_consumer_source_v2.qualify --output /absolute/fresh/evidence
python3 -B -m hia.platform.worker_private_consumer_source_v2.qualify --output /absolute/fresh/evidence --readback
```

Qualification retains both complete source maps before and after; the exact
historical union; raw binding records; the identity inverse; real Git and
preflight receipts; unchanged-builder sources; and the actual archive and
object readbacks. Twenty controls alter owned copies or retained-record
values to reject candidate and reference byte drift, manifest/binding/archive/
script and legacy raw-gate changes, union omission/conflict, unsupported inverse edits, a changed
retained original, projected-as-current claims, a mislabeled reference commit,
and a changed reproduced archive. Neither actual checkout is modified by a
negative control. Failure receipts remain in their original output directory.

Readback checks retained source intervals, raw historical copies, complete
archive members and command streams without executing a compiler or runtime.
Ordinary Worker selection, exact Rust error types, allocation/release failure,
clock/unwind/poisoning equivalence, original complete test execution and
production activation remain open. No ptrace operation is run by this package.
