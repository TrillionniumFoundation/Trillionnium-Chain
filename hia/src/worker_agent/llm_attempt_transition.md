# Worker LLM attempt transition v1

`llm_attempt_transition.hepta` owns the decision immediately after one ordinary
LLM adapter attempt. Its borrowed `f0(readbuf, mutbuf, mutbuf) -> u32` entry
selects success, a non-retriable error, retry exhaustion, or continuation with
the original saturating exponential delay. The ordinary static archive may
rename the entry to `trnm_worker_llm_attempt_transition_hia_v1`.

## Input and output

The input is exactly 17 bytes. All multibyte fields are little endian.

| Input offset | Width | Field |
|---:|---:|---|
| 0 | 8 | Base delay in milliseconds, full `u64` |
| 8 | 4 | Zero-based attempt, full `u32` |
| 12 | 4 | Maximum retry count, full `u32` |
| 16 | 1 | Outcome: `0` success, `1` retriable error, `2` non-retriable error |

The output requires at least 9 bytes. Byte 0 contains the action; bytes 1–8
contain the sleep duration as a little-endian `u64`.

| Action | Meaning | Sleep |
|---:|---|---|
| 0 | Success | 0 |
| 1 | Non-retriable error | 0 |
| 2 | Retriable error with exhausted retry count | 0 |
| 3 | Continue | Saturating exponential delay |

The return value is a status, not an output length: `0` succeeds, `1` rejects
malformed input, and `2` rejects insufficient output capacity.

## Validation and decision order

The kernel checks exact input length, outcome at most 2, and attempt at most
the retry limit before checking output capacity. Thus malformed input returns
1 even when the output is shorter than 9 bytes. These rules apply to every
outcome, including success.

For admitted input, success takes precedence over exhaustion. A non-retriable
error also takes precedence over exhaustion. A retriable error continues only
when the attempt is strictly below the maximum retry count. All terminal
actions have zero sleep, irrespective of base delay or attempt width.

Continuation preserves the original full-width arithmetic: base 0 produces
zero at every attempt; a nonzero base with attempt at least 64 produces
`u64::MAX`; otherwise the result is `min(u64::MAX, base * 2^attempt)`. The
overflow guard precedes the checked shift. No timer or adapter runs inside
this kernel.

Input bytes, scratch bytes, and the output suffix after byte 8 are preserved.
Neither output nor scratch changes on either refusal status. A zero-length
scratch span is valid. The component registry explicitly imports only
`worker_retry_read_le` from the unchanged `adapter_retry_policy.hepta`, whose
SHA-256 remains
`fde8f82aaec6f996b13b7107f9461e47263c40eef3698166bda3ea72d2136abd`.

## Qualification scope

`hia/tests/test_worker_llm_attempt_transition.py` executes actual Direct and
pinned Selfhost machine code. Its cases cover all actions and precedence,
exponents 63/64, exact and overflowing products, zero base, full-width unsigned
input fields, malformed inputs, output capacities 0–8, and unchanged sentinels.
Compilation requires the locked upstream revision and explicit native compiler
identity; no mocked emitter or alternate-backend fallback is used.

The Rust consumer retains adapter execution, error text, retry-loop state and
sleep execution. Ordinary caller integration and whole-loop differential
qualification are separate gates. This additive foundation does not accept
whole-node integration, old-package retirement or production activation, and
does not alter the frozen v1 migration inventory.
