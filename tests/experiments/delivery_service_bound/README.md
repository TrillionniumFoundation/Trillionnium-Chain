# A conditional delivery bound for the PoN development model

**Result.** A burst of four ready packets needs more service capacity than evenly spaced releases. Under the declared two-stage FIFO model below, the largest packet in the existing local replay requires at least **95,589 guaranteed payload bits/s** for the one-packet schedule and **382,356 bits/s** for the four-packet schedule to keep the delivery plus production budget strictly below 10 s. These are exact integer thresholds for one assumed service profile. No network rate, production delay or lifetime probability has been calibrated.

The module adds a service model between two existing pieces of evidence. It reuses five local two-node replay files and generates normal declared events for the upstream cohort checker. It does not run new Node workloads, change any repository source, write a consensus parameter or issue authority. The original qualification remains **HOLD_NO_GO**.

## Evidence and explicit assumptions

[Public revision 660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e) supplies the following interfaces.

- `config/pon/devnet-v1.json` gives 10 s target spacing, 120 s future skew, a 256 transaction limit and two separate confirmation requirements. Target spacing is a scenario input. It imposes no minimum real interarrival time.
- `trillionnium/crates/trnm-pon-node/src/store.rs` lines 6847–6854 and 6963 onward apply the timestamp ceiling to observed history and confirmation. Every relevant ancestor must satisfy eligibility. Other checks, including parent-local median time and full validation, are still required.
- `formal/pon-nakamoto-v1/NATIVE_FORK_MAPPING_V1.md` section 3.1 separates delivery from final parent binding to complete output. Its full provider, receiver, selection and retention premises remain necessary.
- `formal/pon-nakamoto-v1/dynamic_participation_v1.py` uses the strict time difference for eligible paced progress and resolves a deadline after all events at its timestamp. `joint_consensus_qualification.py` keeps native delivery and clock values unknown.

`stages.csv` projects the separately generated `tests/experiments/two_node_replay/observations` files. The fixture ran two legacy SQLite owners in one process, using logical time and in-memory packets. Each of five runs contains four batch sizes. Each batch has ten populated blocks and six empty successors. No WAN service was measured. The projection checks the replay source, runner, report and raw digests, verifies all 320 rows and retains packet bytes and two host-time sums. The producer sum combines signing, making, local admission and activation. The consumer sum combines codec, remote admission, remote activation and confirmation/check overhead. The two sums are proxies. In particular, the source does not emit the exact final parent-binding timestamp or a measured world-ready cut.

| Transfers per populated block | Largest observed packet B | Producer max ms | Consumer max ms | Assumed Γ ms | Assumed Y ms |
|---|---|---|---|---|---|
| 1 | 49,709 | 256.415 | 324.379 | 300.031 | 400.041 |
| 16 | 52,724 | 236.172 | 162.304 | 300.031 | 200.021 |
| 64 | 62,372 | 432.408 | 223.543 | 500.051 | 300.031 |
| 256 | 100,964 | 714.463 | 662.874 | 800.081 | 700.071 |

For sensitivity only, round each local maximum up to the next 100 ms bin and stretch it for a declared 100 ppm minimum clock-rate margin. Γ stands for a bound from final parent binding to complete provider readiness. Y covers a reserved verification and state service including any required recovery and selection work on an eligible request. A measured maximum gives no population bound. These rounded values need independent qualification for each receiver and workload. The same inputs repeat across runs. No independent-sample confidence interval is inferred.

## Integer clock conversion

Use one million ticks per model second. Assume the producer's maximum relevant timestamp, including ancestors, is no later than release time plus A. At release the receiver clock lags model time by at most D and increases by at least 1−ρ ticks per tick throughout the required interval. This is a lower rate assumption, including any pauses. The contract also requires no backward time steps. If ρ is expressed in ppm, a sufficient eligibility wait is

\[
E=\left\lceil\frac{10^6\max(0,A+D-S)}{10^6-\rho}\right\rceil .
\]

Here S is the protocol's 120 s ceiling in ticks. At that time the receiver clock reaches the integer-second threshold of the header minus S. Flooring a receiver clock that has reached an integer threshold still meets that threshold. The same lower-rate conversion bounds a modeled service interval from a declared local monotonic duration ceiling. It does not identify hardware clocks with model time. Wall eligibility, monotonic service and release-time alignment each require evidence.

The scenarios use A=250 ms, D=250 ms or 129 s, ρ=100 ppm, and 50 ms of additional propagation and lookup delay P. The waits are 0 and 9.250926 s. A 129 s lag is a hypothetical late clock. The native 120 s limit is neither a clock-drift estimate nor an RPC timeout.

## Queue model and proof

Let releases tᵢ be nondecreasing. The initial queues are empty. All required packet bytes and dependencies must be available from a provider at the declared release. The release envelope for every j≤i is

\[
t_i-t_j\ge \max(0,i-j-b+1)\sigma .
\]

Here b is the initial burst allowance, and σ is the long-run release interval. The example takes σ=10 s by assumption. Each receiver has reserved payload service R, a FIFO transmission stage xᵢ≤X=⌈8B×10⁶/R⌉, additional path wait pᵢ≤P, clock wait eᵢ≤E and a FIFO owner service yᵢ≤Y. The stages may overlap across packets, and clock waiting can overlap transmission. A service interruption or a hidden shared bottleneck needs its own bound. In particular, R is payload goodput after framing, repair, fanout and competing traffic.

For link completion Uᵢ and fully eligible processed delivery Fᵢ the model is

\[
U_i=\max(U_{i-1},t_i)+x_i,\qquad
F_i=\max(F_{i-1},U_i+p_i,t_i+e_i)+y_i .
\]

Unrolling both recurrences gives two kinds of paths to Fᵢ. A path from release j through link services j…k and owner services k…i has delay above tᵢ bounded by

\[
X+P+Y+(k-j)X+(i-k)Y-\max(0,i-j-b+1)\sigma .
\]

A clock path from k has delay bounded by E+Y+(i−k)Y−max(0,i−k−b+1)σ. If max(X,Y)≤σ, the extra terms beyond the first b jobs cannot increase either maximum. Consequently the exact worst-case delay for this family is

\[
\boxed{\Delta=\max\{X+P+Y+(b-1)\max(X,Y),\ E+bY\}} .
\]

A simultaneous burst of b packets with all stage times at their declared maxima attains this expression in the model. If either serial stage exceeds σ, the family allows a periodic train with a growing backlog and no uniform waiting bound. A finite run can still finish. For multiple receivers the common service deadline is the maximum of their individual bounds only when every required receiver has the stated reservation and coverage. No independence assumption is needed for this deterministic maximum.

The native research interface separates Γ from Δ. The strict test here is Δ+Γ<σ. For fixed Y, P, E, b and Γ, the predicate is monotone in X. The code finds the largest admissible integral X, then computes the minimum integral rate. It checks both that rate and one bit/s below it. If E+bY+Γ≥σ, even arbitrarily fast serialization cannot meet this test. A four-packet bound within one interval does not turn simultaneous releases into four distinct paced events.

## Results and scope

| Maximum packet profile | Minimum payload bits/s, b=1 | Minimum payload bits/s, b=4 |
|---|---|---|
| 49,709 B | 42,992 | 171,968 |
| 52,724 B | 44,635 | 178,538 |
| 62,372 B | 54,534 | 218,134 |
| 100,964 B | 95,589 | 382,356 |

The table assumes E=0. At 128,000 bits/s with 100,964 B, Δ is 7.060321 s for b=1 and 25.991071 s for b=4. At 1,000,000 bits/s those bounds are 1.557783 and 3.980919 s. With a 129 s lag, the b=1 clock term alone yields Δ≥9.950997 s. Adding Γ gives at least 10.751078 s. More bandwidth cannot remove that clock contribution.

- `matrix.csv` covers 64 scenarios. Four have no uniform delay bound, 31 have positive strict margin and 29 have finite delay with nonpositive margin. An empty delay cell means no uniform bound under this envelope. An empty minimum-rate cell means the strict margin is infeasible with this owner and clock budget. The finite proxy wait column feeds measured packet lengths and stretched consumer times through modeled releases and links. It is a simulation.
- The independent service-path expansion agrees at 159,744 endpoints of 53,248 small traces. The finite grid contains 13 three-release schedules with b=2, σ=2, serial times 1 or 2, path delays 0 or 1 and clock waits 0 or 3. Another 1,920 constant-stage burst cases attain the bound. In 1,800 cases the code also checks that reducing the interval below the limiting serial time yields no uniform bound.
- `bridge.py` exports only the 30 bounded b=1 scenarios. Each uses 16 ready times exactly σ apart, a provider and one follower, reference score one, one declared unit of weight and one bookkeeping unit per task. This is a declared ordinal model. No conversion to native work or physical resource units is asserted. The upstream finite checker accepted all 30 traces. It counted 16 paced units in 23 cases and 8 in seven. The example also returned exit 2 when native qualification was required.
- The original joint checker returned exit 0 for consistency and exit 3 for qualification. All 18 parameters remain unknown, all 13 obligations remain open, and there is no bound for common prefix, growth, quality, lifetime or six-successor risk.

**Closed within the declared model** are the deterministic two-stage delay formula, clock conversion, strict integer rate boundary and the adapter to the existing finite event checker. **Still open for the native protocol** are `complete-delivery` and `native-to-model`, including `complete_validated_eligible_delivery_delay`, `availability_queue_verification_and_state_service_capacity`, `stale_parent_and_retention_bounds`, `wall_clock_skew_and_drift_bound`, `wall_to_monotonic_to_model_clock_mapping` and `activation_confirmation_and_recovery_clock_coverage`. All other qualification fields remain unchanged.

The next measurement must timestamp parent binding, complete provider readiness, receiver dependency availability, queue admission, clock eligibility, full validation, recovery and actual selection at every covered owner. Record preexisting backlog, interrupted intervals, censored observations and clock error bounds. A trace that lacks these cuts cannot certify the uniform deadline.

## Reproduce

Run from this directory with Python 3.11 or later. No network or Cargo build is needed.

```sh
sha256sum -c SHA256SUMS
python3 -B verify.py
python3 -B test_model.py
```

Optional checks compare with the earlier two-node experiment and run the unchanged upstream checkers from a trusted public checkout. The replay directory contains `replay.rs`, `run.py` and `observations/`. The source root contains `formal/`, `config/` and `trillionnium/`. The last example is a direct invocation of the upstream finite checker.

```sh
python3 -B verify.py --replay "$REPLAY_DIR"
python3 -B verify.py --source "$PUBLIC_SOURCE_ROOT"
python3 -B "$PUBLIC_SOURCE_ROOT/formal/pon-nakamoto-v1/dynamic_participation_v1.py" --check "$PWD/example.json"
```
