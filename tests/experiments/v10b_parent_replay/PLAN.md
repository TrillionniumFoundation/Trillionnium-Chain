# Protocol fixed before the paired measurements

The receiver rebuilds its completed queries by walking the current packet parent
back to the anchor at the start of live delivery. Keep the same seven-window
checkpoint, not the test archive as a locator. The test archive still checks the
reopened packets independently at the end of each run.

Within one producer step, two calls to confirmations request the same queries,
view and timestamp as the first two saved answers. In the baseline, issue both
a second time. In the treatment, use their serialized responses from that step.
Always request the remaining five. Every answer is still checked on the receiver
both before and after the switch. Any answer or completed-set change rejects the run.

Use two short pilots then eight consecutive services in order ABBA BAAB.
Each service uses 25% of a CPU, 2 GiB and no swap. State and logs on tmpfs.
The first 120 of 128 blocks are retained. Run 80 more with one scheduled per
second after the ten-second lead and five clean owner changes.
Use the same one-second producer binding allowance and six-second scheduled
deadline as before. Report startup, maximum binding, worst delivery, CPU,
switch bytes and history reads for each service. Also check the unchanged
participation rules with explicit departures and reentries. Report admission
even when the stricter whole-service gate fails. No retuning or automatic
promotion on this sample. Treat timing differences as descriptive.
