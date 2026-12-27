# Continuous production while reopening a retained authenticated reader

A local reader that had already validated **120 of 128** blocks restored and rechecked the retained store, caught up, and delivered every new application view within six seconds of its scheduled production start in all four trials at one-second or 1.5-second spacing. The same six-second joint test failed in the other eight trials. Reopening 115 blocks was too slow to finish the prefix in six seconds in all six trials. At 250 ms, both retention levels fell behind despite completing startup before the first live release.

These are two observations per setting on one shared development machine. They do not establish that 120 is the minimum sufficient retention or that one-second spacing is sustainable under general load.

## Controlled observations

[Generated caller](rolling_store.py) extends the [quota-limited overlap experiment](../v10b_quota_handoff/). A trial generates a 128-block development history and opens an AuthenticatedV1 reader. It invokes the original path through K, reads original responses and drops this owner. A new clock starts concurrent production and a fresh reader open in the **same process**. The caller reads all K retained packets by identifier, compares canonical bytes, height, parent and time, and checks cumulative work, active state, balances and tip before applying the rest. The first K views earn no score on the new clock until this complete readback. The reference history and expected results remain available. This is a local retained store with a separate comparison oracle.

Each trial uses a 25,000 microsecond per 100,000 microsecond CPU cap, 2 GiB memory, swap disabled, 256 tasks and nice 10 in a transient Linux user service. The producer and reader share this quota. The launch plan follows one order and then its reverse. Requested live starts are 10 seconds after the new origin plus the stated spacing times the zero-based index. There are 80 new blocks and 12,800 distinct new positive replies in each trial. The application saves the first seven live batches at the seventh update, closes and reopens the owner, checks all seven responses and continues. Both stores reopen again after the last block.

[Records](summary.json) include the initial K-block work, all observed clocks, cgroup counters, changed non-time counters, queue sizes and both service origins. Prior covers the first reader lifetime through its close. B includes opening, rechecking and applying through height 128 from the new clock. The six-second joint check requires B ≤ 6 s **and** every completion by scheduled start + 6 s. The observed live peak counts held packets, including one in service. No network delay is measured.

| Run | K | Spacing ms | Prior s | B s | Peak | Worst from scheduled start s | Late from ready / planned at 6 s | Repeated cutoff ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| live-0 | 115 | 250 | 29.299 | 6.200 | 45 | 56.636 | 73 / 74 | 1149.292 |
| live-1 | 120 | 1500 | 30.196 | 3.794 | 1 | 1.889 | 0 / 0 | 631.702 |
| live-2 | 120 | 1000 | 30.598 | 3.500 | 3 | 2.503 | 0 / 0 | 667.012 |
| live-3 | 115 | 1000 | 28.393 | 6.192 | 4 | 3.508 | 0 / 0 | 871.784 |
| live-4 | 115 | 1500 | 29.216 | 6.093 | 1 | 1.983 | 0 / 0 | 650.874 |
| live-5 | 120 | 250 | 31.802 | 3.882 | 44 | 59.938 | 71 / 74 | 1110.281 |
| live-6 | 120 | 250 | 31.293 | 3.809 | 48 | 59.790 | 74 / 74 | 1234.591 |
| live-7 | 115 | 1500 | 28.683 | 6.015 | 1 | 1.916 | 0 / 0 | 657.676 |
| live-8 | 115 | 1000 | 29.513 | 7.080 | 3 | 2.699 | 0 / 0 | 858.577 |
| live-9 | 120 | 1000 | 29.890 | 3.611 | 2 | 2.295 | 0 / 0 | 656.663 |
| live-10 | 120 | 1500 | 34.332 | 4.271 | 2 | 2.474 | 0 / 0 | 644.053 |
| live-11 | 115 | 250 | 30.985 | 6.505 | 46 | 54.568 | 74 / 74 | 1127.833 |

The repeated cutoff is the [two-stage periodic calculation](../v10b_periodic_admission/) at a six-second live deadline, using just that trial's fixed costs. It does not impose B ≤ 6 s. It is not a new experiment at the computed interval. From the planned starts, each 250 ms run missed 74 of 80 six-second deadlines. At the two slower rates all 640 live updates met that deadline. At eight seconds eight trials met the joint condition. No conclusion about a longer database or an external peer follows.

The [first short pilot](pilot_setup.json) stopped before live operation because the external observer compared its initial 9-block binding count with an expected 16. The corrected observer compares each lifetime with its own length. The two build identities differ. Only the corrected short pilot and twelve completed trials contribute to the records. The first ten full runs completed in sequence, then the launcher's optional 10 GiB disk headroom check stopped before creating live-10. No trial was dropped or restarted. After rechecking the previous outputs, library and executable digests, the last two launches used 6 GiB headroom. Available bytes were 9,012,281,344 and 9,365,106,688. The database stayed on the same filesystem and the service limits were unchanged. [repeat.py](repeat.py) retains the more conservative 10 GiB launch check for a clean reproduction.

## Qualification limits

[Participation projections](projections.json) compare a continuously visible owner with explicit departure and a later generation. The original source checker saw 96 descriptions of the twelve finite traces. All binding intervals fit the declared one-second scenario. All 48 windows extended to the final paced maturity met the declared floor contract. Of the 48 windows ending at the last application commit, 18 were censored by an outstanding deadline. All 48 scheduled floor entries were already admissible under the declared spaced score rule. Satisfying this rule does not establish a deadline for each live release. [joint.py](joint.py) separately reports all-packet deadlines and the number still covered at the computed entry cut. Those counts can include the last archived packet when it matures on the new clock.

Non-time counters before first close agree with the reference. Reopening changes some cache counters in the remaining 8 or 13 steps. [store_trace.py](store_trace.py) preserves those differences and requires the same prefix responses, live block identities, application responses and terminal requery as the independent one-switch reference. A deliberate close and reopen under an active caller establishes neither crash tolerance nor an authenticated prior chain checkpoint. Qualification remains **HOLD_NO_GO**.

## Recheck

From this directory with Python 3.11 or newer and the sibling experiments, run

```sh
python3 -B test_joint.py
python3 -B test_joint.py --source "$V"
```

V is an absolute V10b checkout at 7f00287d4b0a1a6af9bc55d33b002afc1de5556c. The source option recomputes original checker results including the inputs and output digests. For another native series use the exact pinned Cargo stream and six development libraries specified by the [shared-quota test](../v10b_quota_handoff/), on Linux with a delegated cgroup v2 user manager and separate new output directories.

```sh
OUT="$(mktemp -d)"
python3 -B repeat.py "$V" "$STREAM" "$OUT/services"
python3 -B store_trace.py --archive "$OUT/services" "$OUT/records"
python3 -B joint.py --folder "$OUT/records"
python3 -B joint.py --folder "$OUT/records" --source "$V"
```

The archive checks enforce exact build identities. Rebuilds with different libraries, changed file locations or compiler versions require a separately identified observation.
