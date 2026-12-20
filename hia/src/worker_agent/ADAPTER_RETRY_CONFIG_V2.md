# Ordinary Worker numeric configuration v2

`adapter_retry_config_v2.hepta` implements the scalar result of the actual
`main.rs::resolve_u32` and `main.rs::resolve_u64` call chains. The v1 kernel and
its historical identities remain separate and unchanged. The explicit ordinary
Worker Selfhost decisions profile selects the native result in both actual
resolver functions; the default build retains the original Rust behavior.

The reference consists of eight byte-exact declarations from a frozen current
Worker main: the quote and invisible-filler predicates, trim and normalization,
the two typed parsers, and the two resolvers. The reference builder checks the
complete main file and each declaration before copying those bytes into a
standalone Rust 1.95 executable. It records the original source, actual binary,
commands, input fixtures and returned values. No Python parser supplies the
expected values, and this component observation does not claim to run the whole
Worker. See [the reference builder](../../tests/worker_numeric_config_original.py)
and [the functional comparisons](../../tests/test_worker_numeric_config_v2.py).

## Result semantics

A present CLI value at least equal to the minimum returns immediately. A missing
CLI value or one below the minimum falls through to the optional environment
string. A missing environment string returns the supplied default.

For a consumed environment value, the original trim predicate removes any
combination of Unicode whitespace, controls, the exact 21 invisible fillers and
the exact 21 quote-wrapper characters at either end. Internal controls and
invisible fillers are removed. Fullwidth digits map to ASCII digits, fullwidth
plus maps to `+`, and fullwidth minus and U+2212 map to `-`. Unsigned decimal
parsing allows one leading plus and requires digits. Internal whitespace or
quote wrappers, minus signs, other characters and numeric overflow select the
supplied default. A parsed value below the minimum also selects that default;
the default itself is never raised to the minimum.

The native core validates the complete consumed UTF-8 span before parsing.
It uses a scalar state machine and checked accumulation, without constructing a
normalized string or imposing a fixed input-byte limit. An accepted CLI value
never scans the environment text. The byte ABI can therefore demonstrate this
short circuit even with an unused invalid-UTF-8 byte span; the ordinary typed
caller supplies Rust `&str` values.

## Byte ABI

The standard three-buffer entry is `f0(readbuf, mutbuf, mutbuf) -> u32`.
Input is the complete borrowed environment span. Output needs eight bytes and
receives the resolved value as little-endian u64. Any output tail is unchanged.
The third buffer is exactly 36 bytes of metadata and remains byte-for-byte
unchanged on every return.

| Offset | Bytes | Meaning |
| --- | ---: | --- |
| 0 | 8 | ASCII `WNC00002` |
| 8 | 1 | Integer width, exactly 32 or 64 |
| 9 | 1 | CLI presence, exactly 0 or 1 |
| 10 | 1 | Environment presence, exactly 0 or 1 |
| 11 | 1 | Reserved, exactly zero |
| 12 | 8 | CLI value, little-endian u64 |
| 20 | 8 | Default, little-endian u64 |
| 28 | 8 | Minimum, little-endian u64 |

An absent CLI has canonical zero value. An absent environment has zero input
length; `Some("")` retains its distinct presence flag. In the 32-bit mode all
three numeric metadata fields must fit u32. Return zero means success. Return
100 rejects malformed metadata or invalid UTF-8 in a consumed environment.
Return 102 rejects insufficient output capacity. Refused calls leave every
buffer unchanged. All normal semantic parse failures return the original
supplied default with success status; no native failure invokes a Rust fallback.

The ordinary [typed carrier](../../../trillionnium/crates/trnm-worker-task-state-boundary/src/numeric_config.rs)
holds this metadata and the eight-byte result on the stack while borrowing the
original environment text. It checks all 36 unchanged metadata bytes, a 16-byte
metadata guard, and the 17-byte result tail. `resolve_u64` returns a complete
u64; `resolve_u32` checks conversion back to u32. The raw static entry
`trnm_worker_adapter_retry_config_hia_v2` uses the existing u32 status-return /
usize buffer-extent ABI. The shared-library test
wrapper has its own established packed-result carrier and is not the static
production ABI.

The functional fixtures include CLI precedence, defaults below minima, exact
u32/u64 bounds, quote combinations, all control bytes, the filler and whitespace
sets and their neighbors, fullwidth signs/digits, malformed UTF-8, and inputs
beyond one MiB in the Selfhost wrapper. Direct keeps its existing test-wrapper
extent. Neither fixture extent is a policy limit in the v2 core.

## Ordinary callers and source recovery

The two selected functions in
[the actual Worker main](../../../trillionnium/crates/trnm-worker-agent/src/main.rs)
keep their existing call sites, including transaction retry policy, transaction
adapter timeout, and LLM retry/timeout configuration. Unexpected native status
or a changed guard rejects the native contract. It never invokes a Rust parser
as a fallback.

The original two resolvers are retained as `resolve_u32_original` and
`resolve_u64_original` for the default build and tests. Their unchanged sibling
parsers, trim function, and normalization function are compiled only for the
default build or tests. No retained parser calls the selected resolver. The
shared quote and filler predicates retain their original declarations.

[The numeric inverse](../../tests/worker_numeric_config_main_original.py)
checks the complete selected region and test-module declaration before
recovering the exact eighth main with SHA-256
`921e3c287ee0a18a49e3c4e3e9864b122f8931dd5a63557294d637a24a83819f`.
The unchanged clock inverse and the older diagnostic/retry projections then
recover their historical complete files. Only the two explicit resolver
declaration names are normalized; all eight original declaration hashes remain
fixed. The [source controls](../../tests/test_worker_numeric_config_main_original.py)
refuse an original resolver or the retained transaction-policy caller being
rewired to a selected wrapper.

The ordinary [comparison tests](../../../trillionnium/crates/trnm-worker-agent/src/tests_numeric_config.rs)
run in both default and selected profiles. They compare actual u32/u64 dispatch
against retained original declarations across precedence and full-width bounds,
borrowed inputs above one MiB, and the actual transaction-policy caller. The
copied original caller is independently checked with only its declaration and
resolver names changed.

## Qualification scope and reproduction

The component observations passed 4,722 Direct and 4,726 Selfhost comparisons
against the actual retained Rust declarations. The composed numeric, clock,
diagnostic, and retry source controls passed 39 tests. These counts do not
claim completion of the full ordinary Worker suites.

With the repository-pinned compiler and Rust toolchain configured, reproduce
the component and source checks with:

```sh
python3 -B -m unittest hia.tests.test_worker_numeric_config_v2 -v
python3 -B -m unittest hia.tests.test_worker_numeric_config_original hia.tests.test_worker_numeric_config_main_original hia.tests.test_worker_clock_main_original hia.tests.test_worker_retry_main_original hia.tests.test_worker_error_truncate_main_original -v
```

Use the existing [ordinary qualifier](../../platform/worker_decisions/qualify.py)
with separate output and default/selected Cargo targets for full Worker
qualification. The added numeric comparisons must be present in both complete
test rosters. Every prior pure object must match the previous seven-object
publication exactly. The separate clock source publication is rebound to the
new actual main and helpers; its two objects and complete archive remain
byte-for-byte unchanged. The old v1 numeric kernel remains separate.

The versioned eighth composition entry still requires its exact seven pure
roles and eighth reference schema. It must not be reused as a ninth composition
PASS or relaxed to accept an arbitrary prefix.
