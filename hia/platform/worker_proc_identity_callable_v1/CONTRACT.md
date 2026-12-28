# Callable Worker proc identity parser

This publication exposes the existing, unchanged HIA proc parser as an ordinary
static callable object. It gives a process owner an in-process entry; it does
not launch the separate proc-reader executable. The HIA function owns UTF-8
admission, the complete identity parse, all unsigned conversions and publication
of the four fields. The caller retains procfs I/O and its original 1 MiB bound.

## ABI

The only global symbol is `trnm_worker_proc_identity_hia_v1`. Its C declaration
is in [worker_proc_identity.h](worker_proc_identity.h). It takes three disjoint
borrowed byte spans in input, output, scratch order, with pointer and length for
each span, and returns `uint32_t`. The call is synchronous and retains no pointer.
The entry does not allocate, make a syscall, import a host function, or mutate
the input or scratch. A successful call writes exactly twenty bytes:

| Bytes | Little-endian field |
| --- | --- |
| 0–3 | PID, `u32` |
| 4–7 | Parent PID, `u32` |
| 8–11 | Process group, `u32` |
| 12–19 | Start time, `u64` |

Success returns zero. All failures leave the entire output and scratch
unchanged. The output suffix after byte twenty is always preserved. Error
precedence is input extent, complete UTF-8, final `)`, first ASCII space before
that `)`, PID conversion, field count, parent conversion, group conversion,
start-time conversion, then output capacity. Rust's Unicode White_Space set,
optional leading `+`, complete unsigned ranges, ignored trailing fields and
the last closing parenthesis retain their original meanings.

| Status | Meaning |
| --- | --- |
| 1 | Invalid UTF-8 |
| 2 | `worker proc stat shape` |
| 3 | `worker proc pid` |
| 4 | Empty unsigned integer |
| 5 | Invalid unsigned integer digit |
| 6 | Positive integer overflow |
| 7 | `worker proc stat fields` |
| 100 | Input exceeds the original 1 MiB reader limit |
| 102 | Valid identity with an output span shorter than twenty bytes |

## Rust diagnostic bridge

[binding.rs](binding.rs) calls the real static symbol exactly once. Its success
path copies the four little-endian fields; it never calls the Rust parser,
UTF-8 validator or integer parser. Canary checks reject output-suffix or scratch
changes, and failed calls must preserve the entire output.

Only status 1 rechecks the original bytes with `std::str::from_utf8`, to recover
the exact standard `Utf8Error`, including `valid_up_to` and `error_len`. This is
diagnostic reconstruction after HIA has refused the input. Integer statuses
construct the same standard `ParseIntError` kind using fixed, invalid literals;
they never parse the actual identity fields. Structural errors preserve the
original text. Unknown statuses, inconsistent UTF-8 errors and changed canaries
produce an explicit native ABI error. There is no original-parser fallback.

The boxed standard errors in this standalone bridge allow callers to retain
the actual UTF-8 and integer error types. The ordinary Worker's `anyhow` adapter
and process-owner selector are separate integration work. This publication
does not claim that the ordinary Worker has selected this entry.

## Source and executable provenance

[static_build.py](static_build.py) admits the exact existing parser and its two
explicit HIA dependencies, the retained toolchain driver and compiler lock. It
also checks the exact retained `Identity` and `parse_identity` declarations in
the current ordinary Worker source. This new reader leaves historical source
guards unchanged. The complete current source file is captured in the new
receipt, so unrelated current-source changes cannot be hidden during emission.

The pinned selfhost compiler emits the object. `objcopy` renames its sole global
entry without changing its executable bytes. Independent ELF parsing rejects
imports, relocations, unexpected exports, writable executable sections and
additional allocated sections. The deterministic archive contains exactly one
object. The receipt retains the actual emission, source closure, tools and
commands. Source or compiler changes during construction reject publication.

From the repository root with the pinned clean Hepta toolchain and sealed
compiler configured:

```sh
bash scripts/project-preflight.sh
python3 -B -m hia.platform.worker_proc_identity_callable_v1.static_build \
  --output /fresh/external/proc-identity-build
python3 -B -m unittest hia.tests.test_worker_proc_identity_callable
```

The full suite requires the repository's exact Rust version. It executes the
actual static archive through independent C and Rust callers. It compares the
unchanged original parser with the typed native bridge on the existing complete
fixture corpus and real live, invalid-UTF-8-comm and zombie proc records. It also
checks output-capacity/error precedence, read-only and guard-page boundaries,
repeated calls, exact standard error details, source refusals, archive provenance
and deliberate diagnostic-bridge ABI faults. A qualification-only C fault
provider is compiled separately and never enters the product archive.

These are callable-component observations. Procfs ownership, subreaper state,
descendant control, ordinary Worker integration, ARM execution, whole-chain
qualification and package retirement retain their own acceptance requirements.
