# Reopen a retained store before joining

**With 25% of a CPU, both 64-transfer receivers retaining 110 blocks and both 256-transfer receivers retaining 115 blocks finished the backlog within six seconds.** A smaller retained prefix of 110 blocks at load 256 produced one hit and one miss at eight seconds. These are observed points on one host. They establish neither a minimum nor a guarantee.

## What was measured

The [cold projection](../v10b_quota_entry/) removed earlier service costs from recorded traces without measuring reopening. This follow-up uses an [external Rust observer](observer.py) linked against the same six V10b libraries. A separate original producer and peer create the local packet archive, reference states and response bytes. The local fixture is test input. The joining path never installs any reference state.

For K greater than zero a fresh process opens an empty authenticated store. It decodes, admits, activates and checks blocks 1 through K and runs every due confirmation. It closes the store and exits. A new process opens the same durable store, checks the byte representation, identifier, height, timestamp and parent of every retained packet, recomputes the accumulated work, and compares the active state, ledger and selected tip. No earlier confirmation becomes a new positive. The receiver applies K+1 through 128 with the original calls and checks. It then closes and reopens again to recheck all packets, the full terminal state and recovery answers. With K zero the second process starts at genesis.

A 16-block pilot with K nine precedes the 24 main trials. The 12 settings run once in the listed [schedule](records.py) and again in reverse order. Prefix choices were informed by the exploratory cold study. The 25 services contain 46 successful joining processes, including both pilot processes. Each service used Linux CPU quota 25 ms per 100 ms, memory cap 2 GiB, zero swap allowance, 256 tasks and nice 10. Cgroup counters remained available despite a service manager deprecation warning. The CPU budget covers both owner processes within a trial. The local fixture producer runs separately. The host was shared.

An earlier pilot wrapper reused the executable digest variable while preparing the service environment. Its identity assertion stopped the wrapper before the first selector. The new variable is separate. During offline processing an incorrect test module reference in the offset check was corrected. Neither issue changed the measured receiver output.

## Request time and full cost

Each value starts just before opening the store, after loading local fixture bytes, and ends when all checks through 127 finish. A successor is gated until 10 s from that same origin. The entry counts require both completion through 127 by d and completion through 128 by 10 s + d. The latter remains fixed even when a busy reader reaches the gate late.

| Load | K | First pass, s | Reverse pass, s | 6 s | 8 s |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 0 | 24.409 | 25.102 | 0/2 | 0/2 |
| 64 | 104 | 7.099 | 7.599 | 0/2 | 2/2 |
| 64 | 110 | 5.509 | 5.629 | 2/2 | 2/2 |
| 64 | 116 | 3.901 | 3.801 | 2/2 | 2/2 |
| 64 | 122 | 1.704 | 1.800 | 2/2 | 2/2 |
| 64 | 126 | 0.500 | 0.495 | 2/2 | 2/2 |
| 256 | 0 | 33.529 | 36.406 | 0/2 | 0/2 |
| 256 | 110 | 7.488 | 8.003 | 0/2 | 1/2 |
| 256 | 115 | 5.593 | 5.486 | 2/2 | 2/2 |
| 256 | 120 | 3.210 | 3.509 | 2/2 | 2/2 |
| 256 | 123 | 1.903 | 1.901 | 2/2 | 2/2 |
| 256 | 126 | 0.676 | 0.608 | 2/2 | 2/2 |

The [full account](summary.json) measures both process lifetimes separately. At load 64 the total process elapsed time including prior work and waiting for the gate was 28.788–36.271 s with retained history, compared with 26.012–26.866 s for a fresh receiver. At load 256 these ranges were 39.309–46.346 s and 36.121–39.303 s respectively. The request improved by moving work earlier. Total process CPU times overlapped at both loads. There is no demonstrated reduction in total work.

Among retained cases the second process took 96.85–203.12 ms to open and recheck the prefix, including 5.18–87.06 ms beyond opening. Reading and decoding the local fixture took another 13.09–162.91 ms. Adding that measured input duration to every completion without moving the nominal deadlines did not change any classification. Process launch, transfer of artifacts, remote service and data availability remain outside both entry clocks. Earlier work reused the operating system cache on the same host. The last close, reopen and checks after 128 took another 1.103–2.387 s.

## Accounting and conditional proof

Let O be time to reach a fully checked retained prefix. All K inherited views are exposed at O. Later views use their actual observed completion marks. For the same ordered model as the [previous proof](../v10b_quota_entry/), sustainable entry at q requires q ≥ O and each view by the later of q and its own deadline. Write B and F for observed full completion through 127 and 128, respectively. If every completion is shifted later by the same nonnegative x with the same deadlines, entry at d is possible exactly when

    x ≤ min(d − B, 10 s + d − F).

All earlier obligations have matured by d and are covered by B. The last obligation matures after d and requires F. Both inequalities are necessary, so the smaller remaining margin is tight. This describes a uniform shift, without predicting service after a real change in input or scheduling. The 8 s miss at load 256, K 110 was 2,705,663 ns.

The [192 original cohort projections](formal.json) use 24 trajectories, two budgets, two input cost conventions and two cuts (earliest sustainable and requested). All preserve HOLD_NO_GO. A later successful entrance after all deadlines provides zero subsequent coverage. Of the 24 backlog measurements, 16 lay within the range of four fixed-cost cold projections for that K, three below and five above. All four K 126 measurements exceeded their ranges. The [calculator](handover.py) separates the opening difference and the change in suffix work. A cold range provides no upper service bound.

## Recheck

From this directory use Python 3.11+ with assertions enabled. Use a clean [V10b source checkout](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c) for the optional original checker. The [reader](records.py) reconstitutes stdout using the original control answers and pinned history. It verifies every process digest, response boundary, stage order and counter record. The original fixture binaries remain local.

```sh
python3 -B records.py observations
python3 -B handover.py | cmp - summary.json
python3 -B test_handover.py
python3 -B handover.py --source "$V10B" | cmp - formal.json
python3 -B test_handover.py --source "$V10B"
```

[repeat.py](repeat.py) consolidates the separate build, producer, pilot and run commands for the same Linux environment, user cgroup manager, Rust 1.95.0 and pinned offline Cargo JSON stream as the previous observer. Use a fresh private output. The checks require matching builds and exact fixture identities. Do not treat this local test file format as a network or snapshot protocol.

```sh
out=$(mktemp -d)
python3 -B repeat.py "$V10B" "$STREAM" "$out/run"
python3 -B records.py --archive "$out/run" "$out/replay"
python3 -B handover.py --folder "$out/replay"
```
