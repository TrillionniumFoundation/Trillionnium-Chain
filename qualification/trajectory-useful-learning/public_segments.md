# Keeping each journal record once

[Protocol](public_segments_protocol.md) · [Adapter](public_segments.py) · [Cost study](public_segments_cost.py) · [Byte counts](public_segments_cost.json) · [Process study](public_segments_run.py) · [Results](public_segments_results.json) · [Tests](test_public_segments.py)

After 32 successful advances on a synthetic local scope, the published segments occupied 52,296 logical bytes. Extrapolating [full copies](public_generation.md) from the same record lengths gives 776,952 bytes. This saves persistent space. Replaying every prefix still costs 33 native loads for a cold read at that point. Measured wall times were [366 ms](public_segments_time.json) and [366 ms](public_segments_repeat.json), including a new process per native load.

## Storage and work

Each advance appends a 1,461-byte suffix, with a separate 84-byte local head and 84-byte export at every position including zero. For n advances the published length is 168(n+1)+1461n. Full copies would occupy 168(n+1)+1461n(n+1)/2. The suffix is never used on its own as a receipt. Reconstruct every prefix in the registered scope's private scratch under the cooperating lock and reopen through the unchanged native interface. The next compare operates on exactly the verified predecessor. Only an atomic publication of the new directory changes the application-visible sequence.

The cost arrays contain explicit bytes passed to scratch writes by the adapter, native loads, cumulative journal lengths presented to those loads, and all native invocations including register and compare. The 32-advance writer used 594 native invocations, 865,656 adapter write bytes and presented 8,742,624 journal bytes over 561 loads. The final cold read alone presented 771,408 journal bytes. These are logical lengths. They exclude native writes, filesystem overhead, marker file, test control data and application objects. The linear retention bound leaves quadratic input length for a cold replay and cubic cumulative input length when a writer reconstructs every prefix each time.

## Interruption checks

Both complete runs reproduced the same structural results. Forward adoption and restoration each used four positions before publication with three consecutive exits per position. The two positions after publication were exercised once per direction. Across these 28 exits, unpublished work did not accumulate across repeated failures. The largest abandoned payload observed in this two-step experiment was 4,719 bytes. Every first read found precisely the pre-publication or post-publication version as expected. Two retries left one effective step. After restoration the original ID still returned version one. In four two-process races exactly one request advanced.

The adapter refused missing middle directories, earlier snapshots, missing and shortened suffixes and an unknown work entry. A control verifies that an unregistered directory cannot be used for scratch cleanup. The current reader checks all earlier exports. There is no separate device or counter for freshness. A complete rollback of local state, a lost final directory and power-loss durability are outside scope. This is a synthetic test with a single local lock, limited to 32 changes. No consumer benefit or payment is recorded.

## Reproduction

Use the [same probe](public_step.md) and a new working directory. Structural records must match. Timing may vary. All 24 tests in these five modules passed.

~~~sh
set -eu
out=$(mktemp -d)
python -B -m unittest test_public_segments test_public_generation test_public_step test_capacity_v3_owner test_capacity_v3_finite
for trial in a b; do
  python -B public_segments_cost.py "$PROBE" "$out/time-$trial.json" > "$out/cost-$trial.json"
  cmp public_segments_cost.json "$out/cost-$trial.json"
  python -B public_segments_run.py "$PROBE" > "$out/events-$trial.json"
  cmp public_segments_results.json "$out/events-$trial.json"
done
~~~
