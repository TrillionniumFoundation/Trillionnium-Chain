# Native assigned-task eligibility

This component implements the original Worker
`assigned.rs::assigned_skip_reason` decision. It first recognizes Assigned with
the canonical RequestStatus Unicode trim and ASCII normalization helpers.
It then distinguishes an absent assigned worker from a present empty string,
and compares a present worker with the requested worker byte for byte.
The outcome does not grant assignment authority or mutate a record.

## Borrowed entry

The public borrowed entry is
`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32`.
Selfhost exports only `f0`. Direct also exports the canonical scalar helpers
`rs_literal_len`, `rs_literal_byte`, `rs_normal_byte`, and `or_space`; the tests
check each backend's exact export roster.
Scratch is unused and unchanged. Input is read-only. Live buffers must follow
the existing disjoint borrowed-buffer ABI.

The exact input consists of a 40-byte little-endian header and three strings:

| Offset | Field |
| --- | --- |
| 0 | Eight bytes `WAEL0001` |
| 8 | u64 presence: 0 for None, 1 for Some |
| 16 | u64 status byte length |
| 24 | u64 assigned worker byte length |
| 32 | u64 requested worker byte length |
| 40 | Status, assigned worker, requested worker UTF-8 bytes in that order |

An absent worker must have zero assigned bytes. A present empty worker is
valid. Lengths use subtraction against the actual input extent before adding
offsets; a large or overflowing declaration is a framing refusal. No new
string-length ceiling is imposed by the HIA source.

Success returns 0 and writes exactly 16 bytes: `WAER0001`, then a little-endian
u64 reason. Output suffixes remain unchanged.

| Reason | Original result |
| --- | --- |
| 0 | None: eligible |
| 1 | `status_not_assigned` |
| 2 | `assigned_worker_missing` |
| 3 | `assigned_worker_mismatch` |

Boundary return codes are 100 for a malformed frame, 101 for invalid UTF-8 in
any declared string, and 102 for fewer than 16 output bytes. These are native
interface refusals, not new Worker business results. All refusals leave output
and scratch unchanged. Validation order is frame, all UTF-8 strings, output
capacity, then the original status-first business decision.

## Qualification

`hia/tests/test_worker_assigned_eligibility.py` executes actual emitted code
for Unicode trim, exact non-normalized worker identity, every None/Some branch,
status precedence, complete framing, invalid UTF-8, full-width declarations,
output atomicity, scratch reuse and inputs beyond one MiB on Selfhost.
The Direct wrapper's declared one-MiB test boundary remains distinct.

The mandatory original observer creates a fresh copy of the complete Worker
workspace and appends only a test module. Every original production function,
record type, test, manifest and lockfile remains byte-identical. It executes the
retained original assigned regression and calls the actual private
`assigned_skip_reason` for the full fixture corpus through the original
default Cargo graph. The observer copies no eligibility algorithm. Source
hashes are checked before and after observation.

With the pinned compiler environment set, run:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_worker_assigned_eligibility -v
TRNM_HIA_ASSIGNED_BACKEND=direct python3 -B -m unittest hia.tests.test_worker_assigned_eligibility -v
```

This pure decision has no process owner, assignment write, journal operation,
LLM execution, submission effect, performance guarantee or package-retirement
claim. Ordinary Worker selection is a separate source-bound consumer.
