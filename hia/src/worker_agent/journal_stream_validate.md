# Streaming Worker journal validation

The HIA entry `f0(raw_chunk, result, state)` enforces original cumulative
64 MiB, terminal LF, UTF-8, and 100,000 nonblank-line limits in that order.
UTF-8 and count failures are deferred to finalization. Empty chunks preserve
terminal and decoder state. Input and both output suffixes never change.

Buffers must be live and disjoint. Result requires 32 bytes and state 96 bytes.
Initialize state to zero. Change only bit 0 of its first little-endian u64:
zero continues, one finalizes. Final success sets flags 3; preserve the sealed
bit. Resetting the entire checkpoint begins a new stream. The caller owns the
private, unauthenticated checkpoint and must keep accepted state unchanged
between calls except for the final flag. Its shape cannot authenticate prior
bytes, a whole file, filesystem custody or Node authority.

| Status | Meaning | Writes |
| --- | --- | --- |
| 0 | Continue | Result 32 / state 96 |
| 1 | Final valid | Result 32 / state 96 |
| 2 | Byte capacity | None |
| 3 | Missing terminal LF | None |
| 4 | Invalid UTF-8 | Result 32 only |
| 5 | Record capacity | None |
| 100 | Malformed or sealed state | None |
| 101 | Short buffers | None |

Result is four little-endian u64s: total bytes, completed nonblank count
(saturated at 100,001), first UTF-8 `valid_up_to` (`u64::MAX` if absent),
and `error_len` (zero if absent / `None`). Counts admit no rejected stream.
State is twelve little-endian u64s: flags, bytes, count, line-nonblank,
UTF-8 remaining, partial scalar, next minimum, next maximum, leading offset,
first error offset plus one (zero absent), error length, last-LF Boolean.
Inactive decoder scalar, range and leading fields are zero. All partial
prefixes and continuation geometry are checked before output mutation.

Only LF separates lines. CR is whitespace, so CRLF stripping cannot change
nonblank counts. The exact 25 Rust whitespace codepoints are preserved, as
are strict E0/ED/F0/F4 continuation restrictions and original UTF-8 error spans.
BOM, word joiner and zero-width space remain nonblank. The earlier bounded
`journal_line_frame.hepta` descriptor API is unchanged.

```sh
python3 -B -m unittest -v hia.tests.test_worker_journal_stream_validate
```

The five tests require pinned Direct and Selfhost machine code and Rust 1.95.0.
They compile the exact retained original EOF guard, UTF-8 decoder and count
iterator. The isolated native child retains the actual returned checkpoint;
Python never supplies continuation state and no compiler modules run there.
Full 64 MiB and one-byte-over cases use repeated calls within the unchanged
1 MiB fixture bound and 60-second worker timeout. Cases also cover every
mixed-Unicode byte split, all whitespace codepoints, empty chunks, CRLF,
UTF-8 spans and error order, 100,000/100,001 records and private ABI refusals.

This committed HIA source has no component includes or runtime host fallback.
File opening, JSON decoding, durable publication and complete Worker/Node
integration require their separate owners. Component semantics do not close
service-budget or original-package retirement gates.
