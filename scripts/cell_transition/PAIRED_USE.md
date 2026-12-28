# Paired next-use measurement

A transition [receipt](README.md) reports verified local bytes. A subsequent
task must supply its own observation. This offline reader separates the two
and reports the difference between a candidate and the parent on matched
tasks. It cannot grant CURRENT, FinalUse, consensus weight or payment.

## Preconditions

An independent campaign owner freezes the two TCV2 pins, exact workload,
single task per independent cluster, family of comparisons, scoring rules,
budget, eligibility and stop time before revealing outcomes. Retain that
manifest and the original observations outside this reader. Bind the
prospective revision to the realized switch receipt. The receipt captures the
immediately preceding local pin while the writer holds its admission lock.
The measured parent must equal that pin, even when rolling back. Seed and
legacy receipts without a predecessor are ineligible. The immediate local
predecessor may differ from the training ancestor of the candidate. A rollback to the same
bytes under a later revision is a separate trial. Take one final reading at
the fixed stop time. Repeated interim looks need a different statistical plan.

The caller verifies signatures, task provenance, the ancestry of the training artifact,
actual installation, model use, applicable revocation status and a common
measurement window. It supplies the elapsed interval and the original
outcome per task. NoUpdate does not switch the version and belongs in a
separate training-attempt record. Each cost entry includes both arms and
the assigned share of common costs, using a single, predefined unit.
Allocate shared costs once. Use zero for a genuinely free observation.
Do not report an efficiency estimate if measurement is unavailable.

## Interface and meaning

From this directory import Pair, Trial, Outcome and measure from paired_use.
Use a tuple of Pair(task, cluster) for the frozen roster. Build a Trial
with parent pin, switch receipt, roster, number of planned comparisons and
elapsed nanoseconds. Supply a tuple of Outcome records as shown in the
[executable examples](test_paired_use.py). A paired_use requires two Boolean
outcomes on the same task. Other terminal outcomes carry no scores.
Unreturned tasks and reported stops are listed separately. An absent
observation never becomes a tie or an inferred success.

For N predeclared pairs let W and L count candidate-only and parent-only
successes, and M count incomplete pairs. Every unknown difference lies in
[-1, 1]. Therefore the sharp identification interval for the empirical
accuracy difference is [(W−L−M)/N, (W−L+M)/N]. This is a missing-data bound,
with no population coverage guarantee. Observed pairs per second include
ties and losses. They measure service volume only. Net correct per cost is
(W−L) divided by total campaign cost on complete, positive-cost records.

When M is zero, conditional on W+L discordances and independent fair signs
under the null, the one-sided probability is the upper binomial tail at W.
The implementation sums integer coefficients using symmetry, then applies
a Bonferroni adjustment for the predeclared number of comparisons. No
discordances gives 1. Distinct labels alone cannot establish independence,
blind evaluation, fair signs or absence of selection bias. If those
assumptions lack external support, treat the number as arithmetic only.
A favorable result does not validate task retention or a second generation.

## Checks

From the repository root run the following commands.

```sh
python3 -B -m unittest discover -s scripts/cell_transition -v
python3 -B -O -m unittest discover -s scripts/cell_transition -v
```

The eight tests use an actual in-memory switch with synthetic fixture
bytes. They compare all tails through 12 signs against direct enumeration
and the missing-data interval against all ternary completions of eight
partially observed positions with a winning prefix. They also cover ties,
cost, revocation, clock-rate units, duplicate tasks, and mixed revisions.
No model was trained, loaded or evaluated by these tests.
