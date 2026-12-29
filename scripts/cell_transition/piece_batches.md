# Closed-session batches for P-mode accounting

`piece_batches.py` is a standard-library planning and receipt helper for the
three complementary sources in the `piece_ledger` example. It does not open
a socket, verify a file or authorize a release. Use only independently
approved version rows and complete, checked, zero-based cached positions
for that specific file. Run `python3 -ISBO test_piece_batches.py` here.

```python
from piece_batches import fewest_sessions, fewest_waves, quote, replay

version = {"sizes": [16384] * 11, "info_bytes": 152}
checked = [0, 2, 3, 5, 8]
compact = fewest_sessions(version, checked)
shallow = fewest_waves(version, checked)
bill = quote(version, checked, compact)
# For a matching barrier receiver only:
# replay(version, checked, actual_batches, actual_visit)
```

Each batch contains one or two missing positions. A single peer serves
positions with the same index modulo three in one serial session. Two
distinct peers use independent sessions. Precharge every session's full
setup against one file-wide budget. Reserve all batch payload bytes before
connecting. Verify all responses and join both endpoints before persistence.
Release credit only after the checked writer commits each piece. No live
connection spans a write. Re-check the entire version after reopening.

The wire vector contains application bytes sent, received, total messages
and request count. Source positions and counters follow session order.
The positive replay checks the positional plan, totals and the nine-field
P-mode credit events in three phases per batch. It expects a pre-admitting
barrier receiver. It cannot infer socket lifetimes from counters alone.
The stock asynchronous example does not guarantee these barriers.

With a 32 KiB budget and at most one short tail per file, any three pieces
exceed the budget. Each peer with n missing pieces requires at least
ceil(n/2) sessions. Pairing same-peer pieces, then packing any odd singletons
two per batch, attains this bound and minimizes barrier count. A single
session can require two serial request waves. The waves-first alternative
uses distinct sources while possible and pairs a final single-source run.
It models equal request costs only. Neither policy predicts elapsed time,
TCP/IP bytes or the probability of meeting the existing deadlines.
