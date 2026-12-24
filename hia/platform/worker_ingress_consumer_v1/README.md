# Ordinary Worker private and ingress HIA composition

This additive candidate selects the existing complete private-submission v6
owner and the complete ingress snapshot v3 owner in one ordinary Worker.
The original four Worker files, old private bindings, frozen ingress v2/v3
sources, original Cargo lock and original qualification programs remain intact
in the producer. The explicit transform produces a separate real candidate
commit, and its complete inverse recovers all four original files.

The selected `load_ingress_snapshot` performs one actual HIA file read, complete
JSON decode and raw-byte digest. The adapter then copies the native typed
record into all 22 original Worker fields, including five optional provenance
fields, full `u128` timestamps, `u64` task IDs, `i32` reputation, and the
distinction between absent and empty strings. It does not reopen the journal,
parse JSON again, or recompute the digest. The original compare-and-swap save
owner continues to consume the same raw-byte digest. Six additional tests
exercise actual typed values, same-read ownership, errors, concurrent callers
and stale-snapshot rejection.

The single generated Rust library contains the existing private custodian and
one strong ingress read gate. Genuine `serde_json::Error` and `Utf8Error`
values are constructed while their actual native diagnostics are borrowed,
then outlive checked release. An ordinary I/O error remains its original
concrete type. Allocation, panic/unwind, protection/release failure, backtrace
positions and original error-construction timing remain outside acceptance.

## Explicit selection

The separately generated candidate uses:

```sh
TRNM_WORKER_COMPOSED_NATIVE_PROFILE=private-v6-ingress-v1 \
  cargo build --locked --offline -p trnm-worker-agent \
  --features worker-composed-native-candidate
```

The new build contract binds its own complete original and effective source
domains, two native archives, two section scripts and new manifest. It pins
all 60 native globals in the final Worker. The existing private v6 profile is
left unset; its source and binding remain unchanged. Mixing retained profiles
is rejected when the build script runs. Registered profile inputs participate
in Cargo warm rebuilds; an arbitrary newly introduced ambient environment
variable is not claimed to invalidate Cargo's existing cache automatically.

The composition contains 19 private and six ingress objects with disjoint
native namespaces and distinct embedded reader caches. A real partial link
also checks coexistence with the frozen Ack archive. Both complete inspectors
are applied to the same development, test-profile and unit-test Worker ELF;
they compare the actual relocated instruction bodies and embedded reader
images, symbol positions, host dependencies and section permissions.

## Complete source-bound qualification

Use the repository's pinned HIA compiler and Rust 1.95.0 configuration. Run
from the clean committed producer, with fresh output and Cargo target paths:

```sh
bash scripts/project-preflight.sh
python -B -m hia.platform.worker_ingress_consumer_v1.qualify \
  --output /absolute/fresh/joint-worker-evidence \
  --target-dir /absolute/fresh/joint-worker-target
```

The qualifier builds both native owners, materializes and commits the exact
17-path candidate, and runs the complete actual original and selected domains:

| Source domain | Worker units | Bounded flush | Private stdio |
| --- | ---: | ---: | ---: |
| Original | 390 | 5 | 5 |
| Joint selection | 404 | 5 | 5 |

The 404 selected tests consist of all 390 unchanged originals, eight retained
private consumer tests, and exactly six ingress adapter tests. Test names and
binary identities are recorded before execution. Units keep their 1,200-second
deadline and both integrations keep their 60-second deadlines. No test filter,
ignored-test exception, deadline extension or successful-retry substitution is
used. Both integration suites execute even if a unit test fails.

Each domain also verifies the actual locked 28-member workspace and registry
bytes, workspace formatting and strict all-target Worker Clippy. The candidate
has the genuine reference as its sole parent, exactly four modified original
files and 13 additions. All active sources are compared with their real Git
blobs before and after execution; unmaterialized historical archives retain
their full-tree identities and are not represented as freshly executed data.

Raw command streams, failed observations, executable rosters, binary copies,
the actual candidate bundle and before/after source maps remain in the output
directory. A common original/selected failure is still a failure. A PASS of
this gate establishes only the declared Worker composition on its exact source
pair. It does not retire a Rust package, implement native CAS replacement,
complete the model/consensus loops, establish cross-target behavior, or activate
production. The earlier ingress v2 combined-deadline failure stays separate.

Independent source/outcome controls are available with:

```sh
python -B -m unittest hia.tests.test_worker_ingress_consumer_v1 -v
```
