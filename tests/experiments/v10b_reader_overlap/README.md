# Active reader coverage during a change of store

The [plan](PLAN.md) compares two native V10b receiver lifetimes on the
same host. All eight streams finished the retained prefix and every scheduled
block within six seconds. **Five** also met the one-second production binding.
Keeping the previous handle removed every observed deadline with no qualified
receiver. The experiment includes a real response from the old handle after
the new one qualifies. It has no scheduled client during the copy.

| Measure per full stream | Serial (4) | Copy with previous handle (4) |
| --- | ---: | ---: |
| Six-second delivery plus one-second binding | 3 | 2 |
| Slowest delivery from scheduled arrival, seconds | 3.084–5.992 | 4.997–5.893 |
| Longest production binding, seconds | 0.688–1.006 | 0.905–1.095 |
| Change in qualified lifetimes across 20 changes | gap 586–1,003 ms | overlap 6.86–109.51 ms |
| Uncovered six-second deadlines per stream | 4 | 0 |
| Uncovered eight-second deadlines per stream | 3 | 0 |
| Database backup output, bytes | 0 | 79,654,912 |
| Maximum service memory, bytes | 201,785,344 | 299,470,848 |

Each stream has 80 new blocks, 12,800 distinct new transaction confirmations,
five checkpoints totaling 20,189,005 bytes and 195 parent reads totaling
16,600,620 bytes. The earlier reader has no new block writes while SQLite
3.46.1 backs up its database. The successor checks the current state, parent
walk, exact completion history and seven groups of answers. Only then can it
qualify. Old files remain until trial completion. The peak includes the
restricted service, with a CPU budget of 25% of a core, 2 GiB and no swap.
The two pilots are excluded from all comparisons. Full costs include setup,
production and verification. The results describe these runs only.

## Time and participation

Use half-open intervals. At each change the old verified tip is available
before replacement begins. Serial coverage ends conservatively at the start
of close. Copy coverage ends at the recorded end of the last verified old
response. New coverage starts at qualification. If the new start time is at
most the old end at every change, the union of qualified lifetimes contains
the entire interval from prefix qualification to the last observed view.
No assumption about the queue, future views or read latency follows from this
interval identity.

[Exposure](exposure.py) counts deadlines at actual producer readiness plus
six or eight seconds. With the window ending at the last live block, 3–5
or 5–7 deadlines respectively lie after observation. All gaps in the table
occurred within observation. Each remaining observed deadline had at least
one sufficiently advanced reader. The extended rows hold the final reader
and view constant until the final deadline. They are conditional projections.

For the five binding-eligible traces the original development checker uses
six successive reader identities, five departures and a persistent source.
All five six-second projections hold in both windows. The eight-second
original windows each have one censored delivery deadline. All five extended
windows hold, including three serial runs in which the source alone remains
at the paced deadline associated with height 177. A paced floor and a
client's access to a receiver are distinct requirements. This evidence
covers neither continued traffic after this trace nor independent operators,
network recovery or production consensus. Qualification stays HOLD_NO_GO.

## Recheck

Run `python3 -B test_overlap.py` here for receipt reassembly, cost and timing
checks. For all checker records use `python3 -B exposure.py --source ROOT`
and compare stdout with [summary.json](summary.json). ROOT contains the
pinned participation checker and configuration used in the earlier trials.
The source-free test reconstructs the projected inputs, checks the recorded
outcomes and omits the independent checker invocation.

For fresh measurements follow [the native run procedure](../v10b_parent_replay/README.md)
with this directory's `repeat.py CHECKOUT STREAM OUTPUT` and
`collect_overlap.py --archive OUTPUT NEW_FOLDER`. Use a new private tmpfs
directory for each run. Regenerate the summary with `--folder NEW_FOLDER`.
Fresh timings will differ. The measurements used candidate
`7f00287d4b0a1a6af9bc55d33b002afc1de5556c` with an external observer.
