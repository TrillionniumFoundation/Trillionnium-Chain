# Complete six-owner ordinary Worker candidate

This explicit candidate selects private submission, ingress reading, CAS
replacement, ingress flush updates, task-lock lifetime, and complete Ack-v2
append in the real Worker. The retained original Rust implementation remains
the independently executed reference.

## Exact ownership and source domains

| Role | Complete native objects | Defined native globals |
| --- | ---: | ---: |
| Private submission | 19 | 43 |
| Ingress snapshot read | 6 | 17 |
| CAS replacement | 4 | 14 |
| Ingress flush update | 1 | 1 |
| Task-lock lifetime | 2 | 4 |
| Ack-v2 and shared append | 6 | 12 |
| Total | 38 | 91 |

The actual candidate has exactly 17 effective source files and 14 encoded
native artifacts: 31 changed paths, comprising 7 modifications and 24
additions. Its complete inverse restores the seven exact original files:
Worker Cargo manifest, build script, main, commit-salt code, flush consumer,
flush-update adapter, and task-lock adapter. The original Ack adapter stays
unchanged. A separately generated Ack-v2 adapter retains its four original
tests byte for byte and adds four tests of actual failed-byte ownership and
concurrent safe calls.

Each native archive is independently bound. The final Worker ELF is inspected
for every complete member, relocation, constant, initial cache and ownership
section. All six current owners also undergo a real partial link with the
separately retained old Ack archive. The final Worker must contain exactly one
strong Rust append gate; adding a second independent safe wrapper cannot
silently create another lock for the same native File cache.

## Actual same-read error handling

Ack uses the original 144-byte borrowed field frame. Its native clock precedes
buffer allocation, genuine HIA serialization and the complete append
transaction. Only UTF-8 and history JSON failures transfer a diagnostic owner.
The Rust boundary borrows the immutable bytes from that actual failed read;
the Worker constructs the concrete original error from the full raw UTF-8
input or the exact, untrimmed failing str::lines span.

Tokens are private, unique and thread-affine. Loans borrow their owner.
Successful explicit release removes the token; a refusal retains it. Drop
attempts release once and does not call an OS refusal a successful cleanup.
Original clock failure phases remain distinct from reader UTF-8 failure.
Unexpected owner-construction or protection responses remain explicit errors,
without an allocation or unwind equivalence claim.

## Complete Worker qualification

The qualifier uses fresh, distinct reference and candidate Git checkouts. The
selected candidate is a direct child with the exact 31-path difference.
Original Cargo graph and lock admission, complete test rosters, pinned format,
strict Clippy, all final executable inspections, and complete source/native
intervals are required.

- Reference: 390 Worker unit tests and the original two 5-test suites.
- Candidate: 431 Worker unit tests and both unchanged 5-test suites.
- Added tests: all 33 earlier owner tests, all 4 retained Ack tests, and
  4 same-read ownership/concurrency tests.

Run the gate with fresh output and target directories outside the checkout:

```sh
python3 -B -m hia.platform.worker_ingress_consumer_v5.qualify \
  --output /tmp/trnm-six-owner-qualification \
  --target-dir /tmp/trnm-six-owner-target
```

Source transformation, construction, static inspection, complete Worker
runtime and production activation are separate claims. This module does not
label a source-control pass as runtime acceptance. Existing failed attempts,
original source identities, test bodies and deadlines remain unchanged.

## Remaining scope

This candidate does not select native Log append, retire any Rust package, or
activate production. Full-node persistence and recovery, original service
resource budgets, other targets, arbitrary allocator/protection/cleanup
failure equivalence, and whole-chain completion require their own evidence.
The versioned object emitters are explicit platform ISA constructors; their
literals are not counted as newly rewritten business HIA.
