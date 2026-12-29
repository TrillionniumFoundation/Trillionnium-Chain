# Reader clock accounting for completed native reports

This offline tool accepts a native report or its existing CI ZIP, without issuing requests, running the node or changing any gate. Run it after the existing collection and validation steps. It works on the seven sequential submissions, single-packet History pages, and independent confirmation in the recorded four-second scenario. It also accounts for a shorter contiguous prefix with at most one last unpaired History call. Other shapes require a different scope.

```sh
python3 -ISBO scripts/ci/test_confirmation_clock.py
python3 -ISBO scripts/ci/confirmation_clock.py --report "$OUT/confirmation/report.json"
python3 -ISBO scripts/ci/confirmation_clock.py --archive "$ARCHIVE" --project > reader.json
python3 -ISBO scripts/ci/confirmation_clock.py --replay reader.json
```

An archive must have a member named `from-zero-native/confirmation/report.json`. The standalone input is the raw report produced by the native test, before any summary conversion. Projection binds cursors, packet bodies, accepted imports and the reported confirmation to one chain inside that report. It keeps relative timings, counts, flags and the source report digest, omitting packets and identifiers. Replaying a projection assumes the original binding and cannot independently validate the omitted source. Retain the original report. The output supplies no qualification, work verification, finality, or activation authority.

## Interpretation

Times are integer nanoseconds. Use the same monotonic clock and sequential reader order as `tests/public_v3_from_zero.rs`. Every History span uses its own elapsed timer. That timer covers the reported request endpoints and can be slightly wider. Within the outer replay timer, History calls, replay calls and final confirmation are disjoint. Their measured durations plus the residual `outside` equal the outer duration. The caller thread CPU ledger is separate. A missing CPU reading leaves its component and residual unknown. CPU and elapsed span endpoints are sampled separately. Do not sum wall and CPU or use their difference as a particular wait attribution.

For a History call with recorded start b, end e, elapsed h, prior stop p and next replay start r, the unknown start of its elapsed timer lies in [max(p,e−h), min(b,r−h)]. The independent outer timer starts no earlier than the last submission end s and no later than the first call's right endpoint u. For measured outer duration W and last required timestamp t, its end lies in [max(s+W,t),u+W]. A final unpaired call must also finish no earlier than its prior stop plus its elapsed duration. When the native result explicitly grants in-window credit, the outer end cannot exceed 3,999,999,999. The test enumerates small integer placements against the interval computation.

The confirmation marker follows the actual confirmation call. The ordered differences in `post_import_to_marker_ns` are the gap from last replay end, final call duration, and gap to the marker. Neither the outer end nor the marker timestamps the later in-window check. The recorded boolean is preserved. The two-element budget interval is the strict slack at the outer end. Negative values measure a time deficit, without estimating the work remaining. Intersections with [0,4 s) bound the time physically spent before expiry and grant no completion credit.

When a complete first phase and a shorter second phase use the same seven-packet history, `matched` compares the same accepted prefix. It holds the first phase's tail to the outer end fixed and measures how much earlier the second prefix would have to finish to fit strictly inside four seconds. The alternative subtracts even the entire second prefix's History and unassigned time, as a limiting calculation. These are conditional timing diagnostics only. No operation is skipped. No new running time, future bound or pass is inferred.
