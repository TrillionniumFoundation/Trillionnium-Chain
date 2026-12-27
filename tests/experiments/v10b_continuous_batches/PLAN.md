# Fill interior slots in the elapsed-clock series

Retain the original 128-block prefix with 80 batches, a verified prior of
120, the same six libraries, settings, cadence and clock checks. Retain the
same handoff locations and final six empty successor blocks. The difference
is that every other live block carries 256 transfers, including blocks after
the first ten in each interior group of sixteen. All but the last six
blocks can then carry work and still get six successors inside the horizon.
Check every live answer at depths five and six, old and new pending sets,
the retiring read and both reopen inventories.

Run a 32-block short feasibility check at 1.15 s. Then run three 80-block
services at 10 s, 1.15 s, 10 s under 25% of a CPU, 2 GiB and zero swap
with the same independent 1,100 s cap as the elapsed-clock observations.
Retain trial order and any incomplete runs. Compare the 80-block end points
to the existing 50-batch control, with a ceiling of 74 fully observed
batches on the unchanged horizon. Count measured startup, producer binding
and original plan to full receipt separately. Estimate time from batch
construction to the new positive response using individual brackets.
One local service, prepared prefix, one relative clock and development
workload only. No claim about public network load or production operation.
