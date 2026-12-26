# Time eligibility of an observed prefix under three native backends

**A valid development history can contain an earlier timestamp peak.** At heights four through seven of the second schedule the tip-only threshold would be early by 40, 30, 20 and 10 seconds. The actual [stored-header checks](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6870-L6894) and [growth member walk](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs#L17-L52) defer these observations. Keep the full prefix condition on recovery, activation and confirmation.

## A conditional identity

Take a valid non-genesis prefix with timestamps t[1..h]. Hold the prefix and installed skew S fixed. The clock condition for one supplied unsigned integer observation u is the conjunction of t[i] ≤ u + S for every included header. Thus the first eligible tick is

    E(h) = max(0, max(t[1..h]) - S).

Taking the maximum is equivalent to checking every inequality because the right side is identical. The empty prefix has threshold zero. Subtract only after widening or clamping. The threshold increases monotonically as a prefix is extended, while individual timestamps need only exceed the applicable recent median. On a branch change the prefix must be selected again. For a continuous reference time x and observer error bounded by e seconds, floor(x − e) ≥ E(h) suffices for the time condition. If floor(x + e) < E(h), every such observer defers. This implication supplies no bound on e.

The [caller](clock.rs) signs one public fixture transfer per branch. It uses Legacy, AuthenticatedV1 and PermanentAccountGrowthV2 with the corresponding development mode. Each runs two eight-height schedules. The second advances to offset 190 and next uses 150, which is still above the recent median. The supplied offsets are seconds relative to each genesis. At each height it checks the packet at its own early tick, admits it at the prefix threshold, checks the early observed activation and unchanged active pointer, activates at equality, then reopens and invokes recovery. Recovery success alone supplies no fresh clock observation.

Both before and after reopening, the caller checks the history and one confirmation at E−1, E, E+1, E−1 and E. The two early pairs must return TimeDeferred, StaleContext and no owner stop. A later observation cannot cache a successful verdict for the earlier tick. Across the six branches the caller enforces 480 paired queries including 192 deferred pairs. These are counts of checked calls from the fixed control flow. The retained rows are one boundary record per height. Under these specific fixed targets, depth six first coincides with enough credit at height seven. No receipt is finalized or an execution grant. The revised caller selected the installed growth profile explicitly after the generic settings produced a profile refusal during setup.

## Host observations are separate

Four logical machines supplied 15 successful process samples across four trials. One result was unavailable. Each process recorded ten monotonic, wall, monotonic triples. The coordinator recorded integer milliseconds immediately before dispatch and after completing collection. Absolute epochs, machine identities and endpoints are excluded. In [brackets.json](brackets.json), the request is relative to the first dispatch. Triples are relative to that machine's first monotonic and wall readings separately. Only within-process monotonic order enters the check.

If the wall offsets are constant, wrappers preserve causal order and the coordinator does not step, a wall sample W between calls A and B has relative offset in [W − B, W − A]. The reader widens each end by one millisecond for quantization. It intersects these intervals within a machine, with no symmetry assumption about the transport. The largest difference of distinct machines' resulting endpoints is 11.118 s rounded upward. This is the width allowed on one side by these coarse observations under those assumptions. It is neither measured skew nor an installed drift or lifetime bound. Clock discontinuities, long gaps, suspend and precision changes require fresh evidence.

A separate parent spawned one child per check and bracketed its reads over nine trials on each machine. All 36 child wall samples fell between the parent wall readings. The monotonic readings did so on 27 trials. All nine remaining trials used the Python 3.9 macOS runtime. Its independent process origins cannot be compared in this manner. [Python's clock documentation](https://docs.python.org/3/library/time.html#time.monotonic) documents common macOS process origins from 3.10. This concerns the measurement harness. It implies no finding about Rust clock behavior. Carry intervals, explicit process identities and a separately bounded reference between epochs. Never assign cross-process duration by subtracting unmatched origins.

The [child rows](children.json) list the parent monotonic elapsed time, enclosed wall elapsed time, both child monotonic offsets from the parent start and child wall offset from the parent wall start, all in nanoseconds. The initial single check was followed by eight more per machine. [process_clock.py](process_clock.py) illustrates one local acquisition. Its local-relative output omits the original remote coordinator envelopes. The host runs and native fixtures do not share a clock mapping. The joint model parameters remain unset.

## Recheck

Run from this directory. The first commands use the retained records only. For the native repeat use the pinned V10b checkout and matching Cargo JSON stream from the [node replay build](../v10b_node_replay/README.md). In particular use the candidate library stream with its original dependency paths. The repeat compiles the caller in a fresh directory and compares all six output streams at the byte level.

```sh
python3 -B test_clock.py
python3 -B verify.py | cmp - summary.json
python3 -B native.py --source "$V10B" --cargo-json "$CARGO_STREAM"
```
