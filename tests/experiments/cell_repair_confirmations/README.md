# Can confirmed repair funding arrive before a Cell lease expires?

A repair can succeed on the active development chain yet leave no service
time once all its new funding transactions are confirmed. **Only 6 of 24
starting states** still offered one block of service at the first joint
confirmation. This count was the same under both tested local policies.

## Matched cases

The public base is `660e56ddb933c9a30740599d86ea932d07dc6f5e`.
This experiment uses the [native budget recovery fixture](../cell_budget_recovery/README.md)
and the [window study](../cell_budget_window/README.md) transaction builder.
Both backends use development parameters. The SQLite loader boundary was
unqualified. All code changes are external or temporary observation hooks.
The Node and settlement service have no new dispatch or payment rule.

After four original storage tasks, a process exits with one, two or three
members still missing. At starting height 4 or 5 the sponsor places m new
200-unit tasks into groups of q, for every q from 1 through m. A group
occupies one new block. Both policies submit all funding before the first
repair call. The first policy dispatches at the last inclusion. The second
waits until the native confirmation API says all **repair** transactions
are confirmed. Neither policy requires a confirmation check for the four
earlier storage claims. This is a scoped comparison of repair funding.

Each of 24 starting states is initialized twice. The verifier requires
the two runs to match on the task identifiers, transaction identifiers,
inclusion blocks, heights, selected tips and every confirmation observation.
It also matches the initial funded contract and interrupted prefix to the
previous experiment. This design has no competing branch, transport delay,
other workload, private keys from outside the development fixture, or
payment. The test does not establish a probability of reversal.

## Which checks actually ran

The observer queries [Node confirmations](../../../trillionnium/crates/trnm-pon-node/src/store.rs)
or its [growth backend](../../../trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs)
for every new task transaction. It observes the inclusion of the last
funding batch and each of the next six ordinary development blocks.
A fresh process checks all transactions again after the publisher has been
deleted. The native observations must match the request, active tip, local
clock, height and generation. Finality and execution authority must both
remain false. Successful reads verify the whole 651-byte version.

The first attempt to collect this series stopped during an output write
when the shared workspace filled. Partial records are excluded. The full
48-case series ran from the beginning in a new temporary output directory
with the same pinned binaries. Source, configuration, program and input
identities are recorded in [metadata.json](observations/metadata.json).
The marker process alone contains interruption hooks. Preparation,
funding, confirmations, repair dispatch and reopens use unmodified libraries.

## Timing argument

At fixed positive width q the last of m tasks is included at
L = h + ceil(m/q). No earlier block can contain the last task by slot
counting. All observed heights are below the first retarget. The installed
development target gives two required work units per block. A task at
height j has depth t − j and observed work delta 2(t − j) at height t.
The policy requires six successors and 12 units, so every task first
qualifies jointly at L + 6. The verifier checks both values for each item
in every observation, including the cases where only earlier tasks qualify.

For last dispatch D = 11 and exclusive version end E = 12, a one-block
service after waiting requires

```text
L + 6 <= D
L + 6 + 1 <= E
```

Both reduce to L ≤ 5. That forces h = 4 and q = m for these cases.
There are three such choices per backend. The native observations match
all six. Inclusion and confirmation cease to have this fixed separation
if the applicable work threshold takes longer, the tip changes, or
observation is delayed.

## Results

| Per policy | Current chain | Wait for all confirmations |
| --- | ---: | ---: |
| Starting states | 24 | 24 |
| Repair funding transactions included | 56 | 56 |
| Native confirmation batches | 192 | 192 |
| Transaction observations including restarts | 448 | 448 |
| Ancestry steps reported | 1,832 | 1,832 |
| Distinct bodies checked, summed across batches | 320 | 320 |
| Successful service at dispatch | 24 | 6 |
| Late first repair refusals | 0 | 18 |
| Repair bytes committed | 12,016 | 2,570 |
| Complete bytes readable after joint confirmation and restart | 24 versions | 6 versions |
| One-block service available then | 6 versions | 6 versions |

The 9,446 extra bytes in the current-chain arm bought earlier readability.
A customer able to use that interval could value it. The comparison
measures no such customer. The deferred arm included all the funding
tasks even in the 18 late cases. The first late dispatch refused before a
new local hold or physical repair. The original journal remained pending.
An included task is distinct from a local reservation or beneficiary credit.

For a customer requiring s further blocks of coverage, size the original
contract against an explicit confirmation allowance c and inclusion budget,
with D ≥ L + c and E ≥ L + c + s. Physical member terms must cover
the version. A conservative service policy also needs a margin for
validation, clock, propagation and retries. The arithmetic here cannot
certify a finite upper bound for c on an open network.

## Replay

Use Python 3.11+ in a matching checkout next to both parent experiments.
The first two commands check stored results. A full fresh series needs
Rust 1.95.0, the matching Cargo cache and a new output path.

```sh
python3 -B check.py
python3 -B test_confirmations.py
python3 -B experiment.py --offline --out replay
python3 -B check.py replay
```
