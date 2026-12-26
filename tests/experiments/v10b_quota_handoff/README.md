# Continuous production under a shared quota

**A fresh reader and a producer were active together during startup.** At a 25% CPU cap, all 352 live releases missed both six and eight seconds. At a 100% CPU cap the two 250 ms sequences met both live deadlines. Yet one of those readers took 12.70 seconds just to validate the history. The largest measured rate over the live interval came from a saturated run with 50 late packets. Use the deadline counts alongside the rates.

## Measured paths

The [unchanged rolling caller](../v10b_rolling_catchup/) linked six pinned V10b libraries in a development build. One short smoke service preceded twelve fresh services in a fixed order followed by its reverse. Percentages mean fractions of **one** CPU shared across this trial's producer, reader and launcher, with a 100 ms quota period. Each transient Linux user service had 2 GiB memory, no swap, 256 tasks, nice 10. Cgroup counters and membership were recorded. Other work could use the machine. Execution order reduces some temporal confounding but these two observations per setting do not quantify uncertainty in deployment.

Each measured service first generated and checked the same 128 archived blocks. On the reader clock the producer began at or after 10 seconds, with requested start intervals as listed. The reader applied and confirmed blocks using the original AuthenticatedV1 path. At live height seven, the caller preserved responses, closed and reopened the owner and compared replies before continuing. Each service also reopened at the end. [receipt.py](receipt.py) reconstructs the original output digest and checks the answers and native work against the separate reference for each stage. Timed fields vary. The two owners use separate stores and threads of one process. A FIFO large enough to hold the entire suffix carries the packets and comparison data in memory.

Startup B ends at the last archived view. Early counts releases ready before B. Peak counts packets outstanding at release, including one in service. Live rate divides new distinct positive application replies by the interval from first ready through final application completion. Request rate includes startup. Neither includes archive construction or the final recovery check. This fixture has 256 transfers per loaded block, ten loaded blocks per sixteen and finite confirmation depth. Rates are local confirmation observations. They provide no public network TPS estimate.

| Run | Quota % | Requested interval ms | Live | B s | Early | Peak | Worst s | Late 6 / 8 | Zero B late 6 / 8 | Live / request replies per s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| s0 | 25 | 250 | 80 | 56.809 | 80 | 80 | 57.999 | 80 / 80 | 37 / 22 | 129.29 / 116.91 |
| s1 | 100 | 250 | 80 | 12.701 | 11 | 12 | 2.768 | 0 / 0 | 0 / 0 | 607.39 / 410.69 |
| s2 | 100 | 954 | 16 | 8.569 | 0 | 1 | 0.709 | 0 / 0 | 0 / 0 | 176.57 / 104.33 |
| s3 | 25 | 954 | 16 | 39.210 | 16 | 16 | 29.270 | 16 / 16 | 0 / 0 | 67.77 / 53.10 |
| s4 | 25 | 0 | 80 | 57.315 | 80 | 80 | 55.500 | 80 / 80 | 20 / 3 | 131.41 / 118.73 |
| s5 | 100 | 0 | 80 | 8.023 | 0 | 49 | 7.795 | 50 / 0 | 50 / 0 | 746.41 / 470.77 |
| s6 | 100 | 0 | 80 | 9.451 | 0 | 42 | 8.535 | 42 / 6 | 42 / 6 | 657.40 / 431.80 |
| s7 | 25 | 0 | 80 | 58.789 | 80 | 80 | 53.791 | 80 / 80 | 2 / 0 | 130.49 / 117.87 |
| s8 | 25 | 954 | 16 | 38.205 | 16 | 16 | 28.293 | 16 / 16 | 0 / 0 | 70.16 / 54.59 |
| s9 | 100 | 954 | 16 | 7.853 | 0 | 1 | 0.338 | 0 / 0 | 0 / 0 | 177.76 / 104.69 |
| s10 | 100 | 250 | 80 | 7.955 | 0 | 2 | 0.375 | 0 / 0 | 0 / 0 | 642.67 / 427.12 |
| s11 | 25 | 250 | 80 | 57.087 | 80 | 80 | 56.701 | 80 / 80 | 34 / 17 | 130.60 / 117.88 |

Zero B changes only the initial backlog in a fixed replay. In the 954 ms rows at 25%, all live misses disappear under this change. In s0 and s11 there are still 37 and 34 late releases at six seconds. The 250 ms source itself missed its planned starts by up to 21.74 seconds in s11. Thus end-to-end capacity cannot be inferred by treating the requested interval as an observed arrival rate. See [measurements](summary.json) for peak payload, production slip, owner transition and resource data.

## Exact finite boundary

Let R be the ordered ready times immediately before send, C the application completion times and B the end of startup. Define Wᵢ = Cᵢ − max(Rᵢ,Cᵢ₋₁), with C₀ = B. Each Wᵢ includes any scheduler delay or storage work in that interval. Let Sᵢ be its prefix sum. For fixed R and W, induction on the FIFO recurrence gives

    Cᵢ(B) = max(Cᵢ(0), B + Sᵢ).

The first term includes every interval of live service beginning after a release. The second propagates inherited work. Substitution for Cᵢ₋₁ and distributing the addition proves the step, and B ≥ 0 proves the base. Thus all live completions meet Rᵢ + D exactly when the replay at zero meets every deadline and B ≤ minᵢ(Rᵢ + D − Sᵢ). If the initial request must also complete by D, intersect this interval with B ≤ D. Equality is allowed. At the finite live upper endpoint, one additional nanosecond must cause a miss. [overlap.py](overlap.py) checks this boundary and every measured completion. An independent tick scheduler agrees on 21,735 integer examples, including coincident releases. This identity conditions on actual service and ready times. Changing a real reader's startup can also change the competing producer.

## Membership and inherited obligations

The [original participation checker](../v10b_rolling_catchup/membership.py) is applied to two descriptions of the same handover, continuous visibility or an explicit leave and later generation. Historic releases use the declared ten-second spacing. Live binding and ready times are measured. Score starts at one, rises by two per actual block and contributes to the paced floor only when a release is strictly more than D + 1 second after the last credited release. At each of D = 6 and 8 seconds the window either closes at the final view or follows the last paced maturity. These are declared traces without a measured network bound.

Of 96 [projections](cohort.json), eight are set aside because s7 observed a 1.287 second binding interval above the one-second assumption. The other 88 give 38 holds, 40 entries below the current floor and 10 censored deadlines. Extending the window to the last paced maturity gives 24 holds out of 44 eligible projections. None qualify for production.

For a generation with nondecreasing views, admission lower bound L and exclusive leave E, consider even the obligations inherited from before L. For every due time d < E find the first view v with sufficient score. Absence of such a view prevents a continuously qualified suffix of this generation. Otherwise the earliest entry is the maximum of L and all v for which v > d. Indeed at any earlier entry either the view at d is insufficient or the already mature obligation is unmet on entry. At the computed entry every delayed obligation has already been met, and every on-time obligation is met by its due instant. Monotonicity then keeps each one met. A same-tick view is credited before entry, and departure precedes a same-tick maturity. A later generation must include inherited obligations anew.

[entry.py](entry.py) evaluates both the paced score floor and the stricter score of **each** release by its own deadline. The final window for the second criterion is extended through the last packet deadline. The first criterion is checked against the six pinned source files in 44 eligible generation schedules and 20 earlier-boundary probes. Exhaustive integer comparison covers 49,392 examples. See [entry records](entries.json).

For s5 at six seconds under continuous visibility, the initial entry at 8.023 seconds is sufficient for the paced floor, despite 50 late packets. The first entry that can meet the inherited individual packet scores is at 27.189 seconds, with **zero** remaining packet deadlines. In s0 at six seconds, delaying admission to 59.849 seconds leaves zero paced cuts. Late or skipped admission must be reported with its coverage. These finite results establish neither liveness for an unbounded stream nor a right to count an absent reader. Qualification stays **HOLD_NO_GO**.

## Recheck

From this directory with Python 3.11 or newer and the sibling experiments present, run

```sh
python3 -B test_overlap.py
python3 -B test_entry.py
python3 -B test_overlap.py --source "$V"
python3 -B test_entry.py --source "$V"
```

V is an absolute V10b checkout at 7f00287d4b0a1a6af9bc55d33b002afc1de5556c. The last two commands recompute the checker reports. For fresh services on a Linux system with a delegated cgroup v2 user manager and the same Rust build, use the exact original Cargo artifact stream and linked files described by the [rolling experiment](../v10b_rolling_catchup/).

```sh
OUT="$(mktemp -d)"
python3 -B repeat.py "$V" "$STREAM" "$OUT/services"
python3 -B receipt.py --archive "$OUT/services" "$OUT/records"
python3 -B overlap.py --folder "$OUT/records"
python3 -B overlap.py --source "$V" --folder "$OUT/records"
python3 -B entry.py --source "$V" --folder "$OUT/records"
```

The archive checks enforce exact build and library identities, including the original Cargo metadata digest. A different toolchain, relocation or timing is a separate observation. No installed daemon, persistent service or production configuration change is needed.
