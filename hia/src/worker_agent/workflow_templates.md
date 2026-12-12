# Complete Worker commit and reveal display templates

`workflow_templates.hepta` implements the complete strings produced by the active
`commit_template` and `reveal_template` functions in
[`workflow_ops.rs`](../../../trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs).
Every output byte comes from genuine HIA: the command literal, full unsigned
decimal task/nonce values, separators, and both quoted string fields. It does
not use host formatting, execute the displayed command, or authorize submission.

The original safe-byte set is ASCII alphanumeric plus `_-./:@+=`. A nonempty
string containing only those bytes is unchanged. Every other string is enclosed
in single quotes, and each original apostrophe expands to the four bytes
`'\''`. UTF-8 bytes, control characters, NUL, and line endings are otherwise
preserved. The empty string becomes `''`.

## Private input and output

The native entry is `f0(readbuf input, mutbuf output, mutbuf workspace) -> u32`.
All spans are valid, live, disjoint caller-owned regions. The workspace may have
any size, including zero, and remains unchanged on every outcome.

The input starts with the following six little-endian `u64` words:

| Offset | Meaning |
| --- | --- |
| 0 | The eight bytes `WFTMPL01` |
| 8 | Kind `1` for commit or `2` for reveal |
| 16 | Task ID, complete unsigned 64-bit domain |
| 24 | Commit nonce; canonical reveal inputs contain zero |
| 32 | First UTF-8 string byte length |
| 40 | Second UTF-8 string byte length |

The two strings immediately follow the 48-byte header in that order, without
padding or trailing data. Commit strings are worker and commit hash; reveal
strings are result hash and salt. These functions format arbitrary UTF-8
strings exactly as the original display functions do; they do not validate
digest content or worker identity.

Output is one little-endian `u64` template length followed by exactly that many
template bytes. No NUL terminator or final newline is added. Success preserves
any output suffix. Input and workspace remain unchanged.

| Return | Meaning | Writable effect |
| --- | --- | --- |
| `0` | Complete template emitted | Exact output prefix only |
| `100` | Invalid framing, kind, reveal nonce, or UTF-8 | None |
| `102` | Output capacity is below the complete measured result | None |
| `103` | Complete result length is unrepresentable | None |

The entry validates header bounds by subtraction before computing string
offsets. Both complete strings pass genuine HIA UTF-8 validation before
measurement. Checked additions reserve `u64::MAX` as the overflow marker;
such a template could not fit the additional length prefix in a caller span.
All validation and exact output-capacity admission finish before the first
output store. There is no fixed 64 KiB token limit, 1 MiB business limit,
journal limit, or hidden truncation. Actual spans and representable lengths
bound the operation; runtime work is linear in the input and output sizes.

## Construction and qualification

The authoring helper
[`generate_worker_workflow_templates.py`](../../tools/generate_worker_workflow_templates.py)
writes HIA source. It is not a runtime formatter or machine-code emitter.
The only imported functions are genuine HIA `value_utf8`, `tr_read`, and
`tr_put`; quoting, complete templates, decimal formatting, and checked size
arithmetic are implemented in this source.

The dedicated test module builds real Direct and Selfhost products. It checks
the complete strings, every ASCII byte, Unicode scalar boundaries, empty and
control-bearing fields, full unsigned IDs, fields larger than the earlier
single-token component's 64 KiB profile, and atomic invalid/capacity results.
Shell token readback parses the output without executing it. A separately
compiled scalar profile executes decimal and size-overflow boundaries.

The original parity test compiles the unchanged active Rust token and template
functions with the pinned compiler, then compares the complete actual native
outputs. A missing or different Rust compiler is an error; no reference
substitution or skipped success is used. Independent value-oracle tests are
separate from that original-source comparison.

The stock Direct foreign-buffer fixture retains its existing 1 MiB limit.
An additional ordinary Selfhost call uses its freshly built trusted product
and actual owned input/output buffers above that fixture extent. It preserves
all input/work bytes and output suffixes and executes the complete size refusal
before successful full output. This does not change the shared fixture limits
or resolve any unrelated dynamic-loader qualification gate.

After the repository preflight and pinned toolchain setup:

```sh
python3 -B -m unittest -v hia.tests.test_worker_workflow_templates
```

`HIA_WORKER_TEMPLATES_EVIDENCE` selects a fresh directory for native receipts,
products, original compiler/call streams, source identities, and observations.
The component does not implement clock acquisition, private submission replay,
durable append, Worker activation, or Rust package retirement.
