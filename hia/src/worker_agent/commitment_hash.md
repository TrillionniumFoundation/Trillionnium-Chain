# Exact active Worker commitment

[`commitment_hash.hepta`](commitment_hash.hepta) implements the complete value
returned by `commitment` in the active
[`main.rs`](../../../trillionnium/crates/trnm-worker-agent/src/main.rs):

```text
lowercase_hex(SHA256(decimal_u64(task_id) + "|" + result_hash_hex
                    + "|" + salt_hex + "|" + worker))
```

Every separator is one literal ASCII `|`. The decimal task ID has no sign or
leading zeroes, except that zero is written as `0`. The three strings are
hashed as their exact UTF-8 bytes. Empty strings, nonhex text, embedded `|`,
NUL, newlines, Unicode and combining characters keep the original behavior.
The function does not normalize strings, decode hex, quote shell arguments,
or add a domain prefix to the original payload.

The original function itself does not apply the automatic submission
journal's worker-length and 64-hex-digit checks. Those checks remain caller
semantics. The full original main source is bound to SHA-256
`479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d`.

## Genuine HIA execution

All value semantics run in genuine HIA: exact framing admission, UTF-8
validation, decimal conversion, checked total length, streaming SHA-256 and
lowercase hexadecimal emission. The Python generator only authors HIA source;
the observation driver only builds trusted products and supplies owned spans.
The native implementation does not call Python, Rust, a hosted hash function,
or a business proxy.

[`generate_worker_commitment_hash.py`](../../tools/generate_worker_commitment_hash.py)
reproduces the authored source exactly. The selected helpers are explicit in
[`components.json`](../../components.json):

- `value_utf8` from the genuine JSON byte primitives;
- the SHA streaming context and its full-length update/finalization helpers;
- `wft_decimal_size` and `wft_decimal_write` from the complete workflow templates;
- `worker_hex_digit` from the genuine payload digest implementation.

No payload-sized concatenation is allocated. A 1,208-byte SHA context and
21-byte decimal/separator tail are sufficient. The input header is not hashed.
The SHA input is streamed in exactly six updates: decimal plus first separator,
result, separator, salt, separator, and worker. The decimal and first separator
share one update.

## Private ABI

`f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32` takes live,
disjoint caller-owned spans for the duration of the synchronous call. Nothing
is retained. All multibyte header words are unsigned little-endian u64.

| Byte offset | Field |
|---|---|
| 0 | Eight bytes `WCMTH001` |
| 8 | Full u64 task ID |
| 16 | Result-string UTF-8 byte length |
| 24 | Salt-string UTF-8 byte length |
| 32 | Worker-string UTF-8 byte length |
| 40 | Result bytes, then salt bytes, then worker bytes |

The lengths must consume the complete input exactly. No trailing transport
bytes are accepted. The versioned header is a private transport format; it
does not change the original commitment's stored or signed domain.

Successful output is exactly 64 lowercase ASCII hex bytes, with no prefix,
terminator or newline. The output span may be larger; its suffix remains
unchanged. Scratch must contain at least 1,229 bytes. Bytes after that extent
remain unchanged, as do unused bytes after the actual decimal/separator tail.
The input remains unchanged on every return.

| Status | Meaning and writes |
|---|---|
| 0 | Complete original commitment emitted |
| 100 | Malformed private frame or invalid UTF-8; output and scratch unchanged |
| 101 | Scratch shorter than 1,229 bytes; output and scratch unchanged |
| 102 | Output shorter than 64 bytes; output and scratch unchanged |
| 103 | Total framed SHA input is not representable by the existing SHA context; output and scratch unchanged |
| 104 | Internal SHA-context failure; output unchanged, scratch may contain partial computation |

Admission order is frame extents, UTF-8, total SHA length, output capacity,
then scratch capacity. Every normal refusal occurs before the first write.
The three string lengths and decimal/separator length are checked before
addition. The existing genuine SHA context supports at most `2^61 - 1`
input bytes so that its bit length fits u64. That representational boundary is
explicit; there is no 64 KiB, 1 MiB, 2 MiB or journal-specific 64 MiB payload
ceiling. Tests exercise the complete scalar boundary without using fabricated
span lengths or invalid native pointers.

## Actual qualification

Run the complete suite after project preflight:

```sh
python3 -B -m unittest -v hia.tests.test_worker_commitment_hash
```

Set `HIA_WORKER_COMMITMENT_EVIDENCE` to a fresh external directory to retain
the source interval, actual Direct/Selfhost products, Core, build receipts,
complete observations, original inputs/outputs and command outcomes.

The suite covers every ASCII byte in each independent field, every UTF-8
width, combining characters, empty/nonhex/delimiter strings, full u64 decimal
boundaries, deterministic mixed strings, and SHA padding/block boundaries
across field joins. Both native backends return complete 64-byte commitments.
Normal-size refusal tests preserve the complete input/output/scratch spans.
Actual Selfhost calls exceed both the stock 1 MiB foreign fixture extent and
the old 2,098,176-byte SHA helper limit using ordinary owned allocations; the
common fixture limits remain unchanged.

The original comparison extracts the complete active `commitment` function
without editing its bytes. A separate observational driver calls that function
under the real Rust 1.95.0 GNU toolchain. Its distinct fixture projects the
original authenticated Cargo lock, retaining exact `hex 0.4.3` and
`sha2 0.10.9` with the existing workspace `asm` profile. Metadata checks the
complete projected graph and selected features. Every cached registry source
file is checked against its locked crate archive before and after compilation.
Original source, tools, dependency archives and raw outputs are retained.
The default suite requires this real comparison; missing tools are a failure,
with no skipped or substituted original.

## Active caller boundaries

The active callers are `workflow_ops::compute_commit_hash` and both retained
record validation and new commitment construction in
`commit_salt::journal_automatic_submission`. The workflow caller is reached
from `handle_commit_reveal` and `handle_run_once`.

This component implements the complete pure commitment value. It does not
activate those original callsites, acquire entropy, read clocks, serialize
SubmissionRecord, replay a private journal, acquire its mutex/flock, perform
filesystem writes, or retire the original Worker package. The full private
submission owner and production wiring remain separate acceptance work.
