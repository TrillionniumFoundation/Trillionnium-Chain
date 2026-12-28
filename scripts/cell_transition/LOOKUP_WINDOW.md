# Cost of refreshing local lookup records

Optional research model for [the compact IPv4 exercise](LOCAL_DIRECTORY.md).
Use this only on synthetic requests. No network I/O, timestamps, authority
or production TTLs. A request position is one row of keys. Multiple uses
of a key at the same position are a single lookup. Every key has one or
two unchanging local suppliers.

For the measured encodings in that fixture a group with K keys and L local
registrations needs 3L + 4K request/reply pairs. The outgoing and incoming
application payloads observed with five-digit ports were 325L + 380K and
255L + 359K bytes. Thus one encounter of key k costs
w(k) = 580 copies(k) + 739 bytes. Recalibrate for different encodings,
replication, discovery, retransmission or transport headers. TCP, trust
metadata, connection budgets, provider startup and retention do not enter
this model. Publication registries are independent of these cost estimates.

## Two distinct operating rules

A fresh record at position t can serve its key through t + h - 1 for
integer h > 0. For independent records the online choice is to wait until
the first uncovered request for each key. To see optimality, take such
a request at t in any remaining suffix. A covering interval starts no
later than t. Moving that interval to t retains coverage of every remaining
point it served, for the same cost. Repeat on the uncovered suffix.
Costs add across keys. This proof requires stationary positive costs,
no coupling or capacity constraints, and lifetime tied to insertion.
A freshness rule imposed by the owner always takes precedence.

A different rule requires clearing all keys at a common boundary after
at most h positions. Within each epoch the union of requests determines
the minimum cost. For the price W(i,j) of that union in [i,j), take
D(0) = 0 and D(j) = min(D(i) + W(i,j)) for max(0,j-h) <= i < j.
The final epoch has exactly one such start. Cutting there gives the
lower bound, and adjoining the epoch to its optimal prefix attains it.
The program visits each input membership at most h times in the backward
scans. It returns one optimal partition using the full trace. This is an
offline comparison. A fixed global reset every h rows is available with
online(..., aligned=True). It can split a repeat across a boundary.

## Reproduction

```sh
python3 -B scripts/cell_transition/test_lookup_window.py -v
```

For three constant keys and one key varying as a,b,c,d,e,d,a,f,a,
with two listeners each, the numbers of first encounters are

| h | Uniform boundaries | Best common boundaries | Independent ages |
|---|---:|---:|---:|
| 2 | 24 | 24 | 24 |
| 3 | 16 | 16 | 16 |
| 4 | 18 | 16 | 16 |
| 5 | 14 | 14 | 13 |
| 9 | 9 | 9 | 9 |

The independent finite reference enumerates all permitted anchor sets
until it finds the least cardinality cover. It checks 8,194 combinations
of a binary request trace through length nine and a lifetime. Another
6,372 cases through length five with two differently priced keys check
every feasible set of joint boundaries. These are finite correctness
tests, without any availability or network performance claim.
