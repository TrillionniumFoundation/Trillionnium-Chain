# Offline two-of-three share scheduling

Given a placement, a local cache and three link estimates, `solve(data)` chooses the
additional shares needed to recover every stripe. It accepts a Python dictionary and
returns a new dictionary without file or network access. The command-line adapter reads
one local JSON file and prints one JSON object. Use Python 3.10 or newer with the
standard library.

## Quick start

From the repository root, save the following public example as `input.json`.

```json
{
  "links": [
    {"domain": "a", "bytes_per_second": 1000000000, "start_ns": 0},
    {"domain": "b", "bytes_per_second": 1000000000, "start_ns": 0},
    {"domain": "c", "bytes_per_second": 1000000000, "start_ns": 0}
  ],
  "stripes": [
    {"placed": 7, "cached": 1, "share_bytes": 12},
    {"placed": 5, "cached": 0, "share_bytes": 8}
  ],
  "live": 7,
  "control_bytes": 2
}
```

```sh
python3 -ISBO scripts/ci/share_schedule.py input.json
python3 -ISBO scripts/ci/test_share_schedule.py
```

The first stripe has a cached share from role 0. Request its second share from role 1.
Only roles 0 and 2 hold the second stripe. The result has `stripe_roles = [2, 5]`,
`role_requests = [2, 1, 2]`, payloads of 8, 12 and 8 bytes, and 34 logical bytes
including control. Estimated completion is 14 ns.

## Inputs

- `links` contains exactly three entries in role order. Each has a string `domain`,
  a positive integer `bytes_per_second` and a nonnegative integer `start_ns`.
  Equal domain strings group roles for simultaneous unavailability.
- `stripes` has one to ten entries in object order. Each has a positive integer
  `share_bytes` for one share, a `placed` mask for stored roles and a `cached` mask
  for valid local shares. A cached share can still be used when its original role
  is unavailable or no longer stores it.
- `live` selects the roles currently available. Every role mask is an integer
  from 0 to 7. Bits 0, 1 and 2 correspond to the three link entries.
- `control_bytes` is a nonnegative integer charged once for each used role across
  all stripes. It includes both directions if the caller models them together.

Inputs describe one fixed release. The caller must establish that shares have the
correct identity and version, distinct roles are sufficient for decoding, and
access is authorized. The scheduler does not inspect content or verify these assumptions.

## Output

`feasible` reports whether every stripe can reach two distinct shares. For each stripe,
the scheduler chooses exactly as many new roles as needed, from the intersection of
placed and live roles excluding cached roles.

- `stripe_roles[i]` is the additional role mask for stripe i. A cached quorum gives zero.
- `role_requests[j]` is a stripe mask for role j. Bit i asks for stripe i.
  Each used role receives one batch.
- `role_payload_bytes` and `role_finish_ns` list the loads and estimated completion
  times in role order. Unused roles cost zero. `finish_ns` is the largest completion
  time. `logical_bytes` is the sum of all payload and control bytes.
- `missing_stripes` lists zero-based indices with insufficient combined coverage.
  If any stripe is missing, no partial plan is issued. The request masks are all zero,
  `stripe_roles` is empty, and the four byte and time fields are null.

The `placement` report always ignores the cache. `all_online` checks the stored roles
alone. `current` also applies the live mask. `without_domain` maps each domain to
whether all stripes remain readable when that entire domain is removed from the full
placement. `live_without_domain` applies the same removal to the current live set.
`survives_one_domain` requires every entry of `without_domain` to be true. These
conclusions depend on the supplied grouping. The report cannot establish ownership,
physical independence, availability over time or permission to publish.

## Optimization and limits

Used roles start independently. Each pays its startup once, followed by the ceiling of
`(payload + control_bytes) * 1000000000 / bytes_per_second` nanoseconds. All arithmetic
uses integers. The comparison minimizes the maximum completion time, then the number
of used roles, then the sequence of integer `stripe_roles` in input order.

The dynamic program starts with three zero loads. At each stripe it extends every
reachable load triple by every legal choice. Equal loads have the same possible
suffixes, startup costs and completion times. Retaining only the lexicographically
smallest prefix for each triple therefore preserves an optimum and its deterministic
tie break. Each stripe has at most three choices, so ten stripes admit at most
59,049 complete assignments. The tests compare small inputs with independent
exhaustive enumeration.

The estimate assumes fixed rates, one batch per role and no contention between roles.
It omits unmodeled relay traffic, shared bottlenecks, verification, storage and retries.
A new placement, cache state or live set requires a new plan.
