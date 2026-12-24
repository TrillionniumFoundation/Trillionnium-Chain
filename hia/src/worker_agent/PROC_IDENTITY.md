# Worker Linux process identity

`proc_identity.hepta` implements the complete retained Worker
`descendant_owner::parse_identity` operation from
[`command_runtime_exec.rs`](../../../trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs).
The original owner uses the resulting PID, parent PID, process group and
starttime to distinguish its descendants from unrelated or recycled processes.
This component supplies that value operation; acquiring a procfs descriptor,
holding a pidfd, validating ownership and cleanup remain owner operations.

## Exact original semantics

The decoder first validates the **entire** byte string as UTF-8, then uses the
last `)` and the first ASCII space in its prefix. It preserves the original
parser's acceptance of zero IDs, a leading `+`, leading zeros, and prefixes
without an opening parenthesis. It does not silently impose a stricter Linux
grammar on the retained operation. The suffix uses Rust's complete Unicode
White_Space definition. It must contain at least 20 fields before any parent,
process-group or starttime conversion occurs. Unselected fields and extra
fields do not receive numeric validation.

PID, parent and group use the complete unsigned 32-bit range; starttime uses
the complete unsigned 64-bit range. Decimal accumulation checks overflow
without wrapping an accepted value. The original first error wins, including
invalid UTF-8 in an otherwise ignored suffix and too few fields preceding a
malformed parent number. The shared UTF-8 and Unicode whitespace helpers are
declared explicitly in [`components.json`](../../components.json).

## Private native ABI

The sole export is `f0(input:readbuf, output:mutbuf, scratch:mutbuf) -> u32`.
Input is the actual raw stat row, with no artificial header. Its 1 MiB maximum
equals the retained original `read_bounded` limit. A successful operation
writes exactly 20 little-endian bytes: PID at 0, parent at 4, group at 8 and
starttime at 12. It preserves the output suffix and all scratch bytes. Every
refusal preserves the complete output and scratch buffers.

| Result | Meaning |
| --- | --- |
| 0 | Original identity parsed; 20-byte record published |
| 1 | Original UTF-8 error |
| 2 | Original missing final-parenthesis separator |
| 3 | Original missing ASCII PID-prefix separator |
| 4 | Original empty unsigned integer |
| 5 | Original invalid unsigned-integer digit |
| 6 | Original positive unsigned-integer overflow |
| 7 | Original suffix has fewer than 20 fields |
| 100 | Private input exceeds the original reader's 1 MiB limit |
| 102 | Valid identity but output has fewer than 20 bytes |

Result codes 1–7 project the original error categories, rather than replacing
them with success or a fabricated identity. The capacity check follows original
parsing, so a short output buffer cannot hide an original semantic failure.

## Independent comparison

[`test_worker_proc_identity.py`](../../tests/test_worker_proc_identity.py)
extracts the unchanged original `Identity` declaration and complete
`parse_identity` body from the pinned active Worker source. Its standalone Rust
fixture supplies only `Result`, `Option::context`, `ensure!` error plumbing and
byte transport; native HIA never calls that fixture. The exact repository Rust
compiler is required. Both native emitters are compared against that original
operation across all Unicode whitespace characters, non-whitespace controls,
full-width integers, malformed numbers, error precedence, embedded NUL/newline
and false parentheses, and the maximum original input extent.

A separate live child is held through a pidfd while its actual `/proc/PID/stat`
rows are read. The child first sets an invalid-UTF-8 `comm`, then a valid name
containing newline and multiple `)`, and finally exits without being reaped
until the zombie row has been captured. Both emitters must reproduce the
original rejection or complete identity on those genuine kernel inputs. Test
orchestration owns and reaps only its child; those host observations do not
qualify native process supervision or production Worker integration.
