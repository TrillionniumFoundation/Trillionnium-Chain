# Conditional link tests for the pinned delivery archive

Compare two additional transmission stages. The optimistic one may use
the native receipt at the instant ownership transfer begins. The second
starts only after the recorded local delivery and full payload comparison.
The request clock is always the original demand time. No prior transmission.
Require one full serialized response per request, including repeated payloads.

For every trace check extra one-way propagation of 0 or 100 ms and end-to-end
budgets of 250 ms and 1 s from the original demand time. Derive a minimum
whole bit/s link for fluid preemption, with ties admitted at the deadline.
Compare earliest deadlines without interruption at the same rate. Also test
ideal preemptive operation at 8, 16 and 32 Mbit/s. Archive all misses.

This is conditional on the measured generation and read times remaining
unchanged when a separate reserved network is added. No hosted service or
other operator participates. No replacement of live responses by historical
ones. No allocation of native CPU or disk costs to a new link.
