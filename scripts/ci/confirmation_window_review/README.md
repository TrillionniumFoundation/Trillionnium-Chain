# Confirmation timing on two pinned source revisions

This directory contains observations only. It has no production, activation or finality authority.

## Inputs and scopes

The [main baseline](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042) and [other development baseline](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51159917565) supplied three archived native receipt sets each. Their workloads and hosts do not establish independence. The 18 artifact identities in inputs.json include two additional build-input archives. All 18 outer archive digests were checked. For each native run 54 inner files were rehashed. The test binary digest recorded before and after the run was compared. This reader never executes archived binaries.

Six baseline windows each confirmed one transaction. The other six windows acknowledged 42 submissions in total, received 27 in-window history responses and accepted 23 pages in-window. Only one window reported independent confirmation of its one required transaction. The seven submissions in one window belong to a single history. No public transaction rate or hardware ranking follows.

The main x64 observation spent 1,298.90 ms submitting, 105.17 ms reading history, and 2,496.43 ms replaying within a 3,904.21 ms observed business interval. The observation is censored at the four-second phase boundary. A missing completion time cannot be replaced by that boundary. Head polling runs concurrently. The accounting excludes those overlapping polls, clips measured stages to the business interval and retains the remainder explicitly. Internal page-level waits in summary.json cover the full calls and overlap other measurements. They must never be added to the stage totals.

## One response of lookahead

A hypothetical receiver may request the next response using an untrusted candidate cursor once the current response arrives. It keeps the tip fixed and commits nothing until normal verification succeeds in order. A mismatch discards the outstanding response. The replay checks all seven packet identities, cursor transitions and the final tip for each completed historical trace.

Let f_i be the observed fetch time, p_i the observed page replay time. Suppose service times remain fixed, there is one fetch in flight, no retries and one response of lookahead. Once verification of page i begins, the buffer is free to fetch page i+1. The next verification begins after both finish, a delay of max(p_i,f_{i+1}). Total cost equals f_1 plus the sum of these maxima plus p_n. The serial saving is the sum of min(p_i,f_{i+1}) and cannot exceed the sum of the later fetches. Other time is held constant. Seven completed observations imply 0.70% to 3.68% lower observed latency under this model, median 1.34%. Five censored observations receive no estimate. This is a scheduling calculation with fixed inputs. It cannot establish a native speedup or predict the feasibility of any missed deadline.

## Reproduce

Use Python 3.11 or later inside this directory. The first comparison needs only the files here. The other two use original ZIPs named by numeric artifact ID with the .zip extension in a separate directory. GitHub retention limits apply. The package excludes the archives themselves. Failure to acquire an expired input prevents that archive-level recheck.

```bash
set -euo pipefail
python3 -B offline.py | cmp - rollup.json
python3 -B replay_ci.py "$ARCHIVES" | cmp - summary.json
python3 -B lookahead.py "$ARCHIVES" | cmp - lookahead.json
```
